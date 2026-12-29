"""Unit tests for orchestrator/report.py using synthetic JUnit XML."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

JUNIT = """<?xml version="1.0"?>
<testsuites><testsuite name="hil" tests="3">
  <testcase classname="p1.boot" name="test_boots" time="1.25"/>
  <testcase classname="p1.log" name="test_ring" time="0.50">
    <failure message="TEST_FAIL ring_buffer_retention expected=[12] got=[13]">detail</failure>
  </testcase>
  <testcase classname="p1.slow" name="test_skip" time="0.0"><skipped/></testcase>
</testsuite></testsuites>
"""


def run_report(tmp_path):
    xml = tmp_path / "junit.xml"
    xml.write_text(JUNIT)
    return subprocess.run(
        [sys.executable, str(ROOT / "orchestrator" / "report.py"), str(xml)],
        capture_output=True, text=True)


def test_report_counts_and_exit_code(tmp_path):
    r = run_report(tmp_path)
    assert r.returncode == 1  # one failure -> non-zero, but summary still printed
    assert "2/3 passed" in r.stdout
    assert "test_boots" in r.stdout and "PASS" in r.stdout
    assert "TEST_FAIL ring_buffer_retention" in r.stdout
    assert "SKIP" in r.stdout


def test_report_all_pass(tmp_path):
    xml = tmp_path / "junit.xml"
    xml.write_text(JUNIT.replace('<failure message="TEST_FAIL ring_buffer_retention expected=[12] got=[13]">detail</failure>', ""))
    r = subprocess.run(
        [sys.executable, str(ROOT / "orchestrator" / "report.py"), str(xml)],
        capture_output=True, text=True)
    assert r.returncode == 0
    assert "3/3 passed" in r.stdout
