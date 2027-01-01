# Workflow changes waiting for the paste route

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
