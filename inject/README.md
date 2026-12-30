# Fault injector

- `corrupt_image.py` + `run_corrupt_case.py`: **implemented**. Applies
  seeded damage (bitflip / header / crc-zero) to a COPY of P1's
  flash_image.bin; every case leaves a manifest (offset, seed,
  original/replacement bytes, SHA).
  Safety invariant: the damaged image must never execute; whether the
  fallback is rollback or recovery is recorded verbatim, never
  asserted by fiat (that is P1's design call).
  First runs, 2026-12-29: bitflip and crc-zero both PASS — with slot A
  damaged the bootloader did not jump to A, and the fallback was
  BOOT_RECOVERY_UART in both cases (see results/).
  Follow-up: P1 ruled it a real gap and fixed it (bd1e438); P3 re-ran
  with the same seeds — both cases now roll back to B and boot the app
  in full, PASS, case closed. See the ruling-and-verification section
  of docs/fault-injection.md.
- sensor-freeze: **wired and passing** (2026-12-30, freeze_probe.py
  --mode freeze|healthy). P1's ruling governs: the stale detector
  (250 identical raw samples = 5 s) is CORRECT in simulation — a
  static feed is a freeze by definition, no firmware sim exception.
  Scenario rule (contract v0.4 clarification): healthy scenarios vary
  at least one property (Temperature/Pressure/Humidity) at least
  every 5 s; a stopped feed IS the freeze scenario and HEALTH FAULT
  is the expected verdict line. Both modes PASS: freeze fires
  `HEALTH FAULT sensor_stale`, healthy (vary every ~2 s) does not,
  12 STATS lines. The detector is P1's M2 health task; the farm
  supplies stimulus + verdict. (The mechanism probe's MEAS value
  proof stands for the M1 era; M2 retired the MEAS line.)

- power-cut: **wired and passing** (2026-12-30, power_cut.py).
  In-process `machine Reset` via P1's load.resc macro at WP_LOG_*
  checkpoints; 2-cut scenario PASS (recovered 0 -> 6 -> 30) and an
  8-cut soak PASS (recovered climbs to 163, monotonic, no recovery
  UART). OTA checkpoints (WP_OTA_*) join when P1 M4 lands.
