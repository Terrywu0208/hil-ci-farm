# QEMU target (P2 riscv-bootlab)

Status: ✅ implemented and run to PASS (2026-12-30).
`p2_target.py` launches only through P2's `scripts/run-qemu.sh` (the
interface contract); the farm side adds `--extra "-nic none"`;
determinism uses P2's frozen `--icount` (shift=7, sleep=off); the
verdict reads only the serial log's `BOOT_OK riscv-bootlab` sentinel
(the script's exit code is not a verdict input). The image set is P2's
W2 set (run-w2/: the BootMarkDxe CODE image + Image-w2-good), wired in
through a symlink workdir (the script itself copies VARS fresh per
run).
First run (results/p2-run-2026-12-30/): 4/4 stages hit —
BOOTMARK,ENTRY -> BOOTMARK,READY -> KERNEL_ALIVE -> BOOT_OK,
wall 240.3s (icount; guest uptime 243.68; timing_basis labelled
simulated).
