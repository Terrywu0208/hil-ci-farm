#!/usr/bin/env python3
"""Point power-cut injection at P1's write-progress checkpoints.

Method (plan section 3.1, class A): run P1 in ONE Renode process via
P1's own sim/scripts/load.resc (contract section 3 — it registers the
`macro reset` that makes `machine Reset` behave like a hardware
reset in this Renode build; a bare Reset without the macro zeroes
PC/SP and halts the CPU). Flash is a MappedMemory: contents survive
`machine Reset` inside the process, which is exactly the persistence
a real power cut leaves behind. This is a SIMULATED cut (process-level
reset), not a relay cut — no voltage decay, no indeterminate bits;
see docs/honest-gaps.md.

Scenario: boot, let the logger commit records, and the moment the
Nth WP_LOG_PRE_COMMIT is seen on UART, reset. Then the moment the
Mth WP_LOG_POST_COMMIT of the NEXT boot is seen, reset again. After
each reset the firmware must come back with LOG_READY whose
recovered count is positive and non-decreasing, and writing must
resume (WP pairs + STATS keep flowing). BOOT_RECOVERY_UART at any
point fails the run.
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from targets.renode.session import RenodeSession

LOG_READY = re.compile(r"LOG_READY gen=(\d+) recovered=(\d+) erase_count=(\d+)")


def wait_for(uart: Path, needle_count: dict, timeout_s: float = 120.0) -> str:
    """Poll the UART file until every needle reaches its count."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        text = uart.read_text(errors="replace") if uart.exists() else ""
        if all(text.count(k) >= v for k, v in needle_count.items()):
            return text
        time.sleep(0.25)
    return uart.read_text(errors="replace") if uart.exists() else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    ap.add_argument("--pre-cut-at", type=int, default=3,
                    help="reset when this many WP_LOG_PRE_COMMIT seen (boot 1)")
    ap.add_argument("--post-cut-at", type=int, default=2,
                    help="reset when this many WP_LOG_POST_COMMIT seen (boot 2)")
    ap.add_argument("--extra-cycles", type=int, default=0,
                    help="additional POST_COMMIT cut cycles after the first two cuts (soak)")
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    p1 = Path(args.p1_repo)
    uart = out / "uart.log"
    console = out / "renode-console.log"

    env = dict(os.environ, RENODE_HOME=str(Path(args.renode_dir)))
    subprocess.run(["make", "sim-install"], cwd=p1, env=env,
                   check=True, capture_output=True)

    cuts = []
    with RenodeSession(args.renode_dir, p1, console) as s:
        # P1's own entry point: registers macro reset + loads images.
        s.cmd("include @sim/scripts/load.resc", settle=2.0)
        s.cmd(f"sysbus.usart2 CreateFileBackend @{uart} true", settle=0.5)
        s.cmd("start", settle=1.0)
        # Cut 1: at the Nth PRE_COMMIT of boot 1.
        text = wait_for(uart, {"WP_LOG_PRE_COMMIT": args.pre_cut_at})
        s.cmd("pause", settle=0.3)
        s.cmd("machine Reset", settle=0.5)
        cuts.append({"at": "WP_LOG_PRE_COMMIT", "occurrence": args.pre_cut_at,
                     "uart_bytes_before": len(text)})
        s.cmd("start", settle=1.0)
        # Boots 2..N: each must produce its own LOG_READY; cut each at
        # POST_COMMIT (boot 2 is the first of these, then any soak cycles).
        boots = 2 + args.extra_cycles
        for b in range(2, boots + 1):
            text = wait_for(uart, {"LOG_READY": b})
            text = wait_for(uart, {"WP_LOG_POST_COMMIT":
                                   text.count("WP_LOG_POST_COMMIT") + args.post_cut_at})
            s.cmd("pause", settle=0.3)
            s.cmd("machine Reset", settle=0.5)
            cuts.append({"at": "WP_LOG_POST_COMMIT", "occurrence": args.post_cut_at,
                         "boot": b, "uart_bytes_before": len(text)})
            s.cmd("start", settle=1.0)
        # Final boot: recovery + resumed writing is the verdict evidence.
        text = wait_for(uart, {"LOG_READY": boots + 1})
        text = wait_for(uart, {"WP_LOG_POST_COMMIT":
                               text.count("WP_LOG_POST_COMMIT") + 2})
        s.cmd("pause", settle=0.3)

    text = uart.read_text(errors="replace") if uart.exists() else ""
    readies = [(int(g), int(n), int(e)) for g, n, e in LOG_READY.findall(text)]
    recovered_seq = [n for _, n, _ in readies]
    monotonic = all(b >= a for a, b in zip(recovered_seq, recovered_seq[1:]))
    after_last = text.rsplit("LOG_READY", 1)[-1] if "LOG_READY" in text else ""
    commits_after_last = after_last.count("WP_LOG_POST_COMMIT")
    stats_after_last = after_last.count("STATS")
    # Writing resumption is proven by commits after the final boot's
    # LOG_READY (a STATS line is NOT required: STATS ticks ~1/s while
    # two commits can land well inside one tick — the first version
    # of this verdict demanded a STATS and failed a healthy run).
    verdict = (
        len(readies) >= 3
        and all(n > 0 for n in recovered_seq[1:])
        and monotonic
        and commits_after_last >= 2
        and "BOOT_RECOVERY_UART" not in text
    )
    manifest = {"injection": "point power-cut at WP checkpoints (simulated, in-process reset)",
                "method": "load.resc macro reset + machine Reset; flash (MappedMemory) persists in-process",
                "cuts": cuts,
                "log_ready_sequence": [
                    {"gen": g, "recovered": n, "erase_count": e}
                    for g, n, e in readies],
                "recovered_monotonic_non_decreasing": monotonic,
                "commits_after_final_boot": commits_after_last,
                "stats_lines_after_final_boot": stats_after_last,
                "boot_recovery_uart_seen": "BOOT_RECOVERY_UART" in text,
                "timing_basis": "simulated (Renode virtual time)",
                "verdict": "PASS" if verdict else "FAIL"}
    (out / "inject-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
