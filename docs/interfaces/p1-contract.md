# P1 介面合約（P3 ← drone-flight-recorder）

狀態：P3 提出、中央已轉交 P1。UART 協定為三專案合約，版本 **v0.2**
（2026-12-29：平台改 STM32F746、flash 佈局換 F746 sector map），
凍結點 = P3 MVP 第 3 週（屆時升 v1）。

P1 需提供：
1. Build 指令：單一指令、乾淨 checkout 可 build、exit code 可信。
2. 產出物：ELF（帶 symbols）+ raw bin app image（固定 flash 位址）+ manifest（SHA、flags）。
3. 載入慣例：Renode `.resc` 的載入 macro 命名為 `load`，不叫 `reset`
   （reset 慣例會重載韌體，讓 flash 的 OTA 結果假消失）。
4. UART 協定：sentinel 行 + stage markers（含單調時間戳），例：
   `[BOOT] stage=app t_ms=120`、`[LOG] seq=1042 t_ms=8810 temp=36.5`、
   `TEST_PASS` / `TEST_FAIL <name>`。
5. 平台資訊（v0.2 已定）：**STM32F746（Cortex-M7）**、Renode 釘版
   **1.16.1**、BME280 掛 i2c1、位址 **0x76**，用 Renode 內建模型。
   變更理由（P1 實測）：1.16.1 的 STM32F4_I2C 從不呼叫
   FinishTransmission()，BME280 讀過一次後卡死、四種韌體時序都無解；
   F7 的 I2C 模型行為正確，1000 輪壓力測試 0 失敗。
6. Flash 佈局（v0.2，F746 sector map）：S0 bootloader 32K、S1/S2
   config、S4–S5 Slot A 384K、S6 Slot B 256K、S7 log 256K；
   image 上限 256K。P3 的損壞注入 offset 以此為準（注入點落在
   Slot 區內，截斷案不碰 S0）。CRC/簽章位置與寫入計數位置隨 P1
   佈局文件細化。
7. Host 測試入口：單一指令跑完 host unit tests。
8. 寫入進度 marker：bootloader 每 25% 一行（供定點斷電注入對位）。
   v0.2 註記：檢查點不變，僅平台換 F746。
