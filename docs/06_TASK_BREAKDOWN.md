# 06 — Task Breakdown (build order for coding agents)

Tick `[ ]` to `[x]` only when **every** acceptance criterion passes. One task, one commit (`T05: ...`). Follow `AGENTS.md` for the workflow and definition of done.

## 1. Lanes and ownership

| Lane | Owner folder | Tasks |
|---|---|---|
| A — Core | `ossim/` | T00 to T08 |
| B — UI | `app/` | T09 to T14 (can start after T01 using stub data from `tests/fixtures/golden.json`) |
| C — Tests and QA | `tests/` | T15, plus writes tests alongside each A and B task |

## 2. Dependency map

```
T00 scaffold
 └─ T01 models + contract ──┬─ T02 validation ──┬─ T03 scheduling ──┐
                            │                   ├─ T04 paging ──────┼─ T06 integrated ─ T07 insights ─ T08 export+cli
                            │                   └─ T05 analysis ────┘
                            └─ T09 UI foundation ─ T10 tab1 ─ T11 tab2 ─ T12 tab3 ─ T13 tab4 ─ T14 UI tests
                                                                                              └─ T15 QA ─ T16 docs/report ─ T17 stretch
```
Parallelism: after T02, T03 and T04 can run at the same time. T09 to T11 can start once T01 is merged, using hand-built dataclass instances; swap to real calls when T03/T04 land.

## 3. Tasks

### T00 — Scaffold  `[x]`
Create the layout in doc 02 section 3 (empty modules with docstrings), `pyproject.toml` (project metadata, `[tool.pytest.ini_options] testpaths=["tests"]`, `[tool.ruff]` line length 100), `tests/conftest.py` with a `golden` fixture loading `tests/fixtures/golden.json`, `docs/DECISIONS.md` (empty log).
**Accept:** `make install && make check` passes on an empty suite (one trivial import test); `python -c "import ossim"` works.

### T01 — Models and public contract  `[x]`
Implement every dataclass, alias, constant and label dict from doc 04 sections 1 and 2 in `models.py`. Add computed properties: `Segment.duration`, `RefEvent.key`, `ProcessFaultStats.fault_ratio`. Create `ossim/__init__.py` with `__version__ = "1.0.0"` and the re-export list (stubs raising `NotImplementedError` allowed for functions not yet built).
**Accept:** all dataclasses frozen and hashable where sequences are tuples; `Process` equality works; tests construct each dataclass; contract names exactly match doc 04; mypy-style type hints present.

### T02 — Validation  `[x]`
`validation.py` per doc 04 section 3.1 and PRD section 6: `FieldError`, `ValidationError` (collects all errors, message lists them), `parse_ref_string`, `validate_processes`, `validate_paging_input`, `validate_integrated_input`, `processes_from_dicts`. Reject bools, floats, strings that look like numbers in typed fields (JSON ints only), duplicate/invalid/reserved pids, out-of-range values, empty list, unknown algorithm names.
**Accept:** every row of the invalid-input table in doc 07 section 5 raises `ValidationError` with the stated field; multiple errors reported together; `parse_ref_string("7 0,1 ,, 2")` gives `(7,0,1,2)`; `"7 a 1"` error names token `a`.

### T03 — Scheduling  `[x]`
`scheduling.py`: `_fcfs`, `_sjf`, `_priority`, `_round_robin`, shared `_merge_segments` and `_build_result`, registries `SCHEDULERS` and `SCHED_LABELS`, `schedule()`, `compare_scheduling()`. Follow doc 03 sections 1 to 3 exactly, including the RR admit-before-requeue rule and IDLE handling. Calls the validator first.
**Accept:** all `golden["scheduling"]` entries match (timeline, per-process, averages, throughput, utilisation, context switches, total time); input list is never mutated; results identical across repeated calls.

### T04 — Paging  `[x]`
`paging.py`: `_fifo`, `_lru`, `_optimal`, registries `PAGE_REPLACERS` and `PAGE_LABELS`, `simulate_paging()`, `compare_paging()`. Lowest-empty-slot rule, victim slot reuse, Optimal tie-break by earliest load (doc 03 section 4).
**Accept:** all `golden["paging"]` entries match, including the full `steps` stored for `classic20_f3.FIFO` and `short10_f3.Optimal` (frames, fault, slot, victim at every step); `distinct_pages` correct.

