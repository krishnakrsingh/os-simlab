# 04 — Data Models and API (the frozen contract)

Names, fields and signatures here are **frozen after task T01**. UI, CLI and tests are written against them in parallel. Change only with human approval.

## 1. Type aliases and constants (`models.py`)

```python
from dataclasses import dataclass
from typing import Literal, Optional

SchedAlgo = Literal["FCFS", "SJF", "PRIORITY", "RR"]  # stretch adds "SRTF", "PRIORITY_P"
PageAlgo = Literal["FIFO", "LRU", "OPTIMAL"]  # stretch adds "MRU", "LFU", "CLOCK"
Allocation = Literal["global", "local"]
IDLE = "IDLE"  # reserved pid for idle segments
```

Display labels live next to the registries: `SCHED_LABELS = {"FCFS": "FCFS", "SJF": "SJF", "PRIORITY": "Priority", "RR": "Round Robin"}` and `PAGE_LABELS = {"FIFO": "FIFO", "LRU": "LRU", "OPTIMAL": "Optimal"}`. Keys are uppercase and used in code, JSON and CLI (`--algo rr` is case-insensitive and normalised to `RR`).

## 2. Dataclasses (`models.py`) — all `frozen=True`, sequences are tuples

```python
@dataclass(frozen=True)
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int = 0
    refs: tuple[int, ...] = ()


@dataclass(frozen=True)
class Segment:
    pid: str  # a process pid or IDLE
    start: int
    end: int  # exclusive
    # property: duration -> int


@dataclass(frozen=True)
class ProcessMetrics:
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
    algorithm: SchedAlgo
    quantum: Optional[int]  # None unless RR
    timeline: tuple[Segment, ...]
    per_process: tuple[ProcessMetrics, ...]  # input order
    avg_waiting: float
    avg_turnaround: float
    avg_response: float
    throughput: float
    cpu_utilization: float  # percent 0..100
    context_switches: int
    total_time: int


@dataclass(frozen=True)
class FrameStep:
    index: int  # position in the reference string, from 0
    ref: int
    frames: tuple[Optional[int], ...]  # length == frames, None = empty
    fault: bool
    slot: Optional[int]  # slot written (only on fault)
    victim: Optional[int]  # page evicted (None if slot was empty or hit)


@dataclass(frozen=True)
class PagingResult:
    algorithm: PageAlgo
    frames: int
    steps: tuple[FrameStep, ...]
    faults: int
    hits: int
    hit_ratio: float  # 0..1, 4 decimals
    fault_ratio: float  # 0..1, 4 decimals
    distinct_pages: int


@dataclass(frozen=True)
class RefEvent:
    time: int  # absolute CPU time unit that issued the reference
    pid: str
    page: int
    # property: key -> f"{pid}:{page}"


@dataclass(frozen=True)
class ProcessFaultStats:
    pid: str
    refs: int
    faults: int
    # property: fault_ratio


@dataclass(frozen=True)
class IntegratedResult:
    schedule: ScheduleResult
    events: tuple[RefEvent, ...]  # the global reference stream, in order
    event_faults: tuple[bool, ...]  # same length as events; True if that reference faulted
    page_algorithm: PageAlgo
    allocation: Allocation
    frames: int  # total frames requested
    frames_per_process: Optional[int]  # local only, else None
    paging: Optional[PagingResult]  # global only (see below); None for local
    page_labels: tuple[str, ...]  # global only: index = int id, value = "P1:3"; () for local
    local_results: dict[str, PagingResult]  # local only: pid -> result; {} for global
    per_process: tuple[ProcessFaultStats, ...]  # input order
    total_faults: int
    total_refs: int
    fault_ratio: float  # total_faults / total_refs, 4 decimals


@dataclass(frozen=True)
class Insight:
    id: str  # see doc 03 section 6
    severity: Literal["info", "warn"]
    title: str
    message: str
    evidence: dict[str, float | int | str]
```

