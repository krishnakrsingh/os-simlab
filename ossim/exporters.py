"""CSV and JSON export of result dataclasses (doc 04 section 6)."""

import csv
import io
import json
from dataclasses import asdict, is_dataclass
from typing import Any

from ossim.models import IntegratedResult, PagingResult, ScheduleResult
from ossim.validation import FieldError, ValidationError


def _require(value: object, expected: type, field: str) -> None:
    """Reject a result of the wrong type with a field error."""
    if not isinstance(value, expected):
        raise ValidationError(
            [FieldError(field, f"must be a {expected.__name__} (got {type(value).__name__})")]
        )


def _writer() -> tuple[io.StringIO, csv.writer]:
    """Create an in-memory CSV writer with stable Unix line endings."""
    stream = io.StringIO()
    return stream, csv.writer(stream, lineterminator="\n")


def schedule_to_csv(result: ScheduleResult) -> str:
    """Export a scheduling result as timeline, metrics and summary CSV sections."""
    _require(result, ScheduleResult, "result")
    stream, writer = _writer()
    writer.writerow(["# timeline"])
    writer.writerow(["pid", "start", "end"])
    for segment in result.timeline:
        writer.writerow([segment.pid, segment.start, segment.end])
    writer.writerow([])
    writer.writerow(["# metrics"])
    writer.writerow(
        [
            "pid",
            "arrival",
            "burst",
            "first_start",
            "completion",
            "turnaround",
            "waiting",
            "response",
        ]
    )
    for item in result.per_process:
        writer.writerow(
            [
                item.pid,
                item.arrival,
                item.burst,
                item.first_start,
                item.completion,
                item.turnaround,
                item.waiting,
                item.response,
            ]
        )
    writer.writerow([])
    writer.writerow(["# summary"])
    writer.writerow(
        [
            "algorithm",
            "quantum",
            "avg_waiting",
            "avg_turnaround",
            "avg_response",
            "throughput",
            "cpu_utilization",
            "context_switches",
            "total_time",
        ]
    )
    writer.writerow(
        [
            result.algorithm,
            "" if result.quantum is None else result.quantum,
            result.avg_waiting,
            result.avg_turnaround,
            result.avg_response,
            result.throughput,
            result.cpu_utilization,
            result.context_switches,
            result.total_time,
        ]
    )
    return stream.getvalue()


def paging_to_csv(result: PagingResult) -> str:
    """Export a paging result as a step table plus a summary section."""
    _require(result, PagingResult, "result")
    stream, writer = _writer()
    header = ["index", "ref"] + [f"frame_{i}" for i in range(result.frames)] + ["fault", "victim"]
    writer.writerow(header)
    for step in result.steps:
        frames = ["" if value is None else value for value in step.frames]
        writer.writerow(
            [
                step.index,
                step.ref,
                *frames,
                1 if step.fault else 0,
                "" if step.victim is None else step.victim,
            ]
        )
    writer.writerow([])
    writer.writerow(["# summary"])
    writer.writerow(["algorithm", "frames", "faults", "hits", "hit_ratio", "fault_ratio"])
    writer.writerow(
        [
            result.algorithm,
            result.frames,
            result.faults,
            result.hits,
            result.hit_ratio,
            result.fault_ratio,
        ]
    )
    return stream.getvalue()


def integrated_to_csv(result: IntegratedResult) -> str:
    """Export integrated events, per-process faults and a summary as CSV sections."""
    _require(result, IntegratedResult, "result")
    stream, writer = _writer()
    writer.writerow(["time", "pid", "page", "fault"])
    for event, fault in zip(result.events, result.event_faults):
        writer.writerow([event.time, event.pid, event.page, 1 if fault else 0])
    writer.writerow([])
    writer.writerow(["# per_process"])
    writer.writerow(["pid", "refs", "faults", "fault_ratio"])
    for item in result.per_process:
        writer.writerow([item.pid, item.refs, item.faults, item.fault_ratio])
    writer.writerow([])
    writer.writerow(["# summary"])
    writer.writerow(
        [
            "scheduler",
            "page_algorithm",
            "allocation",
            "frames",
            "total_faults",
            "total_refs",
            "fault_ratio",
        ]
    )
    writer.writerow(
        [
            result.schedule.algorithm,
            result.page_algorithm,
            result.allocation,
            result.frames,
            result.total_faults,
            result.total_refs,
            result.fault_ratio,
        ]
    )
    return stream.getvalue()


def _jsonable(value: Any) -> Any:
    """Recursively turn dataclasses and tuples into JSON-safe dictionaries and lists."""
    if is_dataclass(value) and not isinstance(value, type):
        return {key: _jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise ValidationError([FieldError("obj", f"cannot serialise {type(value).__name__}")])


def to_json(obj: Any) -> str:
    """Serialise a result dataclass or a dict of results with indent 2 and unsorted keys."""
    return json.dumps(_jsonable(obj), indent=2, sort_keys=False)
