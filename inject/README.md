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
- sensor-freeze: **mechanism proven** (2026-12-30, freeze_probe.py).
  The canonical monitor path is `sysbus.i2c1.bme280` (the bare name
  bme280 errors with No such command — the first probe version went
  false-green because of exactly that; fixed, and the record kept).
  Setting Temperature=21.5 before boot makes P1's own MEAS line report
  temp_c_x100=2150, an end-to-end match. But MEAS currently appears
  only once, before the sample loop, so loop-phase freeze detection
  still waits for P1's repeated telemetry or M5's FAULT_DETECTED —
  the verdict is not wired, and we do not pretend otherwise.
- power-cut: design is final (docs/fault-injection.md); it activates
  once P1's WP progress emitters land (M3/M4).
