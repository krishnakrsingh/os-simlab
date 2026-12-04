# 05 — UI Specification (Streamlit + Plotly)

The UI is the "show" part of the project. It must look clean on a projector and tell the story without a lecture. It calls only the public API from doc 04. All pure rendering helpers (HTML builders, figure builders) are **functions returning data or figures** so they can be unit-tested without a browser.

## 1. Page structure

`streamlit run app/streamlit_app.py`, wide layout, title **OS SimLab**, subtitle "CPU scheduling and virtual memory, simulated together".

```
┌──────────────────────────────────────────────────────────────────────────┐
│ OS SimLab                         Preset [Sample ▾]  [Load JSON] [Save]  │
├───────────────┬──────────────────────────────────────────────────────────┤
│ SIDEBAR       │  [ CPU scheduling ][ Virtual memory ][ Integrated ][ Insights ]
│ Processes     │                                                          │
│  editable     │   (active tab content)                                   │
│  table        │                                                          │
│ Quantum  [2]  │                                                          │
│ Frames   [6]  │                                                          │
│ Page algo     │                                                          │
│ Allocation    │                                                          │
│ [Run]         │                                                          │
└───────────────┴──────────────────────────────────────────────────────────┘
```

### Sidebar (shared input)
- **Preset** selectbox (keys from `PRESETS`), loads processes, frames, quantum.
- **Process table** via `st.data_editor` (dynamic rows): columns `pid`, `arrival`, `burst`, `priority`, `refs` (text, such as `1 2 3 1 2`). Rows can be added and deleted.
- **Quantum** number input 1..50. **Frames** slider 1..12 for the Virtual memory tab; Integrated tab has its own frames input (1..64) so the two do not interfere.
- Validation runs on every change. Errors appear in a single red banner at the top of the sidebar with one line per `FieldError` (`P2 · burst: must be an integer between 1 and 100 (got 0)`). When invalid, tabs show "Fix the input to see results" and keep no stale charts.
- JSON load (file uploader) and save (download button) use doc 04 section 5.

All results are computed in memory on each rerun (they are cheap). Do not cache across different inputs.

## 2. Tab 1 — CPU scheduling

```
Algorithm  (•) FCFS ( ) SJF ( ) Priority ( ) Round Robin      [x] Compare all
┌ Gantt (Plotly) ─────────────────────────────────────────────────────────┐
│ P1 ████████████                                                         │
│ P2             ██████                                                   │
│ ...    0   2   4   6   8  ...                                           │
└─────────────────────────────────────────────────────────────────────────┘
[Avg waiting 5.75] [Avg turnaround 11.25] [Avg response 5.75] [CPU 100%] [Context switches 3]
Per-process table (pid, AT, BT, first start, CT, TAT, WT, RT)
── Comparison (when "Compare all") ─────────────────────────────────────────
Grouped bar chart: avg waiting / turnaround / response per algorithm
Summary table: one row per algorithm (all aggregates)
[Download CSV] [Download JSON]
▸ Show raw data
```

**Gantt spec** (`app/components/gantt.py::build_gantt(result, palette) -> plotly.graph_objects.Figure`):
- One horizontal stacked-bar figure: y axis = process ids (input order top to bottom), x axis = time. For each segment add a `go.Bar(orientation="h", x=[duration], base=[start], y=[pid])` with a text label of the pid inside when wide enough, otherwise on hover only.
- Hover: `P3 · start 4 · end 6 · duration 2`.
- IDLE segments drawn on their own row named `IDLE`, light gray with diagonal hatch pattern.
- X axis ticks at every integer if total_time <= 40, otherwise every 5. Axis title "Time units". Bar gap 2 px (small white gaps between segments).
- Colours from the palette in section 7, fixed per **pid** (not per position), so P1 is the same colour in every chart and tab.
- Height `max(220, 56 * rows)` px. Font size 14 or larger.
- Compare-all mode: a vertical stack of small Gantts, one per algorithm, sharing the same x range, each with the algorithm name as a left label.

## 3. Tab 2 — Virtual memory

```
Reference string [ 7 0 1 2 0 3 0 4 2 3 ]   (text input; "Use sample" buttons for classic / belady)
Frames [3]  Algorithm (•) FIFO ( ) LRU ( ) Optimal   [x] Compare all
Frame table (HTML, see below)
[Faults 9] [Hits 1] [Hit ratio 10%] [Fault ratio 90%]  (+ red "Thrashing zone" badge when fault_ratio >= 50%)
Comparison: bar chart faults per algorithm  +  small table
Frame sweep: line chart, x = frames 1..max, y = faults, one line per algorithm, marker on each point,
             dashed horizontal line at "distinct pages" (compulsory misses)
Belady panel: two mini frame-count results side by side (3 frames vs 4 frames, FIFO) with a message
              "Anomaly detected: 9 faults at 3 frames, 10 at 4" or "No anomaly for this string"
EAT:         small box with p, EAT in ns, inputs for memory access ns and fault service ns
```

**Frame table spec** (`app/components/frames.py::build_frame_table_html(result) -> str`, a pure function):
- A grid: first row = reference string, next `F` rows = frame slots, last row = H or F marker.
- Cell for the slot just written on a fault: accent background and bold. Other cells: neutral border.
- Result row: fault cell red-tinted with the letter **F**; hit cell green-tinted with the letter **H** (letters, so colour is never the only signal).
- If a victim was evicted, the cell title (tooltip) says `evicted 7`.
- Empty slots show a light dash.
- Font monospace, cell size at least 36 px. Table scrolls horizontally if the string is longer than about 30 references.
- Escape all text content; never inject user text unescaped into HTML (use numbers only plus `html.escape`).

