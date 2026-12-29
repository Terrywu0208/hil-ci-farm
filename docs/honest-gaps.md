# Known gaps of the simulated version (the honesty framework)

- Simulated power loss != real power loss: no voltage decay /
  brown-out, no indeterminate bits mid-program/erase, RAM disappears
  cleanly and completely, and the SPI flash's internal controller
  state machine is not reproduced. We may claim "the recovery logic
  is verified under simulated power cuts at arbitrary virtual-time
  points"; we may not claim "power-fail robustness is proven".
- If Renode's flash uses the MappedMemory model, there is no erase
  granularity and no 1->0-only programming semantics; conclusions
  reach the logic layer only.
- QEMU icount time is "instructions executed x a fixed nanosecond
  count", not cycle-accurate; absolute values have no hardware
  meaning and are used only for regression comparison under identical
  settings.
- QEMU `virt` is not any real board; P2's difference list lives in
  the P2 repo's `docs/virt-vs-hardware.md`.
- Interview answer: "the simulation is done, real-board validation
  is planned" — never bluff.
