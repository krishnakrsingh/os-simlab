"""Shared assertion and factory helpers for the test suite."""

import pytest

from ossim import Process, ScheduleResult


def make_process(
    pid: str,
    arrival: int,
    burst: int,
    priority: int = 0,
    refs: tuple[int, ...] = (),
) -> Process:
    """Build a Process with explicit fields for edge-case tests."""
    return Process(pid, arrival, burst, priority, refs)


def assert_schedule_matches(result: ScheduleResult, expected: dict) -> None:
    """Compare a schedule result with a golden.json entry, approximately on floats."""
    assert [(s.pid, s.start, s.end) for s in result.timeline] == [
        (s["pid"], s["start"], s["end"]) for s in expected["timeline"]
    ]
    assert [
        (m.pid, m.completion, m.turnaround, m.waiting, m.response) for m in result.per_process
    ] == [
        (m["pid"], m["completion"], m["turnaround"], m["waiting"], m["response"])
        for m in expected["per_process"]
    ]
    for field in (
        "avg_waiting",
        "avg_turnaround",
        "avg_response",
        "throughput",
        "cpu_utilization",
    ):
        assert getattr(result, field) == pytest.approx(expected[field], abs=1e-4)
    assert result.context_switches == expected["context_switches"]
    assert result.total_time == expected["total_time"]
