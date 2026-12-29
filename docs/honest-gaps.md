# 模擬版已知落差（誠實框架）

- 模擬斷電 ≠ 真實斷電：沒有電壓衰減/brown-out、沒有 program/erase
  中途的不確定位元、RAM 消失是乾淨完全的、SPI flash 內部控制器
  狀態機不重現。可 claim「恢復邏輯在任意虛擬時間點的模擬斷電下
  驗證通過」；不可 claim「power-fail robustness 已證明」。
- Renode 的 flash 若用 MappedMemory 模型，沒有 erase 粒度與
  1→0-only programming 語意，結論只到邏輯層。
- QEMU icount 時間是「執行指令數 × 固定奈秒」，不是 cycle-accurate，
  絕對值無硬體意義；只用於同設定下的 regression 對照。
- QEMU `virt` 不是任何真板；P2 的差異清單在 P2 repo 的
  `docs/virt-vs-hardware.md`。
- 面試答法：「模擬做完、真板驗證在計畫中」，不裝懂。
