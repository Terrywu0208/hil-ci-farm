# hil-ci-farm

Simulation-based (SIL) CI farm for embedded firmware — Renode/QEMU targets on
GitHub-hosted CI, automated fault injection & git-bisect localization.
A hardware target is an interface (SerialTarget), not yet implemented:
everything here runs in simulation, and the docs say so wherever a
number appears. (The repo keeps its original name, hil-ci-farm;
the technique is software-in-the-loop, and the naming is corrected
in the text rather than by renaming history.)

## Metrics (measured; details in docs/metrics.md)

46 unit tests (35 firmware host + 6 farm pytest + 5 Rust) and 19
fault-injection / OTA / power-cut / bisect scenarios, each with a
manifest in `results/`. Cloud hil-sim run #18: 105 s total wall
(p1-boot job 76 s, p1-corrupt 86 s, renode-smoke 28 s, parallel).
Static-analysis gate: cppcheck + clang-tidy + ASan/UBSan over the
firmware's host-compilable units — 138 findings triaged on
2027-01-01, 1 true minor defect (docs/static-analysis.md).

## What this is (one page, plain language)

Every time P1 (the flight-recorder firmware) and P2 (the RISC-V boot
chain) change code, someone has to re-run the tests by hand to find out
whether anything broke. This project automates that:

```
push to GitHub
  -> GitHub-hosted CI builds automatically
  -> boot the firmware in simulation (Renode for P1 / QEMU for P2)
  -> run regression tests + fault injection (simulated power cuts,
     image corruption, sensor freeze)
  -> produce a report (Job Summary table + log artifacts)
  -> if something regressed: git bisect names the exact commit that broke it
```

One sentence is the whole point: **any firmware regression surfaces
automatically within minutes, with the offending commit named.**

## Honest limits (stated up front)

- Everything is **simulation**: Renode/QEMU are not real hardware.
  A simulated power cut (point reset / killing the process / truncating
  an image) tests the firmware's recovery **logic**, not the physical
  behavior of a real power loss (no voltage decay, no indeterminate
  bits). See `docs/honest-gaps.md`.
- All timing numbers are simulated timing, never presented as hardware
  measurements.
- The real-board layer is currently only an interface
  (`targets/base.py`), not an implementation. If a board is bought
  later, the farm host will be a dedicated small computer on the bench —
  **never Terry's everyday laptop**.

## Where CI runs

Entirely on GitHub-hosted runners (GitHub's Linux machines; public repos
get free unlimited minutes). Terry's Windows laptop is never part of CI
and never runs a runner.
For local Renode/QEMU checks on Windows, use **WSL2** (install
Renode/QEMU inside WSL2 following the Linux flow); hosted Linux results
are the reference.

## Suggested reading order

1. This README (the whole picture)
2. `docs/architecture.md` — component boundaries and data flow
3. `bisect/` — run the toy demo first (below); bisect is this project's main weapon
4. `docs/fault-injection.md` — how the three injection classes work, and their honest limits
5. `docs/interfaces/` — the interface contracts with P1/P2 (the UART protocol is a three-project contract)
6. `targets/` — how the Renode/QEMU simulation targets are wired

## Run the toy demo first (5 minutes, local)

```bash
python3 bisect/run_demo.py --repeats 3
```

It generates a toy firmware repo of 14 commits on the spot (commit 9
hides a ring-buffer off-by-one), runs `git bisect run` unattended
through `bisect/bisect_check.sh` (the sanitizing wrapper), verifies the
named commit is the one with the planted bug, and reports the hit rate.
Measured 2026-12-29: **3/3 hits**, 4 bisect steps per run
(results in `results/bisect-demo-2026-12-29.json`).

## Status

- W1 (bisect scenarios): ✅ done — scenario A 3/3 and scenario B
  (skip path) 3/3, locally and in cloud CI.
- W2 (reporting chain + Rust log tool): ✅ done — report.py, and
  uart-anomaly now parses the delivered v0.3/v0.5 UART grammar
  ([STAGE] sequences + MEAS) with cross-run sequence checks
  (cargo test 5/5).
- W3 (hosted workflows): ✅ done — ci-hosted and hil-sim run in the
  cloud; hil-sim #16 (2026-12-30) is fully green across
  renode-smoke / p1-boot / p1-corrupt / sim.
- MVP (the real P1, contract v0.5): ✅ wired — boot gate asserts the
  8-marker sequence through LOG_READY and RTOS_START; P1 host tests
  tracked per run (14/14 at M1+); LOG_READY flash counters
  (gen / recovered / erase_count) are surfaced in every run's meta.
- Fault injection: ✅ all three classes live. Corrupt-image caught a
  real P1 rollback gap (fixed by P1, same-seed verified, case
  closed) and tracks the v0.4 layout change. Sensor freeze is a
  wired differential pair under P1's ruling (static feed fires
  HEALTH FAULT; varied feed does not). Point power-cut at WP_LOG_*
  checkpoints passes, including an 8-cut soak (recovered records
  climb to 163, monotonic).
- P2 (QEMU): ✅ full chain passes locally (BOOT_OK riscv-bootlab,
  4/4 stages, icount settings frozen with P2).
- P1 M4/M5 (contract v0.6): ✅ all wired, 2026-12-31. OTA point
  power-cut at WP_OTA_PROGRAM_50 passes (device reboots on the old
  slot, no recovery mode), and a clean wire transfer completes
  (OTA_VERIFY_OK -> OTA_PENDING_SET -> new image boots ->
  IMAGE_CONFIRMED) — the first complete OTA suite-level record in
  this sandbox. The faults gate passes 6/6 (host suite 35/35 plus
  the six M5 cases in a session edition; one finding recorded:
  SENSOR_PROBE_FAIL reason=bus vs documented nack). Bisect
  scenario C bisected the farm's own rollback finding on P1's real
  history and machine-found the fix commit bd1e438. P3 is
  complete; the only open item is cloud-side (P1's own GitHub CI
  awaits Terry creating their ci.yml, outside this repo).
