"""OS SimLab web UI: four tabs that only call the public ossim API."""

import json

import pandas as pd
import streamlit as st

import ossim as oss
from app.components.charts import (
    build_compare_bar,
    build_fault_strip_html,
    build_integrated_compare_bar,
    build_paging_compare_bar,
    build_per_process_bar,
    build_sweep_chart,
)
from app.components.frames import build_frame_table_html
from app.components.gantt import build_gantt
from app.components.tables import insight_cards_html, metric_table_html
from app.state import dataframe_to_processes, processes_to_rows
from app.theme import PALETTE

COLUMNS = ["pid", "arrival", "burst", "priority", "refs"]
PRESET_NAMES = list(oss.PRESETS)


def _init_state() -> None:
    """Seed session state from the Sample preset on first run."""
    preset = oss.PRESETS["sample"]
    defaults = {
        "preset": "sample",
        "process_rows": processes_to_rows(preset["processes"]),
        "editor_generation": 0,
        "quantum": preset["quantum"],
        "frames_vm": preset["frames"],
        "frames_int": 6,
        "ref_text": " ".join(str(ref) for ref in preset["refs"]),
        "sched_algo": "FCFS",
        "page_algo": "FIFO",
        "int_sched": "FCFS",
        "int_page": "FIFO",
        "allocation": "global",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _apply_preset(name: str) -> None:
    """Overwrite shared inputs with the selected preset."""
    preset = oss.PRESETS[name]
    st.session_state["process_rows"] = processes_to_rows(preset["processes"])
    st.session_state["editor_generation"] += 1
    st.session_state["quantum"] = preset["quantum"]
    st.session_state["frames_vm"] = preset["frames"]
    st.session_state["frames_int"] = preset["frames"]
    st.session_state["ref_text"] = " ".join(str(ref) for ref in preset["refs"])


def _show_errors(errors: list) -> None:
    """Display every field error in the main area and the sidebar."""
    st.error("Fix the input to see results:")
    for error in errors:
        st.error(f"{error.field}: {error.message}")
        st.sidebar.error(f"{error.field}: {error.message}")


def _metric_cards(*pairs: tuple[str, object]) -> None:
    """Render labelled metric cards in equal columns."""
    columns = st.columns(len(pairs))
    for column, (label, value) in zip(columns, pairs):
        column.metric(label, value)


def _tab_scheduling(processes: tuple, quantum: int) -> None:
    """Render Gantt charts, metrics and comparisons for CPU scheduling."""
    algorithm = st.radio(
        "Algorithm",
        list(oss.SCHEDULERS),
        key="sched_algo",
        horizontal=True,
        format_func=lambda name: oss.SCHED_LABELS[name],
    )
    compare = st.checkbox("Compare all", key="sched_compare")
    if compare:
        results = oss.compare_scheduling(processes, quantum)
        for name, result in results.items():
            st.caption(oss.SCHED_LABELS.get(name, name))
            st.plotly_chart(build_gantt(result, PALETTE), key=f"sched_gantt_{name}")
        st.plotly_chart(build_compare_bar(results), key="sched_compare_chart")
        st.markdown(metric_table_html(results), unsafe_allow_html=True)
        chosen = results.get(algorithm, next(iter(results.values())))
    else:
        chosen = oss.schedule(processes, algorithm, quantum)
        st.plotly_chart(build_gantt(chosen, PALETTE), key="sched_gantt")

    _metric_cards(
        ("Avg waiting", chosen.avg_waiting),
        ("Avg turnaround", chosen.avg_turnaround),
        ("Avg response", chosen.avg_response),
        ("CPU utilisation", f"{chosen.cpu_utilization}%"),
        ("Context switches", chosen.context_switches),
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "pid": item.pid,
                    "arrival": item.arrival,
                    "burst": item.burst,
                    "first_start": item.first_start,
                    "completion": item.completion,
                    "turnaround": item.turnaround,
                    "waiting": item.waiting,
                    "response": item.response,
                }
                for item in chosen.per_process
            ]
        ),
        hide_index=True,
    )
    col_csv, col_json = st.columns(2)
    col_csv.download_button("Download CSV", oss.schedule_to_csv(chosen), file_name="schedule.csv")
    col_json.download_button("Download JSON", oss.to_json(chosen), file_name="schedule.json")
    with st.expander("Show raw data"):
        st.code(oss.to_json(chosen))


