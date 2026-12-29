"""QemuTarget for P2 (riscv-bootlab): OpenSBI -> EDK II -> Linux chain.

Contract (aligned with P2, plan section 5.2):
- The ONLY launch path is P2's scripts/run-qemu.sh.
- Determinism: --icount (shift=7,sleep=off, frozen by P2; never
  sleep=on / shift=auto). QEMU pinned 9.2.4 (xPack) inside P2's tree.
- P2 fixes -smp 2 -m 2048; the farm adds --extra "-nic none" so the
  guest has no network, per the alignment.
- Verdict comes ONLY from the serial log sentinel `BOOT_OK
  riscv-bootlab`; run-qemu.sh's exit code is never trusted (it treats
  timeout 124 as a normal end).
- Image set: P2's W2 set (run-w2/) — the CODE image carrying
  BootMarkDxe plus the known-good kernel Image-w2-good. The script
  hardcodes $WORKDIR/run for pflash, so the farm builds a workdir of
  symlinks into P2's tree with run/ pointing at the W2 images. The
  script itself copies VARS fresh per run, so runs stay comparable.
"""
import json, os, re, subprocess, time
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from targets.base import Target, RunResult

SENTINEL = "BOOT_OK riscv-bootlab"
STAGES = ["BOOTMARK,ENTRY", "BOOTMARK,READY", "KERNEL_ALIVE", SENTINEL]


class P2QemuTarget(Target):
    name = "p2-qemu-riscv64"

    def __init__(self, p2_repo: str | Path, p2_workdir: str | Path):
        self.repo = Path(p2_repo)
        self.src_work = Path(p2_workdir)  # riscv-bootlab-w1 (P2's build tree)
        self.farm_work = Path.home() / "workspace" / "hil-ci-farm" / ".p2-workdir"

    def _prepare_workdir(self) -> None:
        w, s = self.farm_work, self.src_work
        (w / "run").mkdir(parents=True, exist_ok=True)
        links = {
            w / "xpack-qemu": s / "xpack-qemu",
            w / "src" / "opensbi": s / "src" / "opensbi",
            w / "run" / "RISCV_VIRT_CODE.fd": s / "run-w2" / "RISCV_VIRT_CODE.fd",
            w / "run" / "RISCV_VIRT_VARS.fd": s / "run-w2" / "RISCV_VIRT_VARS.fd",
        }
        (w / "src").mkdir(exist_ok=True)
        for dst, src in links.items():
            if dst.is_symlink() or dst.exists():
                if dst.is_dir() and not dst.is_symlink():
                    continue
                dst.unlink(missing_ok=True)
            dst.symlink_to(src)

    def build(self) -> dict:
        # P2 owns building (scripts/build-all.sh, long). The farm does
        # NOT rebuild P2; it verifies the contracted artefacts exist.
        need = [self.src_work / "xpack-qemu" / "bin" / "qemu-system-riscv64",
                self.src_work / "src" / "opensbi" / "build" / "platform" /
                "generic" / "firmware" / "fw_dynamic.bin",
                self.src_work / "run-w2" / "RISCV_VIRT_CODE.fd",
                self.src_work / "run-w2" / "RISCV_VIRT_VARS.fd",
                self.src_work / "run-w2" / "Image-w2-good",
                self.repo / "scripts" / "run-qemu.sh"]
        missing = [str(p) for p in need if not p.exists()]
        return {"artefacts_present": not missing, "missing": missing}

    def run_boot(self, out_dir: str | Path, timeout: int = 240) -> dict:
        out = Path(out_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        self._prepare_workdir()
        log = out / "serial.log"
        env = dict(os.environ, WORKDIR=str(self.farm_work))
        cmd = ["bash", str(self.repo / "scripts" / "run-qemu.sh"),
               "--log", str(log), "--timeout", str(timeout), "--icount",
               "--kernel", str(self.src_work / "run-w2" / "Image-w2-good"),
               "--append", "console=ttyS0 earlycon=sbi",
               "--extra", "-nic none"]
        t0 = time.time()
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, env=env,
                              timeout=timeout + 120)
        wall = round(time.time() - t0, 1)
        (out / "run-qemu-stdout.log").write_text(proc.stdout + proc.stderr)
        text = log.read_text(errors="replace") if log.exists() else ""
        pos, matched = -1, 0
        for s in STAGES:
            i = text.find(s, pos + 1)
            if i == -1:
                break
            pos, matched = i, matched + 1
        return {"passed": matched == len(STAGES),
                "stages_expected": STAGES, "stages_matched": matched,
                "sentinel_seen": SENTINEL in text,
                "script_exit_code": proc.returncode,
                "exit_code_note": "not a verdict input (124 = normal timeout end)",
                "serial_log": str(log), "wall_seconds": wall,
                "timing_basis": "simulated (QEMU, icount shift=7)"}
