"""Golden and edge tests for CPU scheduling (doc 07 sections 3 and 4)."""

import pytest

from ossim import Process, schedule
from tests.helpers import assert_schedule_matches, make_process


@pytest.mark.parametrize(
    "key,algo,quantum",
    [
        ("FCFS", "FCFS", None),
        ("SJF", "SJF", None),
        ("PRIORITY", "PRIORITY", None),
        ("RR_q2", "RR", 2),
        ("RR_q3", "RR", 3),
    ],
)
def test_sample_schedules(golden, sample_processes_no_refs, key, algo, quantum):
    """Every sample golden matches exactly."""
    assert_schedule_matches(
        schedule(sample_processes_no_refs, algo, quantum), golden["scheduling"][key]
    )


@pytest.mark.parametrize(
    "key,algo,quantum,processes",
    [
        ("IDLE_GAP_FCFS", "FCFS", None, (make_process("A", 0, 2), make_process("B", 5, 3))),
        ("IDLE_GAP_RR_q2", "RR", 2, (make_process("A", 0, 2), make_process("B", 5, 3))),
        ("SINGLE_FCFS", "FCFS", None, (make_process("A", 0, 4),)),
        ("SINGLE_RR_q1", "RR", 1, (make_process("A", 0, 4),)),
        (
            "TIE_SJF",
            "SJF",
            None,
            tuple(make_process(pid, 0, 3, 1) for pid in ("A", "B", "C")),
        ),
        (
            "TIE_PRIORITY",
            "PRIORITY",
            None,
            tuple(make_process(pid, 0, 3, 1) for pid in ("A", "B", "C")),
        ),
        (
            "RR_CONVENTION_q2",
            "RR",
            2,
            (make_process("A", 0, 4), make_process("B", 2, 2), make_process("C", 3, 1)),
        ),
    ],
)
def test_edge_goldens(golden, key, algo, quantum, processes):
    """Golden edge cases including idle gaps, ties and the RR requeue rule."""
    assert_schedule_matches(schedule(processes, algo, quantum), golden["scheduling"][key])


def test_headline_numbers(sample_processes_no_refs):
    """The five scheduling findings quote the golden numbers."""
    fcfs = schedule(sample_processes_no_refs, "FCFS")
    sjf = schedule(sample_processes_no_refs, "SJF")
    rr = schedule(sample_processes_no_refs, "RR", 2)
    assert (fcfs.avg_waiting, fcfs.avg_turnaround, fcfs.avg_response) == (5.75, 11.25, 5.75)
    assert fcfs.context_switches == 3
    assert sjf.avg_waiting == 5.25
    assert [s.pid for s in sjf.timeline] == ["P1", "P2", "P4", "P3"]
    assert schedule(sample_processes_no_refs, "PRIORITY").avg_waiting == 5.25
    assert (rr.avg_waiting, rr.avg_response, rr.context_switches) == (9.75, 2.0, 11)
    assert len(rr.timeline) == 12


def test_large_quantum_matches_fcfs(sample_processes_no_refs):
    """A quantum at least as large as every burst degenerates to FCFS."""
    assert (
        schedule(sample_processes_no_refs, "RR", 50).timeline
        == schedule(sample_processes_no_refs, "FCFS").timeline
    )


def test_first_arrival_after_zero_starts_idle():
    """The timeline starts at zero even when the first process arrives later."""
    result = schedule((Process("A", 4, 2),), "FCFS")
    assert result.timeline[0] == type(result.timeline[0])("IDLE", 0, 4)
    assert result.total_time == 6
    assert result.cpu_utilization == 33.33


def test_input_is_not_mutated(sample_processes_no_refs):
    """The input tuple is unchanged and repeated calls are identical."""
    before = tuple(sample_processes_no_refs)
    first = schedule(sample_processes_no_refs, "RR", 2)
    second = schedule(sample_processes_no_refs, "RR", 2)
    assert sample_processes_no_refs == before
    assert first == second
