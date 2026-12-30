//! uart-anomaly — parse UART logs from many farm runs and flag anomalies.
//!
//! The only Rust component in hil-ci-farm, kept deliberately tiny
//! (std-only, one file). It is an analysis tool, NOT a test oracle:
//! it stays out of the git-bisect verdict path (plan section 4).
//!
//! Marker grammar (the P1/P2 UART contract, docs/interfaces/):
//!   Delivered v0.3 (P1, since 2026-12-29):
//!     [STAGE] <NAME> k=v ...        (ordered stage sequence, no timestamps)
//!     MEAS temp_c_x100=<int> press_pa=<int> hum_rh_x1024=<int>
//!   Legacy proposal format (kept working):
//!     [BOOT] stage=<name> t_ms=<int>
//!     [LOG]  seq=<int> t_ms=<int> temp=<float>
//! Lines that do not match are ignored but counted as unparsed.
//!
//! Checks 1 and 4 need timestamps, so they only fire on legacy-format
//! logs; check 4b (stage-sequence consistency across runs) is the
//! v0.3 counterpart. Freeze/seq checks apply to whichever sample
//! stream a log carries ([LOG] lines, or MEAS readings in order).
//!
//! Checks:
//!   1. Per-stage durations per run; across runs, a stage duration is
//!      flagged when it deviates from the cross-run median by more than
//!      max(3 * MAD, 20% of median). Robust stats on purpose: one bad
//!      run must not move the baseline the way mean/std would let it.
//!   2. Sensor freeze: the same temp value repeated >= FREEZE_N
//!      consecutive [LOG] samples (mirrors P1's sensor-freeze injection,
//!      so this tool doubles as that scenario's second pair of eyes).
//!   3. Sequence integrity: missing / duplicate / out-of-order seq
//!      (catches logs truncated by simulated power-cuts).
//!
//! Exit code: 0 = no anomalies, 1 = anomalies found, 2 = usage/IO error.

use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::process::ExitCode;

const FREEZE_N: usize = 5;

#[derive(Debug, Default)]
struct RunData {
    name: String,
    /// stage name -> t_ms at which the stage marker was printed
    boot_marks: Vec<(String, i64)>,
    /// (seq, temp) per [LOG] line, in file order
    samples: Vec<(i64, String)>,
    /// v0.3 [STAGE] names, in file order
    stage_seq: Vec<String>,
    unparsed: usize,
}

fn field<'a>(line: &'a str, key: &str) -> Option<&'a str> {
    for tok in line.split_whitespace() {
        if let Some(v) = tok.strip_prefix(key) {
            if let Some(v) = v.strip_prefix('=') {
                return Some(v);
            }
        }
    }
    None
}

fn parse_run(name: &str, text: &str) -> RunData {
    let mut run = RunData { name: name.to_string(), ..Default::default() };
    for line in text.lines() {
        if line.starts_with("[BOOT]") {
            if let (Some(stage), Some(t)) = (field(line, "stage"), field(line, "t_ms")) {
                if let Ok(t) = t.parse::<i64>() {
                    run.boot_marks.push((stage.to_string(), t));
                    continue;
                }
            }
            run.unparsed += 1;
        } else if line.starts_with("[STAGE]") {
            // [STAGE] <NAME> k=v ... — the name is the second token.
            match line.split_whitespace().nth(1) {
                Some(name) => {
                    run.stage_seq.push(name.to_string());
                    continue;
                }
                None => run.unparsed += 1,
            }
        } else if line.starts_with("MEAS ") {
            // v0.3 one-shot (for now) compensated reading; feed it to
            // the sample stream so freeze detection works unchanged
            // the day MEAS starts repeating in the sample loop.
            if let Some(temp) = field(line, "temp_c_x100") {
                let seq = run.samples.len() as i64 + 1;
                run.samples.push((seq, temp.to_string()));
                continue;
            }
            run.unparsed += 1;
        } else if line.starts_with("[LOG]") {
            if let (Some(seq), Some(temp)) = (field(line, "seq"), field(line, "temp")) {
                if let Ok(seq) = seq.parse::<i64>() {
                    run.samples.push((seq, temp.to_string()));
                    continue;
                }
            }
            run.unparsed += 1;
        } else if !line.trim().is_empty() {
            run.unparsed += 1;
        }
    }
    run
}

