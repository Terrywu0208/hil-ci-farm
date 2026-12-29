# git bisect 自動定位

## 契約（官方，先背起來）
bisect script 的 exit code：0=good；1–127（除 125）=bad；125=skip（測不了）；
128–255 或被 signal 殺掉 = 整個 bisect 中止。
陷阱：shell 的 timeout 回 124、command not found 回 127 — 都是「bad」；
segfault ≥128 直接中止。所以所有判定必須先過 `bisect/bisect_check.sh`
消毒 wrapper：build 不過→125、缺工具→125、harness 錯誤→125，
只有真測試失敗才回 1；每步 3 票多數決，分裂→125。

實作註記：bisect 一律以 `git bisect run sh <wrapper>` 呼叫 wrapper，
不要直接 exec 它 — connector 的 snapshot 推送不保留檔案 executable bit，
2026-12-29 hosted CI 因此實測 0/3（本地有 +x 所以本地全過）。
這也是為什麼每個 demo 都要在 CI 再驗一次：本地綠 ≠ CI 綠。

## 驗收劇本 A（故意埋 bug）
14 個 commit、第 9 個埋 ring buffer off-by-one，無人值守跑
`git bisect run`，斷言指名 commit == 埋 bug 的 commit，整套重跑 ≥3 次
報命中率。實測紀錄在 `results/`。
2026-12-29：3/3 命中（見 results/bisect-demo-2026-12-29.json）。

## 劇本 B（skip 路徑）✅
區間放 2 個 build 不過的 commit（第 4、5 個）→ wrapper 對它們回 125、
bisect 跳過後仍收斂到埋 bug 的第 9 個 commit。
2026-12-29：3/3 通過（results/bisect-demo-b-2026-12-29.json），
含 wrapper 在壞 commit 上 exit code 恰為 125 的直接斷言。
（若 skip 恰好貼著肇事者，git 只能給候選清單 — 那時誠實給清單，不硬湊單一答案。）
