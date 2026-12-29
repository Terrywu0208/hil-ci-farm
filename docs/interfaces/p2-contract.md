# P2 介面合約（P3 ← riscv-bootlab）

狀態：六項全數對齊（2026-12-29）。

1. ✅ QEMU 啟動指令：P2 `scripts/run-qemu.sh`（headless、serial to file、
   每 run 換新 VARS 副本、支援 --icount/--kernel/--initrd/--extra）。
2. ✅ 映像分工：P2 `docs/images.md`（OpenSBI 走 -bios、CODE→pflash0 唯讀、
   VARS→pflash1、pflash 32MiB 定尺寸）。
3. ✅ Boot sentinel：`BOOT_OK` 字串凍結（韌體-only boot 以 `Shell>` 為標記）。
4. ✅ 確定性設定（2026-12-29 雙方確認生效）：`-icount shift=7,sleep=off`，
   禁用 sleep=on / shift=auto；QEMU pin **9.2.4**（xPack）；升版兩邊同週
   rebaseline（P2 重量五段預算、P3 重跑回歸基線 + bisect 命中率），
   舊設定數字永不與新設定混比。P2 固定形狀 `-smp 2 -m 2048` 一併鎖定。
   P3 側：呼叫時以 `--extra "-nic none"` 補無網路；判定只看 serial log
   的 sentinel，不用 run-qemu.sh 的 exit code（124 不得透傳進 bisect）。
5. ✅ Build 指令：P2 `scripts/build-all.sh`。
6. ✅ virt 與真板差異清單：P2 `docs/virt-vs-hardware.md`。