def _tab_paging(frames: int) -> None:
    """Render frame tables, sweeps, Belady and EAT for standalone paging."""
    text = st.text_input("Reference string", key="ref_text")
    try:
        refs = oss.parse_ref_string(text)
    except oss.ValidationError as exc:
        _show_errors(exc.errors)
        return
    if not refs:
        st.info("Enter a reference string, for example 7 0 1 2 0 3.")
        return
    algorithm = st.radio(
        "Algorithm",
        list(oss.PAGE_REPLACERS),
        key="page_algo",
        horizontal=True,
        format_func=lambda name: oss.PAGE_LABELS[name],
    )
    compare = st.checkbox("Compare all", key="vm_compare")
    if compare:
        results = oss.compare_paging(refs, frames)
        chosen = results[algorithm]
        st.plotly_chart(build_paging_compare_bar(results), key="vm_compare_chart")
    else:
        chosen = oss.simulate_paging(refs, frames, algorithm)

    st.markdown(build_frame_table_html(chosen), unsafe_allow_html=True)
    _metric_cards(
        ("Faults", chosen.faults),
        ("Hits", chosen.hits),
        ("Hit ratio", f"{chosen.hit_ratio:.0%}"),
        ("Fault ratio", f"{chosen.fault_ratio:.0%}"),
        ("Distinct pages", chosen.distinct_pages),
    )
    if oss.is_thrashing(chosen):
        st.warning("Thrashing zone: fault ratio is at or above the 50 percent teaching threshold.")

    sweeps = {name: oss.frame_sweep(refs, name, 12) for name in oss.PAGE_REPLACERS}
    st.plotly_chart(build_sweep_chart(sweeps, chosen.distinct_pages), key="vm_sweep")

    demo = oss.belady_demo()
    if demo["anomaly_detected"]:
        st.caption(
            f"Anomaly detected: {demo['low'].faults} faults at {demo['low'].frames} frames, "
            f"{demo['high'].faults} at {demo['high'].frames}."
        )
    else:
        st.caption("No anomaly for this string.")
    st.markdown(build_frame_table_html(demo["low"]), unsafe_allow_html=True)
    st.markdown(build_frame_table_html(demo["high"]), unsafe_allow_html=True)

    mem_access, fault_service = st.columns(2)
    ma = mem_access.number_input("Memory access (ns)", 0.0, 1e9, 100.0)
    pft = fault_service.number_input("Fault service (ns)", 0.0, 1e12, 8_000_000.0)
    st.caption(
        f"Effective access time: {oss.effective_access_time(chosen.fault_ratio, ma, pft):.2f} ns"
    )

    col_csv, col_json = st.columns(2)
    col_csv.download_button("Download CSV", oss.paging_to_csv(chosen), file_name="paging.csv")
    col_json.download_button("Download JSON", oss.to_json(chosen), file_name="paging.json")
    with st.expander("Show raw data"):
        st.code(oss.to_json(chosen))


def _integrated_caption(results: dict, chosen: oss.IntegratedResult) -> str:
    """Build a caption from measured totals, never from generic text."""
    if chosen.allocation == "local":
        return (
            "Scheduling does not change faults with local frames: "
            f"every scheduler has {chosen.total_faults} total faults."
        )
    high_name, high = max(results.items(), key=lambda item: item[1].total_faults)
    low_name, low = min(results.items(), key=lambda item: item[1].total_faults)
    if high.total_faults == low.total_faults:
        return f"All schedulers have {high.total_faults} faults with global frames."
    percent = round((high.total_faults - low.total_faults) / low.total_faults * 100, 1)
    return (
        f"Global allocation: {high_name} caused {high.total_faults - low.total_faults} "
        f"more faults than {low_name} (+{percent}%)."
    )