**How integrated mode reuses `simulate_paging` (which takes plain ints):**
- *Global*: map each distinct `(pid, page)` to a unique int in **first-appearance order** (0, 1, 2, ...), run `simulate_paging` on the mapped stream, keep that `PagingResult` in `paging`, and store the mapping in `page_labels` (`page_labels[3] == "P2:5"`). `event_faults[i] = paging.steps[i].fault`.
- *Local*: `share = frames // n_processes`. For each process run `simulate_paging(process.refs, share, algo)` and store it in `local_results[pid]`. `paging` is `None`, `page_labels` is `()`. The `j`-th event of a given pid corresponds to step `j` of that pid's local result, so `event_faults` is filled from it.
- `per_process` and `total_faults` are computed the same way for both modes: count events per pid and faults per pid.

## 3. Public API (`ossim/__init__.py` re-exports exactly these)

### 3.1 Validation and parsing
```python
class FieldError:           # dataclass(frozen): field: str, message: str
class ValidationError(Exception):
    errors: list[FieldError]          # never empty
    def __str__(self) -> str          # one line per error

def parse_ref_string(text: str) -> tuple[int, ...]
    # "7 0 1, 2" -> (7,0,1,2). Raises ValidationError(field="refs") naming bad tokens.

def validate_processes(processes: Sequence[Process], *, need_refs: bool = False,
                       quantum: int | None = None, algorithm: str | None = None) -> None
def validate_paging_input(refs: Sequence[int], frames: int, *, max_frames: int = 12) -> None
def validate_integrated_input(processes, frames: int, allocation: str) -> None

def processes_from_dicts(rows: Sequence[dict]) -> tuple[Process, ...]
    # Accepts the JSON shape in section 5; converts and validates types (bool rejected).
```

### 3.2 Scheduling
```python
SCHEDULERS: dict[str, Callable[[Sequence[Process], int | None], list[Segment]]]
SCHED_LABELS: dict[str, str]

def schedule(processes: Sequence[Process], algorithm: SchedAlgo, quantum: int | None = None) -> ScheduleResult
def compare_scheduling(processes: Sequence[Process], quantum: int = 2,
                       algorithms: Sequence[str] | None = None) -> dict[str, ScheduleResult]
    # default: all registry keys in registry order; quantum applies to RR only
```

### 3.3 Paging
```python
PAGE_REPLACERS: dict[str, Callable[[Sequence[int], int], list[FrameStep]]]
PAGE_LABELS: dict[str, str]

def simulate_paging(refs: Sequence[int], frames: int, algorithm: PageAlgo) -> PagingResult
def compare_paging(refs: Sequence[int], frames: int,
                   algorithms: Sequence[str] | None = None) -> dict[str, PagingResult]
```

### 3.4 Analysis
```python
THRASH_THRESHOLD: float = 0.5
BELADY_STRING: tuple[int, ...] = (1,2,3,4,1,2,5,1,2,3,4,5)

def frame_sweep(refs: Sequence[int], algorithm: PageAlgo, max_frames: int = 12) -> dict[int, int]
    # {frames: faults} for 1..max_frames. max_frames is capped at 12 by validation.
def is_thrashing(result: PagingResult) -> bool          # fault_ratio >= THRASH_THRESHOLD
def belady_demo(low: int = 3, high: int = 4) -> dict
    # {"refs": tuple, "low": PagingResult, "high": PagingResult, "anomaly_detected": bool}
    # always uses FIFO and BELADY_STRING
def effective_access_time(fault_ratio: float, mem_access_ns: float = 100.0,
                          fault_service_ns: float = 8_000_000.0) -> float
```

### 3.5 Integrated
```python
def build_reference_events(timeline: Sequence[Segment], processes: Sequence[Process]) -> tuple[RefEvent, ...]
def simulate_integrated(processes: Sequence[Process], sched_algorithm: SchedAlgo,
                        page_algorithm: PageAlgo, frames: int, allocation: Allocation,
                        quantum: int | None = None) -> IntegratedResult
def compare_integrated(processes: Sequence[Process], frames: int, allocation: Allocation,
                       page_algorithm: PageAlgo, quantum: int = 2,
                       sched_algorithms: Sequence[str] | None = None) -> dict[str, IntegratedResult]
```

### 3.6 Insights, presets, export
```python
def generate_insights(*, schedules: dict[str, ScheduleResult] | None = None,
                      paging: dict[str, PagingResult] | None = None,
                      sweeps: dict[str, dict[int, int]] | None = None,
                      integrated: dict[str, IntegratedResult] | None = None) -> list[Insight]

PRESETS: dict[str, dict]         # name -> {"processes": tuple[Process], "refs": tuple[int], "frames": int, "quantum": int}
def schedule_to_csv(result: ScheduleResult) -> str
def paging_to_csv(result: PagingResult) -> str
def integrated_to_csv(result: IntegratedResult) -> str
def to_json(obj) -> str          # any result dataclass or dict of them; tuples become lists; indent=2; sorted keys False
```

