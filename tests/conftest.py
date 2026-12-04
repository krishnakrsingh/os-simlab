"""Pytest fixtures: golden data and reusable process sets."""

import json
from pathlib import Path

import pytest

from ossim import Process


@pytest.fixture
def golden() -> dict:
    """Load the hand-verified golden fixture; never mutate it."""
    path = Path(__file__).parent / "fixtures" / "golden.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def sample_processes(golden: dict) -> tuple[Process, ...]:
    """Build the four sample processes including their reference strings."""
    return tuple(Process(**row) for row in golden["sample_processes"])


@pytest.fixture
def sample_processes_no_refs(sample_processes: tuple[Process, ...]) -> tuple[Process, ...]:
    """Build the sample processes with empty references for scheduling-only runs."""
    return tuple(Process(p.pid, p.arrival, p.burst, p.priority) for p in sample_processes)
