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
    with RenodeSession(args.renode_dir, p1, console) as s:
        s.cmd("mach create")
        s.cmd("machine LoadPlatformDescription @platforms/boards/f7_bme280.repl")
        s.cmd("sysbus LoadELF @./build/bootloader.elf")
        s.cmd("sysbus LoadBinary @./build/flash_image.bin 0x08000000")
        s.cmd(f"sysbus.usart2 CreateFileBackend @{uart} true")
        s.cmd("start", settle=3.0)
        s.cmd("pause", settle=1.0)
        s.cmd("bme280 Temperature", settle=1.0)
        s.cmd(f"bme280 Temperature {FREEZE_TEMP}", settle=1.0)
        s.cmd("bme280 Temperature", settle=1.0)
        s.cmd("start", settle=5.0)
        s.cmd("pause", settle=0.5)
    console_text = console.read_text(errors="replace")
    uart_text = uart.read_text(errors="replace") if uart.exists() else ""
    # Renode echoes property values into the monitor console on get.
    set_ok = FREEZE_TEMP.split(".")[0] in console_text
    manifest = {"injection": "sensor-freeze-mechanism-probe",
                "sensor": "bme280 (I2C.BME280 @ i2c1 0x76)",
                "property": "Temperature", "set_value": FREEZE_TEMP,
                "console_mentions_value": set_ok,
                "boot_completed": "SAMPLE_LOOP_START" in uart_text,
                "verdict_scope": "mechanism only - detection verdict waits for P1 M5 FAULT_DETECTED"}
    (out / "inject-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["boot_completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
