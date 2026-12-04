# OS SimLab — Integrated CPU Scheduling and Virtual Memory Simulator

## 1. Title and abstract

OS SimLab is an interactive teaching tool for the Operating Systems capstone. It runs four CPU scheduling algorithms and three page-replacement algorithms on one set of processes, draws Gantt charts and frame tables, and measures a property that separate lab exercises miss: with a shared frame pool, the scheduler decides the order in which processes issue page references, so it changes the number of page faults. On the bundled sample with six shared frames and a round-robin quantum of 2, FCFS causes **12** FIFO faults while Round Robin causes **20** — an increase of 66.7 percent. With per-process (local) frames the scheduler has no effect at all. Every insight shown in the UI quotes the numbers it was computed from.

## 2. Objective and scope

Goal: produce a deterministic, well-tested simulator that visualises scheduling and paging together and explains why each algorithm behaves as it does. In scope: FCFS, SJF, Priority, Round Robin; FIFO, LRU, Optimal; frame sweeps, thrashing, Belady's anomaly, effective access time, global and local allocation, rule-based insights, CSV/JSON export, CLI and a Streamlit UI. Out of scope: real kernel interaction, real traces, TLB and multi-level page tables, fault-service feedback into scheduling, and preemptive/stretch algorithms in the base release. Full limitations are in `LIMITATIONS.md`.

## 3. Background

**CPU scheduling** chooses which ready process runs. FCFS runs in arrival order; SJF runs the shortest ready job; Priority uses the lowest number as the highest priority; Round Robin time-slices with a quantum. Waiting time is `TAT − BT`, turnaround is `CT − AT`, response is `first CPU − AT`.

**Demand paging** loads pages only when referenced. A fault occurs when the referenced page is absent; if all frames are full, a victim is chosen. FIFO evicts the oldest load, LRU the least recently used, and Optimal the page used farthest in the future (a theoretical benchmark).

**Thrashing** is a state where paging dominates execution; this tool flags a fault ratio at or above 0.5 as a teaching threshold. **Belady's anomaly** is the counter-intuitive rise in FIFO faults when frames increase; LRU and Optimal are stack algorithms and cannot show it. **Global allocation** lets all processes share one frame pool, so one process can evict another's page. **Local allocation** divides frames per process, isolating their working sets.

## 4. Tools and environment

Python 3.13.17 (project supports 3.10+), Streamlit 1.67, Plotly 7.2, pandas 3.1, pytest 9.2, pytest-cov 7.1, ruff 0.17. Development host: Windows 11, 64-bit. The core library imports only the Python standard library. The Makefile and `make.ps1` provide the same targets on Unix and Windows.

## 5. Design

The architecture has three downward-only layers:

```
app/streamlit_app.py (UI)      ossim/cli.py (CLI)
          └──────── calls public API ────────┐
ossim/__init__.py  →  insights → integrated → analysis → scheduling / paging
                                            → models, validation, presets, exporters
```

`models.py` holds frozen dataclasses; `validation.py` collects every field error into one `ValidationError`; `scheduling.py` and `paging.py` hold one small function per algorithm and a registry dict; `integrated.py` joins them by converting a schedule into a reference stream. The core is pure and deterministic: no I/O, no globals, no printing. This makes the same functions usable from the UI, the CLI and the tests, and lets a student edit one algorithm in under a minute.

## 6. Algorithms

Each scheduler shares `_build_result`, so metrics are computed identically. Tie-breaks are arrival then input order. FCFS picks earliest arrival; SJF picks `(burst, arrival, index)`; Priority picks `(priority, arrival, index)`. Round Robin admits arrivals up to and including the new time **before** re-queuing the preempted process (`RR_CONVENTION_q2` golden proves this).

Each page replacer uses the lowest empty slot first; on a full frame set it reuses the victim's slot. LRU recency is updated on hits; FIFO load time is not. Optimal evicts the page next used farthest away, and pages never used again are evicted in load order.

The integrated reference-issuance rule is: for time unit `k` of a process with `BT` units and `L` references, issue indices `[floor(k·L/BT), floor((k+1)·L/BT))`. Thus `BT=4` with six references issues `[1] [2,3] [4] [5,6]` over the four units. Global mode maps each `(pid, page)` to an integer in first-appearance order and runs the page algorithm on one stream; local mode runs each process's own list with `frames // n` frames.

Stretch (T17) adds SRTF, preemptive Priority, Priority with aging, MRU, LFU and Clock, each as one function plus one registry line. On the sample SRTF and preemptive Priority give average waiting 5.0, turnaround 10.5 and response 4.25. On the short/classic strings at three frames, MRU faults 8/16, LFU 8/13 and Clock 7/14. Aging uses the quantum as its age interval and restores a starved low-priority process to the front of the ready order.

Worked example (sample, FCFS): timeline `P1[0,5) P2[5,8) P3[8,16) P4[16,22)`, average waiting 5.75, context switches 3. Worked paging example (`7 0 1 2 0 3 0 4 2 3`, 3 frames): FIFO 9 faults, LRU 8, Optimal 6.

## 7. Implementation notes

