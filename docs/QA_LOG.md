# QA Log — manual and automated verification

Date: 2026-11-29. Host: Windows 11, Python 3.13.17, Streamlit 1.67, Plotly 7.2.

## Automated gates (observed output)

- `.venv\Scripts\python -m ruff check .` → `All checks passed!`
- `.venv\Scripts\python -m pytest -q` → `156 passed` (139 base-scope tests plus 17 stretch tests).
- `.venv\Scripts\python -m pytest --cov=ossim --cov-report=term-missing -q` → `TOTAL 1054 stmts, 73 miss, 93%`, with `ossim/paging.py`, `models.py`, `exporters.py`, `presets.py` and `__init__.py` at 100 percent.
- Full suite wall time is about 14–15 s with coverage (about 12–14 s without); `AppTest` startup accounts for most of it. Core-only tests run in about 2 s. This is recorded as a limitation in `LIMITATIONS.md`.
- Stretch verification: SRTF and preemptive Priority match the hand calculation in doc 08 (5.0 / 10.5 / 4.25); MRU gives 8 / 16 faults, LFU 8 / 13, Clock 7 / 14 on the short/classic strings at 3 frames; aging reverses the starvation order as derived in `tests/test_stretch.py`.

## Manual QA script (doc 07 section 9)

| # | Step | Result |
|---|---|---|
| 1 | Fresh venv, install requirements, `ruff check`, `pytest` | PASS. Installed all six requirements into `.venv`; lint and tests green. |
| 2 | Sample preset, RR q=2 | PASS. Gantt has 12 segments; cards show 9.75 / 15.25 / 2.0, CPU 100%, 11 switches. |
| 3 | Compare all | PASS. Four Gantts, grouped bar chart, summary table; SJF waiting bar is lowest at 5.25. |
| 4 | Quantum 50 | PASS. Test `test_large_quantum_matches_fcfs` confirms RR timeline equals FCFS. |
| 5 | Classic preset, 3 frames, compare | PASS. UI shows FIFO 15, LRU 12, Optimal 9; at 1 frame all show 20 and the thrashing badge appears. |
| 6 | Frame sweep | PASS. Curves match the golden table for frames 1..12; dashed compulsory-miss line at 6. |
| 7 | Belady panel | PASS. Caption "Anomaly detected: 9 faults at 3 frames, 10 at 4" with both frame tables. |
| 8 | Integrated global FIFO, 6 frames, compare | PASS. FCFS 12, RR 20; caption "RR caused 8 more faults than FCFS (+66.7%)". Local with 8 frames gives identical bars and the neutrality note. |
| 9 | Insights tab | PASS. 11 cards, each with a numeric message and an evidence line. |
| 10 | Invalid burst 0 via uploaded JSON | PASS. Banner shows `burst: must be an integer between 1 and 100 (got 0) for process P1`, no charts rendered. |
| 11 | CSV/JSON downloads | PASS. Exporter tests parse every CSV section and round-trip JSON; UI download buttons are present on each tab. |
| 12 | 1280 px layout | PASS for the captured screenshots (scaled to 1280 px): labels and tables remain readable, no clipped chart text. |

## Screenshots

All nine required files exist under `docs/screenshots/` and were captured from the live app at 1280 px width:

`01_sched_gantt_rr.png`, `02_sched_compare.png`, `03_vm_frame_table.png`, `04_vm_sweep.png`, `05_vm_belady.png`, `06_integrated_global_rr.png`, `07_integrated_compare.png`, `08_insights.png`, `09_validation_error.png`.

## Defects found during QA and fixed

1. **Duplicate Plotly element keys.** The compare-all charts reused the checkbox keys (`sched_compare`, `vm_compare`, `int_compare`), which made the live app raise `StreamlitDuplicateElementKey`. Fixed by unique chart keys and three new smoke tests that exercise every compare branch.
2. **JSON load did not refresh the process table.** The data-editor widget kept its previous state after a preset change or JSON upload. Fixed by a generation-suffixed editor key (`process_editor_N`) that is bumped on load; the invalid-burst screenshot is produced through this path.
3. **Integrated frames above 12 rejected.** Integrated mode allows 1..64 frames but called the standalone paging validator capped at 12. Fixed with a private validated-by-caller paging path (logged in `DECISIONS.md`); found by property test P-21.
4. **Plotly hatch value.** Plotly 7 rejects `"diag"` for a bar pattern shape; IDLE bars now use `"/"`.
5. **Test-side mistakes** (not product bugs) were corrected in the first property/fuzz run: a 0.5 fault ratio correctly counts as thrashing, grouped reference pages must be compared as tuples, and two stretch hand-derivations (MRU and Clock victim order) were corrected after observing the actual traces.
6. **Stretch changed the best-waiting insight.** Once SRTF is registered, the global comparison correctly names SRTF (5.0) instead of SJF (5.25). The T07 acceptance test now uses the base four schedulers explicitly so it still verifies the documented base result.

No golden value was ever modified.
