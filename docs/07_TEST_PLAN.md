# 07 — Test Plan

Goal: prove the simulator is **correct** (matches hand calculations), **robust** (bad input never crashes it) and **explainable** (the same tests double as report evidence). Ground truth is `tests/fixtures/golden.json`; it must never be edited to make a test pass.

## 1. Strategy

| Layer | Tool | What it proves |
|---|---|---|
| Golden tests | pytest | Exact outputs for known inputs (hand-checked) |
| Edge and boundary | pytest parametrize | Idle gaps, ties, single process, 1 frame, frames above distinct pages, quantum extremes |
| Invalid input | pytest parametrize | Every bad input gives `ValidationError` with the right field |
| Property tests | pytest + seeded `random` (or `hypothesis` if installed) | Invariants hold on hundreds of random inputs |
| Fuzz | pytest | Junk input never raises anything except `ValidationError` |
| Architecture | pytest + `ast` | Core is stdlib-only; UI uses only the public API |
| CLI | pytest | Exit codes and output |
| UI builders and smoke | pytest + `AppTest` | Figures and HTML are correct; app starts for every preset |
| Manual QA | Checklist in section 9 | Visual quality and demo flow |

Targets: core coverage at least 90 percent, suite under 10 seconds, deterministic (random tests use a fixed seed `1234`).

## 2. Fixtures and helpers (`tests/conftest.py`)

- `golden` fixture: `json.load` of `tests/fixtures/golden.json`.
- `sample_processes`: build `Process` tuple from `golden["sample_processes"]`.
- `make_process(pid, arrival, burst, priority=0, refs=())` factory.
- `strip_refs(processes)` helper if needed for scheduling-only golden entries (golden scheduling entries have no refs).
- Comparison helper `assert_schedule_matches(result, expected)` that compares timeline as `[(pid,start,end)]`, per-process tuples, and the aggregates with `pytest.approx(abs=1e-4)`.

Golden shapes:
- `golden["scheduling"][KEY]` = `{timeline:[{pid,start,end}], per_process:[{pid,completion,turnaround,waiting,response}], avg_waiting, avg_turnaround, avg_response, throughput, cpu_utilization, context_switches, total_time}`. Keys: `FCFS`, `SJF`, `PRIORITY`, `RR_q2`, `RR_q3`, `IDLE_GAP_FCFS`, `IDLE_GAP_RR_q2`, `SINGLE_FCFS`, `SINGLE_RR_q1`, `TIE_SJF`, `TIE_PRIORITY`, `RR_CONVENTION_q2`. The inputs for the edge keys are written in doc 03 section 3.6 (sample keys use `golden["sample_processes"]` without refs).
- `golden["paging"][KEY]` = `{refs, frames, FIFO:{faults,hits,hit_ratio,fault_ratio[,steps]}, LRU:{...}, Optimal:{...}}`. Keys: `classic20_f3`, `short10_f3`, `belady_f3`, `belady_f4`, `short10_f1`, `short10_f5`. Note golden uses `"Optimal"`; the API key is `"OPTIMAL"`, so map case-insensitively in tests. Golden `steps` entries: `{ref, frames, fault, slot, victim}`.
- `golden["thrashing_sweep_classic20"]` = `{algo: {frames_as_string: faults}}`.
- `golden["integrated"][KEY]` where KEY is one of `FCFS_q2_global_F6`, `RR_q2_global_F6`, `FCFS_q2_local_F8`, `RR_q2_local_F8`, value `{stream:["P1:1",...], stream_len, memory:{FIFO|LRU|Optimal:{total_faults,total_refs,per_process:{pid:{refs,faults}}}}}`.

## 3. Golden tests (sample)

```python
@pytest.mark.parametrize(
    "key,algo,q",
    [
        ("FCFS", "FCFS", None),
        ("SJF", "SJF", None),
        ("PRIORITY", "PRIORITY", None),
        ("RR_q2", "RR", 2),
        ("RR_q3", "RR", 3),
    ],
)
def test_sample_schedules(golden, sample_processes_no_refs, key, algo, q):
    assert_schedule_matches(schedule(sample_processes_no_refs, algo, q), golden["scheduling"][key])
```
Similar parametrised tests for every golden section. Additional explicit asserts for the headline numbers:

