# git bisect 自動定位

## 契約（官方，先背起來）
bisect script 的 exit code：0=good；1–127（除 125）=bad；125=skip（測不了）；
128–255 或被 signal 殺掉 = 整個 bisect 中止。
陷阱：shell 的 timeout 回 124、command not found 回 127 — 都是「bad」；
segfault ≥128 直接中止。所以所有判定必須先過 `bisect/bisect_check.sh`
消毒 wrapper：build 不過→125、缺工具→125、harness 錯誤→125，
只有真測試失敗才回 1；每步 3 票多數決，分裂→125。

## 驗收劇本 A（故意埋 bug）
14 個 commit、第 9 個埋 ring buffer off-by-one，無人值守跑
`git bisect run`，斷言指名 commit == 埋 bug 的 commit，整套重跑 ≥3 次
報命中率。實測紀錄在 `results/`。
2026-12-29：3/3 命中（見 results/bisect-demo-2026-12-29.json）。

## 劇本 B（skip 路徑，待做）
區間放 2 個 build 不過的 commit → 預期 125 skip 後仍收斂，
或誠實給候選清單（skip 貼著肇事者時 git 只能給清單，不硬湊單一答案）。
