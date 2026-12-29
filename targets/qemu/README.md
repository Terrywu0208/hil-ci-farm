# QEMU target（P2）

狀態：介面已與 P2 對齊（docs/interfaces/p2-contract.md）。
呼叫 P2 的 scripts/run-qemu.sh --icount，P3 側補 --extra "-nic none"；
判定只看 serial log 的 BOOT_OK sentinel；QEMU pin 9.2.4、
icount shift=7,sleep=off，升版兩邊同週 rebaseline。
