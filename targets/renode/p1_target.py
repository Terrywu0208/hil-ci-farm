#!/usr/bin/env python3
"""RenodeTarget for P1 (drone-flight-recorder), contract v0.3.

Drives P1's firmware on the pinned platform (STM32F746, Renode 1.16.1,
f7_bme280 board overlay) WITHOUT P1's Robot suite: the farm's own
orchestrator runs Renode's monitor directly, captures UART (usart2) to a
file backend, and asserts the contract marker sequence itself. P1's
`make ci` stays the authority for P1's internal suites; the farm checks
the cross-project contract: artefacts at fixed paths, `load` semantics,
markers in order.

Verdict rule (same as everywhere in this farm): the UART sentinel
sequence decides, never a process exit code.
"""
from __future__ import annotations

import json, os, re, subprocess, sys, time
from pathlib import Path

EXPECTED_MARKERS = [
    "BOOT_START", "BOOT_CONFIG", "BOOT_JUMP",
    "APP_START", "SENSOR_PROBE_OK",
    # v0.5 (P1 M3): LOG_READY (flash_log scan done) precedes RTOS_START.
    "LOG_READY",
    # v0.7 (P1 B3): STAGE_READY (SPI NOR staging probed) is emitted
    # after LOG_READY; STAGE_FAIL instead would mean the staging
    # area is unusable and OTA cannot be offered.
    "STAGE_READY",
    # v0.4 (P1 M2): RTOS_START is printed just before the scheduler
    # starts; SAMPLE_LOOP_START is printed by a task afterwards, so
    # the observed order is RTOS_START -> SAMPLE_LOOP_START
    # (verified on the wire 2026-12-30, results/p1-run-2026-12-30-v04).
    "RTOS_START", "SAMPLE_LOOP_START",
]
FORBIDDEN_MARKERS = ["BOOT_RECOVERY_UART", "SENSOR_PROBE_FAIL"]


def _run(cmd, cwd=None, env=None, timeout=600):
    # stdin=DEVNULL is load-bearing: if a Renode monitor command errors,
    # Renode drops to an interactive prompt; an inherited open stdin would
    # hang the farm until timeout (observed 2026-12-29, 600 s burn).
    return subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)


