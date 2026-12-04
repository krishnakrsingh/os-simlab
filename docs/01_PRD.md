# 01 — Product Requirements (PRD)

Priority tags: **MUST** (needed for submission), **SHOULD** (do unless time is short), **COULD** (stretch). Every requirement has an ID used by tasks (doc 06) and tests (doc 07).

## 1. Users

| User | Needs |
|---|---|
| Student (primary) | Enter processes, see algorithms run, get numbers and charts for the report, answer viva questions |
| Examiner | See a clear demo, ask for a live change, check correctness against hand calculations |
| Future developer / coding agent | Clear module boundaries, golden data, deterministic behaviour |

## 2. User stories

1. As a student I enter processes (arrival, burst, priority, page references) in a table or load a preset.
2. I pick a scheduling algorithm and see its Gantt chart and metrics; I compare all algorithms side by side.
3. I enter a reference string and frame count and see the frame table, faults and hits step by step.
4. I sweep the frame count to see page faults fall, and see Belady's anomaly for FIFO.
5. I run the **integrated** simulation and see how scheduling changes page faults with global vs local frames.
6. I read auto-generated insights that quote the measured numbers.
7. I export results as CSV or JSON for my report.
8. When I type something invalid I am told exactly which field is wrong and why.

## 3. Functional requirements

### 3.1 Input and presets
| ID | Pri | Requirement |
|---|---|---|
| FR-01 | MUST | Accept a list of processes: `pid`, `arrival`, `burst`, `priority`, `refs` (list of page numbers) |
| FR-02 | MUST | Accept a standalone reference string (text such as `7 0 1 2 0 3` or `7,0,1,2`) and a frame count for paging-only mode |
| FR-03 | MUST | Built-in presets: **Sample** (4 processes from README), **Classic paging** (20-ref string), **Belady** (12-ref string), **Idle gap**, **Tie-break** |
| FR-04 | SHOULD | Load and save the full input as JSON (`examples/sample_processes.json` format) |
| FR-05 | SHOULD | Random generator with an explicit seed and size limits (for stress demos) |

### 3.2 CPU scheduling (see doc 03 section 3)
| ID | Pri | Requirement |
|---|---|---|
| FR-10 | MUST | FCFS |
| FR-11 | MUST | SJF (non-preemptive) |
| FR-12 | MUST | Priority (non-preemptive, lower number = higher priority) |
| FR-13 | MUST | Round Robin with configurable quantum |
| FR-14 | MUST | Output a **timeline** of segments (pid, start, end) including `IDLE` gaps |
| FR-15 | MUST | Per-process metrics: completion, turnaround, waiting, response |
| FR-16 | MUST | Aggregates: avg waiting, avg turnaround, avg response, throughput, CPU utilisation, context switches, total time |
| FR-17 | MUST | Compare all four algorithms for the same input |
| FR-18 | COULD | SRTF, preemptive priority, priority aging |

### 3.3 Virtual memory (see doc 03 section 4)
| ID | Pri | Requirement |
|---|---|---|
| FR-20 | MUST | FIFO page replacement |
| FR-21 | MUST | LRU page replacement |
| FR-22 | MUST | Optimal page replacement |
| FR-23 | MUST | Step table: for each reference, frame contents, hit or fault, slot used, victim |
| FR-24 | MUST | Totals: faults, hits, hit ratio, fault ratio |
| FR-25 | MUST | Compare the three algorithms for the same string and frames |
| FR-26 | MUST | **Frame sweep**: faults for frames 1..N for each algorithm (thrashing demo) |
| FR-27 | MUST | **Belady demo**: built-in string showing FIFO 9 faults at 3 frames vs 10 at 4 frames |
| FR-28 | SHOULD | Effective access time from fault ratio (formula in doc 03 section 4.6) |
| FR-29 | COULD | MRU, LFU, Clock (second chance) |

