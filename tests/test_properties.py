"""Seeded property and fuzz tests (doc 07 sections 6 and 7)."""

import random

import pytest

from ossim import (
    ValidationError,
    build_reference_events,
    compare_paging,
    compare_scheduling,
    effective_access_time,
    frame_sweep,
    generate_insights,
    integrated_to_csv,
    is_thrashing,
    paging_to_csv,
    parse_ref_string,
    processes_from_dicts,
    schedule,
    schedule_to_csv,
    simulate_integrated,
    simulate_paging,
    to_json,
    validate_integrated_input,
    validate_paging_input,
    validate_processes,
)
from ossim.models import Process

SEED = 1234
ALGOS = ("FCFS", "SJF", "PRIORITY", "RR")
PAGE_ALGOS = ("FIFO", "LRU", "OPTIMAL")


def random_processes(rng: random.Random, *, need_refs: bool = False, all_zero: bool = False):
    """Build a small random valid process set."""
    result = []
    for index in range(rng.randint(1, 8)):
        arrival = 0 if all_zero else rng.randint(0, 20)
        burst = rng.randint(1, 10)
        count = rng.randint(1, 12) if need_refs else rng.randint(0, 12)
        refs = tuple(rng.randint(0, 5) for _ in range(count))
        result.append(Process(f"P{index + 1}", arrival, burst, rng.randint(0, 5), refs))
    return tuple(result)


def test_scheduling_properties():
    """P-01 to P-10 hold on 300 seeded random workloads for every scheduler."""
    rng = random.Random(SEED)
    for _ in range(300):
        processes = random_processes(rng)
        before = tuple(processes)
        results = {name: schedule(processes, name, 2) for name in ALGOS}
        for result in results.values():
            timeline = result.timeline
            assert timeline[0].start == 0
            assert timeline[-1].end == result.total_time
            for first, second in zip(timeline, timeline[1:]):
                assert first.end == second.start
            for metric in result.per_process:
                source = next(p for p in processes if p.pid == metric.pid)
                used = sum(s.duration for s in timeline if s.pid == metric.pid)
                assert used == source.burst
                assert timeline[0].start >= 0
                assert all(s.start >= source.arrival for s in timeline if s.pid == metric.pid)
                assert metric.completion >= source.arrival + source.burst
                assert metric.waiting >= 0
                assert metric.response <= metric.waiting
                assert metric.turnaround == metric.completion - source.arrival
                assert metric.waiting == metric.turnaround - source.burst
            expected_util = round(100 * sum(p.burst for p in processes) / result.total_time, 2)
            assert result.cpu_utilization == expected_util
            assert schedule(processes, result.algorithm, result.quantum) == result
            assert processes == before
        for name in ("FCFS", "SJF", "PRIORITY"):
            assert all(
                len([s for s in results[name].timeline if s.pid == p.pid]) == 1 for p in processes
            )
        completion_order = sorted(
            results["FCFS"].per_process,
            key=lambda m: m.completion,
        )
        expected_order = sorted(
            results["FCFS"].per_process,
            key=lambda m: (
                next(p.arrival for p in processes if p.pid == m.pid),
                [p.pid for p in processes].index(m.pid),
            ),
        )
        assert [m.pid for m in completion_order] == [m.pid for m in expected_order]
        assert schedule(processes, "RR", 50).timeline == results["FCFS"].timeline
        zero = random_processes(rng, all_zero=True)
        sjf = schedule(zero, "SJF")
        assert all(sjf.avg_waiting <= schedule(zero, name, 2).avg_waiting for name in ALGOS)


