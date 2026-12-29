#!/usr/bin/env python3
"""Sensor-freeze MECHANISM probe (verdict wiring waits for P1 M5).

Proves the farm can change the BME280's world mid-run: boot P1 in an
interactive Renode session, pause, read the sensor's Temperature
property, set it to a fixed value, read it back, resume, let the boot
finish. The injection manifest records set/readback values.

What this does NOT prove (yet): that P1 detects the freeze. P1's app
prints no temperature telemetry and FAULT_DETECTED arrives with M5;
until then this is mechanism-only, labelled as such everywhere.
"""
import argparse, json, os, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from targets.renode.session import RenodeSession

FREEZE_TEMP = "21.500000"  # arbitrary fixed value, recorded in manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    p1 = Path(args.p1_repo)
    uart = out / "uart.log"
    console = out / "renode-console.log"

    import subprocess
    env = dict(os.environ, RENODE_HOME=str(Path(args.renode_dir)))
    subprocess.run(["make", "sim-install"], cwd=p1, env=env,
                   check=True, capture_output=True)
    SENSOR = "sysbus.i2c1.bme280"  # canonical monitor path (bare "bme280" errors)
    with RenodeSession(args.renode_dir, p1, console) as s:
        s.cmd("mach create")
        s.cmd("machine LoadPlatformDescription @platforms/boards/f7_bme280.repl")
        s.cmd("sysbus LoadELF @./build/bootloader.elf")
        s.cmd("sysbus LoadBinary @./build/flash_image.bin 0x08000000")
        s.cmd(f"sysbus.usart2 CreateFileBackend @{uart} true")
        # Stimulus BEFORE start: if the mechanism works, the app's own
        # MEAS line must report the injected temperature end-to-end.
        s.cmd(f"{SENSOR} Temperature {FREEZE_TEMP}", settle=1.0)
        s.cmd(f"{SENSOR} Temperature", settle=1.0)
        s.cmd("start", settle=6.0)
        s.cmd("pause", settle=0.5)
    console_text = console.read_text(errors="replace")
    uart_text = uart.read_text(errors="replace") if uart.exists() else ""
    # Readback = the bare value line printed right after the get command.
    lines = [ln.strip() for ln in console_text.splitlines()]
    readback = None
    for i, ln in enumerate(lines):
        if ln.endswith(f"{SENSOR} Temperature") and i + 1 < len(lines):
            readback = lines[i + 1]
    import re
    meas = re.search(r"MEAS temp_c_x100=(-?\d+)", uart_text)
    meas_temp = int(meas.group(1)) if meas else None
    expected_x100 = int(round(float(FREEZE_TEMP) * 100))
    manifest = {"injection": "sensor-freeze-mechanism-probe",
                "sensor": "bme280 (I2C.BME280 @ i2c1 0x76)",
                "monitor_path": SENSOR,
                "property": "Temperature", "set_value": FREEZE_TEMP,
                "readback": readback,
                "meas_temp_c_x100": meas_temp,
                "expected_meas_x100": expected_x100,
                "end_to_end_match": meas_temp == expected_x100,
                "boot_completed": "SAMPLE_LOOP_START" in uart_text,
                "verdict_scope": "mechanism only - detection verdict waits for P1 M5 FAULT_DETECTED"}
    (out / "inject-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["boot_completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
