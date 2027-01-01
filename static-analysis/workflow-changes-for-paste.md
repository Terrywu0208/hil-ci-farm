# Workflow changes — LANDED 2027-01-01 (kept for the record)

Both changes below were applied on 2027-01-01 (via the web UI
and, once it opened, the token channel with Workflows
permission), and the repo description was switched to the SIL
wording at the same time. The first cloud run of the new
static-analysis job immediately earned its keep: it failed on
a cppcheck 2.13 suppressions-format bug that the local 2.16
toolchain had tolerated (bare `#` comment line — root-caused
and fixed the same day; see docs/static-analysis.md). Nothing
in this file is still waiting.

Original text:

The GitHub App that pushes this repo lacks Workflows permission,
so `.github/workflows/*` changes land by pasting in the web UI
(the route used for every workflow file so far). Two changes are
prepared and waiting:

1. **ci-hosted.yml — add the static-analysis job.**
   The complete job block is in `static-analysis/ci-job.snippet.yml`
   (same file, ready to paste as an additional job).

2. **hil-sim.yml line 167 — SIL wording.**
   Change `echo "## HIL regression" >> "$GITHUB_STEP_SUMMARY"` to
   `echo "## SIL regression" >> "$GITHUB_STEP_SUMMARY"`, so the
   cloud report title matches the repo's corrected framing
   (simulation-based, not hardware-in-the-loop). The local
   equivalent (orchestrator/report.py's default title) already
   says SIL.

Until these are pasted, the static gate runs locally
(`static-analysis/run_gate.sh`, green on 2027-01-01) and the
cloud summary keeps the old title. Nothing else is blocked.
