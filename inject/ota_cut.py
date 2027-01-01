#!/usr/bin/env python3
"""OTA power-cut scenario (P1 contract v0.6 M4; v0.7 staging).

Drives P1's UART OTA wire protocol from the Renode monitor:
OTA_BEGIN / D<hex> data lines / OTA_END, sent CHAR BY CHAR via
`sysbus.usart2 WriteChar <code>` — whole-line writes lose bytes on
this Renode UART model (P1's harness finding, 2026-12-30; their
ota_lib.py is the reference implementation of the pacing).

  cut — start an OTA to the idle slot, and the moment
        WP_OTA_PROGRAM_50 appears, `machine Reset`. The device
        must come back on the OLD image (slot A): a half-written
        transfer is never booted, nothing is pending, no brick.
        On v0.7 the transfer lands in SPI NOR staging, so this
        also proves internal flash is untouched before verify.

The clean-transfer case (full verify + confirm + boot) lived
here until v0.6; on v0.7 it moved to inject/robot_ota/ because
the verify path it traverses does not complete in this sandbox
under the session harness (nor, as it turned out, under any
other — see docs/fault-injection.md, v0.7 record).

Line construction mirrors P1's tests/renode/ota_lib.py (64-byte
chunks, OTA_ACK expected every 1024 bytes); the image is P1's own
build/ota_image.bin.
"""
import argparse, json, os, struct, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from targets.renode.session import RenodeSession

CHUNK = 64


def wait_for(uart: Path, needle: str, count: int = 1, timeout_s: float = 180.0) -> str:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        text = uart.read_text(errors="replace") if uart.exists() else ""
        if text.count(needle) >= count:
            return text
        time.sleep(0.25)
    return uart.read_text(errors="replace") if uart.exists() else ""


class OtaDriver:
    def __init__(self, session: RenodeSession, image: Path):
        data = image.read_bytes()
        magic, version, length, crc, _build = struct.unpack("<IIIIQ", data[:24])
        assert magic == 0x31465244, "bad OTA image magic"
        self.body = data[32:32 + length]
        assert len(self.body) == length
        self.version, self.crc = version, crc
        self.s = session

    def send_line(self, line: str, settle_per_line: float = 0.35):
        # Char-by-char; a small settle per line lets the guest drain
        # its receive path (P1's probe: unpaced lines lose bytes).
        raw = self.s.proc.stdin
        for ch in line + "\n":
            raw.write(f"sysbus.usart2 WriteChar {ord(ch)}\n".encode())
        raw.flush()
        time.sleep(settle_per_line)

    def begin(self):
        self.send_line(f"OTA_BEGIN {len(self.body)} {self.crc:08x} {self.version}",
                       settle_per_line=0.8)

    def send_data_until(self, uart: Path, stop_needle: str | None):
        """Send data lines; return True if stop_needle was seen mid-transfer."""
        n = (len(self.body) + CHUNK - 1) // CHUNK
        for i in range(n):
            chunk = self.body[i * CHUNK:(i + 1) * CHUNK]
            self.send_line("D" + chunk.hex())
            if stop_needle and stop_needle in (
                    uart.read_text(errors="replace") if uart.exists() else ""):
                return True
        return stop_needle is None


def advance(s: RenodeSession, uart: Path, needle: str, count: int = 1,
            chunk_s: int = 1, max_chunks: int = 60) -> str:
    """Advance the paused guest in RunFor chunks, polling the UART
    file after each chunk. This is the only pacing that proved
    reliable in interactive sessions: free-running + file polling
    races (the guest consumes its UART buffer far slower than the
    monitor accepts WriteChar commands, and the file backend lags),
    while RunFor chunks make guest progress and file state agree."""
    text = uart.read_text(errors="replace") if uart.exists() else ""
    for _ in range(max_chunks):
        if text.count(needle) >= count:
            return text
        s.cmd(f'emulation RunFor "00:00:{chunk_s:02d}"',
              settle=chunk_s * 1.5 + 1.0)
        text = uart.read_text(errors="replace") if uart.exists() else ""
    return text


def send_raw(s: RenodeSession, line: str):
    raw = s.proc.stdin
    for ch in line + "\n":
        raw.write(f"sysbus.usart2 WriteChar {ord(ch)}\n".encode())
    raw.flush()


