# Fault injector

- `corrupt_image.py` + `run_corrupt_case.py`：**已實作**。對 P1
  flash_image.bin 的副本做 seeded 損壞（bitflip / header / crc-zero），
  每案留 manifest（offset、seed、原/後位元組、SHA）。
  安全不變量：損壞的 image 絕不能被執行；fallback 走 rollback 還是
  recovery 如實記錄、不硬斷言（那是 P1 的設計裁量）。
  2026-12-29 首跑：bitflip 與 crc-zero 兩案皆 PASS — slot A 損壞後
  bootloader 未跳 A，fallback 皆為 BOOT_RECOVERY_UART（見 results/）。
  觀察：slot B 有有效 image 卻未被嘗試，此行為是否符合 P1 設計
  意圖已回報中央轉 P1 確認（BOOT_ROLLBACK reason=bad_crc 在協定裡
  存在，但可能只保留給 OTA pending/unconfirmed 流程）。
- power-cut / sensor-freeze：設計定案（docs/fault-injection.md），
  等 P1 的 WP progress 發射（M3/M4）與 FAULT marker（M5）到位才啟用。
