# P1 interface contract (P3 <- drone-flight-recorder)

Status: **v0.3 delivered** (2026-12-29; P1's `make ci` is green
end-to-end). The UART protocol is a three-project contract; the freeze
point is week 3 of the P3 MVP (it becomes v1 then).
The P3 consumer side is implemented: targets/renode/p1_target.py +
orchestrator/run_p1.py; the first run passed on 2026-12-29 (host tests
11/11, boot markers in full order).

What P1 provides (v0.3 delivery status, item by item):
1. Build commands: ✅ `make ci` / `make test-host` / `make sim-install`
   work (`make faults` fails honestly; it waits for P1 M5).
2. Artefacts: ✅ under build/: bootloader/app_a/app_b .elf/.bin +
   flash_image.bin + results.json. Note: app_a.bin is the complete
   image with its 32-byte header (flashable directly at the slot
   base); .body.bin files are intermediate products, not contract
   items.
3. Loading convention: the load macro in Renode `.resc` files is
   named `load`, never `reset` (the reset convention reloads the
   firmware and makes OTA results in flash falsely disappear).
4. UART protocol: ✅ implemented (P1's docs/uart-protocol.md governs;
   format `[STAGE] <NAME> k=v ...`, on usart2). Emitted so far:
   BOOT_START -> BOOT_CONFIG -> BOOT_JUMP -> APP_START ->
   SENSOR_PROBE_OK -> SAMPLE_LOOP_START (verified line by line in
   P3's first run). Not yet emitted (arrives with P1 M2–M5):
   RTOS_START, LOG_READY, IMAGE_CONFIRMED, OTA_*, FAULT_*,
   [PROGRESS] WP_*. P3 designs injection and assertions only against
   what has been delivered; it does not assume undelivered markers.
   Original proposal (history): sentinel lines + stage markers, e.g.
   `[BOOT] stage=app t_ms=120`, `[LOG] seq=1042 t_ms=8810 temp=36.5`,
   `TEST_PASS` / `TEST_FAIL <name>`.
5. Platform (fixed in v0.2): **STM32F746 (Cortex-M7)**, Renode pinned
   at **1.16.1**, BME280 on i2c1 at address **0x76**, using Renode's
   built-in model. Reason for the change (measured by P1): 1.16.1's
   STM32F4_I2C never calls FinishTransmission(), so the BME280 hangs
   after a single read and no firmware timing workaround helps; the
   F7 I2C model behaves correctly (1000-round stress test, 0 failures).
6. Flash layout (v0.2/v0.3, F746 sector map): S0 bootloader 32K,
   S1/S2 config, S4–S5 Slot A 384K, S6 Slot B 256K, S7 log 256K;
   image size cap 256K. The machine-readable source of truth is P1's
   firmware/include/flash_layout.h: image CRC32 @ header+12, config
   CRC32 @ +16, config generation (+4) doubles as the config write
   counter, log erase_count @ sector header+4.
   **Signatures: this project has no cryptographic signatures, only
   CRC32/CRC16 (a P1 design decision).** P3 accepts this: corruption
   injection tests "detection + rollback", for which CRC semantics
   are sufficient; no signature is additionally required. P3's
   injection offsets follow the sector map (never touching S0).
7. Host test entry: ✅ `make test-host` (Unity, 11 tests, JUnit at
   build/test-results.xml).
8. Write-progress markers: ✅ the names are fixed (the nine
   [PROGRESS] WP_* checkpoints + the firmware checkpoint() hook
   symbol); the emitters land with P1 M3/M4. The bootloader currently
   only reads config and never writes flash (boot_count increments
   wait for M3/M4's flash_if), so P3's point power-cut injection
   activates only after the WP emitters land — it does not pretend
   to test what is not there.