class P1RenodeTarget:
    name = "p1-renode"

    def __init__(self, p1_repo: str | Path, renode_dir: str | Path):
        self.p1 = Path(p1_repo).resolve()
        self.renode = Path(renode_dir).resolve()
        self.env = dict(os.environ, RENODE_HOME=str(self.renode))
        # The ARM toolchain is not on every shell's PATH (it lives in
        # P1's work dir). A farm run must not depend on ambient PATH:
        # prepend the toolchain bin when it exists. Override with
        # ARM_TOOLCHAIN_BIN. (Observed 2026-12-30: identical farm runs
        # alternately built or failed with Error 127 depending on the
        # caller's PATH.)
        tc = os.environ.get(
            "ARM_TOOLCHAIN_BIN",
            str(Path.home() / "workspace" / "drone-flight-recorder-work" /
                "toolchain" / "arm-gnu-toolchain-13.3.rel1-x86_64-arm-none-eabi" / "bin"))
        if (Path(tc) / "arm-none-eabi-gcc").exists() and \
                tc not in self.env.get("PATH", ""):
            self.env["PATH"] = tc + os.pathsep + self.env.get("PATH", "")

    # -- build ------------------------------------------------------------
    def build(self) -> dict:
        """Cross-build all P1 images via P1's own Makefile (`make all`)."""
        r = _run(["make", "all"], cwd=self.p1, env=self.env)
        if r.returncode != 0:
            raise RuntimeError(f"P1 make all failed:\n{r.stdout[-800:]}\n{r.stderr[-800:]}")
        results = json.loads((self.p1 / "build" / "results.json").read_text()) \
            if (self.p1 / "build" / "results.json").exists() else {}
        artefacts = {}
        for name in ("bootloader.elf", "bootloader.bin", "app_a.elf", "app_a.bin",
                     "app_b.elf", "app_b.bin", "flash_image.bin"):
            p = self.p1 / "build" / name
            if not p.exists():
                raise RuntimeError(f"missing contract artefact: build/{name}")
            artefacts[name] = p.stat().st_size
        return {"artefacts": artefacts, "p1_results": results}

    def host_tests(self) -> dict:
        """Run P1's host unit tests; return counts from their JUnit XML."""
        r = _run(["make", "test-host"], cwd=self.p1, env=self.env)
        if r.returncode != 0:
            raise RuntimeError(f"P1 make test-host failed:\n{r.stdout[-800:]}")
        import xml.etree.ElementTree as ET
        root = ET.parse(self.p1 / "build" / "test-results.xml").getroot()
        suite = root if root.tag == "testsuite" else root.find("testsuite")
        return {"tests": int(suite.get("tests", 0)),
                "failures": int(suite.get("failures", 0)),
                "errors": int(suite.get("errors", 0))}

    # -- simulate -----------------------------------------------------------
    def run_boot(self, out_dir: str | Path, virtual_seconds: int = 10,
                 flash_image: str | Path | None = None) -> dict:
        """Boot the full chain once; assert the contract marker sequence."""
        out = Path(out_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        uart_log = out / "uart.log"
        if uart_log.exists():
            uart_log.unlink()
        _run(["make", "sim-install"], cwd=self.p1, env=self.env)
        cmds = [
            "mach create",
            "machine LoadPlatformDescription @platforms/boards/f7_bme280.repl",
            "sysbus LoadELF @./build/bootloader.elf",
            f"sysbus LoadBinary @{flash_image if flash_image else './build/flash_image.bin'} 0x08000000",
            f"sysbus.usart2 CreateFileBackend @{uart_log} true",
            f"emulation RunFor '00:00:{virtual_seconds:02d}'",
            "quit",
        ]
        args = [str(self.renode / "renode"), "--disable-xwt", "--console", "--plain"]
        for c in cmds:
            args += ["-e", c]
        started = time.time()
        try:
            r = _run(args, cwd=self.p1, env=self.env, timeout=420)
            console_text = r.stdout + r.stderr
        except subprocess.TimeoutExpired as e:
            console_text = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")) + \
                           ((e.stderr or b"").decode(errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or ""))
            (out / "renode-console.log").write_text(console_text)
            raise RuntimeError("Renode run timed out (partial console in renode-console.log)")
        wall = time.time() - started
        console = out / "renode-console.log"
        console.write_text(console_text)
        if "Unhandled Exception" in console_text:
            raise RuntimeError("Renode crashed (see renode-console.log)")
        text = uart_log.read_text(errors="replace") if uart_log.exists() else ""
        seen = re.findall(r"\[STAGE\] (\w+)", text)
        # ordered-subsequence check for the expected boot chain
        idx = 0
        for m in seen:
            if idx < len(EXPECTED_MARKERS) and m == EXPECTED_MARKERS[idx]:
                idx += 1
        forbidden = [m for m in FORBIDDEN_MARKERS if m in seen]
        passed = (idx == len(EXPECTED_MARKERS)) and not forbidden
        # Flash counters from LOG_READY (contract v0.5): surfaced in
        # every run's meta so erase/generation trends are trackable
        # across runs without scraping logs by hand.
        lr = re.search(r"LOG_READY gen=(\d+) recovered=(\d+) erase_count=(\d+)", text)
        log_ready = ({"gen": int(lr.group(1)), "recovered": int(lr.group(2)),
                      "erase_count": int(lr.group(3))} if lr else None)
        return {
            "passed": passed,
            "log_ready": log_ready,
            "markers_seen": seen,
            "markers_expected": EXPECTED_MARKERS,
            "markers_matched": idx,
            "forbidden_seen": forbidden,
            "uart_log": str(uart_log),
            "wall_seconds": round(wall, 1),
            "virtual_seconds": virtual_seconds,
            "timing_basis": "simulated (Renode virtual time)",
        }


if __name__ == "__main__":
    t = P1RenodeTarget(sys.argv[1], sys.argv[2])
    print(json.dumps(t.build(), indent=2))
    print(json.dumps(t.host_tests(), indent=2))
    print(json.dumps(t.run_boot(sys.argv[3]), indent=2))
