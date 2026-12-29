#!/usr/bin/env python3
"""One farm run against P2 (riscv-bootlab): artefact check + full-chain
boot via P2's run-qemu.sh, judged by the BOOT_OK sentinel in the
serial log. Produces serial.log / run-qemu-stdout.log / meta.json /
junit.xml in --out-dir.

Usage: run_p2.py --out-dir results/<dir>
Env: P2_REPO (riscv-bootlab), P2_WORKDIR (riscv-bootlab-w1).
"""
import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from orchestrator.run_p1 import junit_write
from targets.qemu.p2_target import P2QemuTarget


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p2-repo", default=os.environ.get("P2_REPO", ""))
    ap.add_argument("--p2-workdir", default=os.environ.get("P2_WORKDIR", ""))
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = P2QemuTarget(args.p2_repo, args.p2_workdir)

    build = target.build()
    boot = target.run_boot(out) if build["artefacts_present"] else \
        {"passed": False, "stages_matched": 0, "sentinel_seen": False}
    meta = {"target": target.name, "build": build, "boot": boot,
            "verdict": "PASS" if build["artefacts_present"] and boot["passed"] else "FAIL"}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    junit_write(out / "junit.xml", [
        ("artefacts_present", build["artefacts_present"], str(build["missing"])),
        ("boot_chain_sentinel", boot["passed"],
         f"stages {boot['stages_matched']}/4, sentinel={boot['sentinel_seen']}"),
    ])
    print(json.dumps({"verdict": meta["verdict"], "out": str(out),
                      "stages_matched": boot["stages_matched"]}, indent=2))
    return 0 if meta["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