## 4. Tab 3 — Integrated (the showpiece)

```
Scheduler (•) FCFS ( ) SJF ( ) Priority ( ) RR     Page algo [LRU ▾]    Frames [6]
Allocation (•) Global shared pool  ( ) Local equal split         [x] Compare schedulers

Row 1: Gantt of the chosen scheduler, bars annotated with a red "×N" badge = faults inside that segment
Row 2: Reference-stream strip: each reference a small square with label "P1:3", red border if it faulted
Row 3: Metric cards: Total faults | Fault ratio | per-process faults (small bar chart)
Row 4 (Compare): grouped bar chart, x = scheduler, bars = total faults, split by page algorithm
        Caption (generated): "Global allocation: RR caused 8 more faults than FCFS (+66.7%)."
Row 5: Local-mode note when allocation = local: "Scheduling does not change faults with local frames." and the unused-frames note if frames % n != 0.
```
Rules:
- In global mode, display page labels from `page_labels` (`P2:5`), not the internal ints.
- In local mode, show one frame table per process inside an `st.expander` (re-use the frame table builder with that process's `local_results[pid]`).
- If any process has empty refs, show the validation message and do not simulate.
- The "Compare schedulers" chart is the headline demo; make it large.

## 5. Tab 4 — Insights and export

- A list of insight cards from `generate_insights` using everything computed on the other tabs for the current input (run comparisons with defaults: all schedulers, all page algorithms at current frames, FIFO sweep, integrated global and local).
- Card layout: severity icon, bold title, message, small grey line "Evidence: avg_waiting_SJF=5.25, avg_waiting_RR=9.75".
- Export buttons: schedule CSV, paging CSV, integrated CSV, everything as one JSON. Use `st.download_button` with strings from `exporters`.
- "Report helper" expander: a ready-to-copy markdown block of the key tables (agent may generate from the same data) for pasting into the report.

## 6. Interaction and state

- `st.session_state` keys: `processes_df`, `quantum`, `frames_vm`, `frames_int`, `ref_text`, `preset`. Changing preset overwrites them.
- Text-to-model conversion (`app/state.py`): DataFrame rows to `Process` using `parse_ref_string`; rows that are completely empty are dropped. Any `ValidationError` is shown, not raised.
- No `st.experimental_*` APIs; pin a stable Streamlit release in requirements if needed.
- Everything works with no network.

## 7. Visual design

- Light theme, white background, dark text. Optional dark mode is not required.
- Categorical palette, assigned to pids by input order (first 8, then repeat with a lighter shade for 9 to 12):

| Slot | Hex |
|---|---|
| 1 | `#2a78d6` |
| 2 | `#eb6834` |
| 3 | `#1baf7a` |
| 4 | `#6250d6` |
| 5 | `#eda100` |
| 6 | `#e87ba4` |
| 7 | `#008300` |
| 8 | `#e34948` |

- IDLE: `#b4b2a9` with hatch. Fault: red text/border `#d03b3b`. Hit: green `#0ca30c`. Accent highlight: `#2a78d6` at 12 percent opacity.
- Charts: gridlines light gray, no vertical gridlines on time axes, bar thickness at most 24 px for bar charts, chart text at least 13 px, legend only when more than one series.
- Gantt and bar labels must be readable at 1280 px width and on a projector.
- Use plain language, sentence case, no emoji in UI text, verbs on buttons ("Run comparison", "Download CSV").

## 8. Empty, loading and error states

| State | Behaviour |
|---|---|
| No processes | Tabs show "Add at least one process in the sidebar." |
| Invalid input | Red banner listing every error; results hidden |
| Reference string empty on tab 2 | "Enter a reference string, for example 7 0 1 2 0 3." |
| Integrated with local allocation and frames < processes | "Local allocation needs at least one frame per process (you have F frames for N processes)." |
| Unexpected exception | `st.error("Something went wrong. Details are in the expander.")` + traceback in an expander; app keeps running |

## 9. Testable builders (required, for `tests/test_ui_builders.py`)

| Function | Returns | Tests assert |
|---|---|---|
| `build_gantt(result, palette)` | Plotly Figure | number of bar traces equals number of segments; IDLE row present when the timeline has IDLE; x max equals total_time |
| `build_frame_table_html(result)` | str | contains exactly `faults` letters F and `hits` letters H; contains `evicted` tooltip when victims exist; escapes input |
| `build_compare_bar(results)` | Figure | one trace per metric, one x per algorithm |
| `build_sweep_chart(sweeps, distinct_pages)` | Figure | one line per algorithm, x = frame counts |
| `build_fault_strip_html(integrated)` | str | one cell per event; cells for faults carry the fault class |
| `dataframe_to_processes(df)` | tuple[Process,...] or raises `ValidationError` | blank rows dropped, bad types reported |

## 10. Screenshots required for the report

Capture at 1280 px width and store in `docs/screenshots/` with these names: `01_sched_gantt_rr.png`, `02_sched_compare.png`, `03_vm_frame_table.png`, `04_vm_sweep.png`, `05_vm_belady.png`, `06_integrated_global_rr.png`, `07_integrated_compare.png`, `08_insights.png`, `09_validation_error.png`.
