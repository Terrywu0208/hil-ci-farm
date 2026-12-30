# Resume bullets (measured numbers only, all simulated)

Every number below was measured by a farm run in `results/`; the
timing basis is simulated (Renode virtual time / QEMU icount) and a
bullet that uses a number must keep that label.

- Built a hardware-in-the-loop CI farm (GitHub Actions + Renode +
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
- Wrote the farm's only Rust component, a std-only UART log
  analyzer (cross-run median/MAD stage outliers, stage-sequence
  deviation, freeze and sequence-gap detection), kept deliberately
  out of the bisect verdict path.