def drive_transfer(s, uart, drv, lines, cut_at_50: bool):
    """Paced OTA transfer on a paused guest. Returns True if the
    PROGRAM_50 marker was observed live (cut mode only)."""
    s.cmd("pause", settle=0.5)
    send_raw(s, f"OTA_BEGIN {len(drv.body)} {drv.crc:08x} {drv.version}")
    advance(s, uart, "OTA_BEGIN slot=B", max_chunks=30)
    hit = False
    for line in lines:
        send_raw(s, line)
        text = advance(s, uart, "WP_OTA_PROGRAM_50", max_chunks=3)
        if cut_at_50 and "WP_OTA_PROGRAM_50" in text:
            hit = True
            break
    if not cut_at_50:
        # v0.7 lesson (2027-01-01): the agent writes every chunk to
        # SPI NOR staging as it arrives, so it is still busy when
        # the last data line lands. An unpaced OTA_END streamed in
        # at that moment overruns the UART RX and the line is lost —
        # the device then waits for END forever (600 virtual
        # seconds produced no WP_OTA_POST_PROGRAM/PRE_VERIFY, while
        # ota_core_finish emits both immediately on entry). Wait
        # for the final ACK, then send END paced, char by char.
        advance(s, uart, f"OTA_ACK {len(drv.body)}", max_chunks=40)
        for ch in "OTA_END\n":
            s.proc.stdin.write(
                f"sysbus.usart2 WriteChar {ord(ch)}\n".encode())
            s.proc.stdin.flush()
            time.sleep(0.05)
        # Fixed generous virtual-time advance: the guest certainly
        # finishes verify+pending; live file reads lag too far behind
        # to pace this (measured 2026-12-31, runs d/e).
        for _ in range(30):
            s.cmd('emulation RunFor "00:00:01"', settle=2.5)
    return hit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--p1-repo", default=os.environ.get("P1_REPO", ""))
    ap.add_argument("--renode-dir", default=os.environ.get("RENODE_DIR", ""))
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    p1 = Path(args.p1_repo)

    env = dict(os.environ, RENODE_HOME=str(Path(args.renode_dir)))
    tc = Path.home() / "workspace" / "drone-flight-recorder-work" / "toolchain" / \
        "arm-gnu-toolchain-13.3.rel1-x86_64-arm-none-eabi" / "bin"
    if tc.exists():
        env["PATH"] = str(tc) + os.pathsep + env.get("PATH", "")
    subprocess.run(["make", "all"], cwd=p1, env=env, check=True, capture_output=True)
    subprocess.run(["make", "sim-install"], cwd=p1, env=env, check=True, capture_output=True)

    result = {}
    # Two SEPARATE sessions (segmentation, as with the faults gate):
    # the combined session's monitor queue repeatedly lost the final
    # reset/start behind queued RunFor commands (run e), while every
    # sub-behavior passed repeatedly across runs a/b/d/e.
    # ---- session 1: cut at WP_OTA_PROGRAM_50 -------------------------
    uart1 = out / "uart-cut.log"
    with RenodeSession(args.renode_dir, p1, out / "console-cut.log") as s:
        s.cmd("include @sim/scripts/load.resc", settle=2.0)
        s.cmd(f"sysbus.usart2 CreateFileBackend @{uart1} true", settle=0.5)
        s.cmd("start", settle=1.0)
        wait_for(uart1, "SAMPLE_LOOP_START")
        drv = OtaDriver(s, p1 / "build" / "ota_image.bin")
        lines = ["D" + drv.body[i * CHUNK:(i + 1) * CHUNK].hex()
                 for i in range((len(drv.body) + CHUNK - 1) // CHUNK)]
        hit = drive_transfer(s, uart1, drv, lines, cut_at_50=True)
        s.cmd("machine Reset", settle=0.5)
        s.cmd("start", settle=1.0)
        # Advance-poll for the second boot instead of a bare wall-
        # clock wait: the guest may still be paused from the
        # transfer pacing, and the file backend needs the guest to
        # run for its lines to land (v07b lost the whole reboot
        # segment to this; final settle lets the backend flush).
        advance(s, uart1, "SAMPLE_LOOP_START", count=2, max_chunks=60)
        time.sleep(3.0)
    full1 = uart1.read_text(errors="replace")
    seg1 = full1.split("BOOT_JUMP")[1] if full1.count("BOOT_JUMP") >= 2 else ""
    result["cut"] = {
        "checkpoint_hit": hit and "WP_OTA_PROGRAM_50" in seg1
                          and "OTA_VERIFY_OK" not in seg1,
        "booted_slot_after_cut": "A" if full1.split("BOOT_JUMP")[-1]
            .startswith(" slot=A") else "other",
        "recovery_uart_seen": "BOOT_RECOVERY_UART" in full1,
        "sample_loop_after_cut": full1.count("SAMPLE_LOOP_START") >= 2,
    }
    # The clean-transfer case is NOT here anymore: on contract
    # v0.7 it traverses the SPI staging verify path, which does
    # not complete in this sandbox under any harness (P1's own
    # ota.robot included) — see docs/fault-injection.md, v0.7
    # record. The clean / bad-CRC / bad-signature cases live in
    # inject/robot_ota/ and go green when that path is fixed.
    verdict = (
        result["cut"]["checkpoint_hit"]
        and result["cut"]["booted_slot_after_cut"] == "A"
        and result["cut"]["sample_loop_after_cut"]
        and not result["cut"]["recovery_uart_seen"]
    )
    manifest = {"injection": "OTA power-cut at WP_OTA_PROGRAM_50 (staging transfer)",
                "method": "char-by-char WriteChar wire driving; guest paused "
                          "and advanced in RunFor chunks; cut via load.resc "
                          "macro reset; verdicts from final logs",
                "ota_body_bytes": len(drv.body),
                **result,
                "timing_basis": "simulated (Renode virtual time)",
                "verdict": "PASS" if verdict else "FAIL"}
    (out / "inject-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
