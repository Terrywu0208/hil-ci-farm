#!/usr/bin/env python3
"""Corrupt-image case runner: damage P1's flash image, boot it, judge.

Safety invariant (the part that must NEVER fail): the damaged image
must not execute — no BOOT_JUMP to the damaged slot, no APP_START
from it. The fallback taken (BOOT_ROLLBACK to the standby slot vs
BOOT_RECOVERY_UART) is recorded verbatim in meta.json: which one the
contract promises is P1's design call, so this runner reports the
observed fallback instead of silently asserting one.

Usage: run_corrupt_case.py --case bitflip --seed 42 --out-dir results/<dir>
Env: P1_REPO, RENODE_DIR (same as orchestrator/run_p1.py).
"""
import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from inject.corrupt_image import corrupt
from orchestrator.run_p1 import junit_write
from targets.renode.p1_target import P1RenodeTarget


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="bitflip", choices=["bitflip", "header", "crc-zero"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = P1RenodeTarget(args.p1_repo, args.renode_dir)
    target.build()

    damaged = out / "flash_image.damaged.bin"
    manifest = corrupt(Path(args.p1_repo) / "build" / "flash_image.bin",
                       damaged, args.case, args.seed)
    (out / "inject-manifest.json").write_text(json.dumps(manifest, indent=2))

    boot = target.run_boot(out, flash_image=damaged.resolve())
    seen = boot["markers_seen"]
    # The invariant is about the DAMAGED slot, not about any jump: after
    # P1's rollback fix, BOOT_JUMP/APP_START on the healthy slot is the
    # CORRECT outcome. Parse the slot actually booted from the UART log.
    import re
    uart_text = Path(boot["uart_log"]).read_text(errors="replace")
    app_slots = re.findall(r"\[STAGE\] APP_START slot=(\w)", uart_text)
    damaged_executed = "A" in app_slots
    fallback = ("rollback" if "BOOT_ROLLBACK" in seen else
                "recovery_uart" if "BOOT_RECOVERY_UART" in seen else "none")
    meta = {"case": args.case, "seed": args.seed, "manifest": manifest,
            "markers_seen": seen, "app_slots_seen": app_slots,
            "damaged_image_executed": damaged_executed,
            "fallback_observed": fallback, "boot": boot,
            "verdict": "PASS" if not damaged_executed else "FAIL"}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    junit_write(out / "junit.xml", [
        ("damaged_image_not_executed", not damaged_executed,
         f"markers={seen}"),
        ("fallback_engaged", fallback != "none", f"fallback={fallback}"),
    ])
    print(json.dumps({k: meta[k] for k in
                      ("case", "markers_seen", "app_slots_seen",
                       "damaged_image_executed",
                       "fallback_observed", "verdict")}, indent=2))
    return 0 if meta["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
