# P1 介面合約（P3 ← drone-flight-recorder）

狀態：**v0.3 已交付**（2026-12-29，P1 `make ci` 端到端綠）。UART 協定
為三專案合約，凍結點 = P3 MVP 第 3 週（屆時升 v1）。
P3 側已實作消費端：targets/renode/p1_target.py + orchestrator/run_p1.py，
2026-12-29 首跑 PASS（host tests 11/11、開機 marker 全序命中）。

P1 需提供（v0.3 交付狀態逐項註記）：
1. Build 指令：✅ `make ci` / `make test-host` / `make sim-install` 可用
   （`make faults` 誠實 fail，等 P1 M5）。
2. 產出物：✅ build/ 下 bootloader/app_a/app_b 的 .elf/.bin +
   flash_image.bin + results.json。注意：app_a.bin 是帶 32-byte header
   的完整 image（可直接燒 slot base）；.body.bin 是中間產物，非合約品。
3. 載入慣例：Renode `.resc` 的載入 macro 命名為 `load`，不叫 `reset`
   （reset 慣例會重載韌體，讓 flash 的 OTA 結果假消失）。
4. UART 協定：✅ 已實作（P1 docs/uart-protocol.md 為準，格式
   `[STAGE] <NAME> k=v ...`，usart2）。已輸出：BOOT_START → BOOT_CONFIG
   → BOOT_JUMP → APP_START → SENSOR_PROBE_OK → SAMPLE_LOOP_START
   （P3 首跑逐行驗證）。未輸出（P1 M2–M5 才有）：RTOS_START、
   LOG_READY、IMAGE_CONFIRMED、OTA_*、FAULT_*、[PROGRESS] WP_*。
   P3 的注入與斷言只對已輸出者設計，不假設未交付的 marker。
   原始提案（歷史）：sentinel 行 + stage markers，例：
   `[BOOT] stage=app t_ms=120`、`[LOG] seq=1042 t_ms=8810 temp=36.5`、
   `TEST_PASS` / `TEST_FAIL <name>`。
5. 平台資訊（v0.2 已定）：**STM32F746（Cortex-M7）**、Renode 釘版
   **1.16.1**、BME280 掛 i2c1、位址 **0x76**，用 Renode 內建模型。
   變更理由（P1 實測）：1.16.1 的 STM32F4_I2C 從不呼叫
   FinishTransmission()，BME280 讀過一次後卡死、四種韌體時序都無解；
   F7 的 I2C 模型行為正確，1000 輪壓力測試 0 失敗。
6. Flash 佈局（v0.2/v0.3，F746 sector map）：S0 bootloader 32K、S1/S2
   config、S4–S5 Slot A 384K、S6 Slot B 256K、S7 log 256K；
   image 上限 256K。機器可讀真源 = P1 firmware/include/flash_layout.h：
   image CRC32 @ header+12、config CRC32 @ +16、config generation
   （+4）同時是 config 寫入計數、log erase_count @ sector header+4。
   **簽章：本專案沒有密碼學簽章，只有 CRC32/CRC16（P1 設計決定）。**
   P3 接受：損壞注入測的是「偵測 + rollback」，CRC 語義足夠；
   不另要求簽章。P3 注入 offset 以 sector map 為準（不碰 S0）。
7. Host 測試入口：✅ `make test-host`（Unity 11 tests，JUnit @ build/test-results.xml）。
8. 寫入進度 marker：✅ 名稱已定（[PROGRESS] WP_* 九個檢查點 +
   firmware checkpoint() hook 符號），發射端隨 P1 M3/M4 落地；
   bootloader 目前只讀 config 不寫 flash（boot_count 遞增等 M3/M4
   的 flash_if），P3 的定點斷電注入等 WP 發射後才啟用，不假裝能測。