## 4. Exceptions

Only `ValidationError` escapes the public API for bad input. Unknown algorithm name: `ValidationError` with `field="algorithm"` and the list of valid names. Programming bugs may raise other exceptions; tests must prove user input never causes them (doc 07, fuzz).

## 5. JSON input format (`examples/sample_processes.json`)

```json
{
  "processes": [
    {"pid": "P1", "arrival": 0, "burst": 5, "priority": 2, "refs": [1, 2, 3, 1, 2]}
  ],
  "config": {
    "sched_algorithm": "RR",
    "quantum": 2,
    "frames": 6,
    "page_algorithm": "LRU",
    "allocation": "global"
  }
}
```
`priority` and `refs` are optional (defaults 0 and `[]`). `config` is optional; missing keys use defaults: `sched_algorithm "FCFS"`, `quantum 2`, `frames 3`, `page_algorithm "FIFO"`, `allocation "global"`. Unknown keys are ignored with no error. Loader function in `ossim/cli.py` and `app/state.py` shares `processes_from_dicts`.

## 6. CSV formats

**Schedule CSV** (`schedule_to_csv`): two sections separated by a blank line.

```
# timeline
pid,start,end
P1,0,5
...

# metrics
pid,arrival,burst,first_start,completion,turnaround,waiting,response
P1,0,5,0,5,5,0,0
...
# summary
algorithm,quantum,avg_waiting,avg_turnaround,avg_response,throughput,cpu_utilization,context_switches,total_time
FCFS,,5.75,11.25,5.75,0.1818,100.0,3,22
```
(Section header lines start with `# `. Quantum is empty for non-RR.)

**Paging CSV** (`paging_to_csv`): header `index,ref,frame_0..frame_{F-1},fault,victim`, empty cell for `None`, `fault` is `1` or `0`. A trailing `# summary` section with `algorithm,frames,faults,hits,hit_ratio,fault_ratio`.

**Integrated CSV** (`integrated_to_csv`): `time,pid,page,fault` for each event (`fault` 1 or 0 for that reference), then `# per_process` section `pid,refs,faults,fault_ratio`, then `# summary` with scheduler, page algorithm, allocation, frames, total_faults, total_refs, fault_ratio.

**JSON export**: dataclass fields as keys, tuples as lists, `None` as `null`, floats as numbers.

## 7. CLI (`python -m ossim.cli`)

```
ossim sched   --input FILE [--algo fcfs|sjf|priority|rr|all] [--quantum N] [--csv OUT] [--json OUT]
ossim paging  (--refs "7 0 1 ..." | --input FILE) --frames N [--algo fifo|lru|optimal|all] [--steps] [--sweep MAX]
ossim integrated --input FILE --frames N --alloc global|local --page-algo lru [--sched all|fcfs|rr] [--quantum N]
ossim belady
ossim insights --input FILE
```
Behaviour: tables are fixed-width text. `--algo all` prints a comparison table. Exit codes: 0 success, 2 validation or usage error (message on stderr), 1 unexpected error. `--input` uses the section 5 JSON; for `paging` it may contain a top-level `"refs"` list instead of processes.

## 8. Presets (`presets.py`)

| Preset key | Content |
|---|---|
| `sample` | The 4-process sample from doc 03, quantum 2, frames 6 |
| `classic_paging` | Classic 20-ref string, 3 frames (no processes needed; uses one dummy process only in UI) |
| `belady` | `BELADY_STRING`, frames 3 |
| `idle_gap` | A(0,2), B(5,3) with refs `[1,2]` and `[3,4,5]` |
| `tie_break` | A, B, C all (0, 3, priority 1) with refs `[1,2,3]` each |
| `refs_ne_burst` | One process burst 4 with 6 refs, one process burst 3 with 2 refs (exercises the issuance rule) |

`PRESETS[name]` returns a dict with keys `processes` (tuple of `Process`), `refs` (tuple, used by paging tab), `frames`, `quantum`.
