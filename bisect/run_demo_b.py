#!/usr/bin/env python3
"""Planted-bug bisect acceptance demo, script B: the skip path (plan 4.3).

Same toy repo as script A, but commits 4 and 5 do not even compile.
The sanitizing wrapper must answer 125 (skip) for them — never "bad" —
and the bisect must still converge on the planted bug at commit 9.

Two assertions per repeat:
  1. wrapper exits exactly 125 on each broken commit (checked directly);
  2. `git bisect run` names the planted commit as first bad.

Usage: python3 run_demo_b.py [--repeats 3]
Writes results/bisect-demo-b-<date>.json.
"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOY_GEN = ROOT / "tests" / "toy" / "make_toy_repo.py"
WRAPPER = HERE / "bisect_check.sh"
BROKEN = "4,5"


def sh(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def one_run(idx):
    tmp = Path(tempfile.mkdtemp(prefix=f"hil-bisect-demoB-{idx}-"))
    repo = tmp / "toy"
    gen = sh([sys.executable, str(TOY_GEN), str(repo), "--broken", BROKEN])
    if gen.returncode != 0:
        return {"run": idx, "error": "generator failed", "detail": gen.stderr[-500:]}
    planted = json.loads((tmp / "planted.json").read_text())

    # Assertion 1: wrapper says 125 (skip) on every broken commit.
    skip_ok = True
    for sha in planted["broken_shas"].values():
        sh(["git", "-C", str(repo), "checkout", "-q", sha])
        rc = sh(["sh", str(WRAPPER)], cwd=repo).returncode
        if rc != 125:
            skip_ok = False
    sh(["git", "-C", str(repo), "checkout", "-q", "main"])

    # Assertion 2: bisect still converges on the planted commit.
    sh(["git", "-C", str(repo), "bisect", "reset"])
    sh(["git", "-C", str(repo), "bisect", "start", "HEAD", planted["first_sha"]])
    run = sh(["git", "-C", str(repo), "bisect", "run", "sh", str(WRAPPER)], cwd=repo)
    out = run.stdout + run.stderr
    # Primary source: the refs/bisect/bad ref git maintains — parsing the
    # human-readable output is version-sensitive (it changed wording across
    # git releases), the ref is not. Fall back to the classic line anyway.
    ref = sh(["git", "-C", str(repo), "rev-parse", "refs/bisect/bad"])
    found = ref.stdout.strip() if ref.returncode == 0 else None
    if not found:
        m = re.search(r"^([0-9a-f]{40}) is the first bad commit", out, re.M)
        found = m.group(1) if m else None
    sh(["git", "-C", str(repo), "bisect", "reset"])
    shutil.rmtree(tmp, ignore_errors=True)
    return {"run": idx, "wrapper_skip_125_on_broken": skip_ok,
            "planted_sha": planted["planted_sha"], "found_sha": found,
            "hit": found == planted["planted_sha"] and skip_ok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()
    results = [one_run(i + 1) for i in range(args.repeats)]
    hits = sum(1 for r in results if r.get("hit"))
    summary = {"demo": "planted-bug bisect with unbuildable commits, script B",
               "broken_commits": [4, 5], "repeats": args.repeats,
               "hits": hits, "hit_rate": f"{hits}/{args.repeats}", "runs": results}
    print(json.dumps(summary, indent=2))
    outdir = ROOT / "results"
    outdir.mkdir(exist_ok=True)
    from datetime import date
    outfile = outdir / f"bisect-demo-b-{date.today().isoformat()}.json"
    outfile.write_text(json.dumps(summary, indent=2))
    print(f"wrote {outfile}")
    return 0 if hits == args.repeats else 1


if __name__ == "__main__":
    sys.exit(main())