### T05 — Analysis  `[x]`
`analysis.py`: `THRASH_THRESHOLD`, `BELADY_STRING`, `frame_sweep`, `is_thrashing`, `belady_demo`, `effective_access_time`.
**Accept:** `golden["thrashing_sweep_classic20"]` matches for all three algorithms and F=1..7; `belady_demo()` returns FIFO faults 9 at 3 frames and 10 at 4 with `anomaly_detected is True`; `effective_access_time(0.0) == 100.0`; `effective_access_time(0.001) == 8099.9` (that is 100 x 0.999 + 8,000,000 x 0.001 = 99.9 + 8000); `is_thrashing` true at 0.5 exactly.

### T06 — Integrated  `[x]`
`integrated.py`: `build_reference_events`, `simulate_integrated`, `compare_integrated` per doc 03 section 5 and doc 04 section 2 (mapping to ints for global mode, per-process local runs, `event_faults`).
**Accept:** every `golden["integrated"]` entry matches (stream order, total faults and per-process faults for FIFO/LRU/Optimal); issuance rule test for `BT=4, refs=[a..f]` (use ints `1..6`) yields unit pages `[1] [2,3] [4] [5,6]`; local mode with `frames < n_processes` raises `ValidationError`; stream length equals the sum of ref lengths.

### T07 — Insights  `[x]`
`insights.py`: one `_rule_*` per ID in doc 03 section 6, `generate_insights`.
**Accept:** on the sample data (all schedulers, all page algos at 3 frames on the short string, global and local integrated at F=6/8) the output contains `SCHED_BEST_WAIT` naming SJF/Priority with 5.25, `SCHED_RR_RESPONSE`, `SCHED_CTX_COST`, `PAGE_BEST`, `INTEG_INTERLEAVE` mentioning 12 and 20 faults for FIFO, `INTEG_LOCAL_NEUTRAL`; `PAGE_BELADY` appears only when the FIFO sweep on `BELADY_STRING` is supplied; every insight has non-empty evidence and a number in its message; no insight on empty input.

### T08 — Exporters, presets, CLI  `[x]`
`exporters.py` (formats in doc 04 section 6), `presets.py`, `cli.py` (doc 04 section 7) using `argparse`.
**Accept:** exported CSV parses back with the `csv` module and totals equal the result; `to_json` round-trips through `json.loads`; CLI `sched --algo all` prints a table with 4 rows; invalid input prints the message to stderr and exits 2; `python -m ossim.cli belady` prints 9 and 10.

### T09 — UI foundation  `[x]`
`app/streamlit_app.py`, `state.py`, `theme.py`, sidebar with presets, editable table, quantum, validation banner, tab skeletons, `dataframe_to_processes`.
**Accept:** `streamlit run` starts; selecting each preset fills the table; entering an invalid burst shows the banner and hides results; `dataframe_to_processes` unit tests pass.

### T10 — Tab 1: CPU scheduling  `[x]`
`components/gantt.py`, `charts.build_compare_bar`, metric cards, per-process table, compare-all mode, CSV/JSON download, raw-data expander (doc 05 section 2).
**Accept:** Sample + RR shows a 12-segment Gantt; compare-all shows 4 Gantts and a grouped bar chart; builder tests in doc 05 section 9 pass.

### T11 — Tab 2: Virtual memory  `[x]`
`components/frames.py`, sweep chart, comparison, Belady panel, thrashing badge, EAT box.
**Accept:** classic string at 3 frames shows 15/12/9; sweeping shows the table in doc 03 section 4.6; Belady panel shows "9 vs 10 anomaly detected"; frame table HTML escapes content and has F and H letters.

### T12 — Tab 3: Integrated  `[x]`
Fault-annotated Gantt, reference strip, per-process bars, compare-schedulers chart with generated caption, local/global handling, per-process frame tables in local mode.
**Accept:** Sample, F=6, LRU, global, compare: FCFS 12 vs RR 19 shown with caption; FIFO shows 12 vs 20; local F=8 shows identical totals and the neutrality note; local with frames below process count shows the specific error.

