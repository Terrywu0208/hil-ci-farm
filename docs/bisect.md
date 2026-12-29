# Automated git bisect localization

## The contract (official; learn it first)
A bisect script's exit code: 0 = good; 1–127 (except 125) = bad;
125 = skip (cannot test); 128–255 or killed by a signal = the whole
bisect aborts.
Traps: a shell timeout returns 124 and command-not-found returns 127 —
both read as "bad"; a segfault (>= 128) aborts the run outright. So
every verdict must pass through the `bisect/bisect_check.sh`
sanitizing wrapper first: build failure -> 125, missing tool -> 125,
harness error -> 125; only a real test failure returns 1. Each step
takes a 3-vote majority; a split vote -> 125.

Implementation note: always invoke the wrapper as
`git bisect run sh <wrapper>`, never exec it directly — the
connector's snapshot push does not preserve the executable bit, and
hosted CI measured 0/3 because of exactly that on 2026-12-29 (local
runs all passed because the bit was set locally). This is also why
every demo must be re-verified in CI: local green != CI green.

## Acceptance scenario A (planted bug)
14 commits, commit 9 hides a ring-buffer off-by-one; run
`git bisect run` unattended and assert the named commit == the planted
one; repeat the whole thing >= 3 times and report the hit rate.
Records live in `results/`.
2026-12-29: 3/3 hits (see results/bisect-demo-2026-12-29.json).

## Scenario B (skip path) ✅
Place 2 commits that do not build inside the range (commits 4 and 5)
-> the wrapper returns 125 for them, bisect skips them and still
converges on the planted commit 9.
2026-12-29: 3/3 passed (results/bisect-demo-b-2026-12-29.json),
including a direct assertion that the wrapper's exit code on the
broken commits is exactly 125.
(If a skip lands right next to the culprit, git can only offer a
candidate list — then report the list honestly instead of forcing a
single answer.)
