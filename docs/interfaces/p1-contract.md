# P1 介面合約（P3 ← drone-flight-recorder）

狀態：P3 提出、中央已轉交 P1。UART 協定為三專案合約，版本 v0，
凍結點 = P3 MVP 第 3 週（屆時升 v1）。

P1 需提供：
1. Build 指令：單一指令、乾淨 checkout 可 build、exit code 可信。
2. 產出物：ELF（帶 symbols）+ raw bin app image（固定 flash 位址）+ manifest（SHA、flags）。
3. 載入慣例：Renode `.resc` 的載入 macro 命名為 `load`，不叫 `reset`
   （reset 慣例會重載韌體，讓 flash 的 OTA 結果假消失）。
4. UART 協定：sentinel 行 + stage markers（含單調時間戳），例：
   `[BOOT] stage=app t_ms=120`、`[LOG] seq=1042 t_ms=8810 temp=36.5`、
   `TEST_PASS` / `TEST_FAIL <name>`。
5. 平台資訊：Renode 版本 + `.repl`（模擬板已定 STM32F407 Discovery）、
   BME280 模型實跑確認。
6. Flash 佈局：雙 slot 位址、CRC/簽章位置、log 區範圍、寫入計數位置。
7. Host 測試入口：單一指令跑完 host unit tests。
8. 寫入進度 marker：bootloader 每 25% 一行（供定點斷電注入對位）。