def _tab_integrated(processes: tuple, quantum: int) -> None:
    """Render the showpiece: schedule-driven reference streams and fault counts."""
    scheduler = st.radio(
        "Scheduler",
        list(oss.SCHEDULERS),
        key="int_sched",
        horizontal=True,
        format_func=lambda name: oss.SCHED_LABELS[name],
    )
    page_algorithm = st.selectbox(
        "Page algorithm",
        list(oss.PAGE_REPLACERS),
        key="int_page",
        format_func=lambda name: oss.PAGE_LABELS[name],
    )
    frames = st.number_input("Frames", 1, 64, key="frames_int")
    allocation = st.radio("Allocation", ["global", "local"], key="allocation", horizontal=True)
    compare = st.checkbox("Compare schedulers", key="int_compare", value=True)

    try:
        if compare:
            results = oss.compare_integrated(processes, frames, allocation, page_algorithm, quantum)
            chosen = results.get(scheduler, next(iter(results.values())))
            st.plotly_chart(build_integrated_compare_bar(results), key="int_compare_chart")
            st.caption(_integrated_caption(results, chosen))
        else:
            chosen = oss.simulate_integrated(
                processes, scheduler, page_algorithm, frames, allocation, quantum
            )
    except oss.ValidationError as exc:
        _show_errors(exc.errors)
        return

    st.plotly_chart(build_gantt(chosen.schedule, PALETTE), key="int_gantt")
    st.caption("Reference stream (red border means the reference faulted):")
    st.markdown(build_fault_strip_html(chosen), unsafe_allow_html=True)
    _metric_cards(
        ("Total faults", chosen.total_faults),
        ("Fault ratio", f"{chosen.fault_ratio:.0%}"),
        ("References", chosen.total_refs),
        ("Frames", chosen.frames),
    )
    st.plotly_chart(build_per_process_bar(chosen), key="int_per_process")

    if allocation == "local":
        st.info("Scheduling does not change faults with local frames.")
        n = len(processes)
        if chosen.frames % n:
            st.caption(f"One frame is unused: {chosen.frames} frames split between {n} processes.")
        for pid, result in chosen.local_results.items():
            with st.expander(f"Frame table for {pid}"):
                st.markdown(build_frame_table_html(result), unsafe_allow_html=True)

    col_csv, col_json = st.columns(2)
    col_csv.download_button(
        "Download CSV", oss.integrated_to_csv(chosen), file_name="integrated.csv"
    )
    col_json.download_button("Download JSON", oss.to_json(chosen), file_name="integrated.json")
    with st.expander("Show raw data"):
        st.code(oss.to_json(chosen))


def _tab_insights(processes: tuple, quantum: int) -> None:
    """Render measurement-backed insight cards, exports and a report helper."""
    try:
        refs = oss.parse_ref_string(st.session_state["ref_text"])
        schedules = oss.compare_scheduling(processes, quantum)
        paging = oss.compare_paging(refs, 3)
        sweeps = {"FIFO": oss.frame_sweep(oss.BELADY_STRING, "FIFO", 4)}
        integrated = {
            **{
                f"global_{name}": result
                for name, result in oss.compare_integrated(
                    processes, 6, "global", "FIFO", quantum
                ).items()
            },
            **{
                f"local_{name}": result
                for name, result in oss.compare_integrated(
                    processes, 8, "local", "FIFO", quantum
                ).items()
            },
        }
    except oss.ValidationError as exc:
        _show_errors(exc.errors)
        return

    findings = oss.generate_insights(
        schedules=schedules, paging=paging, sweeps=sweeps, integrated=integrated
    )
    st.caption(f"{len(findings)} findings computed from the current numbers.")
    st.markdown(insight_cards_html(findings), unsafe_allow_html=True)

    col_csv, col_json = st.columns(2)
    col_csv.download_button(
        "Schedule CSV", oss.schedule_to_csv(schedules["FCFS"]), file_name="schedule.csv"
    )
    col_json.download_button("Everything JSON", oss.to_json(schedules), file_name="all.json")
    with st.expander("Report helper"):
        lines = ["| Algorithm | Avg waiting | Avg turnaround | Avg response |", "|---|---|---|---|"]
        for name, result in schedules.items():
            lines.append(
                f"| {name} | {result.avg_waiting} | "
                f"{result.avg_turnaround} | {result.avg_response} |"
            )
        st.code("\n".join(lines), language="markdown")


