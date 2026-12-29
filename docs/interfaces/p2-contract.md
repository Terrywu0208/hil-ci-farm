# P2 interface contract (P3 <- riscv-bootlab)

Status: all six items aligned (2026-12-29).

1. ✅ QEMU launch command: P2's `scripts/run-qemu.sh` (headless,
   serial to file, a fresh VARS copy per run, supports
   --icount/--kernel/--initrd/--extra).
2. ✅ Image layout: P2's `docs/images.md` (OpenSBI via -bios,
   CODE -> pflash0 read-only, VARS -> pflash1, pflash fixed at
   exactly 32 MiB).
3. ✅ Boot sentinel: the `BOOT_OK` string is frozen (for a
   firmware-only boot, the `Shell>` prompt is the marker).
4. ✅ Determinism settings (confirmed by both sides, effective
   2026-12-29): `-icount shift=7,sleep=off`; sleep=on and shift=auto
   are forbidden; QEMU pinned at **9.2.4** (xPack); on a version bump
   both sides re-baseline in the same week (P2 re-measures its
   five-stage budget, P3 re-runs the regression baseline + bisect hit
   rate), and numbers from the old settings are never mixed with the
   new. P2's fixed shape `-smp 2 -m 2048` is locked in as well.
   P3 side: calls add `--extra "-nic none"` for no networking; the
   verdict reads only the serial log's sentinel, never run-qemu.sh's
   exit code (124 must not leak into bisect).
5. ✅ Build command: P2's `scripts/build-all.sh`.
6. ✅ virt-vs-real-board difference list: P2's
   `docs/virt-vs-hardware.md`.
