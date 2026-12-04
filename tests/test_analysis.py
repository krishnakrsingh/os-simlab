"""Golden sweep, Belady, thrashing and EAT tests."""

from ossim import (
    BELADY_STRING,
    THRASH_THRESHOLD,
    belady_demo,
    effective_access_time,
    frame_sweep,
    is_thrashing,
    simulate_paging,
)


def test_sweep_matches_golden(golden):
    """Every frame count of the classic string matches the golden sweep table."""
    refs = golden["paging"]["classic20_f3"]["refs"]
    for algo, expected in golden["thrashing_sweep_classic20"].items():
        sweep = frame_sweep(refs, algo, 7)
        assert {str(key): value for key, value in sweep.items()} == expected


def test_belady_demo():
    """FIFO faults rise from 9 at 3 frames to 10 at 4 on the Belady string."""
    demo = belady_demo()
    assert demo["refs"] == BELADY_STRING
    assert (demo["low"].faults, demo["high"].faults) == (9, 10)
    assert demo["anomaly_detected"] is True


def test_belady_no_anomaly_for_lru():
    """LRU never shows the anomaly on the same string."""
    low = simulate_paging(BELADY_STRING, 3, "LRU").faults
    high = simulate_paging(BELADY_STRING, 4, "LRU").faults
    assert high < low


def test_effective_access_time():
    """The EAT formula and its two documented probes match exactly."""
    assert effective_access_time(0.0) == 100.0
    assert effective_access_time(0.001) == 8099.9


def test_thrashing_threshold():
    """The threshold is inclusive at 0.5."""
    assert THRASH_THRESHOLD == 0.5
    result = simulate_paging((1, 2, 1, 2), 1, "FIFO")
    assert is_thrashing(result) is True
    assert is_thrashing(simulate_paging((1, 2, 1, 2, 1, 2), 5, "FIFO")) is False
