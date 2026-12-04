"""Pure HTML builders for metric tables and insight cards."""

import html

from ossim import Insight, ScheduleResult


def metric_table_html(results: dict[str, ScheduleResult]) -> str:
    """Build a comparison table of the aggregate scheduling metrics."""
    headers = (
        "algorithm",
        "avg waiting",
        "avg turnaround",
        "avg response",
        "switches",
        "total time",
    )
    rows = [
        (
            name,
            result.avg_waiting,
            result.avg_turnaround,
            result.avg_response,
            result.context_switches,
            result.total_time,
        )
        for name, result in results.items()
    ]
    parts = ['<table class="metrics"><tr>']
    parts.extend(f"<th>{html.escape(header)}</th>" for header in headers)
    parts.append("</tr>")
    for row in rows:
        parts.append("<tr>")
        parts.extend(f"<td>{html.escape(str(value))}</td>" for value in row)
        parts.append("</tr>")
    parts.append("</table>")
    return "".join(parts)


def insight_cards_html(insights: list[Insight]) -> str:
    """Build insight cards with a severity label, title, message and evidence line."""
    parts = ["<div>"]
    for insight in insights:
        evidence = ", ".join(f"{key}={value}" for key, value in insight.evidence.items())
        parts.append(
            '<div style="border-left:4px solid #2a78d6;padding:8px 12px;margin:8px 0">'
            f"<b>{html.escape(insight.title)}</b> "
            f"<small>({html.escape(insight.severity)})</small>"
            f"<div>{html.escape(insight.message)}</div>"
            f'<div style="color:#777"><small>evidence: {html.escape(evidence)}</small></div>'
            "</div>"
        )
    parts.append("</div>")
    return "".join(parts)
