"""CPU scheduling algorithms and shared metric computation (doc 03 sections 1-3)."""

from collections import deque
from typing import Callable, Optional, Sequence

from ossim.models import IDLE, Process, ProcessMetrics, ScheduleResult, Segment
from ossim.validation import validate_algorithm_name, validate_processes

SchedulerFn = Callable[[Sequence[Process], Optional[int]], list[Segment]]


def _merge_segments(segments: Sequence[Segment]) -> list[Segment]:
    """Merge adjacent touching segments with the same pid into one segment."""
    merged: list[Segment] = []
    for segment in segments:
        if segment.end == segment.start:
            continue
        if merged and merged[-1].pid == segment.pid and merged[-1].end == segment.start:
            previous = merged[-1]
            merged[-1] = Segment(previous.pid, previous.start, segment.end)
        else:
            merged.append(segment)
    return merged


def _fcfs(processes: Sequence[Process], quantum: Optional[int]) -> list[Segment]:
    """Model First Come First Served: earliest arrival runs to completion."""
    remaining = list(processes)
    order = {p.pid: i for i, p in enumerate(processes)}
    t = 0
    raw: list[Segment] = []
    while remaining:
        ready = [p for p in remaining if p.arrival <= t]
        if not ready:
            nxt = min(p.arrival for p in remaining)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (p.arrival, order[p.pid]))
        raw.append(Segment(chosen.pid, t, t + chosen.burst))
        t += chosen.burst
        remaining.remove(chosen)
    return _merge_segments(raw)


def _sjf(processes: Sequence[Process], quantum: Optional[int]) -> list[Segment]:
    """Model non-preemptive SJF: shortest burst among arrived processes runs first."""
    remaining = list(processes)
    order = {p.pid: i for i, p in enumerate(processes)}
    t = 0
    raw: list[Segment] = []
    while remaining:
        ready = [p for p in remaining if p.arrival <= t]
        if not ready:
            nxt = min(p.arrival for p in remaining)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (p.burst, p.arrival, order[p.pid]))
        raw.append(Segment(chosen.pid, t, t + chosen.burst))
        t += chosen.burst
        remaining.remove(chosen)
    return _merge_segments(raw)


def _priority(processes: Sequence[Process], quantum: Optional[int]) -> list[Segment]:
    """Model non-preemptive Priority: lowest priority number wins, lower number is higher."""
    remaining = list(processes)
    order = {p.pid: i for i, p in enumerate(processes)}
    t = 0
    raw: list[Segment] = []
    while remaining:
        ready = [p for p in remaining if p.arrival <= t]
        if not ready:
            nxt = min(p.arrival for p in remaining)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (p.priority, p.arrival, order[p.pid]))
        raw.append(Segment(chosen.pid, t, t + chosen.burst))
        t += chosen.burst
        remaining.remove(chosen)
    return _merge_segments(raw)


def _round_robin(processes: Sequence[Process], quantum: Optional[int]) -> list[Segment]:
    """Model Round Robin: arrivals are queued before the just-preempted process."""
    q = quantum if quantum is not None else 1
    order = {p.pid: i for i, p in enumerate(processes)}
    remaining = {p.pid: p.burst for p in processes}
    admitted: set[str] = set()
    queue: deque[str] = deque()
    t = 0
    raw: list[Segment] = []

    def admit(now: int) -> None:
        """Admit every arrived, unfinished process in (arrival, input order)."""
        candidates = sorted(
            (p for p in processes if p.arrival <= now and p.pid not in admitted),
            key=lambda p: (p.arrival, order[p.pid]),
        )
        for process in candidates:
            admitted.add(process.pid)
            queue.append(process.pid)

    admit(t)
    while any(remaining.values()):
        if not queue:
            nxt = min(p.arrival for p in processes if remaining[p.pid] > 0)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            admit(t)
            continue
        pid = queue.popleft()
        run = min(q, remaining[pid])
        raw.append(Segment(pid, t, t + run))
        t += run
        remaining[pid] -= run
        admit(t)
        if remaining[pid] > 0:
            queue.append(pid)
    return _merge_segments(raw)


def _srtf(processes: Sequence[Process], quantum: int | None) -> list[Segment]:
    """Model SRTF: at each time unit the ready process with least remaining time runs."""
    remaining = {p.pid: p.burst for p in processes}
    order = {p.pid: i for i, p in enumerate(processes)}
    t = 0
    raw: list[Segment] = []
    while any(remaining.values()):
        ready = [p for p in processes if p.arrival <= t and remaining[p.pid] > 0]
        if not ready:
            nxt = min(p.arrival for p in processes if remaining[p.pid] > 0)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (remaining[p.pid], p.arrival, order[p.pid]))
        raw.append(Segment(chosen.pid, t, t + 1))
        remaining[chosen.pid] -= 1
        t += 1
    return _merge_segments(raw)


