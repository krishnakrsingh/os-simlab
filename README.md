# OS SimLab — Integrated CPU Scheduling and Virtual Memory Simulator

Operating Systems capstone (B.Tech CSE). Project #19 from the capstone idea list.

OS SimLab takes a set of processes (arrival time, burst time, priority, page references) and shows, visually and with numbers:

1. **CPU scheduling**: FCFS, SJF, Priority, Round Robin, with Gantt charts and waiting, turnaround, response time.
2. **Virtual memory**: FIFO, LRU, Optimal page replacement, with frame tables, page faults, hit ratio, thrashing and Belady's anomaly.
3. **Integration** (the part that makes it a capstone): the CPU schedule decides the *order* in which processes issue page references, so the scheduling algorithm changes the number of page faults when memory is shared. The tool measures that effect.
4. **Insights**: rule-based findings computed from the measured numbers, never generic text.

## Start here (humans and coding agents)

Read in this order:

| # | File | What it gives you |
|---|------|-------------------|
| 1 | `AGENTS.md` | Rules for coding agents. Read first. |
| 2 | `docs/00_CONTEXT_AND_GOALS.md` | Why this project exists, goal, rubric mapping |
| 3 | `docs/01_PRD.md` | Every requirement with an ID |
| 4 | `docs/02_ARCHITECTURE.md` | Folder layout, modules, data flow |
| 5 | `docs/03_ALGORITHM_SPECS.md` | Exact algorithm rules, tie-breaks, worked examples with expected numbers |
| 6 | `docs/04_DATA_MODELS_AND_API.md` | Dataclasses, function signatures, JSON and CSV formats, CLI |
| 7 | `docs/05_UI_SPEC.md` | Screens, wireframes, chart specs |
| 8 | `docs/06_TASK_BREAKDOWN.md` | Ordered build tasks with acceptance criteria and agent prompts |
| 9 | `docs/07_TEST_PLAN.md` | Test strategy, expected values, edge cases, manual QA script |
| 10 | `docs/08_VIVA_AND_SUBMISSION.md` | Report skeleton, demo script, viva Q and A, live-modification playbook |

Golden test data (computed and hand-verified): `tests/fixtures/golden.json`.
Example input: `examples/sample_processes.json`.

## Stack

Python 3.10+, standard library only in the core (`ossim/`), Streamlit + Plotly for the UI, pytest for tests.

## Quick start (after the build is done)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
make test          # runs the full test suite
make run           # starts the web UI
python -m ossim.cli sched --input examples/sample_processes.json --algo rr --quantum 2
```

## Status

Complete. Base scope T00–T16 and stretch T17 are done. 156 tests pass, `ruff check .` is clean and core coverage is 93 percent. `make check` (or `.\make.ps1 check` on Windows) verifies everything. Report: `docs/REPORT.md`; QA evidence and screenshots: `docs/QA_LOG.md` and `docs/screenshots/`.
