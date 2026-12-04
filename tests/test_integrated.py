"""Golden, issuance-rule and allocation tests for the integrated model."""

import pytest

from ossim import ValidationError, build_reference_events, schedule, simulate_integrated
from tests.helpers import make_process

ALGO_MAP = {"FIFO": "FIFO", "LRU": "LRU", "Optimal": "OPTIMAL"}


@pytest.mark.parametrize(
    "key,sched,alloc,frames",
    [
        ("FCFS_q2_global_F6", "FCFS", "global", 6),
        ("RR_q2_global_F6", "RR", "global", 6),
        ("FCFS_q2_local_F8", "FCFS", "local", 8),
        ("RR_q2_local_F8", "RR", "local", 8),
    ],
)
def test_integrated_goldens(golden, sample_processes, key, sched, alloc, frames):
    """Streams, totals and per-process faults match every integrated golden."""
    entry = golden["integrated"][key]
    for golden_name, algo in ALGO_MAP.items():
        result = simulate_integrated(sample_processes, sched, algo, frames, alloc, 2)
        assert [event.key for event in result.events] == entry["stream"]
        assert len(result.events) == entry["stream_len"]
        expected = entry["memory"][golden_name]
        assert result.total_faults == expected["total_faults"]
        assert result.total_refs == expected["total_refs"]
        assert {
            stats.pid: {"refs": stats.refs, "faults": stats.faults} for stats in result.per_process
        } == expected["per_process"]


def test_headline_integrated_numbers(sample_processes):
    """FCFS causes 12 faults and RR 20 with six shared FIFO frames."""
    fcfs = simulate_integrated(sample_processes, "FCFS", "FIFO", 6, "global")
    rr = simulate_integrated(sample_processes, "RR", "FIFO", 6, "global", 2)
    assert (fcfs.total_faults, rr.total_faults) == (12, 20)
    assert {s.pid: s.faults for s in rr.per_process} == {"P1": 5, "P2": 3, "P3": 7, "P4": 5}


def test_local_allocation_is_scheduler_neutral(sample_processes):
    """Local frames make every scheduler produce the same faults."""
    totals = {
        sched: simulate_integrated(sample_processes, sched, "FIFO", 8, "local", 2).total_faults
        for sched in ("FCFS", "RR")
    }
    assert set(totals.values()) == {18}
    assert (
        simulate_integrated(sample_processes, "RR", "FIFO", 8, "local", 2).frames_per_process == 2
    )


def test_issuance_rule_many_refs_per_unit():
    """BT=4 and six refs issue pages [1] [2,3] [4] [5,6] over four time units."""
    process = make_process("A", 0, 4, refs=(1, 2, 3, 4, 5, 6))
    timeline = schedule((process,), "FCFS").timeline
    events = build_reference_events(timeline, (process,))
    grouped: dict[int, tuple[int, ...]] = {}
    for event in events:
        grouped.setdefault(event.time, []).append(event.page)
    assert {time: tuple(pages) for time, pages in grouped.items()} == {
        0: (1,),
        1: (2, 3),
        2: (4,),
        3: (5, 6),
    }


def test_issuance_rule_some_units_issue_nothing():
    """BT=4 and two refs issue one page at unit 1 and one at unit 3."""
    process = make_process("A", 0, 4, refs=(1, 2))
    events = build_reference_events(schedule((process,), "FCFS").timeline, (process,))
    assert [(event.time, event.page) for event in events] == [(1, 1), (3, 2)]


def test_local_frames_below_process_count_rejected(sample_processes):
    """Local allocation with fewer frames than processes raises a field error."""
    with pytest.raises(ValidationError) as exc:
        simulate_integrated(sample_processes, "FCFS", "FIFO", 3, "local")
    assert any(error.field == "frames" for error in exc.value.errors)


def test_idle_gap_has_no_events(sample_processes):
    """References never appear during an IDLE segment."""
    processes = (make_process("A", 0, 2, refs=(1, 2)), make_process("B", 5, 2, refs=(3, 4)))
    result = simulate_integrated(processes, "FCFS", "FIFO", 4, "global")
    assert sorted({event.time for event in result.events}) == [0, 1, 5, 6]
    assert result.total_faults == 4
