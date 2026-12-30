#!/usr/bin/env python3
"""Sensor-freeze scenarios against P1's M2 health detector.

Contract basis (P1 ruling on the v0.4 clarification, 2026-12-30):
P1's stale detector fires when the raw ADC stream is identical for
250 consecutive samples (5 s at 50 Hz). A real BME280's raw low bits
always jitter, so a live sensor can never trigger it; Renode's
perfectly static feed IS a freeze by definition — the detector is
correct, and there is no firmware sim exception. Therefore:

  - mode=freeze : set Temperature once, never vary it. Expected:
    `HEALTH FAULT sensor_stale` appears on UART. That line IS the
    detection verdict (P1's own health task is the detector; the
    farm supplies the stimulus and reads the verdict).
  - mode=healthy: vary a property at least every 5 s (we use ~2 s).
    Expected: no HEALTH FAULT; STATS lines keep counting.

Evidence design: P1's M2 restructure retired the MEAS one-shot line
(its M1 end-to-end job was done; the value-level proof stands in
results/p1-freeze-probe-2026-12-30). The M2-era proof is the
differential pair: the SAME static feed that fires the detector in
freeze mode must not fire it in healthy mode, where the only change
is periodic property variation — if the property path did not reach
the sensor reads, varying it could not change the outcome.
The canonical monitor path is sysbus.i2c1.bme280 (the bare name
"bme280" errors with No such command — a first version of this probe
went false-green on exactly that; the strict checks below are the
scar tissue).
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from targets.renode.session import RenodeSession

SENSOR = "sysbus.i2c1.bme280"
BASE_TEMP = 21.5


def boot_session(s: RenodeSession, p1: Path, uart: Path):
    s.cmd("mach create")
    s.cmd("machine LoadPlatformDescription @platforms/boards/f7_bme280.repl")
    s.cmd("sysbus LoadELF @./build/bootloader.elf")
    s.cmd("sysbus LoadBinary @./build/flash_image.bin 0x08000000")
    s.cmd(f"sysbus.usart2 CreateFileBackend @{uart} true")
    s.cmd(f"{SENSOR} Temperature {BASE_TEMP}", settle=1.0)
    s.cmd(f"{SENSOR} Temperature", settle=1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["freeze", "healthy"], required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    p1 = Path(args.p1_repo)
    uart = out / "uart.log"
    console = out / "renode-console.log"

    env = dict(os.environ, RENODE_HOME=str(Path(args.renode_dir)))
    subprocess.run(["make", "sim-install"], cwd=p1, env=env,
                   check=True, capture_output=True)
    with RenodeSession(args.renode_dir, p1, console) as s:
        boot_session(s, p1, uart)
        if args.mode == "freeze":
            # One static feed for ~14 virtual seconds: the stale
            # detector must fire (it needs 5 s of identical raw data).
            s.cmd("start", settle=1.0)
            s.cmd("emulation RunFor \"00:00:14\"", settle=20.0)
            s.cmd("pause", settle=0.5)
        else:
            # Healthy: vary Temperature every ~2 virtual seconds so
            # no 5 s window of identical raw data can form.
            s.cmd("start", settle=1.0)
            for k in range(7):
                s.cmd("emulation RunFor \"00:00:02\"", settle=4.0)
                s.cmd("pause", settle=0.3)
                s.cmd(f"{SENSOR} Temperature {BASE_TEMP + 0.37 * (k + 1):.2f}",
                      settle=0.5)
                s.cmd("start", settle=0.3)
            s.cmd("pause", settle=0.5)
    uart_text = uart.read_text(errors="replace") if uart.exists() else ""
    fault = "HEALTH FAULT sensor_stale" in uart_text
    stats = len(re.findall(r"^STATS ", uart_text, re.M))
    boot_ok = "SAMPLE_LOOP_START" in uart_text
    if args.mode == "freeze":
        verdict = fault and boot_ok
        expect = "HEALTH FAULT sensor_stale present (detector fires on a static feed)"
    else:
        verdict = (not fault) and boot_ok and stats >= 5
        expect = "no HEALTH FAULT while a property varies at least every 5 s"
    manifest = {"injection": f"sensor-freeze scenario ({args.mode})",
                "sensor": "bme280 (I2C.BME280 @ i2c1 0x76)",
                "monitor_path": SENSOR,
                "boot_completed": boot_ok,
                "health_fault_sensor_stale": fault,
                "stats_lines": stats,
                "expected": expect,
                "verdict": "PASS" if verdict else "FAIL"}
    (out / "inject-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
