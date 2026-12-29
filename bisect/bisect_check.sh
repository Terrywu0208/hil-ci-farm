#!/bin/sh
# bisect_check.sh — the sanitizing wrapper between `git bisect run` and the test.
#
# WHY THIS FILE EXISTS (the trap it defuses):
#   git bisect reads the script's exit code as a verdict:
#     0        = good
#     1..127   = bad        (except 125)
#     125      = skip / cannot be tested
#     128..255 = ABORT the whole bisect
#   Raw tool codes would poison it: timeout=124 and command-not-found=127
#   both look like "bad commit", a segfault (>=128) kills the bisect.
#   So EVERY exit path is normalized here. Only a genuine test failure
#   may leave this script as 1.
#
# This script lives OUTSIDE the repo being bisected (a checkout must never
# be able to replace the judge). It runs in the checked-out tree.
#
# Verdict rule: run the check 3 times, majority wins (plan section 4.2).
# A split vote or any harness error => 125 (skip), never a guess.
#
# Env: CHECK_CMD — the test command, default "python3 check.py".

set -u
CHECK_CMD="${CHECK_CMD:-python3 check.py}"

# Build gate: code that cannot even compile/import is UNTESTABLE, not bad.
# (Official git-bisect example uses the same pattern: `make || exit 125`.)
python3 -m py_compile recorder.py 2>/dev/null || exit 125
command -v python3 >/dev/null 2>&1 || exit 125

pass=0; fail=0; n=0
while [ "$n" -lt 3 ]; do
  n=$((n+1))
  # shellcheck disable=SC2086
  timeout 30 sh -c "$CHECK_CMD" >/dev/null 2>&1
  rc=$?
  case "$rc" in
    0) pass=$((pass+1)) ;;
    1) fail=$((fail+1)) ;;
    *) echo "bisect_check: harness error rc=$rc on attempt $n -> skip" >&2; exit 125 ;;
  esac
done

echo "bisect_check: votes pass=$pass fail=$fail" >&2
if [ "$fail" -ge 2 ]; then exit 1; fi
if [ "$pass" -ge 2 ]; then exit 0; fi
exit 125
