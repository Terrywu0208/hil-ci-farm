#!/usr/bin/env python3
"""Farm runner for the v0.7 signed-OTA Robot gate.

Drives renode-test (P1's harness class) on the farm's own suite
(inject/robot_ota/ota_signed.robot: clean / badcrc / badsig) with
the process discipline this sandbox taught us: renode-test runs
in its own process group (a plain timeout would orphan the
runner), each run gets its own results directory, and stale
Renode instances are killed first. Verdicts are parsed from the
Robot output XML into a manifest next to it.
"""
import argparse, json, os, re, signal, subprocess, sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    ap.add_argument("--timeout", type=int, default=1500)
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    p1 = Path(args.p1_repo).resolve()

    env = dict(os.environ, RENODE_HOME=args.renode_dir,
               P1_REPO=str(p1), TMPDIR=os.environ.get(
                   "TMPDIR", str(Path.home() / "sim-tools/tmp")))
    tc = Path.home() / "workspace" / "drone-flight-recorder-work" / \
        "toolchain" / "arm-gnu-toolchain-13.3.rel1-x86_64-arm-none-eabi" / "bin"
    if tc.exists():
        env["PATH"] = str(tc) + os.pathsep + env.get("PATH", "")
    venv_bin = str(Path.home() / "sim-tools/hilvenv/bin")
    env["PATH"] = venv_bin + os.pathsep + args.renode_dir + \
        os.pathsep + env["PATH"]

    subprocess.run(["make", "all"], cwd=p1, env=env, check=True,
                   capture_output=True)
    subprocess.run(["make", "sim-install"], cwd=p1, env=env, check=True,
                   capture_output=True)

    suite = Path(__file__).resolve().parent / "ota_signed.robot"
    results_dir = out / "renode-test-results"
    cmd = ["renode-test", "-r", str(results_dir),
           "--kill-stale-renode-instances", str(suite)]
    proc = subprocess.Popen(cmd, cwd=p1, env=env,
                            stdout=open(out / "renode-test.log", "wb"),
                            stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        rc = proc.wait(timeout=args.timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        rc = proc.wait()
        print(f"renode-test timed out after {args.timeout}s", flush=True)

    xml_path = results_dir / "results-ota_signed.robot.xml"
    cases = []
    if xml_path.exists():
        xml = xml_path.read_text(errors="replace")
        for m in re.finditer(
                r'<test id="[^"]*" name="([^"]+)"[^>]*>(.*?)</test>',
                xml, re.S):
            name, body = m.groups()
            st = re.search(r'<status status="(\w+)"', body)
            cases.append({"case": name,
                          "verdict": st.group(1) if st else "UNKNOWN"})
    manifest = {
        "gate": "signed OTA (contract v0.7), Robot/terminal-tester harness",
        "cases": cases,
        "renode_test_exit": rc,
        "timing_basis": "simulated (Renode virtual time)",
        "verdict": "PASS" if cases and all(
            c["verdict"] == "PASS" for c in cases) else "FAIL",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    for c in cases:
        print(f"{c['case']}: {c['verdict']}")
    print(json.dumps({"verdict": manifest["verdict"], "out": str(out)}))
    return 0 if manifest["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
