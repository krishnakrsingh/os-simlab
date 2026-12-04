"""Pure UI builder tests from doc 05 section 9 (no browser needed)."""

import pandas as pd
import pytest

from app.components.charts import (
    build_compare_bar,
    build_fault_strip_html,
    build_sweep_chart,
)
from app.components.frames import build_frame_table_html
from app.components.gantt import build_gantt
from app.state import dataframe_to_processes
from app.theme import PALETTE
from ossim import (
    IDLE,
    FrameStep,
    PagingResult,
    ValidationError,
    compare_scheduling,
    simulate_integrated,
    simulate_paging,
)


def test_gantt_traces_and_range(sample_processes):
    """One bar trace per segment, an IDLE row when present, and x max at total_time."""
    result = compare_scheduling(sample_processes, 2)["RR"]
    figure = build_gantt(result, PALETTE)
    assert len(figure.data) == len(result.timeline)
    assert figure.layout.xaxis.range[1] == result.total_time
    assert IDLE not in [segment.pid for segment in result.timeline]

    from ossim import Process, schedule

    idle_result = schedule((Process("A", 0, 2), Process("B", 5, 3)), "FCFS")
    idle_figure = build_gantt(idle_result, PALETTE)
    assert IDLE in [trace.y[0] for trace in idle_figure.data]


def test_frame_table_counts_and_tooltip():
    """The result row has exactly faults F letters and hits H letters."""
    result = simulate_paging((7, 0, 1, 2, 0, 3, 0, 4, 2, 3), 3, "FIFO")
    markup = build_frame_table_html(result)
    assert markup.count("F") == result.faults
    assert markup.count("H") == result.hits
    assert "evicted 7" in markup


def test_frame_table_escapes_input():
    """HTML in a reference cell is escaped before rendering."""
    step = FrameStep(0, "<script>", (None,), True, 0, None)
    result = PagingResult("FIFO", 1, (step,), 1, 0, 0.0, 1.0, 1)
    markup = build_frame_table_html(result)
    assert "<script>" not in markup
    assert "&lt;script&gt;" in markup


def test_compare_bar_traces(sample_processes):
    """One bar trace per metric and one x value per algorithm."""
    results = compare_scheduling(sample_processes, 2)
    figure = build_compare_bar(results)
    assert len(figure.data) == 3
    assert len(figure.data[0].x) == len(results)


def test_sweep_chart_lines():
    """One scatter line per algorithm plus the compulsory-miss reference line."""
    sweeps = {name: {1: 10, 2: 8} for name in ("FIFO", "LRU", "OPTIMAL")}
    figure = build_sweep_chart(sweeps, 6)
    assert len(figure.data) == 3
    assert list(figure.data[0].x) == [1, 2]


def test_fault_strip_cells(sample_processes):
    """There is one strip cell per event and fault cells carry the fault class."""
    result = simulate_integrated(sample_processes, "RR", "FIFO", 6, "global", 2)
    markup = build_fault_strip_html(result)
    assert markup.count("<span") == len(result.events)
    assert markup.count('class="fault"') == result.total_faults


def test_dataframe_to_processes_drops_blank_rows():
    """Completely empty rows are ignored; reference text is parsed."""
    frame = pd.DataFrame(
        [
            {"pid": "A", "arrival": 0, "burst": 2, "priority": 0, "refs": "1 2"},
            {"pid": "", "arrival": None, "burst": None, "priority": None, "refs": ""},
        ]
    )
    from ossim import Process

    assert dataframe_to_processes(frame) == (Process("A", 0, 2, 0, (1, 2)),)


def test_dataframe_to_processes_reports_bad_types():
    """A zero burst raises ValidationError with the burst field."""
    frame = pd.DataFrame([{"pid": "A", "arrival": 0, "burst": 0, "priority": 0, "refs": "1"}])
    with pytest.raises(ValidationError) as exc:
        dataframe_to_processes(frame)
    assert any(error.field == "burst" for error in exc.value.errors)
