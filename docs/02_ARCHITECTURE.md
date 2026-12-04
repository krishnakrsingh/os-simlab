# 02 — Architecture

## 1. Principles

1. **Core is a pure library.** `ossim/` takes plain data in and returns frozen dataclasses out. No I/O, no printing, no globals, no third-party imports.
2. **One algorithm, one small function.** Algorithms are registered in dicts. Adding one is a 10-line change (this is what the viva will test).
3. **UI and CLI are thin.** They parse input, call the public API, and render. They contain no algorithm logic.
4. **Determinism everywhere.** Tie-break rules are explicit (doc 03). Output never depends on dict ordering or hash seeds.
5. **Integers for time.** Abstract time units; averages computed at the end and rounded once.

## 2. Layers

```
┌─────────────────────────────────────────────────────────────┐
│  app/streamlit_app.py   (UI)        ossim/cli.py   (CLI)     │
│  tabs, charts, tables, export       argparse, text tables    │
└───────────────┬──────────────────────────────┬───────────────┘
                │ calls public API only        │
┌───────────────▼──────────────────────────────▼───────────────┐
│  ossim/__init__.py   public API (re-exports, see doc 04)      │
├──────────────────────────────────────────────────────────────┤
│  insights.py      rule engine: numbers in, findings out       │
│  integrated.py    schedule -> reference stream -> paging      │
│  analysis.py      frame sweep, Belady demo, EAT, comparisons  │
├──────────────────────────────────────────────────────────────┤
│  scheduling.py    FCFS, SJF, Priority, RR (+ registry)        │
│  paging.py        FIFO, LRU, Optimal (+ registry)             │
├──────────────────────────────────────────────────────────────┤
│  models.py        frozen dataclasses, enums/literals          │
│  validation.py    ValidationError, validators, text parsers   │
│  presets.py       sample datasets (constants)                 │
│  exporters.py     results -> CSV text / JSON text             │
└──────────────────────────────────────────────────────────────┘
```

Dependency rule: arrows only point **downward**. `scheduling.py` and `paging.py` never import each other. `integrated.py` imports both. Nothing in `ossim/` imports `app/`.

## 3. Repository layout (target)

```
os-capstone/
├── README.md  AGENTS.md  CLAUDE.md  Makefile  requirements.txt  pyproject.toml
├── docs/                     (these documents, plus DECISIONS.md, screenshots/)
├── examples/sample_processes.json
├── ossim/
│   ├── __init__.py           public API re-exports + __version__
│   ├── models.py
│   ├── validation.py
│   ├── presets.py
│   ├── scheduling.py
│   ├── paging.py
│   ├── analysis.py
│   ├── integrated.py
│   ├── insights.py
│   ├── exporters.py
│   └── cli.py
├── app/
│   ├── streamlit_app.py      entry point, page layout, tabs
│   ├── state.py              session-state helpers, input parsing to models
│   ├── theme.py              palette and chart defaults
│   └── components/
│       ├── gantt.py          Plotly Gantt figure builder
│       ├── frames.py         HTML frame-table builder (pure function + render)
│       ├── charts.py         comparison bars, sweep line, fault timeline
│       └── tables.py         metric tables, insight cards
└── tests/
    ├── fixtures/golden.json  (provided, do not edit)
    ├── test_validation.py  test_scheduling.py  test_paging.py
    ├── test_analysis.py    test_integrated.py  test_insights.py
    ├── test_exporters.py   test_cli.py         test_properties.py
    ├── test_ui_smoke.py    test_ui_builders.py
    └── conftest.py           loads golden.json, helper factories
```

## 4. Module responsibilities

