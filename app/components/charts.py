"""Pure Plotly and HTML builders for comparisons, sweeps and reference strips."""

import html

import plotly.graph_objects as go

from app.theme import ACCENT, FAULT_COLOR, HIT_COLOR
from ossim import IntegratedResult, PagingResult, ScheduleResult

METRICS = ("avg_waiting", "avg_turnaround", "avg_response")


def build_compare_bar(results: dict[str, ScheduleResult]) -> go.Figure:
    """Build one grouped bar trace per scheduling metric, with algorithms on x."""
    figure = go.Figure()
    for metric in METRICS:
        figure.add_trace(
            go.Bar(
                name=metric.replace("avg_", ""),
                x=list(results),
                y=[getattr(result, metric) for result in results.values()],
            )
        )
    figure.update_layout(
        barmode="group",
        height=380,
        font=dict(size=13),
        yaxis_title="Time units",
        legend=dict(orientation="h"),
    )
    return figure


def build_paging_compare_bar(results: dict[str, PagingResult]) -> go.Figure:
    """Build a fault-count bar chart for the page algorithms."""
    return go.Figure(
        go.Bar(
            x=list(results),
            y=[result.faults for result in results.values()],
            marker=dict(color=ACCENT),
            text=[result.faults for result in results.values()],
            textposition="outside",
        )
    ).update_layout(height=360, font=dict(size=13), yaxis_title="Page faults")


def build_sweep_chart(sweeps: dict[str, dict[int, int]], distinct_pages: int) -> go.Figure:
    """Build one line per algorithm plus a dashed compulsory-miss reference line."""
    figure = go.Figure()
    for algorithm, sweep in sweeps.items():
        frames = sorted(sweep)
        figure.add_trace(
            go.Scatter(
                x=frames,
                y=[sweep[frame] for frame in frames],
                mode="lines+markers",
                name=algorithm,
            )
        )
    figure.add_hline(
        y=distinct_pages,
        line_dash="dash",
        line_color="#888888",
        annotation_text="compulsory misses",
    )
    figure.update_layout(
        height=420,
        font=dict(size=13),
        xaxis_title="Frames",
        yaxis_title="Page faults",
        legend=dict(orientation="h"),
    )
    return figure


def build_fault_strip_html(integrated: IntegratedResult) -> str:
    """Return one small cell per issued reference, bordered red when it faulted."""
    labels = integrated.page_labels
    by_key: dict[str, str] = {}
    if labels:
        for event in integrated.events:
            key = event.key
            if key not in by_key:
                by_key[key] = labels[len(by_key)]
    cells = [
        '<div class="strip">',
        "<style>.strip{display:flex;flex-wrap:wrap;gap:3px}"
        ".strip span{border:1px solid #cfcfcf;padding:3px 5px;font:12px monospace}"
        ".strip .fault{border-color:#d03b3b;color:#d03b3b}"
        ".strip .hit{color:#0ca30c}</style>",
    ]
    for index, event in enumerate(integrated.events):
        label = by_key.get(event.key, f"{event.pid}:{event.page}")
        kind = "fault" if integrated.event_faults[index] else "hit"
        cells.append(f'<span class="{kind}">{html.escape(label)}</span>')
    cells.append("</div>")
    return "".join(cells)


def build_per_process_bar(integrated: IntegratedResult) -> go.Figure:
    """Build a fault-count bar chart split by process."""
    return go.Figure(
        go.Bar(
            x=[stats.pid for stats in integrated.per_process],
            y=[stats.faults for stats in integrated.per_process],
            marker=dict(color=FAULT_COLOR),
            text=[stats.faults for stats in integrated.per_process],
            textposition="outside",
        )
    ).update_layout(height=320, font=dict(size=13), yaxis_title="Faults")


def build_integrated_compare_bar(results: dict[str, IntegratedResult]) -> go.Figure:
    """Build the headline chart: total faults per scheduler for one page policy."""
    return go.Figure(
        go.Bar(
            x=list(results),
            y=[result.total_faults for result in results.values()],
            marker=dict(color=HIT_COLOR),
            text=[result.total_faults for result in results.values()],
            textposition="outside",
        )
    ).update_layout(height=420, font=dict(size=14), yaxis_title="Total page faults")
