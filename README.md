# hil-ci-farm

Simulation-first HIL CI farm for embedded firmware — Renode/QEMU targets on
GitHub-hosted CI, automated fault injection & git-bisect localization.
Hardware target is an interface, not yet implemented.

## 這是什麼（一頁白話）

P1（飛行紀錄器韌體）和 P2（RISC-V 開機鏈）每次改完程式，都要有人手動
重跑測試才知道有沒有弄壞東西。這個專案把那件事自動化：

```
push 到 GitHub
  → GitHub-hosted CI 自動 build
  → 在 Renode（P1）/ QEMU（P2）模擬裡啟動韌體
  → 跑回歸測試 + 故障注入（模擬斷電、映像損壞、感測器凍結）
  → 產出報告（Job Summary 表格 + log artifact）
  → 若有 regression：git bisect 自動指出是哪一筆 commit 弄壞的
```

主軸只有一句：**任何韌體改動的 regression，幾分鐘內自動現形，
並指出是哪一筆 commit 弄壞的。**

## 誠實邊界（先講在前面）

- 全部是**模擬**：Renode/QEMU 不是真硬體。模擬斷電（定點 reset /
  kill 程序 / 截斷映像）測的是韌體的恢復**邏輯**，不是真實拔電的
  物理行為（沒有電壓衰減、沒有不確定位元）。詳見 `docs/honest-gaps.md`。
- 所有時間數字都是 simulated timing，永不寫成硬體實測。
- 真板層目前只有介面（`targets/base.py`），沒有實作。未來買板後，
  農場主機會用一台獨立小電腦接板，**永遠不用 Terry 的日常筆電**。

## CI 在哪跑

全部 GitHub-hosted runner（GitHub 的 Linux 機器，公開 repo 免費不限
分鐘）。Terry 的 Windows 筆電不接 CI、不裝 runner。
本地想自己跑 Renode/QEMU 驗證時，Windows 走 **WSL2**（在 WSL2 裡照
Linux 流程裝 Renode/QEMU）；CI 結果一律以 hosted Linux 為準。

## 建議閱讀順序

1. 本 README（全貌）
2. `docs/architecture.md` — 元件邊界與資料流
3. `bisect/` — 先跑一次玩具 demo（下方）， bisect 是本專案的主軸武器
4. `docs/fault-injection.md` — 三類注入的做法與誠實邊界
5. `docs/interfaces/` — 與 P1/P2 的介面合約（UART 協定是三專案合約）
6. `targets/` — Renode/QEMU 兩個模擬 target 的接法

## 先跑一次玩具 demo（5 分鐘，本地即可）

```bash
python3 bisect/run_demo.py --repeats 3
```

它會現場生成一個 14 個 commit 的玩具韌體 repo（第 9 個 commit 埋了
ring buffer off-by-one），用 `bisect/bisect_check.sh`（消毒 wrapper）
無人值守跑 `git bisect run`，驗證指名的 commit 是否就是埋 bug 的那個，
並回報命中率。2026-12-29 實測：**3/3 命中**，每次 4 個 bisect 步驟
（結果在 `results/bisect-demo-2026-12-29.json`）。

## 狀態

- W1（bisect 劇本）：✅ 玩具版完成 — 劇本 A 3/3、劇本 B（skip 路徑）3/3
- W2（報告鏈 + Rust log 工具）：✅ 本地完成（report.py 測試 2/2、uart-anomaly cargo test 3/3 + golden logs）
- W3（hosted workflow 建置）：✅ 完成 — ci-hosted 全綠（run #5），hil-sim 的 renode-smoke job 在雲端實跑 Renode 1.16.1 + STM32F746 + 官方 Dartino 範例通過（run #6，SMOKE_PASS）
- MVP（接 P1 真身）：✅ 進行中 — P1 合約 v0.3 已交付，農場本地與雲端
  (hil-sim p1-boot) 皆 PASS；corrupt-image 注入兩案抓到 P1 真缺口，
  P1 修復後同 seed 驗證 PASS 結案；sensor-freeze 機制端到端實證
  （MEAS 吻合），判定等 P1 M5；P2 全鏈 QEMU run PASS（BOOT_OK）。
