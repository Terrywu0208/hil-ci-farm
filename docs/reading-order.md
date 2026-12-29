# Suggested reading order

1. `README.md` — the whole picture on one page, plus the honest limits
2. `docs/architecture.md` — who owns what, and how data flows
3. `bisect/run_demo.py` + `bisect/bisect_check.sh` — the main weapon; run it before reading about it
4. `docs/fault-injection.md` — the three injection classes
5. `docs/interfaces/p1-contract.md` / `p2-contract.md` — the cross-project contracts
6. `orchestrator/report.py` — how reports are produced
7. `tools/uart-anomaly/` — the only Rust component, deliberately kept small
