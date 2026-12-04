"""Frozen dataclasses and type aliases shared by every layer of OS SimLab."""

from dataclasses import dataclass
from typing import Literal, Optional

SchedAlgo = Literal["FCFS", "SJF", "PRIORITY", "RR", "SRTF", "PRIORITY_P", "AGING"]
PageAlgo = Literal["FIFO", "LRU", "OPTIMAL", "MRU", "LFU", "CLOCK"]
Allocation = Literal["global", "local"]

IDLE = "IDLE"


@dataclass(frozen=True)
class Process:
    """One process: arrival, CPU burst, priority and its page reference string."""

    pid: str
    arrival: int
    burst: int
    priority: int = 0
    refs: tuple[int, ...] = ()


@dataclass(frozen=True)
class Segment:
    """One CPU time interval [start, end) owned by a pid (or by IDLE)."""

    pid: str
    start: int
    end: int

    @property
    def duration(self) -> int:
        """Return the number of time units in this segment."""
        return self.end - self.start


@dataclass(frozen=True)
class ProcessMetrics:
    """Scheduling metrics for a single process in input order."""

    pid: str
    arrival: int
    burst: int
    first_start: int
    completion: int
    turnaround: int
    waiting: int
    response: int


@dataclass(frozen=True)
class ScheduleResult:
    """A complete scheduling run: merged timeline, per-process and aggregate metrics."""

    algorithm: str
    quantum: Optional[int]
    timeline: tuple[Segment, ...]
    per_process: tuple[ProcessMetrics, ...]
    avg_waiting: float
    avg_turnaround: float
    avg_response: float
    throughput: float
    cpu_utilization: float
    context_switches: int
    total_time: int


@dataclass(frozen=True)
class FrameStep:
    """One reference in a paging run: frame snapshot, hit/fault, written slot and victim."""

    index: int
    ref: int
    frames: tuple[Optional[int], ...]
    fault: bool
    slot: Optional[int]
    victim: Optional[int]


@dataclass(frozen=True)
class PagingResult:
    """A complete page-replacement run with totals and hit/fault ratios."""

    algorithm: str
    frames: int
    steps: tuple[FrameStep, ...]
    faults: int
    hits: int
    hit_ratio: float
    fault_ratio: float
    distinct_pages: int


@dataclass(frozen=True)
class RefEvent:
    """One page reference issued by a process at an absolute CPU time unit."""

    time: int
    pid: str
    page: int

    @property
    def key(self) -> str:
        """Return the global identity of the referenced page as 'pid:page'."""
        return f"{self.pid}:{self.page}"


@dataclass(frozen=True)
class ProcessFaultStats:
    """Paging totals attributed to one process inside an integrated run."""

    pid: str
    refs: int
    faults: int

    @property
    def fault_ratio(self) -> float:
        """Return faults divided by references, rounded to four decimals."""
        return round(self.faults / self.refs, 4) if self.refs else 0.0


@dataclass(frozen=True)
class IntegratedResult:
    """A scheduling run joined to a paging run through the issued reference stream."""

    schedule: ScheduleResult
    events: tuple[RefEvent, ...]
    event_faults: tuple[bool, ...]
    page_algorithm: str
    allocation: str
    frames: int
    frames_per_process: Optional[int]
    paging: Optional[PagingResult]
    page_labels: tuple[str, ...]
    local_results: dict[str, PagingResult]
    per_process: tuple[ProcessFaultStats, ...]
    total_faults: int
    total_refs: int
    fault_ratio: float


@dataclass(frozen=True)
class Insight:
    """One rule-based finding with the measured numbers that triggered it."""

    id: str
    severity: Literal["info", "warn"]
    title: str
    message: str
    evidence: dict[str, float | int | str]
