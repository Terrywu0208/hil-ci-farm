# QEMU target (P2 riscv-bootlab)

狀態：✅ 已實作並實跑 PASS（2026-12-30）。
`p2_target.py` 只透過 P2 的 `scripts/run-qemu.sh` 啟動（介面契約），
農場側補 `--extra "-nic none"`，確定性用 P2 凍結的 `--icount`
(shift=7,sleep=off)，判定只看 serial log 的 `BOOT_OK riscv-bootlab`
sentinel（script exit code 不作數）。映像組用 P2 的 W2 set
（run-w2/：BootMarkDxe 版 CODE + Image-w2-good），以 symlink workdir
接入（script 自己每 run 複製 VARS）。
首跑（results/p2-run-2026-12-30/）：4/4 階段命中 —
BOOTMARK,ENTRY → BOOTMARK,READY → KERNEL_ALIVE → BOOT_OK，
wall 240.3s（icount，guest uptime 243.68，timing_basis 已標 simulated）。
