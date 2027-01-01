# Fault injection design (three classes: method and limits)

Every case leaves a manifest (file / offset / bytes / seed / virtual
time point). Reproducible, or it did not happen.

## 1. Simulated power-cut
- Main gate (implemented, `inject/power_cut.py`): a point reset at a
  write-progress checkpoint. One Renode process is entered through
  P1's own `sim/scripts/load.resc`, whose `macro reset` makes
  `machine Reset` behave like a hardware reset in this Renode build
  (a bare Reset without the macro zeroes PC/SP and halts the CPU —
  P1 M3 finding, contract v0.5). Flash (MappedMemory) survives the
  reset in-process. The scenario resets the moment a WP_LOG_*
  checkpoint appears on UART and verifies LOG_READY recovery
  (recovered counts positive, non-decreasing) plus resumed commits.
- Soak (implemented, same script, `--extra-cycles`): repeated
  in-process resets in one session. The originally sketched variant
  (kill -9 + restart from a flash backing file) is NOT possible with
  stock Renode — flash does not persist across processes — so the
  soak lives inside one process by design; that substitution is
  recorded here, not hidden.
- Image layer: truncate the host-side image file mid-write, then boot
  it and verify CRC/rollback (the corrupt-image class, section 2).

## 2. Corrupt-image (operates only on a per-run copy)
Truncation (raw images only) / header damage / seeded bit-flip /
CRC-trailer zeroing. The expected result is "detected + safe fallback
to the old version", not a normal boot.
Note: QEMU pflash images must be exactly 32 MiB, so the truncation
case does not apply to pflash.

## 3. Sensor freeze (wired; P1's ruling governs the semantics)
Value freeze is implemented (`inject/freeze_probe.py`, two modes);
hook freeze and sensor death remain design sketches. Semantics per
P1's ruling (2026-12-30, contract v0.4 clarification): the stale
detector fires on 250 identical raw ADC samples (5 s at 50 Hz); a
real BME280's raw low bits always jitter, so a live sensor can never
trigger it — and Renode's perfectly static feed IS a freeze by
definition. The detector is correct in simulation; the firmware has
no sim exception, by design. Farm scenario rule: healthy scenarios
vary at least one property (Temperature / Pressure / Humidity) at
least every 5 s; a stopped feed is the freeze scenario and
`HEALTH FAULT sensor_stale` is its expected verdict line. Both modes
pass (see the measured record). The BME280 uses Renode's built-in
model (`I2C.BME280`), canonical monitor path `sysbus.i2c1.bme280`:
the platform is fixed at STM32F746 + Renode 1.16.1, i2c1 @ 0x76 (the
F4 I2C model is defective and hangs; the F7 passed P1's 1000-round
stress test with 0 failures; contract v0.2, see
docs/interfaces/p1-contract.md).

The full honesty statement: `docs/honest-gaps.md`.

## Measured record (P1 v0.3, 2026-12-29)
Two corrupt-image cases (bitflip seed=42, crc-zero seed=7):
slot A damaged -> BOOT_START -> BOOT_CONFIG -> BOOT_RECOVERY_UART;
the damaged image was never executed (safety invariant PASS); the
fallback was recovery rather than rollback to the valid slot B —
whether that matched the design intent was referred to P1.

Ruling and verification (evening of 2026-12-29): central/P1 ruled it
a real behavior gap (option b) — "the machine flies out there and
cannot be retrieved"; an active image failing while a valid B exists,
yet dropping into recovery, means a bricked device. P1's fix (commit
bd1e438): on verification failure, try the other slot regardless of
pending/active; BOOT_RECOVERY_UART is reserved for "no valid image in
either slot"; the fallback does not write config back (the bootloader
stays read-only). P3 re-ran with the same seeds: both cases now show
BOOT_ROLLBACK from=A to=B reason=bad_crc -> BOOT_JUMP slot=B ->
APP_START slot=B -> the full app sequence, PASS. Case closed.
(P3-side lesson: the runner's "damaged image not executed" invariant
originally did not distinguish slots and briefly reported FAIL after
the fix — it now parses slots.)

## Measured record (P1 v0.6, 2026-12-31)
- OTA wire scenarios (inject/ota_cut.py, two segmented sessions;
  char-by-char WriteChar driving, guest paused and advanced in
  RunFor chunks, verdicts computed from the final logs — live file
  polling is unreliable in interactive sessions, the backend flush
  can lag the guest by thousands of lines): cut at
  WP_OTA_PROGRAM_50 -> reboot on slot A, sample loop reached, no
  BOOT_RECOVERY_UART, PASS; clean transfer -> OTA_VERIFY_OK,
  OTA_PENDING_SET slot=B, BOOT_JUMP slot=B, IMAGE_CONFIRMED, PASS.
  IMAGE_CONFIRMED is the terminal assertion of P1's own ota.robot;
  the v0.2.0 OTA image confirms and goes no further.