| Test ID | Assertion |
|---|---|
| G-01 | FCFS sample: avg WT 5.75, TAT 11.25, RT 5.75, context switches 3 |
| G-02 | SJF sample: avg WT 5.25; timeline `P1 P2 P4 P3` |
| G-03 | Priority sample equals SJF numbers |
| G-04 | RR q=2: avg WT 9.75, RT 2.0, context switches 11, 12 segments |
| G-05 | RR q=3: avg WT 8.5, context switches 7 |
| G-06 | Paging classic 3 frames: FIFO 15, LRU 12, Optimal 9 |
| G-07 | Paging short 3 frames: FIFO 9, LRU 8, Optimal 6; Optimal step list equals golden steps |
| G-08 | Belady: FIFO 9 at 3 frames, 10 at 4; `belady_demo().anomaly_detected` True |
| G-09 | Sweep table equals doc 03 section 4.6 for all three algorithms |
| G-10 | Integrated global F=6: FCFS 12/12/12, RR 20/19/13 (FIFO/LRU/OPT); per-process counts match golden |
| G-11 | Integrated local F=8: FCFS and RR identical, 18/19/16 |
| G-12 | Reference stream for RR q=2 equals the 22-item golden list, element by element |

## 4. Edge and boundary tests

| ID | Scenario | Expected |
|---|---|---|
| E-01 | Idle gap A(0,2) B(5,3), FCFS and RR | Timeline contains `IDLE[2,5)`, CPU util 62.5, context switches 1 |
| E-02 | Single process, any algorithm | One segment, WT 0, RT 0, context switches 0 |
| E-03 | All arrive at 0, equal burst, equal priority | Input-order completion for FCFS, SJF, Priority |
| E-04 | First arrival greater than 0 (A arrives at 4) | Timeline starts with `IDLE[0,4)` |
| E-05 | RR quantum 1 on sample | Every segment has duration 1 until only one process remains; metrics consistent with P-01 to P-05 |
| E-06 | RR quantum 50 (at least max burst) | Timeline equals FCFS timeline |
| E-07 | RR arrival-vs-requeue convention (`RR_CONVENTION_q2`) | `A[0,2) B[2,4) A[4,6) C[6,7)` |
| E-08 | Priority with equal priorities and different arrivals | Earlier arrival first |
| E-09 | SJF with equal bursts | Earlier arrival, then input order |
| E-10 | 12 processes (maximum) | Runs, correct invariants |
| E-11 | Paging 1 frame | faults = 1 + number of positions where ref differs from previous |
| E-12 | Paging frames equal distinct pages | faults = distinct pages, all algorithms |
| E-13 | Paging frames greater than distinct pages (frames 12 on a 6-page string) | Same as E-12; unused slots stay `None` |
| E-14 | Paging string of length 1 | 1 fault, hit ratio 0.0 |
| E-15 | Paging all references the same page | 1 fault, rest hits |
| E-16 | Optimal tie-break: pages never used again | Earliest loaded evicted (construct `1 2 3 4` with 3 frames: evict 1) |
| E-17 | LRU vs FIFO differ on hit-then-evict | String `1 2 1 3` with 2 frames: FIFO evicts 1, LRU evicts 2 |
| E-18 | Issuance rule BT=4, refs `1..6` | Per-unit pages `[1] [2,3] [4] [5,6]` |
| E-19 | Issuance rule BT=4, refs `[1,2]` | Per-unit pages `[] [1] [] [2]` |
| E-20 | Integrated local, frames 9, 4 processes | share 2, one frame unused; UI note flag available (`frames_per_process == 2`) |
| E-21 | Integrated, process finishes before another arrives (idle gap) | No events during IDLE; event times skip the gap |
| E-22 | Integrated global, frames at least total distinct (pid,page) pairs (12) | Faults = 12 for any scheduler and algorithm |

## 5. Invalid-input tests (`ValidationError`, check `.errors[*].field`)

