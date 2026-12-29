#!/usr/bin/env python3
"""Flaky-test quarantine (plan section 2.5).

Scans farm run history (results/*/junit.xml), classifies each test:
- stable-pass / stable-fail: same outcome in every recent run
- flaky: mixed outcomes in the recent window -> quarantined

A quarantined test still runs and is reported, but it does not block
the merge gate; the main suite stays trustworthy, which is the whole
point — a gate people stop believing gets bypassed. Two consecutive
passes mark a quarantined test as a release candidate (reported, not
auto-released: a human/farm decision).

Usage: quarantine.py [--results results] [--window 10] [--out quarantine.json]
"""
import argparse, json
import xml.etree.ElementTree as ET
from pathlib import Path


def collect(results_dir: Path) -> dict[str, list[bool]]:
    history: dict[str, list[bool]] = {}
    for junit in sorted(results_dir.glob("*/junit.xml")):
        root = ET.parse(junit).getroot()
        for case in root.iter("testcase"):
            name = f"{case.get('classname')}::{case.get('name')}"
            failed = case.find("failure") is not None or case.find("error") is not None
            skipped = case.find("skipped") is not None
            if not skipped:
                history.setdefault(name, []).append(not failed)
    return history


def classify(history: dict[str, list[bool]], window: int) -> dict:
    out = {}
    for name, outcomes in history.items():
        recent = outcomes[-window:]
        passes, fails = recent.count(True), recent.count(False)
        if passes and fails:
            status = "flaky-quarantined"
        elif fails:
            status = "stable-fail"
        else:
            status = "stable-pass"
        release_candidate = status == "flaky-quarantined" and \
            len(recent) >= 2 and recent[-1] and recent[-2]
        out[name] = {"status": status, "recent": recent,
                     "release_candidate": release_candidate}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--window", type=int, default=10)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    result = classify(collect(Path(args.results)), args.window)
    text = json.dumps(result, indent=2)
    if args.out:
        Path(args.out).write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
