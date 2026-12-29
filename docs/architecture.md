# Architecture

Component boundaries (each component does only its own column's job):

| Component | Location | Responsibility |
|---|---|---|
| Hosted CI (light work) | `.github/workflows/ci-hosted.yml` | lint, formatting, host unit tests; PRs run only this tier |
| Hosted Sim CI (heavy work) | `.github/workflows/hil-sim.yml` | install/cache the pinned Renode/QEMU on hosted Linux; run build -> simulate -> test -> inject -> report |
| Orchestrator | `orchestrator/` (Python + pytest) | assemble one run, collect outputs, produce meta.json; keep harness errors separate from test failures |
| Sim Target | `targets/renode/`, `targets/qemu/` | each target's boot, UART capture, sentinel verdict |
| Fault Injector | `inject/` (Python) | power-cut / image corruption / sensor freeze, one manifest per case |
| Bisect Engine | `bisect/` | `git bisect run` + the sanitizing wrapper outside the repo (exit-code normalization) |
| Report | `orchestrator/report.py` | JUnit XML -> Markdown -> GitHub Job Summary |
| Log Analyzer | `tools/uart-anomaly/` (Rust) | parse UART markers across runs, flag timing anomalies / freezes |

For the data flow, see the diagram in the README. The full design and
its rationale are in the approved plan:
`~/workspace/goals/embedded-engineer-2027/files/p3-hil-ci-farm-plan-2026-12-28.md`