### T13 — Tab 4: Insights and export  `[x]`
Cards, evidence line, downloads (3 CSV + JSON), report-helper markdown block.
**Accept:** on Sample at least 6 insight cards render; every download button returns non-empty text that parses.

### T14 — UI tests  `[x]`
`tests/test_ui_builders.py` (doc 05 section 9) and `tests/test_ui_smoke.py` with `streamlit.testing.v1.AppTest`: app starts without exception for every preset; changing preset and quantum does not raise; invalid input produces an error element and no chart.
**Accept:** both files green; suite under 10 s.

### T15 — QA and hardening  `[x]`
Implement all of doc 07 not yet covered: property tests, fuzz test (random invalid input never escapes as non-`ValidationError`), traceability table complete, coverage report at or above 90 percent for `ossim/`, `ruff` clean, manual QA script executed once with results pasted into `docs/QA_LOG.md`.
**Accept:** `make check` green; `docs/QA_LOG.md` filled; traceability table in doc 07 section 10 has a test for every MUST.

### T16 — Documentation and report assets  `[x]`
Fill `docs/screenshots/` (doc 05 section 10), update README status, produce `docs/REPORT.md` from the skeleton in doc 08 using real numbers and screenshots, write `docs/LIMITATIONS.md`.
**Accept:** every screenshot name in doc 05 section 10 exists; REPORT.md has no placeholder text; README quick start works on a clean clone.

### T17 — Stretch (only after T15)  `[x]`
In this order: SRTF, preemptive Priority, MRU, LFU, Clock, aging. Each: function, registry line, label, hand-derived test, UI picks it up automatically.
**Accept:** no UI or CLI code edited to add an algorithm (registry only); each new algorithm has at least two tests with hand calculations in comments.

## 4. Kickoff prompts (copy-paste to your agents)

**Agent A (core):**
> You are building the core library of OS SimLab in this repo. First read `AGENTS.md`, then docs 00, 01, 03, 04. Execute tasks T00 through T08 from `docs/06_TASK_BREAKDOWN.md` in order, one commit per task. Tests first, using `tests/fixtures/golden.json` as ground truth. Standard library only in `ossim/`. Do not touch `app/`. When a task's acceptance criteria all pass, tick it. If anything is ambiguous, log your assumption in `docs/DECISIONS.md` and continue.

**Agent B (UI), start after T01 is merged:**
> You are building the Streamlit UI of OS SimLab. Read `AGENTS.md`, then docs 00, 04, 05. Execute T09 through T14 in order. Use only the public API from `ossim/__init__.py`; no algorithm logic in `app/`. Until core tasks land, build against hand-made dataclass instances from `tests/fixtures/golden.json`. Keep every rendering helper a pure function so it can be unit-tested. Do not edit `ossim/`.

**Agent C (tests and QA), start after T03 and T04:**
> You own `tests/`. Read `AGENTS.md`, docs 03 and 07. Implement the test plan in doc 07: golden tests, edge and invalid tables, property tests, fuzz test, CLI tests, coverage gate. Never edit `tests/fixtures/golden.json`. Report any golden mismatch with a hand calculation instead of changing expectations. Then execute T15.

**Single-agent mode (one agent does everything):**
> Read `AGENTS.md` and all docs in `docs/` in numeric order. Build the project by completing tasks T00 to T16 in order, one commit each, following the definition of done. Stop and summarise after each phase: Core (T00-T08), UI (T09-T14), QA and docs (T15-T16).

## 5. Risk register

| Risk | Mitigation |
|---|---|
| Agents implement RR with the wrong requeue order | Golden `RR_CONVENTION_q2` and doc 03 section 3.4 |
| Optimal tie-break differs | Golden full-step trace for `short10_f3.Optimal` |
| Integrated model drifts | Golden stream and fault counts per process |
| UI logic leaks into core or vice versa | AGENTS.md hard rules; builder tests; import check test in doc 07 |
| Student cannot explain generated code | Doc 08 viva playbook; each algorithm is its own small function; code walk-through before submission |
| Streamlit version breaks | Pin the version in `requirements.txt` at T00 after first successful run |