| ID | Input | Field |
|---|---|---|
| V-01 | Empty process list | `processes` |
| V-02 | 13 processes | `processes` |
| V-03 | Duplicate pid | `pid` |
| V-04 | pid `IDLE` or `idle` | `pid` |
| V-05 | pid empty, `1A`, `P 1`, 11 chars | `pid` |
| V-06 | arrival -1, 1001, 2.5, `"3"`, `True`, `None` | `arrival` |
| V-07 | burst 0, 101, -4, 3.0, `True` | `burst` |
| V-08 | priority -1, 100, `1.5` | `priority` |
| V-09 | refs containing -1, 1000, `"a"`, 2.5 | `refs` |
| V-10 | refs longer than 200 | `refs` |
| V-11 | RR with quantum `None`, 0, 51, `True` | `quantum` |
| V-12 | Unknown scheduler or page algorithm name | `algorithm` (message lists valid names) |
| V-13 | Paging with empty refs | `refs` |
| V-14 | Paging frames 0, 13, `True`, 2.5 | `frames` |
| V-15 | Integrated frames 0 or 65 | `frames` |
| V-16 | Integrated with a process that has empty refs | `refs` (message names the pid) |
| V-17 | Local allocation with frames below process count | `frames` |
| V-18 | Unknown allocation value | `allocation` |
| V-19 | `parse_ref_string("7 a 1")` | `refs`, message names token `a` |
| V-20 | `parse_ref_string("7 0,1 ,, 2")` | valid: `(7,0,1,2)` |
| V-21 | Multiple problems at once (bad burst, bad pid, bad arrival) | One `ValidationError` containing all three errors |
| V-22 | `processes_from_dicts` with missing `pid` / `burst` key | `pid` / `burst` error, not `KeyError` |

## 6. Property tests (`tests/test_properties.py`, seed 1234, at least 300 random cases each)

Random process sets: 1 to 8 processes, arrival 0 to 20, burst 1 to 10, priority 0 to 5, refs length 0 to 12 with pages 0 to 5.

**Scheduling invariants (all algorithms):**
- P-01 Timeline is contiguous, non-overlapping, starts at 0, ends at `total_time`.
- P-02 For each process, total time in the timeline equals its burst.
- P-03 No process runs before its arrival.
- P-04 `completion >= arrival + burst`; `waiting >= 0`; `response <= waiting`; `turnaround = completion - arrival`; `waiting = turnaround - burst`.
- P-05 `cpu_utilization = 100 * sum(burst) / total_time` (round 2).
- P-06 Non-preemptive algorithms (FCFS, SJF, Priority): each process appears in exactly one segment.
- P-07 FCFS: completion order equals `(arrival, input order)` order.
- P-08 RR with quantum at least max burst gives the same timeline as FCFS.
- P-09 When all arrivals are 0, SJF avg waiting is less than or equal to that of every other algorithm.
- P-10 Determinism: two calls return equal results; the input tuple is unchanged.

**Paging invariants (all algorithms):**
- P-11 `hits + faults = len(refs)`; `distinct_pages <= faults <= len(refs)`.
- P-12 Frames never contain duplicate pages; a hit leaves frames unchanged; a fault writes the referenced page into `slot`.
- P-13 If an empty slot existed before a fault, `victim is None` and the lowest empty slot was used.
- P-14 Optimal faults are less than or equal to FIFO and to LRU faults.
- P-15 When `frames >= distinct_pages`, faults equal distinct pages.
- P-16 LRU and Optimal fault counts are non-increasing as frames increase (stack property).
- P-17 FIFO may increase: assert the Belady string does (G-08), but do **not** assert monotonicity for FIFO.

**Integrated invariants:**
- P-18 Number of events equals the sum of ref lengths; events for each pid appear in the same order as that pid's `refs`.
- P-19 Event times are non-decreasing and fall inside non-IDLE segments.
- P-20 Local allocation: total faults identical for all schedulers.
- P-21 Global allocation with enough frames for every distinct (pid,page): faults equal distinct pairs for every scheduler.
- P-22 `total_faults = sum(per_process faults) = count(True in event_faults)`.

## 7. Fuzz and architecture tests

- **F-01 Fuzz:** generate 500 junk inputs (None, strings, floats, negatives, huge ints, bools, nested lists, wrong container types) for every public function with arguments. The only exception allowed to escape is `ValidationError`; any other exception fails the test.
- **A-01 Core is stdlib-only:** parse every file in `ossim/` with `ast`; every imported top-level module must be in `sys.stdlib_module_names` or be `ossim` itself.
- **A-02 No UI in core:** no module in `ossim/` imports `app`, `streamlit`, `plotly`, `pandas`.
- **A-03 UI uses the public API:** files in `app/` may only `import ossim` or `from ossim import ...` (no `ossim.scheduling` and so on).
- **A-04 Registries drive UI and CLI:** a test monkeypatches `SCHEDULERS` with an extra dummy key and checks the CLI `--algo` choices include it (proves registry-driven design).
- **A-05 No mutation:** results are frozen dataclasses (assigning an attribute raises `FrozenInstanceError`).

