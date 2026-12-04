"""T17 stretch algorithms: each expected value is hand-derived in a comment."""

from ossim import (
    PAGE_LABELS,
    PAGE_REPLACERS,
    SCHED_LABELS,
    SCHEDULERS,
    compare_integrated,
    compare_paging,
    compare_scheduling,
    schedule,
    simulate_paging,
)
from ossim.models import Process

SHORT = (7, 0, 1, 2, 0, 3, 0, 4, 2, 3)
CLASSIC = (7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1)


def test_registries_expose_all_stretch_algorithms():
    """Adding an algorithm needs only a function, a registry line and a label."""
    assert {"SRTF", "PRIORITY_P", "AGING"} <= set(SCHEDULERS)
    assert {"MRU", "LFU", "CLOCK"} <= set(PAGE_REPLACERS)
    assert all(name in SCHED_LABELS for name in ("SRTF", "PRIORITY_P", "AGING"))
    assert all(name in PAGE_LABELS for name in ("MRU", "LFU", "CLOCK"))


def test_srtf_sample_hand_calculation(sample_processes):
    """Hand: P1 runs unit 0 (rem 4); P2 arrives and runs 1-4 (rem 3 < 4);
    P1 finishes 4-8, P4 (6) before P3 (8) gives 8-14 and 14-22.
    WT = (3 + 0 + 12 + 5)/4 = 5.0; TAT = (8 + 3 + 20 + 11)/4 = 10.5;
    RT = (0 + 0 + 12 + 5)/4 = 4.25.
    """
    result = schedule(sample_processes, "SRTF", 1)
    assert [(s.pid, s.start, s.end) for s in result.timeline] == [
        ("P1", 0, 1),
        ("P2", 1, 4),
        ("P1", 4, 8),
        ("P4", 8, 14),
        ("P3", 14, 22),
    ]
    assert (result.avg_waiting, result.avg_turnaround, result.avg_response) == (5.0, 10.5, 4.25)


def test_srtf_single_process_merges():
    """Hand: with one process SRTF issues four unit segments that merge into [0,4)."""
    result = schedule((Process("A", 0, 4),), "SRTF", 1)
    assert len(result.timeline) == 1
    assert result.timeline[0].end == 4
    assert result.context_switches == 0


def test_preemptive_priority_hand_calculation(sample_processes):
    """Hand: at t=1 P2 priority 1 preempts P1 priority 2; from t=4 P1 (arrived 0)
    beats P4 (priority 2, arrived 3) by arrival, then P4, then P3 priority 3.
    """
    result = schedule(sample_processes, "PRIORITY_P", 1)
    assert [(s.pid, s.start, s.end) for s in result.timeline] == [
        ("P1", 0, 1),
        ("P2", 1, 4),
        ("P1", 4, 8),
        ("P4", 8, 14),
        ("P3", 14, 22),
    ]


def test_preemptive_priority_idle_gap():
    """Hand: A(0,2,p1) then idle 2-5, then B(5,2,p0) runs to completion."""
    result = schedule((Process("A", 0, 2, 1), Process("B", 5, 2, 0)), "PRIORITY_P")
    assert [(s.pid, s.start, s.end) for s in result.timeline] == [
        ("A", 0, 2),
        ("IDLE", 2, 5),
        ("B", 5, 7),
    ]
    assert result.cpu_utilization == 57.14


def test_aging_removes_starvation_hand_calculation():
    """Hand: B(p1) runs 0-6. At t=6 plain priority picks C (p1, arrived 3)
    over A (p5, arrived 0). With interval 1, A's effective priority is max(0,5-6)=0
    and C's is max(0,1-3)=0, so the arrival tie-break gives A first.
    """
    processes = (Process("B", 0, 6, 1), Process("A", 0, 2, 5), Process("C", 3, 2, 1))
    plain = schedule(processes, "PRIORITY")
    aged = schedule(processes, "AGING", 1)
    assert [(s.pid, s.start, s.end) for s in plain.timeline] == [
        ("B", 0, 6),
        ("C", 6, 8),
        ("A", 8, 10),
    ]
    assert [(s.pid, s.start, s.end) for s in aged.timeline] == [
        ("B", 0, 6),
        ("A", 6, 8),
        ("C", 8, 10),
    ]


def test_aging_no_wait_no_change():
    """Hand: all processes arrive at 0, so no aging occurs and Priority is unchanged."""
    processes = (Process("A", 0, 2, 5), Process("B", 0, 2, 1))
    assert schedule(processes, "AGING", 2).timeline == schedule(processes, "PRIORITY").timeline


def test_mru_hand_calculation():
    """Hand: short string at 3 frames faults 8 times; classic faults 16 times.
    MRU is worse than LRU because a just-used page is likely to be used again.
    """
    assert simulate_paging(SHORT, 3, "MRU").faults == 8
    assert simulate_paging(CLASSIC, 3, "MRU").faults == 16


def test_mru_evicts_most_recent_page():
    """Hand: 1 2 3 2 with 2 frames: loading 3 evicts the most recent page 2;
    the later reference to 2 evicts page 3. All four references fault.
    """
    result = simulate_paging((1, 2, 3, 2), 2, "MRU")
    assert [step.victim for step in result.steps if step.fault] == [None, None, 2, 3]


def test_lfu_hand_calculation():
    """Hand: short string 8 faults; classic 13. Frequent pages stay, so LFU
    beats FIFO (15) and LRU (12) is still better because it tracks recency.
    """
    assert simulate_paging(SHORT, 3, "LFU").faults == 8
    assert simulate_paging(CLASSIC, 3, "LFU").faults == 13


def test_lfu_tie_breaks_by_earliest_load():
    """Hand: 1 2 3 4 with 3 frames: all counts are 1, so earliest loaded page 1 is evicted."""
    result = simulate_paging((1, 2, 3, 4), 3, "LFU")
    assert result.steps[3].victim == 1


def test_clock_hand_calculation():
    """Hand: the hand gives each page a second chance, so Clock faults 7 times on
    the short string and 14 on the classic string at 3 frames.
    """
    assert simulate_paging(SHORT, 3, "CLOCK").faults == 7
    assert simulate_paging(CLASSIC, 3, "CLOCK").faults == 14


def test_clock_sets_bit_on_hit():
    """Hand: 1 1 2 3 with 2 frames: both reference bits are set before the last
    reference, so the hand clears both and evicts page 1 at slot 0.
    """
    result = simulate_paging((1, 1, 2, 3), 2, "CLOCK")
    assert result.faults == 3
    assert result.steps[3].victim == 1


def test_stretch_algorithms_flow_through_comparisons():
    """No UI or CLI code was edited: registry-driven comparisons include the new names."""
    assert set(compare_scheduling((Process("A", 0, 2),))) >= {"SRTF", "PRIORITY_P", "AGING"}
    assert set(compare_paging(SHORT, 3)) >= {"MRU", "LFU", "CLOCK"}
    integrated = compare_integrated((Process("A", 0, 2, 0, (1, 2)),), 4, "global", "CLOCK")
    assert set(integrated) >= {"FCFS", "RR", "SRTF", "AGING"}