Registries (`SCHEDULERS`, `PAGE_REPLACERS`) are the only place algorithm names are enumerated; UI and CLI read from them. Adding SRTF or MRU is one function plus one registry line. Validation is central and field-level; the UI shows every error in one banner and hides stale charts. Determinism comes from explicit tie-breaks, `round(x, 4)` applied once, and integer time. The integrated frame limit of 64 uses a private unchecked paging helper after its own validation, because standalone paging is capped at 12 frames (logged in `DECISIONS.md`).

## 8. Testing

Strategy: golden tests from `tests/fixtures/golden.json`, edge and boundary tables, invalid-input tables, 300-case seeded property tests per layer, a 500-input fuzz test, architecture checks (`ast`), CLI/exporter tests and headless UI smoke tests.

Three golden examples:

| Test | Expected |
|---|---|
| Sample RR q=2 | WT 9.75, RT 2.0, 11 context switches, 12 segments |
| Classic string, 3 frames | FIFO 15, LRU 12, Optimal 9 faults |
| Integrated sample, 6 global frames | FCFS 12 vs RR 20 FIFO faults; per process 3/2/4/3 vs 5/3/7/5 |

Property example: for any workload, optimal faults are never greater than FIFO or LRU faults, and LRU/Optimal fault counts never increase as frames are added. Coverage is **93 percent** of `ossim/`; 156 tests pass (139 base plus 17 stretch); `ruff check .` is clean. The full suite takes about 12–15 s on the development host (see `LIMITATIONS.md`).

Normal data: the sample preset (4 processes). Boundary data: one process, idle gaps, all arrivals equal, quantum 1 and 50, one frame, frames above distinct pages. Invalid data: empty process list, burst 0, duplicate/reserved pid, bad ref tokens, quantum 0, 13 processes, frames below process count in local mode.

## 9. Results and output evidence

| Scheduler | Avg WT | Avg TAT | Avg RT | Context switches |
|---|---|---|---|---|
| FCFS | 5.75 | 11.25 | 5.75 | 3 |
| SJF | 5.25 | 10.75 | 5.25 | 3 |
| Priority | 5.25 | 10.75 | 5.25 | 3 |
| RR q=2 | 9.75 | 15.25 | 2.0 | 11 |

| Frames | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| FIFO | 20 | 15 | 15 | 10 | 9 | 6 | 6 |
| LRU | 20 | 17 | 12 | 8 | 7 | 6 | 6 |
| Optimal | 20 | 13 | 9 | 8 | 7 | 6 | 6 |

Belady string: FIFO 9 faults at 3 frames and 10 at 4 frames. Integrated sample (6 global frames): FCFS 12/12/12 and RR 20/19/13 for FIFO/LRU/Optimal. Local with 8 frames: 18/19/16 for every scheduler.

Screenshots are stored in `docs/screenshots/`: `01_sched_gantt_rr.png`, `02_sched_compare.png`, `03_vm_frame_table.png`, `04_vm_sweep.png`, `05_vm_belady.png`, `06_integrated_global_rr.png`, `07_integrated_compare.png`, `08_insights.png`, `09_validation_error.png`. Any screenshot that could not be captured in this environment is listed in `QA_LOG.md`.

## 10. Observations and analysis

1. SJF has the lowest average waiting time (5.25) versus FCFS 5.75 and RR 9.75 — the textbook result for the sample.
2. RR has the best response time (2.0) but 11 context switches against FCFS's 3.
3. On the classic string at three frames, Optimal has 9 faults, LRU 12 and FIFO 15; FIFO gains nothing from 2 to 3 frames.
4. FIFO shows Belady's anomaly: 9 faults at three frames, 10 at four.
5. With six shared frames, switching FCFS to RR raises FIFO faults from 12 to 20 (+66.7 percent); with local frames the scheduler is neutral.

## 11. Limitations and future work

See `LIMITATIONS.md`. Future work: SRTF, preemptive Priority, aging, MRU, LFU and Clock (all registry additions), proportional local allocation, and real trace import.

## 12. Conclusion

OS SimLab meets the capstone requirements: two integrated OS areas, seven core algorithms, central validation, measured metrics, visual output, tests with hand-verified ground truth, documented errors, and a live-demonstrable UI. The headline experiment shows that scheduling and memory management are not independent when frames are shared.

## 13. References

- Course capstone brief and OS laboratory manual.
- Silberschatz, Galvin & Gagne, *Operating System Concepts*, chapters on CPU scheduling and virtual memory.
- Belady, L. A. (1969), "A Study of Replacement Algorithms for a Virtual-Storage Computer", IBM Systems Journal.

## 14. Appendix

Repository layout: `ossim/` (pure core), `app/` (Streamlit UI and pure render helpers), `tests/` (golden fixture and suite), `docs/` (specification, report, screenshots), `examples/sample_processes.json`.

Run: `pip install -r requirements.txt`, then `make test`, `make cov`, `make lint`, `make run` (Windows: `.\make.ps1 check`, `.\make.ps1 run`).

JSON input shape and CLI commands are documented in `docs/04_DATA_MODELS_AND_API.md` sections 5 and 7.