| Module | Owns | Must not |
|---|---|---|
| `models.py` | `Process`, `Segment`, `ProcessMetrics`, `ScheduleResult`, `FrameStep`, `PagingResult`, `RefEvent`, `IntegratedResult`, `Insight`, type aliases | contain logic beyond trivial properties |
| `validation.py` | `ValidationError`, `validate_processes`, `validate_paging_input`, `validate_integrated_input`, `parse_ref_string` | print or touch UI |
| `scheduling.py` | `SCHEDULERS`, `schedule()`, `compare_scheduling()`, one `_name` function per algorithm, `_build_result()` metrics helper | know about paging |
| `paging.py` | `PAGE_REPLACERS`, `simulate_paging()`, `compare_paging()`, one `_name` function per algorithm | know about processes or scheduling |
| `analysis.py` | `frame_sweep()`, `belady_demo()`, `effective_access_time()`, `BELADY_STRING` | recompute algorithms; it **calls** `simulate_paging` |
| `integrated.py` | `build_reference_events()`, `simulate_integrated()`, `compare_integrated()` | reimplement scheduling or paging |
| `insights.py` | `generate_insights()` and one `_rule_*` function per rule | return generic text without evidence numbers |
| `exporters.py` | `schedule_to_csv`, `paging_to_csv`, `integrated_to_csv`, `to_json` | write files (returns strings; the caller writes) |
| `cli.py` | argparse commands, text tables, exit codes | contain algorithms |
| `app/*` | Rendering only | import anything except `ossim` public API, pandas, plotly, streamlit |

## 5. Data flow

```
 user input (table / JSON / text)
        │ parse + validate
        ▼
  list[Process]  ──────────────►  schedule(procs, algo, q) ──► ScheduleResult
        │                                   │ timeline
        │                                   ▼
        │                         build_reference_events(timeline, procs)
        │                                   │ list[RefEvent]
        │                                   ▼
        └────────────────────────► simulate_integrated(...) ──► IntegratedResult
                                            │ calls simulate_paging per policy
 refs + frames ──► simulate_paging(refs, frames, algo) ──► PagingResult
        │
        ├──► frame_sweep / belady_demo / effective_access_time
        ▼
  generate_insights(schedule_results, paging_results, integrated_results, sweeps) ──► list[Insight]
        ▼
  UI renders  /  exporters.to_csv, to_json
```

## 6. Technology choices

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.10+ | Course language, readable, dataclasses |
| Core deps | None (stdlib) | Easy to explain, easy to test, runs anywhere |
| UI | Streamlit | One-file apps, fast iteration for agents, projector friendly |
| Charts | Plotly (`graph_objects`) | Interactive Gantt via stacked horizontal bars, hover details, PNG export |
| Tables | pandas DataFrame + Streamlit `st.dataframe` / `st.data_editor` | Editable process table |
| Tests | pytest, pytest-cov, optional `hypothesis` | Golden + property tests |
| Lint | ruff | One tool, fast |
| UI tests | `streamlit.testing.v1.AppTest` | Headless smoke tests |

## 7. Error handling strategy

- All user-facing input goes through `validation.py`. Validators **collect** every problem and raise one `ValidationError` holding a list of `FieldError(field, message)`.
- The core functions **call the validator themselves** (public functions are safe to call directly), so the CLI, UI and tests all get the same behaviour.
- Internal invariants (impossible states) use `assert` with a message; they must never be reachable from user input.
- UI catches `ValidationError` only, shows messages next to inputs or in one `st.error` banner, and keeps the previous valid result visible.
- CLI prints errors to stderr and exits with code 2 (usage/validation) or 1 (unexpected).

## 8. Extensibility contract (for the viva)

To add a scheduling algorithm:
1. Write `_srtf(processes, quantum) -> list[Segment]` in `scheduling.py` returning the **raw timeline** (the shared `_build_result` computes all metrics).
2. Add `"SRTF": _srtf` to `SCHEDULERS` and add the display name to `SCHED_LABELS`.
3. Add a golden-style test. The UI and CLI pick it up automatically from the registry.

To add a page replacement algorithm:
1. Write `_mru(refs, frames) -> list[FrameStep]` in `paging.py`.
2. Add `"MRU": _mru` to `PAGE_REPLACERS`.
3. Add a test. Totals, charts, sweeps and insights work automatically.

The registries are the **only** place algorithm names are enumerated; UI and CLI must read from them.

## 9. Performance and limits

Limits in PRD section 6 keep every simulation under a few thousand steps. Optimal's "next use" lookup is O(n) per eviction, which is fine at these sizes (n at most 200 standalone, at most 12 x 200 = 2400 in integrated mode). Do **not** optimise prematurely; clarity beats speed here.

## 10. Logging and observability

None in the core. The CLI has `--verbose` that prints step tables. The UI has an "Show raw data" expander on each tab that displays the result dataclass as JSON for debugging and for the viva.
