# 故障注入設計（三案，做法與邊界）

每案必留 manifest（檔案/offset/位元組/seed/虛擬時間點），可重現才算數。

## 1. 模擬斷電 power-cut
- 主閘門：虛擬時間點定點 reset（hook 或 RunFor 到指定點 → reset，
  不重跑載入 macro，flash 保留）。確定性高，可進 bisect。
- Soak：kill -9 + flash backing file 重啟，N 次隨機延遲，只做統計、
  不當 pass/fail 閘門（存活由 host 檔案 flush 決定，不是裝置物理）。
- 映像層：寫入一半截斷 host 端映像檔再啟動，驗 CRC/rollback。

## 2. 映像損壞 corrupt-image（只對 per-run 副本操作）
截斷（raw image 限定）/ header 破壞 / seeded bit-flip / CRC trailer 清零。
預期結果是「被偵測 + 安全退回舊版」，不是照常開機。
注意：QEMU pflash 映像必須正好 32MiB，截斷案不適用於 pflash。

## 3. 感測器凍結 sensor-freeze（三種，測不同 code path）
值凍結（stale-data 偵測）/ hook 凍結（執行中途凍結的偵測時延）/
感測器死亡（I2C timeout 路徑）。BME280 用 Renode 內建模型
（`I2C.BME280`）：平台已定 STM32F746 + Renode 1.16.1、i2c1 @ 0x76
（F4 的 I2C 模型有缺陷會卡死，F7 經 P1 1000 輪壓力測試 0 失敗；
合約 v0.2，見 docs/interfaces/p1-contract.md）。

誠實邊界全文：`docs/honest-gaps.md`。

## 實測紀錄（P1 v0.3，2026-12-29）
corrupt-image 兩案（bitflip seed=42、crc-zero seed=7）：
slot A 損壞 → BOOT_START → BOOT_CONFIG → BOOT_RECOVERY_UART，
損壞 image 未被執行（安全不變量 PASS）；fallback 為 recovery 而非
rollback 到有效 slot B — 是否符合設計意圖已轉 P1 確認。

裁示與驗證（2026-12-29 晚）：中央/P1 裁定為真行為缺口（選項 b） —
「機器飛在外面收不回來」，active 壞掉又有有效 B 卻進 recovery 等於
變磚。P1 修復（commit bd1e438）：驗證失敗不論 pending/active 先試
另一 slot，BOOT_RECOVERY_UART 只留給兩槽皆無有效 image；fallback
不寫回 config（bootloader 保持唯讀）。P3 用同一組 seed 重跑驗證：
兩案皆 BOOT_ROLLBACK from=A to=B reason=bad_crc → BOOT_JUMP slot=B
→ APP_START slot=B → 完整 app 序列，PASS。此案結案。
（P3 側教訓：runner 的「損壞 image 未被執行」不變量原本不分 slot，
修復後一度誤報 FAIL — 已改為 slot-aware 解析。）
