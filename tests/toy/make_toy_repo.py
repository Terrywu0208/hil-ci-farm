#!/usr/bin/env python3
"""Generate the toy 'firmware' repo used by the planted-bug bisect demo.

Creates a git repo with N commits. Exactly one commit (PLANTED_INDEX,
1-based) introduces a ring-buffer off-by-one bug; the commits before it
pass the check, the commits after it keep failing. The planted commit's
SHA is written to <target>/../planted.json so the demo can verify that
git bisect names the right commit.

Usage: make_toy_repo.py <target_dir>
"""
import json, subprocess, sys
from pathlib import Path

N_COMMITS = 14
PLANTED_INDEX = 9  # 1-based

BASE = '''"""Toy flight-data recorder (stand-in for P1 firmware logic)."""


class RingBuffer:
    """Fixed-capacity ring buffer: keeps the most recent `capacity` samples."""

    def __init__(self, capacity):
        self.capacity = capacity
        self._buf = []

    def push(self, sample):
        self._buf.append(sample)
        if len(self._buf) > self.capacity:
            self._buf.pop(0)

    def contents(self):
        return list(self._buf)
'''

BUG_PATCH = ("if len(self._buf) > self.capacity:", "if len(self._buf) >= self.capacity:")

CHECK = '''"""Invariant check for the toy recorder. Exit 0 = pass, 1 = fail."""
import sys
from recorder import RingBuffer

def main():
    rb = RingBuffer(8)
    for i in range(20):
        rb.push(i)
    expected = list(range(12, 20))
    got = rb.contents()
    if got == expected:
        print("TEST_PASS ring_buffer_retention")
        return 0
    print(f"TEST_FAIL ring_buffer_retention expected={expected} got={got}")
    return 1

if __name__ == "__main__":
    sys.exit(main())
'''

def benign_variant(i):
    """Harmless edits: doc/comment/helper churn that must not change behaviour."""
    extra = f"\n\n# maintenance note {i}: reviewed, no behaviour change.\n"
    if i % 3 == 0:
        extra += f"\n\ndef helper_{i}():\n    return {i}\n"
    return BASE + extra

def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True)

def broken_code(i):
    # varies per commit so consecutive broken commits still differ
    return f"def broken_{i}(:\\n    # this commit does not even compile\\n"


def main():
    target = Path(sys.argv[1]).resolve()
    broken = set()
    if "--broken" in sys.argv:
        spec = sys.argv[sys.argv.index("--broken") + 1]
        broken = {int(x) for x in spec.split(",") if x}
        assert PLANTED_INDEX not in broken, "planted commit must stay testable"
    target.mkdir(parents=True, exist_ok=True)
    git(target, "init", "-b", "main")
    git(target, "config", "user.email", "demo@hil-ci-farm.local")
    git(target, "config", "user.name", "hil-ci-farm demo")
    planted_sha = None
    broken_shas = {}
    for i in range(1, N_COMMITS + 1):
        code = benign_variant(i)
        if i >= PLANTED_INDEX:
            old, new = BUG_PATCH
            assert old in code
            code = code.replace(old, new)
        if i in broken:
            code = broken_code(i)
        (target / "recorder.py").write_text(code)
        (target / "check.py").write_text(CHECK)
        git(target, "add", "-A")
        if i == PLANTED_INDEX:
            msg = f"commit {i}: planted bug (off-by-one)"
        elif i in broken:
            msg = f"commit {i}: broken build (does not compile)"
        else:
            msg = f"commit {i}: benign change"
        git(target, "commit", "-m", msg)
        sha = subprocess.run(["git", "-C", str(target), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        if i == PLANTED_INDEX:
            planted_sha = sha
        if i in broken:
            broken_shas[str(i)] = sha
        if i == 1:
            first_sha = sha
    info = {"n_commits": N_COMMITS, "planted_index": PLANTED_INDEX,
            "planted_sha": planted_sha, "first_sha": first_sha,
            "broken_shas": broken_shas}
    (target.parent / "planted.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info))

if __name__ == "__main__":
    main()
