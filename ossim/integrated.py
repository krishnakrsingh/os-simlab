"""Join scheduling and paging: a schedule fixes the order of page references."""

from typing import Sequence

from ossim.models import (
    IDLE,
    IntegratedResult,
    PagingResult,
    Process,
    ProcessFaultStats,
    RefEvent,
    Segment,
)
from ossim.paging import _simulate_unchecked
from ossim.scheduling import SCHEDULERS, schedule
from ossim.validation import (
    FieldError,
    ValidationError,
    validate_algorithm_name,
    validate_integrated_input,
    validate_processes,
)


def build_reference_events(
    timeline: Sequence[Segment], processes: Sequence[Process]
) -> tuple[RefEvent, ...]:
    """Spawn each process's references in the order its CPU time units are scheduled."""
    validate_processes(processes)
    if not isinstance(timeline, (list, tuple)):
        raise ValidationError(
            [FieldError("timeline", f"must be a list (got {type(timeline).__name__})")]
        )
    by_pid = {p.pid: p for p in processes}
    executed = {p.pid: 0 for p in processes}
    events: list[RefEvent] = []
    for segment in timeline:
        if not isinstance(segment, Segment):
            raise ValidationError([FieldError("timeline", "must contain Segment objects")])
        if segment.pid == IDLE:
            continue
        if segment.pid not in by_pid:
            raise ValidationError([FieldError("timeline", f"unknown pid {segment.pid!r}")])
        process = by_pid[segment.pid]
        length = len(process.refs)
        burst = process.burst
        first_unit = executed[segment.pid]
        for offset in range(segment.duration):
            unit = first_unit + offset
            lo = unit * length // burst
            hi = (unit + 1) * length // burst
            for ref_index in range(lo, hi):
                events.append(
                    RefEvent(segment.start + offset, process.pid, process.refs[ref_index])
                )
        executed[segment.pid] += segment.duration
    return tuple(events)


def simulate_integrated(
    processes: Sequence[Process],
    sched_algorithm: str,
    page_algorithm: str,
    frames: int,
    allocation: str,
    quantum: int | None = None,
) -> IntegratedResult:
    """Run one scheduler and one page policy with global or local frame allocation."""
    validate_integrated_input(processes, frames, allocation)
    validate_algorithm_name(sched_algorithm, "sched")
    validate_algorithm_name(page_algorithm, "paging")
    sched_name = sched_algorithm.upper()
    page_name = page_algorithm.upper()
    alloc = allocation.lower()

    schedule_result = schedule(processes, sched_name, quantum)
    events = build_reference_events(schedule_result.timeline, processes)

    paging: PagingResult | None = None
    page_labels: tuple[str, ...] = ()
    local_results: dict[str, PagingResult] = {}
    frames_per_process: int | None = None
    event_faults: tuple[bool, ...]

    if alloc == "global":
        labels: list[str] = []
        ids: dict[str, int] = {}
        mapped: list[int] = []
        for event in events:
            key = event.key
            if key not in ids:
                ids[key] = len(labels)
                labels.append(key)
            mapped.append(ids[key])
        paging = _simulate_unchecked(mapped, frames, page_name)
        page_labels = tuple(labels)
        event_faults = tuple(paging.steps[i].fault for i in range(len(events)))
    else:
        share = frames // len(processes)
        frames_per_process = share
        for process in processes:
            local_results[process.pid] = _simulate_unchecked(process.refs, share, page_name)
        counters = {p.pid: 0 for p in processes}
        faults: list[bool] = []
        for event in events:
            index = counters[event.pid]
            counters[event.pid] += 1
            faults.append(local_results[event.pid].steps[index].fault)
        event_faults = tuple(faults)

    ref_counts = {p.pid: 0 for p in processes}
    fault_counts = {p.pid: 0 for p in processes}
    for event, fault in zip(events, event_faults):
        ref_counts[event.pid] += 1
        if fault:
            fault_counts[event.pid] += 1
    per_process = tuple(
        ProcessFaultStats(p.pid, ref_counts[p.pid], fault_counts[p.pid]) for p in processes
    )
    total_faults = sum(fault_counts.values())
    total_refs = len(events)

    return IntegratedResult(
        schedule=schedule_result,
        events=events,
        event_faults=event_faults,
        page_algorithm=page_name,
        allocation=alloc,
        frames=frames,
        frames_per_process=frames_per_process,
        paging=paging,
        page_labels=page_labels,
        local_results=local_results,
        per_process=per_process,
        total_faults=total_faults,
        total_refs=total_refs,
        fault_ratio=round(total_faults / total_refs, 4) if total_refs else 0.0,
    )


def compare_integrated(
    processes: Sequence[Process],
    frames: int,
    allocation: str,
    page_algorithm: str,
    quantum: int = 2,
    sched_algorithms: Sequence[str] | None = None,
) -> dict[str, IntegratedResult]:
    """Compare schedulers for one page policy and frame allocation."""
    validate_integrated_input(processes, frames, allocation)
    validate_algorithm_name(page_algorithm, "paging")
    names = tuple(sched_algorithms) if sched_algorithms is not None else tuple(SCHEDULERS)
    for name in names:
        validate_algorithm_name(name, "sched")
    return {
        name: simulate_integrated(processes, name, page_algorithm, frames, allocation, quantum)
        for name in names
    }
