# Fault injector

- `corrupt_image.py` + `run_corrupt_case.py`：**已實作**。對 P1
  flash_image.bin 的副本做 seeded 損壞（bitflip / header / crc-zero），
  每案留 manifest（offset、seed、原/後位元組、SHA）。
  安全不變量：損壞的 image 絕不能被執行；fallback 走 rollback 還是
  recovery 如實記錄、不硬斷言（那是 P1 的設計裁量）。
  2026-12-29 首跑：bitflip 與 crc-zero 兩案皆 PASS — slot A 損壞後
  bootloader 未跳 A，fallback 皆為 BOOT_RECOVERY_UART（見 results/）。
  後續：P1 裁定為真缺口並修復（bd1e438），P3 同 seed 重跑 —
  兩案皆 rollback 到 B 並完整啟動 app，PASS，結案。詳見
  docs/fault-injection.md 的裁示與驗證段。
- power-cut / sensor-freeze：設計定案（docs/fault-injection.md），
  等 P1 的 WP progress 發射（M3/M4）與 FAULT marker（M5）到位才啟用。