- Faults gate, session edition (inject/faults_session.py): P1's
  renode-test suite cannot complete in this sandbox (clean solo
  runs: two cases hang in the terminal-tester setup, one fails with
  a tester-side InvalidOperationException — the same wall P1
  reported). The six M5 cases are mirrored 1:1 as farm sessions:
  freeze / absent / stall / bad-CRC / erase-cut PASS here, the
  log-commit case is covered by the power-cut runs above. Host
  suite 35/35. Finding: on the CPU-only platform the firmware
  reports SENSOR_PROBE_FAIL reason=bus; P1's suite documents
  reason=nack (behavior — fail + degraded boot — is correct).
- Bisect scenario C (bisect/run_scenario_c.py): on a clone of P1's
  real history, endpoints machine-verified (320a0b9 ->
  recovery_uart, bd1e438 -> rollback) and git bisect found
  bd1e438 as the first fixed commit. The pair is adjacent in an
  11-commit milestone-snapshot history, so the search converges in
  one step by construction; scenarios A/B carry the multi-step
  proof.

## Measured record (P1 v0.4/v0.5, 2026-12-30)
- Corrupt-image on the v0.4 layout (vector table moved to slot+128):
  bitflip re-aimed at >= slot+128 (seed 42 lands at 242 in-slot),
  PASS with rollback; crc-zero (offset unchanged), PASS with rollback.
- Sensor freeze: freeze mode (static feed) -> HEALTH FAULT
  sensor_stale fired, PASS; healthy mode (Temperature varied every
  ~2 s) -> no fault, STATS flowing, PASS. The detector is P1's M2
  health task; the farm supplies stimulus + verdict.
- Power-cut: 2-cut scenario PASS (LOG_READY recovered 0 -> 6 -> 30);
  soak with 6 extra cycles PASS — 8 cuts, 9 boots, recovered climbs
  0 -> 5 -> 28 -> 51 -> 72 -> 94 -> 116 -> 139 -> 163, monotonic,
  no BOOT_RECOVERY_UART; erase_count stayed 0 (the log sector does
  not recycle at this volume yet).

## Measured record (P1 v0.7, 2027-01-01) — signed OTA adaptation

Contract v0.7 (P1 B3) made OTA staged and signed. Farm results:

- Baseline boot gate: PASS with STAGE_READY added to the expected
  sequence (results/p1-run-2027-01-01-v07).
- Power cut during the staging transfer (WP_OTA_PROGRAM_50):
  PASS — the device rebooted on the old slot and reached the
  sample loop; internal flash is untouched before verification
  by design, and the run proves it (results/p1-ota-cut-2027-01-01-v07c,
  cut session).
- Verify-path cases (clean confirm, bad-CRC, bad-signature) run
  on the Robot/terminal-tester harness (inject/robot_ota/), for
  the reason below.

**Finding (for P1): the v0.7 verify path does not complete in
this sandbox under any harness tried.** A completed transfer
reaches WP_OTA_PRE_VERIFY and the OTA task then never returns:
no OTA_VERIFY_OK / FAIL / OTA_ERROR within 600+ virtual seconds,
while the rest of the system keeps logging normally. This was
reproduced with the farm's session harness in three driving
styles (pause/RunFor-paced, free-running, ACK-gated), with the
farm's Robot suite on the terminal tester, and — the decisive
cross-check — with **P1's own tests/renode/ota.robot**, whose
happy-path case failed after 892 s in this environment
(renode-test run log, 2027-01-01; an XML fragment suggesting a
pass was traced to a 7 ms retry artifact and is not a real
completion). Host-side verify passes (P1 host suite 47/47), so
the suspect is the one path host tests cannot exercise: the SPI
NOR staging readback against Renode's MT25Q model — the console
log shows the flash model desyncing at least once
("Transmission finished in the unexpected state:
RecognizeOperation"). Every device-side loop on the path is
bounded in the source (staged-read loop, SPI poll timeouts), so
the block is below the firmware's own logic, in the model or
the bus wiring. The farm's verify-path cases (clean confirm,
bad CRC, bad signature) are implemented on the Robot harness
(inject/robot_ota/) and stand ready; they go green when the
verify path completes here. The session harness keeps every
case that does not traverse verify (transfer cut, sensor
faults, boot gates, log power cuts).
