"""Interactive Renode session for mid-run injection.

The one-shot target (p1_target.py) runs a static command list; fault
injection needs to act WHILE the firmware runs: pause the emulation,
change the world (sensor property, ...), resume. This drives Renode's
monitor over a stdin pipe. Discipline learned the hard way: stdin is
a PIPE we own (never inherited, never /dev/null while the monitor is
at a prompt), every command is logged, and quit is always sent.

Timing honesty: with SetGlobalAdvanceImmediately the guest runs as
fast as the host allows, so a wall-clock pause lands at an imprecise
virtual time. Fine for state faults (sensor freeze); point-precise
cuts use the marker-triggered design instead (docs/fault-injection.md).
"""
import subprocess, threading, time
from pathlib import Path


class RenodeSession:
    def __init__(self, renode_dir: str | Path, workdir: str | Path,
                 log_path: str | Path):
        self.renode = Path(renode_dir) / "renode"
        self.workdir = str(workdir)
        self.log = open(log_path, "wb")
        self.proc: subprocess.Popen | None = None

    def __enter__(self):
        import os
        env = dict(os.environ, RENODE_HOME=str(self.renode.parent))
        self.proc = subprocess.Popen(
            [str(self.renode), "--console", "--disable-xwt", "--plain"],
            cwd=self.workdir, stdin=subprocess.PIPE, stdout=self.log,
            stderr=subprocess.STDOUT, env=env)
        self._drain_thread = threading.Thread(target=self._drain, daemon=True)
        self._drain_thread.start()
        time.sleep(3)  # monitor banner / prompt settle
        return self

    def _drain(self):
        # stdout goes straight to the log file; this thread exists so a
        # future variant can watch for markers without blocking sends.
        return

    def cmd(self, command: str, settle: float = 0.6) -> None:
        assert self.proc and self.proc.stdin
        self.proc.stdin.write((command + "\n").encode())
        self.proc.stdin.flush()
        time.sleep(settle)

    def __exit__(self, *exc):
        try:
            self.cmd("quit", settle=1.0)
            self.proc.wait(timeout=30)
        except Exception:
            self.proc.kill()
        self.log.close()
