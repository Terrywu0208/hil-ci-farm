"""Farm-level P1 boot test. Runs only when P1_REPO and RENODE_DIR are set
(local dev / future self-hosted-style job); the public hosted CI skips it
because P1's repo is a separate checkout. The standalone entry point is
orchestrator/run_p1.py, which also writes meta.json + junit.xml.
"""
import os
import pytest

pytestmark = pytest.mark.skipif(
    not (os.environ.get("P1_REPO") and os.environ.get("RENODE_DIR")),
    reason="P1_REPO/RENODE_DIR not set — P1 integration test skipped",
)


def test_p1_boot_marker_sequence(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from targets.renode.p1_target import P1RenodeTarget

    target = P1RenodeTarget(os.environ["P1_REPO"], os.environ["RENODE_DIR"])
    target.build()
    host = target.host_tests()
    assert host["tests"] > 0 and host["failures"] == 0 and host["errors"] == 0
    boot = target.run_boot(tmp_path)
    assert boot["passed"], boot
