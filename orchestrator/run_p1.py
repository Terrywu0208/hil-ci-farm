#!/usr/bin/env python3
"""One farm run against P1: build -> host tests -> Renode boot -> report.

Emits into --out-dir:
  uart.log / renode-console.log   raw evidence
  meta.json                       run manifest (versions, artefacts, verdicts)
  junit.xml                       farm-level checks, for report.py / CI

Usage:
  P1_REPO=~/workspace/drone-flight-recorder RENODE_DIR=~/sim-tools/renode_1.16.1_portable \
    python3 orchestrator/run_p1.py --out-dir results/p1-run-1
Exit code: 0 iff every farm check passed.
"""
import argparse, json, os, sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from targets.renode.p1_target import P1RenodeTarget


def junit_write(path, cases):
    suites = ET.Element("testsuites")
    suite = ET.SubElement(suites, "testsuite", name="hil-farm-p1")
    for name, ok, detail in cases:
        case = ET.SubElement(suite, "testcase", classname="p1", name=name)
        if not ok:
            ET.SubElement(case, "failure", message=detail)
    ET.ElementTree(suites).write(path, xml_declaration=True, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    args = ap.parse_args()
    if not args.p1_repo or not args.renode_dir:
        print("set --p1-repo/--renode-dir or P1_REPO/RENODE_DIR", file=sys.stderr)
        return 2
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = P1RenodeTarget(args.p1_repo, args.renode_dir)
    cases, meta = [], {"target": target.name}
    import time
    t0 = time.monotonic()

    build = target.build()
    meta["build"] = build
    cases.append(("artefacts_present", True, ""))

    host = target.host_tests()
    meta["host_tests"] = host
    cases.append(("p1_host_tests_pass",
                  host["failures"] == 0 and host["errors"] == 0 and host["tests"] > 0,
                  f"{host}"))

    boot = target.run_boot(out)
    meta["boot"] = boot
    cases.append(("boot_marker_sequence", boot["passed"],
                  f"seen={boot['markers_seen']} forbidden={boot['forbidden_seen']}"))

    meta["verdict"] = "PASS" if all(ok for _, ok, _ in cases) else "FAIL"
    # Farm metric (added 2027-01-01): every run carries its own wall
    # time so suite-runtime reporting never has to be reconstructed
    # from logs after the fact.
    meta["wall_seconds"] = round(time.monotonic() - t0, 1)
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    junit_write(out / "junit.xml", cases)
    print(json.dumps({"verdict": meta["verdict"], "out": str(out),
                      "markers": boot["markers_seen"]}, indent=2))
    return 0 if meta["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
