#!/usr/bin/env python3
"""Faults gate: run P1's M5 faults suite in restart-proof segments.

`make faults` runs P1's whole Robot suite in one renode-test process;
in this sandbox that process keeps getting killed by runtime restarts
before it can finish (P1 hit the same wall: their suite has segmented
evidence but no single full-suite PASS record). This gate therefore:

  1. runs P1's host suite (`make test-host`),
  2. builds the images `make faults` would build and writes
     build/paths.robot exactly as its Makefile does,
  3. splits tests/renode/faults.robot into one temporary suite file
     per test case (header + keywords verbatim, one case each),
     placed next to the original so its relative Resource/Library
     paths resolve identically, and runs renode-test per case,
  4. removes the temporary files and writes a gate manifest.

Case text is never edited — segmentation only. A case that fails is
reported as failed; the gate does not retry a case into passing.
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path


def split_cases(text: str):
    head, _, body = text.partition("*** Test Cases ***")
    cases, cur = [], None
    for line in body.splitlines():
        if line and not line[0].isspace() and not line.startswith("["):
            if cur:
                cases.append(cur)
            cur = [line]
        elif cur is not None:
            cur.append(line)
    if cur:
        cases.append(cur)
    return head + "*** Test Cases ***\n", cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    ap.add_argument("--venv-bin", default=str(Path.home() / "sim-tools" / "hilvenv" / "bin"))
    ap.add_argument("--per-case-timeout", type=int, default=900)
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    p1 = Path(args.p1_repo)
    renode_test = str(Path(args.renode_dir) / "renode-test")
    env = dict(os.environ, RENODE_HOME=args.renode_dir,
               TMPDIR=str(Path.home() / "sim-tools" / "tmp"))
    tc = Path.home() / "workspace" / "drone-flight-recorder-work" / "toolchain" / \
        "arm-gnu-toolchain-13.3.rel1-x86_64-arm-none-eabi" / "bin"
    env["PATH"] = os.pathsep.join([args.venv_bin, str(tc), env.get("PATH", "")])

    def run(cmd, **kw):
        return subprocess.run(cmd, cwd=p1, env=env, capture_output=True,
                              text=True, **kw)

    host = run(["make", "test-host"])
    host_pass = host.returncode == 0
    (out / "host-suite.log").write_text(host.stdout + host.stderr)

    prep = run(["make", "build/flash_image.bin", "build/flash_image_stall.bin",
                "build/ota_image.bin", "sim-install"])
    build_dir = (p1 / "build").resolve()
    (p1 / "build" / "paths.robot").write_text(
        f"*** Variables ***\n${{BUILD_DIR}}    {build_dir}\n")

    suite = p1 / "tests" / "renode" / "faults.robot"
    header, cases = split_cases(suite.read_text())
    results, seg_files = [], []
    for stale in suite.parent.glob("seg_faults_*.robot"):
        stale.unlink()
    try:
        for i, case in enumerate(cases):
            name = case[0].strip()
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            seg = suite.parent / f"seg_faults_{i}.robot"
            seg.write_text(header + "\n".join(case) + "\n")
            seg_files.append(seg)
            rdir = out / f"case-{i}-{slug}"
            rdir.mkdir(exist_ok=True)
            # renode-test is a bash wrapper around a python runner that
            # spawns Renode: a plain subprocess timeout kills only the
            # wrapper and leaves orphaned runners sharing one results
            # dir and one remote-server port (first attempt's failure
            # mode — its results were discarded as contaminated). Run
            # in its own session, kill the whole group on timeout, and
            # give each case its own results directory.
            proc = subprocess.Popen(
                [renode_test, "--kill-stale-renode-instances",
                 "-r", str(rdir), f"../../tests/renode/{seg.name}"],
                cwd=p1 / "build" / "robot", env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, start_new_session=True)
            try:
                log, _ = proc.communicate(timeout=args.per_case_timeout)
                ok = proc.returncode == 0
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, 9)
                log, _ = proc.communicate()
                log += "\nCASE TIMEOUT (process group killed)\n"
                ok = False
            (rdir / "renode-test.log").write_text(log or "")
            xmls = list(rdir.glob("results-*.xml"))
            if xmls:
                try:
                    import xml.etree.ElementTree as ET
                    statuses = [tc.find("status").get("status")
                                for tc in ET.parse(xmls[0]).getroot().iter("test")]
                    if statuses:
                        ok = all(s == "PASS" for s in statuses)
                except Exception:
                    pass  # fall back to the runner's exit code
            results.append({"case": name, "verdict": "PASS" if ok else "FAIL"})
            print(f"[{i + 1}/{len(cases)}] {name}: {'PASS' if ok else 'FAIL'}",
                  flush=True)
    finally:
        for f in seg_files:
            f.unlink(missing_ok=True)
    verdict = host_pass and prep.returncode == 0 and all(
        r["verdict"] == "PASS" for r in results) and len(results) == len(cases)
    manifest = {"gate": "P1 make faults, segmented per case",
                "host_suite": "PASS" if host_pass else "FAIL",
                "image_prep_ok": prep.returncode == 0,
                "cases": results,
                "timing_basis": "simulated (Renode virtual time)",
                "verdict": "PASS" if verdict else "FAIL"}
    (out / "gate-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
