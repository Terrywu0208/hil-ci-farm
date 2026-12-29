#!/usr/bin/env python3
"""Planted-bug bisect acceptance demo (plan section 4.3, script A).

Generates the toy repo (14 commits, bug planted at commit 9), then runs
`git bisect run` unattended with the sanitizing wrapper in this folder.
Repeats the whole run N times (default 3) and reports the hit rate:
a single lucky run is not a verified capability.

Usage: python3 run_demo.py [--repeats 3] [--keep]
Writes: results/bisect-demo-<date>.json next to this file's repo root
(or prints only, with --keep also keeping the temp toy repos).
"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOY_GEN = ROOT / "tests" / "toy" / "make_toy_repo.py"
WRAPPER = HERE / "bisect_check.sh"


def sh(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def one_run(idx, keep):
    tmp = Path(tempfile.mkdtemp(prefix=f"hil-bisect-demo-{idx}-"))
    repo = tmp / "toy"
    gen = sh([sys.executable, str(TOY_GEN), str(repo)])
    if gen.returncode != 0:
        return {"run": idx, "error": "generator failed", "detail": gen.stderr[-500:]}
    planted = json.loads((tmp / "planted.json").read_text())
    sh(["git", "-C", str(repo), "bisect", "reset"])
    # bisect start <bad=HEAD> <good=first commit>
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
    hit = (found == planted["planted_sha"])
    if not keep:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"run": idx, "planted_sha": planted["planted_sha"],
            "found_sha": found, "hit": hit,
            "bisect_steps": out.count("bisect_check: votes")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    results = [one_run(i + 1, args.keep) for i in range(args.repeats)]
    hits = sum(1 for r in results if r.get("hit"))
    summary = {"demo": "planted-bug bisect, script A",
               "repeats": args.repeats, "hits": hits,
               "hit_rate": f"{hits}/{args.repeats}", "runs": results}
    print(json.dumps(summary, indent=2))
    outdir = ROOT / "results"
    outdir.mkdir(exist_ok=True)
    from datetime import date
    outfile = outdir / f"bisect-demo-{date.today().isoformat()}.json"
    outfile.write_text(json.dumps(summary, indent=2))
    print(f"wrote {outfile}")
    return 0 if hits == args.repeats else 1


if __name__ == "__main__":
    sys.exit(main())
