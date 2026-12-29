# Orchestrator

- `report.py`: JUnit XML -> the Markdown tables used in the GitHub
  Job Summary (W2).
- `run_p1.py` / `run_p2.py`: assemble one farm run
  (build -> target -> verdict) and produce meta.json + junit.xml per
  run under `results/`.
- `quarantine.py`: classifies tests from run history
  (stable-pass / stable-fail / flaky-quarantined); see plan section 2.5.