/// stage durations: time from this stage's marker to the next stage's marker
fn stage_durations(run: &RunData) -> Vec<(String, i64)> {
    let mut out = Vec::new();
    for w in run.boot_marks.windows(2) {
        out.push((w[0].0.clone(), w[1].1 - w[0].1));
    }
    out
}

fn median(mut v: Vec<f64>) -> f64 {
    v.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let n = v.len();
    if n == 0 { return 0.0; }
    if n % 2 == 1 { v[n / 2] } else { (v[n / 2 - 1] + v[n / 2]) / 2.0 }
}

fn mad(values: &[f64], med: f64) -> f64 {
    median(values.iter().map(|x| (x - med).abs()).collect())
}

fn check_freeze(run: &RunData, anomalies: &mut Vec<String>) {
    let mut streak = 1usize;
    for w in run.samples.windows(2) {
        if w[1].1 == w[0].1 {
            streak += 1;
            if streak == FREEZE_N {
                anomalies.push(format!(
                    "{}: sensor freeze: temp={} repeated >= {} consecutive samples (at seq {})",
                    run.name, w[1].1, FREEZE_N, w[1].0
                ));
            }
        } else {
            streak = 1;
        }
    }
}

fn check_seq(run: &RunData, anomalies: &mut Vec<String>) {
    let mut prev: Option<i64> = None;
    for (seq, _) in &run.samples {
        if let Some(p) = prev {
            if *seq == p {
                anomalies.push(format!("{}: duplicate seq {}", run.name, seq));
            } else if *seq < p {
                anomalies.push(format!("{}: out-of-order seq {} after {}", run.name, seq, p));
            } else if *seq > p + 1 {
                anomalies.push(format!(
                    "{}: missing seq {}..{} (gap after {})",
                    run.name, p + 1, seq - 1, p
                ));
            }
        }
        prev = Some(*seq);
    }
}

/// v0.3 logs carry no timestamps, so durations are unavailable; the
/// cross-run check is sequence consistency instead. The canonical
/// sequence is the one the majority of runs share (ties: first seen).
fn check_stage_sequences(runs: &[RunData], anomalies: &mut Vec<String>) {
    let with_seq: Vec<&RunData> = runs.iter().filter(|r| !r.stage_seq.is_empty()).collect();
    if with_seq.len() < 2 {
        return;
    }
    let mut counts: BTreeMap<&Vec<String>, usize> = BTreeMap::new();
    for r in &with_seq {
        *counts.entry(&r.stage_seq).or_default() += 1;
    }
    let canonical = counts.iter().max_by_key(|(_, c)| *c).map(|(s, _)| *s).unwrap();
    for r in &with_seq {
        if r.stage_seq != *canonical {
            anomalies.push(format!(
                "{}: stage sequence differs from the majority: got [{}], expected [{}]",
                r.name,
                r.stage_seq.join(", "),
                canonical.join(", ")
            ));
        }
    }
}

