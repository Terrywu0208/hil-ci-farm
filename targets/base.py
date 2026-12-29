"""Target interface — the one seam between the farm and 'what runs the firmware'.

Today there are two implementations: RenodeTarget (P1) and QemuTarget (P2),
both simulations. A future SerialTarget (real board on a dedicated small
computer) must implement the same interface; the orchestrator never changes.
Nothing in this file talks to real hardware.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class RunResult:
    passed: bool
    uart_log: str = ""
    sentinel_found: bool = False
    meta: dict = field(default_factory=dict)


class Target(Protocol):
    name: str

    def build(self, source_dir: str) -> dict:
        """Build the firmware; return artifact manifest. Raise on failure."""
        ...

    def run(self, artifacts: dict, scenario: str = "none", timeout_s: int = 120) -> RunResult:
        """Load + run under the given fault-injection scenario name.
        Verdict comes from the UART sentinel, never from a process exit code."""
        ...
