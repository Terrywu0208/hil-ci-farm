# 建議閱讀順序

1. `README.md` — 一頁全貌與誠實邊界
2. `docs/architecture.md` — 誰負責什麼、資料怎麼流
3. `bisect/run_demo.py` + `bisect/bisect_check.sh` — 主軸武器，先跑再讀
4. `docs/fault-injection.md` — 注入三案
5. `docs/interfaces/p1-contract.md` / `p2-contract.md` — 跨專案合約
6. `orchestrator/report.py` — 報告怎麼產生
7. `tools/uart-anomaly/` — 唯一的 Rust 元件，刻意保持小
