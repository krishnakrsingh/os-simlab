"""Plotly Gantt figure builder: one bar trace per timeline segment."""

import plotly.graph_objects as go

from app.theme import IDLE_COLOR
from ossim import IDLE, ScheduleResult


def build_gantt(result: ScheduleResult, palette: tuple[str, ...]) -> go.Figure:
    """Build a horizontal Gantt with one trace per segment and a stable pid colour."""
    order = [metric.pid for metric in result.per_process]
    if any(segment.pid == IDLE for segment in result.timeline):
        order.append(IDLE)
    colours = {pid: palette[index % len(palette)] for index, pid in enumerate(order)}
    colours[IDLE] = IDLE_COLOR

    figure = go.Figure()
    for segment in result.timeline:
        colour = colours.get(segment.pid, IDLE_COLOR)
        wide = segment.duration >= 2
        figure.add_trace(
            go.Bar(
                x=[segment.duration],
                y=[segment.pid],
                base=[segment.start],
                orientation="h",
                name=segment.pid,
                showlegend=False,
                hovertemplate=(
                    f"{segment.pid} · start {segment.start} · end {segment.end} "
                    f"· duration {segment.duration}<extra></extra>"
                ),
                text=segment.pid if wide else "",
                textposition="inside",
                marker=dict(
                    color=colour,
                    line=dict(color="#ffffff", width=2),
                    pattern=dict(shape="/" if segment.pid == IDLE else ""),
                ),
            )
        )
    figure.update_layout(
        barmode="stack",
        height=max(220, 56 * max(1, len(order))),
        margin=dict(l=80, r=20, t=20, b=50),
        font=dict(size=14),
        xaxis=dict(
            title="Time units",
            range=[0, result.total_time],
            dtick=1 if result.total_time <= 40 else 5,
            showgrid=False,
        ),
        yaxis=dict(
            title="",
            categoryorder="array",
            categoryarray=list(reversed(order)),
        ),
    )
    return figure