fn check_stage_outliers(runs: &[RunData], anomalies: &mut Vec<String>) {
    // stage -> [(run name, duration)]
    let mut by_stage: BTreeMap<String, Vec<(String, i64)>> = BTreeMap::new();
    for run in runs {
        for (stage, dur) in stage_durations(run) {
            by_stage.entry(stage).or_default().push((run.name.clone(), dur));
        }
    }
    for (stage, vals) in &by_stage {
        if vals.len() < 3 {
            continue; // not enough runs for a baseline; say nothing rather than guess
        }
        let ds: Vec<f64> = vals.iter().map(|(_, d)| *d as f64).collect();
        let med = median(ds.clone());
        let threshold = (3.0 * mad(&ds, med)).max(0.20 * med.abs());
        for (name, d) in vals {
            if (*d as f64 - med).abs() > threshold {
                anomalies.push(format!(
                    "{}: stage '{}' duration {} ms deviates from cross-run median {:.1} ms (threshold {:.1})",
                    name, stage, d, med, threshold
                ));
            }
        }
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        eprintln!("usage: uart-anomaly <uart.log> [more.log ...]");
        return ExitCode::from(2);
    }
    let mut runs = Vec::new();
    for path in &args {
        match fs::read_to_string(path) {
            Ok(text) => runs.push(parse_run(path, &text)),
            Err(e) => {
                eprintln!("cannot read {}: {}", path, e);
                return ExitCode::from(2);
            }
        }
    }
    let mut anomalies = Vec::new();
    for run in &runs {
        println!(
            "run {}: {} boot stages, {} v0.3 stages, {} samples, {} unparsed lines",
            run.name,
            run.boot_marks.len(),
            run.stage_seq.len(),
            run.samples.len(),
            run.unparsed
        );
        if !run.stage_seq.is_empty() {
            println!("  stages: {}", run.stage_seq.join(" -> "));
        }
        for (stage, dur) in stage_durations(run) {
            println!("  stage {:<12} {} ms", stage, dur);
        }
        check_freeze(run, &mut anomalies);
        check_seq(run, &mut anomalies);
    }
    check_stage_outliers(&runs, &mut anomalies);
    check_stage_sequences(&runs, &mut anomalies);
    if anomalies.is_empty() {
        println!("OK: no anomalies");
        ExitCode::from(0)
    } else {
        println!("ANOMALIES ({}):", anomalies.len());
        for a in &anomalies {
            println!("  - {}", a);
        }
        ExitCode::from(1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_markers() {
        let run = parse_run("x", "[BOOT] stage=spl t_ms=0\n[BOOT] stage=app t_ms=30\n[LOG] seq=1 t_ms=5 temp=36.5\nnoise\n");
        assert_eq!(run.boot_marks.len(), 2);
        assert_eq!(stage_durations(&run), vec![("spl".to_string(), 30)]);
        assert_eq!(run.samples.len(), 1);
        assert_eq!(run.unparsed, 1);
    }

    #[test]
    fn detects_freeze_and_gap() {
        let mut text = String::new();
        for i in 1..=6 {
            text += &format!("[LOG] seq={} t_ms={} temp=36.5\n", i, i * 100);
        }
        text += "[LOG] seq=9 t_ms=900 temp=36.6\n";
        let run = parse_run("f", &text);
        let mut a = Vec::new();
        check_freeze(&run, &mut a);
        check_seq(&run, &mut a);
        assert_eq!(a.len(), 2, "{:?}", a);
    }

    #[test]
    fn parses_v03_format() {
        let text = "[STAGE] BOOT_START build=dev\n[STAGE] BOOT_JUMP slot=A\nMEAS temp_c_x100=2150 press_pa=110000 hum_rh_x1024=1851\n[STAGE] SAMPLE_LOOP_START rate_hz=50\n";
        let run = parse_run("v03", text);
        assert_eq!(run.stage_seq, vec!["BOOT_START", "BOOT_JUMP", "SAMPLE_LOOP_START"]);
        assert_eq!(run.samples.len(), 1);
        assert_eq!(run.samples[0].1, "2150");
        assert_eq!(run.unparsed, 0);
    }

    #[test]
    fn flags_sequence_mismatch() {
        let good = parse_run("g", "[STAGE] A\n[STAGE] B\n");
        let good2 = parse_run("g2", "[STAGE] A\n[STAGE] B\n");
        let bad = parse_run("b", "[STAGE] A\n[STAGE] RECOVERY\n");
        let mut a = Vec::new();
        check_stage_sequences(&[good, good2, bad], &mut a);
        assert_eq!(a.len(), 1, "{:?}", a);
        assert!(a[0].contains("b:"));
    }

    #[test]
    fn median_and_mad() {
        assert_eq!(median(vec![1.0, 2.0, 3.0]), 2.0);
        assert_eq!(median(vec![1.0, 2.0, 3.0, 4.0]), 2.5);
        assert_eq!(mad(&[10.0, 11.0, 12.0], 11.0), 1.0);
    }
}