def _priority_p(processes: Sequence[Process], quantum: int | None) -> list[Segment]:
    """Model preemptive Priority: at each time unit the highest priority process runs."""
    remaining = {p.pid: p.burst for p in processes}
    order = {p.pid: i for i, p in enumerate(processes)}
    t = 0
    raw: list[Segment] = []
    while any(remaining.values()):
        ready = [p for p in processes if p.arrival <= t and remaining[p.pid] > 0]
        if not ready:
            nxt = min(p.arrival for p in processes if remaining[p.pid] > 0)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (p.priority, p.arrival, order[p.pid]))
        raw.append(Segment(chosen.pid, t, t + 1))
        remaining[chosen.pid] -= 1
        t += 1
    return _merge_segments(raw)


def _priority_aging(processes: Sequence[Process], quantum: int | None) -> list[Segment]:
    """Model non-preemptive Priority with aging: waiting lowers the effective priority."""
    interval = quantum or 1
    order = {p.pid: i for i, p in enumerate(processes)}
    remaining = [p.burst for p in processes]
    t = 0
    raw: list[Segment] = []
    while any(remaining):
        ready = [i for i, p in enumerate(processes) if p.arrival <= t and remaining[i] > 0]
        if not ready:
            nxt = min(p.arrival for i, p in enumerate(processes) if remaining[i] > 0)
            raw.append(Segment(IDLE, t, nxt))
            t = nxt
            continue

        def effective(index: int) -> int:
            """Return priority reduced by one per age interval spent waiting."""
            waited = t - processes[index].arrival
            return max(0, processes[index].priority - waited // interval)

        chosen = min(
            ready, key=lambda i: (effective(i), processes[i].arrival, order[processes[i].pid])
        )
        raw.append(Segment(processes[chosen].pid, t, t + remaining[chosen]))
        t += remaining[chosen]
        remaining[chosen] = 0
    return _merge_segments(raw)


SCHEDULERS: dict[str, SchedulerFn] = {
    "FCFS": _fcfs,
    "SJF": _sjf,
    "PRIORITY": _priority,
    "RR": _round_robin,
    "SRTF": _srtf,
    "PRIORITY_P": _priority_p,
    "AGING": _priority_aging,
}
SCHED_LABELS = {
    "FCFS": "FCFS",
    "SJF": "SJF",
    "PRIORITY": "Priority",
    "RR": "Round Robin",
    "SRTF": "SRTF",
    "PRIORITY_P": "Preemptive Priority",
    "AGING": "Priority + aging",
}


def _build_result(
    algorithm: str,
    processes: Sequence[Process],
    quantum: Optional[int],
    timeline: Sequence[Segment],
) -> ScheduleResult:
    """Compute every metric from a merged timeline using the shared formulas."""
    first_start: dict[str, int] = {}
    completion: dict[str, int] = {}
    for segment in timeline:
        if segment.pid == IDLE:
            continue
        first_start.setdefault(segment.pid, segment.start)
        completion[segment.pid] = segment.end

    per_process = tuple(
        ProcessMetrics(
            pid=p.pid,
            arrival=p.arrival,
            burst=p.burst,
            first_start=first_start.get(p.pid, p.arrival),
            completion=completion.get(p.pid, p.arrival),
            turnaround=completion.get(p.pid, p.arrival) - p.arrival,
            waiting=completion.get(p.pid, p.arrival) - p.arrival - p.burst,
            response=first_start.get(p.pid, p.arrival) - p.arrival,
        )
        for p in processes
    )

    total_time = timeline[-1].end if timeline else 0
    n = len(processes)
    busy = sum(s.duration for s in timeline if s.pid != IDLE)
    active = [s for s in timeline if s.pid != IDLE]
    context_switches = sum(1 for a, b in zip(active, active[1:]) if a.pid != b.pid)

    return ScheduleResult(
        algorithm=algorithm,
        quantum=quantum,
        timeline=tuple(timeline),
        per_process=per_process,
        avg_waiting=round(sum(m.waiting for m in per_process) / n, 4) if n else 0.0,
        avg_turnaround=round(sum(m.turnaround for m in per_process) / n, 4) if n else 0.0,
        avg_response=round(sum(m.response for m in per_process) / n, 4) if n else 0.0,
        throughput=round(n / total_time, 4) if total_time else 0.0,
        cpu_utilization=round(100 * busy / total_time, 2) if total_time else 0.0,
        context_switches=context_switches,
        total_time=total_time,
    )


def schedule(
    processes: Sequence[Process], algorithm: str, quantum: Optional[int] = None
) -> ScheduleResult:
    """Run one validated scheduling algorithm and return all timeline metrics."""
    validate_algorithm_name(algorithm, "sched")
    name = algorithm.upper()
    validate_processes(processes, quantum=quantum, algorithm=name)
    timeline = SCHEDULERS[name](processes, quantum)
    return _build_result(name, processes, quantum, timeline)


def compare_scheduling(
    processes: Sequence[Process], quantum: int = 2, algorithms: Sequence[str] | None = None
) -> dict[str, ScheduleResult]:
    """Run several schedulers on the same processes and key results by algorithm name."""
    validate_processes(processes)
    names = tuple(algorithms) if algorithms is not None else tuple(SCHEDULERS)
    for name in names:
        validate_algorithm_name(name, "sched")
    return {name: schedule(processes, name, quantum) for name in names}
