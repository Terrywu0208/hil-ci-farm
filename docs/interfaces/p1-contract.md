# P1 interface contract (P3 <- drone-flight-recorder)

Status: **v0.7** (P1 B3, 2027-01-01: SPI NOR staging + Ed25519-
signed OTA with anti-rollback; farm adaptation the same day — see
the v0.7 note at the end). v0.7 changes, in the farm's terms:
flash layout v2 (bootloader 64 KB; config pages moved to sectors
2/3; slots and log unchanged); the image body starts with a
64-byte Ed25519 signature (body[64..] is authenticated; the
signature covers a 44-byte manifest); the bootloader verifies
CRC + signature + the anti-rollback floor (BOOT_CONFIG gains
min_version; BOOT_ROLLBACK gains reasons bad_signature and
downgrade); OTA is staged through SPI NOR — transfers land in
staging and are copied to the slot only after CRC and signature
verify, so the wire protocol is unchanged and the signature
travels inside the body; new waypoints WP_OTA_PRE_VERIFY,
WP_OTA_PRE_COPY, WP_OTA_POST_COPY; OTA_VERIFY_FAIL gains reasons
signature and downgrade; the app emits STAGE_READY (or
STAGE_FAIL) after LOG_READY; the platform gains a Micron MT25Q
SPI flash on SPI1. Bit-flip fixtures still fail CRC first, so
their expected rollback reasons are unchanged. Earlier: **v0.6** (P1 M4+M5, 2026-12-31; farm re-verified the same
day: baseline boot gate, OTA cut/clean scenarios, faults gate 6/6,
bisect scenario C). OTA wire protocol, WP_OTA_* checkpoints (all
progress markers now carry bytes_done/bytes_total), IMAGE_CONFIRMED
and BOOT_ROLLBACK reason=unconfirmed are live; RTOS_START reports
tasks=5. Earlier: **v0.5** (P1 M3, 2026-12-30). LOG_READY is live in its final
form `LOG_READY gen=<g> recovered=<n> erase_count=<e>`, the WP_LOG_*
checkpoints emit, and P1's load.resc now registers the `macro reset`
this Renode build needs for `machine Reset` to behave like a
hardware reset (a bare Reset otherwise zeroes PC/SP and halts the
CPU). P3's power-cut injection is built on exactly that mechanism. v0.3 was delivered 2026-12-29
with P1's `make ci` green end-to-end; v0.4 changes the image layout
and adds the RTOS_START marker (item 4/6 below). P3 adjusted and
re-verified the same day (see the v0.4 verification note at the end). The UART protocol is a three-project contract; the freeze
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
   image size cap 256K. **v0.4 image layout**: the application vector
   table sits at slot+128 (IMAGE_VECTOR_OFFSET), not slot+32 —
   Cortex-M vector tables need >=128-byte VTOR alignment and the old
   placement was silently re-based by hardware (P1's FreeRTOS boot
   self-check caught it). Bytes [32,128) are zero padding, included
   in the CRC; image_length grew by 96 and the body shifted by +96.
   P3's bitflip fixture now aims at >= slot+128. The machine-readable source of truth is P1's
   firmware/include/flash_layout.h: image CRC32 @ header+12, config
   CRC32 @ +16, config generation (+4) doubles as the config write
   counter, log erase_count @ sector header+4.
   **Signatures: this project has no cryptographic signatures, only
   CRC32/CRC16 (a P1 design decision).** P3 accepts this: corruption
   injection tests "detection + rollback", for which CRC semantics
   are sufficient; no signature is additionally required. P3's
   injection offsets follow the sector map (never touching S0).
7. Host test entry: ✅ `make test-host` (Unity; 11 tests at v0.3,
   14 since M1; JUnit at build/test-results.xml).
8. Write-progress markers: ✅ the names are fixed (the nine
   [PROGRESS] WP_* checkpoints + the firmware checkpoint() hook
   symbol); the emitters land with P1 M3/M4. The bootloader currently
   only reads config and never writes flash (boot_count increments
   wait for M3/M4's flash_if), so P3's point power-cut injection
   activates only after the WP emitters land — it does not pretend
   to test what is not there.

## v0.4 verification (P3, 2026-12-30)

- run_p1 with the 7-marker sequence (incl. RTOS_START in the observed
  position): PASS (results/p1-run-2026-12-30-v04b).
- corrupt bitflip seed 42 with the corrected base: offset 242 within
  the slot (>= 128, inside the body), PASS, rollback to B
  (results/p1-corrupt-bitflip-v04-2026-12-30).
- corrupt crc-zero seed 7 (offset unchanged, header+12): PASS,
  rollback to B (results/p1-corrupt-crczero-v04-2026-12-30).
- Sensor-stale semantics (P1 ruling, v0.4 clarification): the
  `HEALTH FAULT sensor_stale` line the M2 health task emits in
  simulation is a TRUE positive, not a false alarm — the detector
  fires on 250 identical raw samples (5 s), a real BME280's raw low
  bits always jitter, and Renode's static feed is a freeze by
  definition. No firmware sim exception exists, by design. Farm
  scenario rule: healthy scenarios vary at least one property at
  least every 5 s; a stopped feed is the freeze scenario and the
  HEALTH FAULT line is its expected verdict. P3 wired both modes
  (inject/freeze_probe.py): freeze PASS (fault fired), healthy PASS
  (varied every ~2 s, no fault).

## v0.7 verification (P3, 2027-01-01)

Adapted the day the contract landed. Boot gate PASS with
STAGE_READY in the expected sequence; mid-transfer power cut
PASS against the staging design (internal flash untouched
before verify, old image boots); session fault cases 4/4 PASS
(freeze / absent / stall / erase-cut). The static gate re-ran
green on the B3 tree under both cppcheck 2.13 and 2.16 (the
rerun also closed the farm's one earlier firmware finding —
P1 deleted the flash_log.c dead assignment — and baselined
three new style advisories in the B3 code, reported with the
rerun). One finding stands: the verify path itself does not
complete in this sandbox under any harness, P1's own ota.robot
included — the OTA task enters verify and never returns while
the rest of the system runs normally. Full evidence in
docs/fault-injection.md (v0.7 record). The farm's verify-path
cases (clean confirm, bad CRC, bad signature) are implemented
on the Robot harness (inject/robot_ota/) and go green when the
path completes; a downgrade case queues behind the same fix,
since it needs a completed first OTA.