## 8. CLI, exporter, UI tests

| ID | Test |
|---|---|
| C-01 | `main(["sched","--input",sample,"--algo","all"])` returns 0 and prints 4 algorithm rows |
| C-02 | Invalid JSON input returns exit code 2 and a message on stderr naming the field |
| C-03 | `paging --refs "7 0 1 2 0 3 0 4 2 3" --frames 3 --algo all` prints 9, 8, 6 |
| C-04 | `belady` prints 9 and 10 |
| C-05 | `integrated ... --alloc global --page-algo fifo --sched all` prints FCFS 12 and RR 20 for the sample at 6 frames |
| X-01 | `schedule_to_csv` output parses with `csv`, summary row equals result |
| X-02 | `paging_to_csv` row count equals len(refs) plus header and summary |
| X-03 | `integrated_to_csv` fault column sum equals total_faults |
| X-04 | `to_json` round-trips with `json.loads` and preserves timeline and totals |
| U-01 | UI builder tests listed in doc 05 section 9 |
| U-02 | `AppTest` smoke: app starts for each preset without exception |
| U-03 | `AppTest`: invalid burst in the table produces an error element and no chart |

## 9. Manual QA script (run once before submission, paste results into `docs/QA_LOG.md`)

1. Fresh clone, new virtualenv, `pip install -r requirements.txt`, `make check`: green.
2. `make run`. Preset **Sample**. Tab CPU scheduling, Round Robin, quantum 2: Gantt has 12 segments; averages 9.75 / 15.25 / 2.0; context switches 11.
3. Tick **Compare all**: four Gantts and the grouped bar chart. SJF has the lowest waiting bar.
4. Set quantum 50: RR Gantt matches FCFS.
5. Tab Virtual memory, preset Classic, 3 frames: FIFO 15, LRU 12, Optimal 9. Slide frames to 1: all show 20 faults and the thrashing badge appears.
6. Open the sweep chart: curves match the table in doc 03 section 4.6.
7. Belady panel: "anomaly detected, 9 vs 10".
8. Tab Integrated, Sample, FIFO, 6 frames, global, Compare: FCFS 12 vs RR 20, caption shows +8 faults (+66.7%). Switch to local with 8 frames: identical bars and the neutrality note.
9. Tab Insights: at least 6 cards, each with evidence numbers.
10. Enter burst `0` in the table: banner shows `burst` error, charts hidden. Fix it: results return.
11. Download CSV and JSON from each tab; open in a spreadsheet and a JSON viewer.
12. Resize window to 1280 px width: no clipped labels. Take the screenshots listed in doc 05 section 10.

## 10. Traceability (every MUST has a test)

| Requirement | Tests |
|---|---|
| FR-01, FR-02 | V-06 to V-10, V-19 to V-22, U-03 |
| FR-03 | `test_presets_valid` (every preset validates and runs), U-02 |
| FR-10 to FR-13 | G-01 to G-05, E-01 to E-09, P-01 to P-10 |
| FR-14 to FR-17 | G-01 to G-05, E-01, P-01 to P-05, C-01 |
| FR-20 to FR-25 | G-06, G-07, E-11 to E-17, P-11 to P-16, C-03 |
| FR-26, FR-27 | G-08, G-09 |
| FR-30 to FR-34 | G-10 to G-12, E-18 to E-22, P-18 to P-22, C-05 |
| FR-40 | `test_insights.py`: T07 acceptance list, plus "every insight has evidence" |
| FR-41 | X-01 to X-04 |
| FR-50 to FR-52 | V-01 to V-22, F-01, U-03 |
| NFR-01 | P-10 |
| NFR-03 | A-01, A-02 |
| NFR-06 | A-04 |

## 11. Reporting a failure

If a golden test fails, do not edit the golden file. Write a hand calculation in `docs/DECISIONS.md` showing which side is wrong, then ask the human. Include the input, expected, actual and the first step where they diverge (for paging, print the step table; for scheduling, print both timelines).
