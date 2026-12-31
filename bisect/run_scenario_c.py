#!/usr/bin/env python3
"""Bisect scenario C: a real regression boundary in P1's history.

The regression is the farm's own finding #1 (2026-12-29): with the
active slot's image corrupted, the bootloader entered
BOOT_RECOVERY_UART even though the standby slot held a valid image.
P1 fixed it in bd1e438 ("Fix corrupt-active-image fallback"). The
commit before the fix, 320a0b9, shows the buggy behavior.

This script bisects that boundary on a fresh clone of P1's public
history, using the farm's corrupt-image case as the verdict and the
sanitizing-wrapper discipline (build/tool failure -> 125 skip; only
an observed fallback decides). Terms are renamed to match what is
being searched: --term-old=buggy, --term-new=fixed.

Scope honesty: P1's history has 11 milestone-snapshot commits, and
this pair is adjacent — the bisect converges in one step. A richer
multi-step scenario C is impossible on this history (earlier commits
lack the artefacts the verdict needs; later behavior changes are
bundled inside milestone commits). Scenarios A and B carry the
multi-step bisect proof; scenario C proves the machinery against a
real project's real regression.
"""
import argparse, json, os, subprocess, sys
from pathlib import Path

BUGGY = "320a0b9"   # fallback = BOOT_RECOVERY_UART (farm finding #1)
FIXED = "bd1e438"   # fallback = BOOT_ROLLBACK to the standby slot


def run(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)


def fallback_at(clone: Path, commit: str, cache: Path, env) -> str:
    """Corrupt-image fallback observed at a commit: rollback /
    recovery / none / untestable. Cached per commit."""
    cf = cache / f"fallback-{commit}.json"
    if cf.exists():
        return json.loads(cf.read_text())["fallback"]
    run(["git", "checkout", "-q", commit], clone, check=True)
    out = cache / f"run-{commit}"
    r = run([sys.executable, "inject/run_corrupt_case.py", "--case", "bitflip",
             "--seed", "42", "--out-dir", str(out), "--p1-repo", str(clone),
             "--renode-dir", env["RENODE_DIR"]],
            Path(__file__).resolve().parent.parent, env=env)
    meta_f = out / "meta.json"
    fb = "untestable"
    if meta_f.exists():
        fb = json.loads(meta_f.read_text()).get("boot", {}).get(
            "fallback_observed") or json.loads(meta_f.read_text()).get(
            "fallback_observed", "untestable")
    cf.write_text(json.dumps({"commit": commit, "fallback": fb,
                              "runner_rc": r.returncode}))
    return fb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--clone", default=str(Path.home() / "workspace" / "p1-history"))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    clone = Path(args.clone)
    env = dict(os.environ, RENODE_DIR=args.renode_dir,
               TMPDIR=str(Path.home() / "sim-tools" / "tmp"))
    if not (clone / ".git").exists():
        run(["git", "clone", "-q",
             "https://github.com/Terrywu0208/drone-flight-recorder",
             str(clone)], clone.parent, check=True)

    endpoints = {BUGGY: fallback_at(clone, BUGGY, out, env),
                 FIXED: fallback_at(clone, FIXED, out, env)}
    print("endpoints:", endpoints, flush=True)

    wrapper = out / "bisect_wrapper.py"
    wrapper.write_text(f'''#!/usr/bin/env python3
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, {str(Path(__file__).resolve().parent.parent)!r})
from bisect.run_scenario_c import fallback_at
env = dict(__import__("os").environ, RENODE_DIR={args.renode_dir!r},
           TMPDIR=str(Path.home() / "sim-tools" / "tmp"))
fb = fallback_at(Path({str(clone)!r}),
                 subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                cwd={str(clone)!r}, capture_output=True,
                                text=True).stdout.strip(),
                 Path({str(out)!r}), env)
sys.exit({{"rollback": 1, "recovery_uart": 0, "recovery": 0}}.get(fb, 125))
''')
    run(["git", "bisect", "reset"], clone)
    start = run(["git", "bisect", "start", "--term-old=buggy",
                 "--term-new=fixed", FIXED, BUGGY], clone)
    bisect_run = run(["git", "bisect", "run", sys.executable, str(wrapper)],
                     clone)
    (out / "bisect-log.txt").write_text(start.stdout + bisect_run.stdout
                                        + bisect_run.stderr)
    run(["git", "bisect", "reset"], clone)
    found = FIXED in bisect_run.stdout and "first fixed" in bisect_run.stdout
    manifest = {"scenario": "C — real P1 history, corrupt-active-image fallback",
                "history_commits": 11,
                "endpoints": endpoints,
                "bisect_boundary_found": FIXED if found else None,
                "scope_note": "Adjacent-commit pair in an 11-commit "
                              "milestone-snapshot history; the bisect "
                              "converges in one step by construction. "
                              "Multi-step proof lives in scenarios A/B.",
                "timing_basis": "simulated (Renode virtual time)",
                "verdict": "PASS" if (found and endpoints[BUGGY] == "recovery_uart"
                                      and endpoints[FIXED] == "rollback")
                           else "FAIL"}
    (out / "scenario-c-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
