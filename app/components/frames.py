"""Pure HTML builder for the paging frame table (no Streamlit calls)."""

import html

from ossim import PagingResult

STYLE = (
    "<style>"
    ".frame-table table{border-collapse:collapse;font-family:monospace;"
    "font-size:16px;min-width:36px;text-align:center}"
    ".frame-table td{border:1px solid #d9d9d9;min-width:36px;padding:4px}"
    ".frame-table .label{font-family:sans-serif;text-align:left;color:#555;font-size:13px}"
    ".frame-table .ref{font-weight:bold}"
    ".frame-table .written{background:#dbe9fb;font-weight:bold}"
    ".frame-table .fault{background:#fbe1e1;color:#d03b3b;font-weight:bold}"
    ".frame-table .hit{background:#dff3df;color:#0ca30c;font-weight:bold}"
    "</style>"
)


def build_frame_table_html(result: PagingResult) -> str:
    """Return a frame-table grid whose result row letters F and H encode faults and hits."""
    cells = ['<div class="frame-table">', STYLE, "<table>", "<tr>", '<td class="label">ref</td>']
    for step in result.steps:
        cells.append(f'<td class="ref">{html.escape(str(step.ref))}</td>')
    cells.append("</tr>")

    for slot in range(result.frames):
        cells.append("<tr>")
        cells.append(f'<td class="label">frame {slot}</td>')
        for step in result.steps:
            value = step.frames[slot]
            classes = ["cell"]
            title = ""
            if step.fault and step.slot == slot:
                classes.append("written")
                if step.victim is not None:
                    title = f' title="evicted {step.victim}"'
            text = "–" if value is None else html.escape(str(value))
            cells.append(f'<td class="{" ".join(classes)}"{title}>{text}</td>')
        cells.append("</tr>")

    cells.append("<tr>")
    cells.append('<td class="label">result</td>')
    for step in result.steps:
        mark = "F" if step.fault else "H"
        kind = "fault" if step.fault else "hit"
        cells.append(f'<td class="mark {kind}">{mark}</td>')
    cells.append("</tr>")
    cells.append("</table></div>")
    return "".join(cells)
