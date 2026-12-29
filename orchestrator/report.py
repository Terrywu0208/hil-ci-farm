#!/usr/bin/env python3
"""JUnit XML -> Markdown summary for GitHub Job Summary (plan: report chain).

Deliberately tiny and dependency-free: GitHub Actions does not render
JUnit XML by itself, and a third-party reporter action is one more thing
to trust on a public repo. This reads the junit file pytest already
emits and writes a Markdown table to stdout (the workflow appends it
to $GITHUB_STEP_SUMMARY) — and it must also work for FAILED runs, so
the workflow calls it with `if: always()`.

Usage: report.py <junit.xml> [--title "..."]
Exit code: 0 if all tests passed, 1 otherwise (the summary is printed
either way).
"""
import argparse, sys
import xml.etree.ElementTree as ET


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("junit")
    ap.add_argument("--title", default="HIL regression")
    args = ap.parse_args()

    root = ET.parse(args.junit).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    rows, total, failed, skipped = [], 0, 0, 0
    for suite in suites:
        for case in suite.iter("testcase"):
            total += 1
            name = f"{case.get('classname', '')}::{case.get('name', '')}".strip(":")
            dur = float(case.get("time", 0))
            status, detail = "PASS", ""
            for child in case:
                if child.tag == "failure":
                    status, failed = "FAIL", failed + 1
                    detail = (child.get("message") or "").splitlines()[0][:120] if child.get("message") else ""
                elif child.tag == "error":
                    status, failed = "ERROR", failed + 1
                    detail = (child.get("message") or "").splitlines()[0][:120] if child.get("message") else ""
                elif child.tag == "skipped":
                    status, skipped = "SKIP", skipped + 1
            rows.append((name, status, f"{dur:.2f}", detail))

    print(f"## {args.title}")
    print()
    print(f"**{total - failed}/{total} passed**, {skipped} skipped")
    print()
    print("| Test | Result | Time (s) | First failure line |")
    print("|---|---|---|---|")
    for name, status, dur, detail in rows:
        print(f"| {name} | {status} | {dur} | {detail} |")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
