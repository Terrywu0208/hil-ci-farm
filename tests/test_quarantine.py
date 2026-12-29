import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from orchestrator.quarantine import classify


def test_stable_and_flaky_classification():
    h = {"a::always_ok": [True, True, True],
         "b::always_bad": [False, False],
         "c::flaky": [True, False, True]}
    out = classify(h, window=10)
    assert out["a::always_ok"]["status"] == "stable-pass"
    assert out["b::always_bad"]["status"] == "stable-fail"
    assert out["c::flaky"]["status"] == "flaky-quarantined"


def test_release_candidate_needs_two_recent_passes():
    h = {"c::flaky": [False, True, True]}
    assert classify(h, 10)["c::flaky"]["release_candidate"] is True
    h2 = {"c::flaky": [True, False, True]}
    assert classify(h2, 10)["c::flaky"]["release_candidate"] is False


def test_window_limits_history():
    h = {"c::old_flaky": [False] + [True] * 12}
    assert classify(h, window=10)["c::old_flaky"]["status"] == "stable-pass"
