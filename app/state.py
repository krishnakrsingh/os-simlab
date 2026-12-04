"""Convert editable table rows into validated Process objects, without algorithm logic."""

import math
import re
from typing import Any

import pandas as pd

from ossim import Process, parse_ref_string, validate_processes

COLUMNS = ("pid", "arrival", "burst", "priority", "refs")


def _empty(value: Any) -> bool:
    """Return True for blank cells, including pandas NaN."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and not value.strip()


def _integer(value: Any) -> Any:
    """Convert numpy/whole-number cells to Python ints; leave bad values for validation."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if hasattr(value, "item") and not isinstance(value, str):
        try:
            return value.item()
        except (ValueError, AttributeError):
            return value
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        return int(value.strip())
    return value


def _references(value: Any) -> tuple[int, ...]:
    """Parse a text cell or an existing sequence of page numbers."""
    if _empty(value):
        return ()
    if isinstance(value, str):
        return parse_ref_string(value)
    if isinstance(value, (list, tuple)):
        return tuple(_integer(item) for item in value)
    return parse_ref_string(str(value))


def dataframe_to_processes(df: pd.DataFrame | None) -> tuple[Process, ...]:
    """Convert editable rows to validated Processes, dropping completely blank rows."""
    if df is None:
        validate_processes(())
        return ()
    rows = df.to_dict("records") if isinstance(df, pd.DataFrame) else list(df)
    processes: list[Process] = []
    for row in rows:
        if not isinstance(row, dict) or all(_empty(row.get(column)) for column in COLUMNS):
            continue
        processes.append(
            Process(
                pid="" if _empty(row.get("pid")) else str(row["pid"]).strip(),
                arrival=_integer(row.get("arrival", 0)),
                burst=_integer(row.get("burst", 0)),
                priority=_integer(row.get("priority", 0)),
                refs=_references(row.get("refs", "")),
            )
        )
    validate_processes(processes)
    return tuple(processes)


def processes_to_rows(processes: tuple[Process, ...]) -> list[dict]:
    """Turn Processes into editable table rows with a text reference field."""
    return [
        {
            "pid": process.pid,
            "arrival": process.arrival,
            "burst": process.burst,
            "priority": process.priority,
            "refs": " ".join(str(ref) for ref in process.refs),
        }
        for process in processes
    ]
