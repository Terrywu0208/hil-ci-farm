# uart-anomaly (Rust)

Parses UART logs from many farm runs and flags: stage-duration outliers
(cross-run median/MAD, legacy timestamped format), stage-sequence
deviations from the majority (the delivered v0.3 [STAGE] format has no
timestamps), sensor freezes (same temp >= 5 consecutive samples, from
[LOG] lines or v0.3 MEAS readings), and seq gaps/duplicates/disorder
(truncated logs).

    cargo run -- samples/normal1.log samples/frozen.log samples/truncated.log

Exit 0 = clean, 1 = anomalies, 2 = usage/IO error. Std-only, one file
(`src/main.rs`), `cargo test` for the unit tests. It is an analysis
tool, not a test oracle: it never feeds the git-bisect verdict.
