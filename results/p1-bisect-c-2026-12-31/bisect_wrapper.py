#!/usr/bin/env python3
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, '/home/hatch/workspace/hil-ci-farm')
from bisect.run_scenario_c import fallback_at
env = dict(__import__("os").environ, RENODE_DIR='/home/hatch/sim-tools/renode_1.16.1_portable',
           TMPDIR=str(Path.home() / "sim-tools" / "tmp"))
fb = fallback_at(Path('/home/hatch/workspace/p1-history'),
                 subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                cwd='/home/hatch/workspace/p1-history', capture_output=True,
                                text=True).stdout.strip(),
                 Path('/home/hatch/workspace/hil-ci-farm/results/p1-bisect-c-2026-12-31'), env)
sys.exit({"rollback": 1, "recovery_uart": 0, "recovery": 0}.get(fb, 125))
