# Resume bullets (measured numbers only, all simulated)

Every number below was measured by a farm run in `results/`; the
timing basis is simulated (Renode virtual time / QEMU icount) and a
bullet that uses a number must keep that label.

- Built a simulation-based (SIL) CI farm (GitHub Actions + Renode +
  QEMU) that boots real firmware images on every change and reports
  a pass/fail verdict from UART stage markers — P1 boot gate green
  in cloud CI (hil-sim run #16, 4/4 jobs).
- Automated git-bisect harness with a sanitizing wrapper (build or
  tool failures vote "skip", never "bad") and 3-vote majority per
  commit: located a planted regression 3/3 runs, locally and in CI,
  including a skip-path scenario (3/3).
- Fault injection found a real firmware bug: a corrupted active
  image dropped the device into a recovery UART despite a valid
  backup image; after the firmware fix, the same-seed re-run showed
  rollback to the backup slot and a full boot.
- Point power-cut injection at firmware write-progress checkpoints
  (in-process reset, flash persists): log recovery verified across
  8 consecutive cuts, with recovered record counts climbing
  monotonically to 163 and no unrecoverable boot.
- Sensor-freeze scenarios against the firmware's own health
  detector: a static simulated feed triggers the stale-sensor fault
  (250 identical raw samples), a feed varied every ~2 s does not —
  a differential pair, both passing.
- QEMU target runs a RISC-V boot chain (OpenSBI + EDK2 + kernel)
  under frozen icount determinism settings shared with the firmware
  project: 4/4 boot stages verified from the serial log sentinel.
- Drove the firmware's UART OTA protocol end-to-end from the test
  harness (char-by-char wire pacing, guest advanced in deterministic
  chunks): a power cut at the 50% programming checkpoint reboots on
  the old image with no recovery mode, and a clean transfer verifies,
  boots the new image and self-confirms (IMAGE_CONFIRMED).
- Ran the firmware's fault-injection suite as a segmented gate
  (6/6 cases: sensor freeze/absent, logger stall, log-commit reset,
  OTA bad-CRC, OTA erase-point cut; host suite 35/35) after the
  vendor test runner proved unable to complete in the sandbox, and
  bisected a real regression on the firmware project's own git
  history, machine-locating the fix commit.
- Added a static-analysis and sanitizer gate over the firmware's
  host-compilable units (cppcheck, clang-tidy, ASan/UBSan in CI):
  138 findings triaged on the first run — 0 errors, one true minor
  defect (a dead store, confirmed by two tools and reported to the
  firmware project), the rest documented false positives, scope
  artifacts, or advisory style; the sanitizer suite passes 35/35
  with zero reports.
- Wrote the farm's only Rust component, a std-only UART log
  analyzer (cross-run median/MAD stage outliers, stage-sequence
  deviation, freeze and sequence-gap detection), kept deliberately
  out of the bisect verdict path.
- Adapted the farm to the firmware's signed-OTA release (Ed25519
  signatures, SPI-NOR staging, anti-rollback) the day its
  contract landed: boot gate, transfer power-cut, and fault
  cases green on the new design, and isolated a platform-level
  failure in the new verify path — reproduced across three
  harnesses including the firmware project's own test suite —
  and handed it upstream with the evidence chain.
