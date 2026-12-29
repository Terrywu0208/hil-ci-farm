# 架構

元件邊界（每個元件只做自己那欄的事）：

| 元件 | 位置 | 責任 |
|---|---|---|
| Hosted CI（輕活） | `.github/workflows/ci-hosted.yml` | lint、格式、host unit tests；PR 只跑這層 |
| Hosted Sim CI（重活） | `.github/workflows/hil-sim.yml` | hosted Linux 上裝/快取鎖定版 Renode/QEMU，跑 build→模擬→測試→注入→報告 |
| Orchestrator | `orchestrator/`（Python+pytest） | 組裝一次 run、收集產出、產生 meta.json；分開 harness 錯誤與測試失敗 |
| Sim Target | `targets/renode/`、`targets/qemu/` | 各自的啟動、UART 擷取、sentinel 判定 |
| Fault Injector | `inject/`（Python） | 斷電/映像損壞/感測器凍結，每案留 manifest |
| Bisect Engine | `bisect/` | `git bisect run` + repo 外的消毒 wrapper（exit code 正規化） |
| Report | `orchestrator/report.py` | JUnit XML → Markdown → GitHub Job Summary |
| Log Analyzer | `tools/uart-anomaly/`（Rust） | 跨 run 解析 UART markers、標記時序異常/凍結 |

資料流見 README 的流程圖。完整設計與理由見定案計畫：
`~/workspace/goals/embedded-engineer-2027/files/p3-hil-ci-farm-plan-2026-12-28.md`