### 3.4 Integration (see doc 03 section 5)
| ID | Pri | Requirement |
|---|---|---|
| FR-30 | MUST | Build the **global reference stream** from the schedule: references issued in the order processes run |
| FR-31 | MUST | **Global allocation**: one shared frame pool, pages identified as (pid, page) |
| FR-32 | MUST | **Local allocation**: frames split equally per process (`frames // n_processes`, minimum 1), each process evicts only its own pages |
| FR-33 | MUST | Per-process fault counts and totals for each (scheduler, page algorithm, allocation) combination |
| FR-34 | MUST | Compare schedulers for a fixed page algorithm and allocation, and show the fault difference |
| FR-35 | SHOULD | Timeline view: Gantt segments annotated with number of faults inside each segment |

### 3.5 Insights, export, CLI
| ID | Pri | Requirement |
|---|---|---|
| FR-40 | MUST | Rule-based insights, each with its numeric evidence (rules in doc 03 section 7) |
| FR-41 | MUST | Export results to CSV and JSON (formats in doc 04) |
| FR-42 | SHOULD | CLI: `sched`, `paging`, `integrated`, `compare` commands printing tables and optional JSON/CSV |
| FR-43 | COULD | Download chart as PNG (Plotly built-in toolbar is enough) |

### 3.6 Validation and errors
| ID | Pri | Requirement |
|---|---|---|
| FR-50 | MUST | Central validator returns **all** errors at once, each with field name and message |
| FR-51 | MUST | UI shows errors next to the field or in one banner; computation never starts on invalid input |
| FR-52 | MUST | No unhandled exception can reach the user for any input (fuzz test) |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Deterministic: identical input always gives identical output (no randomness without seed, no dict-order dependence) |
| NFR-02 | Performance: any single simulation within limits (section 6) finishes in under 100 ms on a laptop; full UI refresh under 1 s |
| NFR-03 | Core library imports only the Python standard library |
| NFR-04 | Core test coverage at least 90 percent; whole suite under 10 s |
| NFR-05 | Every public function has type hints and a one-line docstring |
| NFR-06 | Each algorithm is a separate small function registered in a dict (live-modification friendliness) |
| NFR-07 | UI usable at 1280 px width and on a projector (large fonts in charts, high contrast) |
| NFR-08 | Colours never carry meaning alone (labels or patterns also used) |
| NFR-09 | `make check` passes on a clean clone with only `pip install -r requirements.txt` |

## 5. Scope: base vs stretch

**Base scope (must ship):** everything tagged MUST.

**Stretch (design so they are easy to add, build only after base is green):**
- SRTF and preemptive Priority (new functions in `scheduling.py`, registry line, tests)
- Priority aging (starvation demonstration)
- MRU, LFU, Clock page replacement
- Page-fault service delay feeding back into scheduling (complex; not required)

Stretch items double as **live-modification practice** for the viva.

## 6. Input limits and validation rules

| Field | Rule |
|---|---|
| Processes | 1 to 12 |
| `pid` | Unique, matches `^[A-Za-z][A-Za-z0-9_-]{0,9}$`, must not equal `IDLE` (case-insensitive) |
| `arrival` | Integer 0 to 1000 |
| `burst` | Integer 1 to 100 |
| `priority` | Integer 0 to 99 (lower = higher priority) |
| `refs` | 0 to 200 integers, each 0 to 999. Optional for scheduling-only use; **required (non-empty) when running integrated mode**; length need not equal burst |
| Quantum | Integer 1 to 50, required only for Round Robin |
| Frames | Integer 1 to 12 (standalone paging); 1 to 64 (integrated) |
| Local allocation | Requires `frames >= number of processes` (each process gets at least 1 frame) |
| Text parsing | Reference string accepts whitespace or comma separation; empty tokens ignored; non-integer tokens are errors naming the token |
| Booleans | Rejected where integers are expected (`True` is not a valid burst) |

Error message style: `burst: must be an integer between 1 and 100 (got 0) for process P2`.

## 7. Acceptance for the whole product

The product is accepted when:
- All MUST requirements are implemented and each has at least one passing test (traceability table in doc 07 section 10).
- The 5-minute demo script in doc 08 runs without errors.
- Screenshots listed in doc 08 are captured and committed under `docs/screenshots/`.