def test_paging_properties():
    """P-11 to P-17 hold on 300 seeded random reference strings."""
    rng = random.Random(SEED)
    for _ in range(300):
        refs = tuple(rng.randint(0, 5) for _ in range(rng.randint(1, 30)))
        frames = rng.randint(1, 6)
        results = {name: simulate_paging(refs, frames, name) for name in PAGE_ALGOS}
        for result in results.values():
            assert result.hits + result.faults == len(refs)
            assert result.distinct_pages <= result.faults <= len(refs)
            previous: tuple[int | None, ...] = tuple([None] * frames)
            for step in result.steps:
                present = [v for v in step.frames if v is not None]
                assert len(set(present)) == len(present)
                if step.fault:
                    assert step.frames[step.slot] == step.ref
                    if None in previous:
                        assert step.victim is None
                        assert step.slot == previous.index(None)
                else:
                    assert step.frames == previous
                previous = step.frames
        assert results["OPTIMAL"].faults <= results["FIFO"].faults
        assert results["OPTIMAL"].faults <= results["LRU"].faults
        high = simulate_paging(refs, 12, "FIFO")
        assert high.faults == high.distinct_pages
        lru_counts = [simulate_paging(refs, f, "LRU").faults for f in range(1, 7)]
        opt_counts = [simulate_paging(refs, f, "OPTIMAL").faults for f in range(1, 7)]
        assert lru_counts == sorted(lru_counts, reverse=True)
        assert opt_counts == sorted(opt_counts, reverse=True)


def test_integrated_properties():
    """P-18 to P-22 hold on 300 seeded random process sets."""
    rng = random.Random(SEED)
    for _ in range(300):
        processes = random_processes(rng, need_refs=True)
        frames = max(2, len(processes) * 2)
        global_runs = {
            name: simulate_integrated(processes, name, "FIFO", frames, "global", 2)
            for name in ("FCFS", "RR")
        }
        local_runs = {
            name: simulate_integrated(processes, name, "LRU", frames, "local", 2)
            for name in ("FCFS", "RR")
        }
        expected_refs = sum(len(p.refs) for p in processes)
        for result in global_runs.values():
            assert len(result.events) == expected_refs
            assert len(result.event_faults) == expected_refs
            for process in processes:
                issued = [e.page for e in result.events if e.pid == process.pid]
                assert issued == list(process.refs)
            times = [event.time for event in result.events]
            assert times == sorted(times)
            for event, fault in zip(result.events, result.event_faults):
                segment = next(
                    s
                    for s in result.schedule.timeline
                    if s.pid == event.pid and s.start <= event.time < s.end
                )
                assert segment.pid != "IDLE"
                assert fault in (True, False)
            assert result.total_faults == sum(s.faults for s in result.per_process)
            assert result.total_faults == sum(result.event_faults)
            distinct = len({event.key for event in result.events})
            if frames >= distinct:
                assert result.total_faults == distinct
        assert local_runs["FCFS"].total_faults == local_runs["RR"].total_faults


JUNK = [
    None,
    "",
    "junk",
    3,
    -1,
    10**9,
    True,
    False,
    2.5,
    [None],
    {"pid": "P1"},
    [[1, 2]],
    (1, 2),
    object(),
    {1, 2},
]


def test_fuzz_never_leaks_non_validation_errors():
    """F-01: no public function raises anything but ValidationError on junk input."""
    calls = [
        lambda v: validate_processes(v),
        lambda v: validate_paging_input(v, 3),
        lambda v: validate_integrated_input(v, 3, "global"),
        lambda v: parse_ref_string(v),
        lambda v: processes_from_dicts(v),
        lambda v: schedule(v, "FCFS"),
        lambda v: compare_scheduling(v),
        lambda v: simulate_paging(v, 3, "FIFO"),
        lambda v: compare_paging(v, 3),
        lambda v: frame_sweep(v, "FIFO", 3),
        lambda v: is_thrashing(v),
        lambda v: build_reference_events(v, (Process("A", 0, 2, 0, (1, 2)),)),
        lambda v: simulate_integrated(v, "FCFS", "FIFO", 6, "global"),
        lambda v: generate_insights(schedules=v),
        lambda v: schedule_to_csv(v),
        lambda v: paging_to_csv(v),
        lambda v: integrated_to_csv(v),
        lambda v: to_json(v),
    ]
    rng = random.Random(SEED)
    for _ in range(500):
        value = rng.choice(JUNK)
        for call in calls:
            try:
                call(value)
            except ValidationError:
                pass
            except Exception as exc:  # pragma: no cover - fails the test with the culprit
                pytest.fail(f"{call} leaked {type(exc).__name__} for {value!r}: {exc}")


def test_effective_access_time_rejects_junk():
    """EAT accepts only numbers in range."""
    for value in ("0.5", True, -0.1, 1.1, None):
        with pytest.raises(ValidationError):
            effective_access_time(value)
