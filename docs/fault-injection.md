# Fault injection design (three classes: method and limits)

Every case leaves a manifest (file / offset / bytes / seed / virtual
time point). Reproducible, or it did not happen.

## 1. Simulated power-cut
- Main gate: a point reset at a fixed virtual-time point (hook, or
  RunFor to the point -> reset, without re-running the load macro, so
  flash persists). Highly deterministic; allowed into bisect.
- Soak: kill -9 plus a restart from the flash backing file, N runs at
  random delays; statistics only, never a pass/fail gate (survival is
  decided by host file flushing, not device physics).
- Image layer: truncate the host-side image file mid-write, then boot
  it and verify CRC/rollback.

## 2. Corrupt-image (operates only on a per-run copy)
Truncation (raw images only) / header damage / seeded bit-flip /
CRC-trailer zeroing. The expected result is "detected + safe fallback
to the old version", not a normal boot.
Note: QEMU pflash images must be exactly 32 MiB, so the truncation
case does not apply to pflash.

## 3. Sensor freeze (three variants, three different code paths)
Value freeze (stale-data detection) / hook freeze (detection latency
when frozen mid-execution) / sensor death (the I2C timeout path).
The BME280 uses Renode's built-in model (`I2C.BME280`): the platform
is fixed at STM32F746 + Renode 1.16.1, i2c1 @ 0x76 (the F4 I2C model
is defective and hangs; the F7 passed P1's 1000-round stress test with
0 failures; contract v0.2, see docs/interfaces/p1-contract.md).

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