def _load_uploaded_json(uploaded) -> None:
    """Apply an uploaded input file to shared session state."""
    try:
        data = json.loads(uploaded.getvalue())
        if not isinstance(data, dict):
            raise oss.ValidationError([oss.FieldError("input", "must be a JSON object")])
        rows = data.get("processes", [])
        if not isinstance(rows, list):
            raise oss.ValidationError([oss.FieldError("processes", "must be a list")])
        st.session_state["process_rows"] = [
            {
                "pid": row.get("pid", ""),
                "arrival": row.get("arrival", 0),
                "burst": row.get("burst", 0),
                "priority": row.get("priority", 0),
                "refs": " ".join(str(ref) for ref in row.get("refs", [])),
            }
            for row in rows
            if isinstance(row, dict)
        ]
        st.session_state["editor_generation"] += 1
        config = data.get("config", {})
        if isinstance(config, dict):
            if "quantum" in config:
                st.session_state["quantum"] = config["quantum"]
            if "frames" in config:
                st.session_state["frames_vm"] = config["frames"]
                st.session_state["frames_int"] = config["frames"]
    except (json.JSONDecodeError, oss.ValidationError, AttributeError) as exc:
        st.sidebar.error(f"Could not load JSON: {exc}")


def main() -> None:
    """Lay out the sidebar, validation banner and four result tabs."""
    st.set_page_config(page_title="OS SimLab", layout="wide")
    st.title("OS SimLab")
    st.caption("CPU scheduling and virtual memory, simulated together")
    _init_state()

    selected = st.sidebar.selectbox(
        "Preset", PRESET_NAMES, index=PRESET_NAMES.index(st.session_state["preset"])
    )
    if selected != st.session_state["preset"]:
        _apply_preset(selected)
        st.session_state["preset"] = selected
        st.rerun()

    uploaded = st.sidebar.file_uploader("Load JSON", type=["json"])
    if uploaded is not None:
        _load_uploaded_json(uploaded)

    st.sidebar.caption("Processes")
    frame = pd.DataFrame(st.session_state["process_rows"], columns=COLUMNS)
    editor_key = f"process_editor_{st.session_state['editor_generation']}"
    edited = st.sidebar.data_editor(frame, num_rows="dynamic", key=editor_key)
    st.session_state["process_rows"] = edited.to_dict("records")
    st.sidebar.number_input("Quantum", 1, 50, key="quantum")
    st.sidebar.slider("Frames (virtual memory)", 1, 12, key="frames_vm")
    st.sidebar.download_button(
        "Save JSON",
        oss.to_json(
            {
                "processes": [
                    {
                        "pid": process.pid,
                        "arrival": process.arrival,
                        "burst": process.burst,
                        "priority": process.priority,
                        "refs": list(process.refs),
                    }
                    for process in _safe_processes(edited)
                ],
                "config": {"quantum": st.session_state["quantum"]},
            }
        ),
        file_name="input.json",
    )

    try:
        processes = dataframe_to_processes(edited)
    except oss.ValidationError as exc:
        _show_errors(exc.errors)
        return

    tabs = st.tabs(["CPU scheduling", "Virtual memory", "Integrated", "Insights and export"])
    with tabs[0]:
        _tab_scheduling(processes, st.session_state["quantum"])
    with tabs[1]:
        _tab_paging(st.session_state["frames_vm"])
    with tabs[2]:
        _tab_integrated(processes, st.session_state["quantum"])
    with tabs[3]:
        _tab_insights(processes, st.session_state["quantum"])


def _safe_processes(frame: pd.DataFrame) -> tuple:
    """Return valid processes for the JSON download, or an empty tuple."""
    try:
        return dataframe_to_processes(frame)
    except oss.ValidationError:
        return ()


if __name__ == "__main__":
    main()
