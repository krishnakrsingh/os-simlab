"""CSV and JSON round-trip tests (doc 07 section 8)."""

import csv
import io
import json

from ossim import (
    integrated_to_csv,
    paging_to_csv,
    schedule,
    schedule_to_csv,
    simulate_integrated,
    simulate_paging,
    to_json,
)


def test_schedule_csv_parses(sample_processes):
    """Schedule CSV sections parse and the summary equals the result."""
    result = schedule(sample_processes, "RR", 2)
    text = schedule_to_csv(result)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ["# timeline"]
    assert len([row for row in rows if row and row[0] == "P1"]) >= 2
    summary = rows[rows.index(["# summary"]) + 2]
    assert summary[0] == "RR"
    assert float(summary[-1]) == result.total_time


def test_paging_csv_row_count():
    """Paging CSV has one data row per reference plus headers and summary."""
    result = simulate_paging((7, 0, 1, 2, 0, 3, 0, 4, 2, 3), 3, "FIFO")
    rows = [row for row in csv.reader(io.StringIO(paging_to_csv(result))) if row]
    assert len(rows) == 1 + len(result.steps) + 1 + 1 + 1


def test_integrated_csv_fault_sum(sample_processes):
    """The fault column of integrated CSV sums to the total faults."""
    result = simulate_integrated(sample_processes, "RR", "FIFO", 6, "global", 2)
    rows = list(csv.reader(io.StringIO(integrated_to_csv(result))))
    faults = sum(int(row[3]) for row in rows[1:] if row and row[0].isdigit())
    assert faults == result.total_faults


def test_to_json_roundtrip(sample_processes):
    """JSON export round-trips through json.loads with tuples as lists."""
    result = simulate_integrated(sample_processes, "FCFS", "LRU", 6, "global")
    decoded = json.loads(to_json(result))
    assert decoded["total_faults"] == result.total_faults
    assert decoded["events"][0]["pid"] == "P1"
    assert isinstance(decoded["events"], list)
