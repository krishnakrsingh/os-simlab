# AGENTS.md — rules for any coding agent working on this repo

You are building **OS SimLab**, a university OS capstone. A human will defend it in a viva and will be asked to modify it live, so **code must be simple, readable and easy to explain**. Cleverness is a defect here.

## Read before writing any code
1. `docs/00_CONTEXT_AND_GOALS.md`
2. `docs/01_PRD.md`
3. `docs/03_ALGORITHM_SPECS.md` (the source of truth for behaviour)
4. `docs/04_DATA_MODELS_AND_API.md` (the frozen contract: names and signatures)
5. The task you were assigned in `docs/06_TASK_BREAKDOWN.md`

If two docs disagree, `03_ALGORITHM_SPECS.md` wins for behaviour and `04_DATA_MODELS_AND_API.md` wins for names and signatures. If something is missing or ambiguous, **write your assumption in `docs/DECISIONS.md` (append only) and continue**; do not silently invent behaviour.

## Hard rules
- **Core (`ossim/`) uses the Python standard library only.** No numpy, pandas, or third-party imports in the core. UI and tests may use Streamlit, Plotly, pandas, pytest.
- **Core functions are pure and deterministic.** No global state, no printing, no file access, no randomness (if randomness is ever needed for a generator, take an explicit `seed`).
- **No UI code in the core. No algorithm code in the UI.** The UI only calls the public functions in `ossim/__init__.py`.
- Use the dataclasses and function names in `docs/04_DATA_MODELS_AND_API.md` exactly. Do not rename, reorder positional args, or add required parameters.
- Type hints on every function. A one-line docstring on every public function stating what it does and which OS concept it models.
- Each algorithm lives in **its own small, clearly named function** (for example `_fcfs`, `_sjf`, `_priority`, `_round_robin`, `_fifo`, `_lru`, `_optimal`). Examiners will ask for a live change; a developer must be able to find and edit one algorithm in under a minute.
- Algorithms are registered in a dict (`SCHEDULERS`, `PAGE_REPLACERS`) so a new algorithm is added with one function and one registry line.
- Reject bad input with `ValidationError` (see doc 04). Never let a raw `KeyError`, `ZeroDivisionError` or `IndexError` reach the user.
- Never edit `tests/fixtures/golden.json` to make a test pass. If you believe a golden value is wrong, stop, explain with a hand calculation in `docs/DECISIONS.md`, and flag it for the human.

## Workflow for every task
1. Write or extend tests first (they should fail).
2. Implement until they pass.
3. Run `make check` (lint + tests). It must be green.
4. Keep diffs small. One task = one commit. Commit message: `T05: implement LRU and Optimal page replacement`.
5. Tick the task in `docs/06_TASK_BREAKDOWN.md` (change `[ ]` to `[x]`) only when its acceptance criteria all pass.

## Definition of done (every task)
- All acceptance criteria in the task pass.
- Tests added, and `pytest` is green with core coverage at or above 90 percent.
- No lint errors (`ruff check .`).
- Public behaviour matches `docs/03_ALGORITHM_SPECS.md` including tie-breaks.
- No TODOs left in code you wrote, unless logged in `docs/DECISIONS.md`.

## Commands
```
make install   # create venv and install requirements
make test      # pytest -q
make cov       # pytest with coverage report
make lint      # ruff check .
make check     # lint + test
make run       # streamlit run app/streamlit_app.py
```

## Multiple agents working in parallel
Lanes are defined in `docs/06_TASK_BREAKDOWN.md`. Lane A owns `ossim/`, Lane B owns `app/`, Lane C owns `tests/`. Do not edit files outside your lane without writing the reason in `docs/DECISIONS.md`. The contract in doc 04 is frozen after task T01; changes need human approval.
