"""Central input validation: one ValidationError carrying every FieldError."""

import re
from dataclasses import dataclass
from typing import Optional, Sequence

from ossim.models import IDLE, Process

PID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,9}$")

MAX_PROCESSES = 12
MAX_REFS = 200
MAX_PAGE = 999
MAX_ARRIVAL = 1000
MAX_BURST = 100
MAX_PRIORITY = 99
MAX_QUANTUM = 50
MAX_INTEGRATED_FRAMES = 64


@dataclass(frozen=True)
class FieldError:
    """A single field problem: the field name and a human-readable message."""

    field: str
    message: str


class ValidationError(Exception):
    """Collected input errors; ``errors`` is never empty."""

    def __init__(self, errors: list[FieldError]) -> None:
        """Store a non-empty list of field errors and build a readable message."""
        if not errors:
            errors = [FieldError("input", "invalid input")]
        self.errors = errors
        super().__str__()
        super().__init__("\n".join(f"{e.field}: {e.message}" for e in errors))


def _is_int(value: object) -> bool:
    """Return True only for real integers, never for booleans."""
    return isinstance(value, int) and not isinstance(value, bool)


def _who(index: int, process: Process) -> str:
    """Return a short label identifying a process in an error message."""
    pid = process.pid
    return f" for process {pid}" if isinstance(pid, str) and pid else f" for row {index + 1}"


def _int_field(
    errors: list[FieldError],
    value: object,
    field: str,
    low: int,
    high: int,
    who: str,
) -> None:
    """Append an error when value is not an integer in [low, high]."""
    if not _is_int(value):
        errors.append(
            FieldError(field, f"must be an integer between {low} and {high}, got {value!r}{who}")
        )
    elif not low <= value <= high:
        errors.append(
            FieldError(field, f"must be an integer between {low} and {high} (got {value}){who}")
        )


def _algorithm_names(kind: str) -> tuple[str, ...]:
    """Return registry keys for a given algorithm kind, imported lazily."""
    try:
        if kind == "sched":
            from ossim.scheduling import SCHEDULERS

            return tuple(SCHEDULERS)
        from ossim.paging import PAGE_REPLACERS

        return tuple(PAGE_REPLACERS)
    except (ImportError, AttributeError):
        return ("FCFS", "SJF", "PRIORITY", "RR") if kind == "sched" else ("FIFO", "LRU", "OPTIMAL")


def validate_algorithm_name(name: object, kind: str, field: str = "algorithm") -> None:
    """Reject an unknown algorithm name, listing the valid registry keys."""
    valid = _algorithm_names(kind)
    if not isinstance(name, str) or name.upper() not in valid:
        raise ValidationError(
            [FieldError(field, f"must be one of {', '.join(valid)} (got {name!r})")]
        )


def parse_ref_string(text: str) -> tuple[int, ...]:
    """Parse whitespace- or comma-separated page numbers into a tuple of ints."""
    if not isinstance(text, str):
        raise ValidationError([FieldError("refs", f"must be text (got {type(text).__name__})")])
    tokens = [tok for tok in re.split(r"[\s,]+", text.strip()) if tok]
    refs: list[int] = []
    errors: list[FieldError] = []
    for tok in tokens:
        if not re.fullmatch(r"[+-]?\d+", tok):
            errors.append(FieldError("refs", f"token {tok!r} is not an integer"))
            continue
        value = int(tok)
        if not 0 <= value <= MAX_PAGE:
            errors.append(FieldError("refs", f"token {tok!r} must be between 0 and {MAX_PAGE}"))
            continue
        refs.append(value)
    if len(refs) > MAX_REFS:
        errors.append(
            FieldError("refs", f"must have at most {MAX_REFS} integers (got {len(refs)})")
        )
    if errors:
        raise ValidationError(errors)
    return tuple(refs)


def validate_processes(
    processes: Sequence[Process],
    *,
    need_refs: bool = False,
    quantum: Optional[int] = None,
    algorithm: Optional[str] = None,
) -> None:
    """Validate a process collection and optional scheduling settings, collecting all errors."""
    errors: list[FieldError] = []
    if not isinstance(processes, (list, tuple)) or isinstance(processes, (str, bytes)):
        raise ValidationError(
            [
                FieldError(
                    "processes", f"must be a list of processes (got {type(processes).__name__})"
                )
            ]
        )
    if not 1 <= len(processes) <= MAX_PROCESSES:
        errors.append(
            FieldError(
                "processes",
                f"must contain between 1 and {MAX_PROCESSES} processes (got {len(processes)})",
            )
        )

    seen: set[str] = set()
    for index, process in enumerate(processes):
        if not isinstance(process, Process):
            errors.append(
                FieldError(
                    "processes",
                    f"row {index + 1}: must be a Process (got {type(process).__name__})",
                )
            )
            continue
        who = _who(index, process)

        pid = process.pid
        if not isinstance(pid, str) or not PID_RE.fullmatch(pid):
            errors.append(
                FieldError(
                    "pid",
                    f"must match ^[A-Za-z][A-Za-z0-9_-]{{0,9}}$ (got {pid!r}){who}",
                )
            )
        elif pid.upper() == IDLE:
            errors.append(FieldError("pid", f"must not be {IDLE!r}{who}"))
        elif pid in seen:
            errors.append(FieldError("pid", f"duplicate pid {pid!r}{who}"))
        else:
            seen.add(pid)

        _int_field(errors, process.arrival, "arrival", 0, MAX_ARRIVAL, who)
        _int_field(errors, process.burst, "burst", 1, MAX_BURST, who)
        _int_field(errors, process.priority, "priority", 0, MAX_PRIORITY, who)

        refs = process.refs
        if not isinstance(refs, (list, tuple)) or isinstance(refs, (str, bytes)):
            errors.append(
                FieldError("refs", f"must be a list of integers (got {type(refs).__name__}){who}")
            )
            continue
        if need_refs and not refs:
            errors.append(FieldError("refs", f"must not be empty in integrated mode{who}"))
        if len(refs) > MAX_REFS:
            errors.append(
                FieldError("refs", f"must have at most {MAX_REFS} integers (got {len(refs)}){who}")
            )
        for j, ref in enumerate(refs):
            if not _is_int(ref) or not 0 <= ref <= MAX_PAGE:
                errors.append(
                    FieldError(
                        "refs", f"item {j} must be an integer 0..{MAX_PAGE} (got {ref!r}){who}"
                    )
                )

    if algorithm is not None:
        valid = _algorithm_names("sched")
        if not isinstance(algorithm, str) or algorithm.upper() not in valid:
            errors.append(
                FieldError("algorithm", f"must be one of {', '.join(valid)} (got {algorithm!r})")
            )
        if isinstance(algorithm, str) and algorithm.upper() == "RR" and quantum is None:
            errors.append(FieldError("quantum", "is required for Round Robin"))
    if quantum is not None:
        _int_field(errors, quantum, "quantum", 1, MAX_QUANTUM, "")

    if errors:
        raise ValidationError(errors)


def validate_paging_input(refs: Sequence[int], frames: int, *, max_frames: int = 12) -> None:
    """Validate a reference string and frame count for standalone paging mode."""
    errors: list[FieldError] = []
    if not isinstance(refs, (list, tuple)) or isinstance(refs, (str, bytes)):
        errors.append(FieldError("refs", f"must be a list of integers (got {type(refs).__name__})"))
    else:
        if not refs:
            errors.append(FieldError("refs", "must not be empty"))
        if len(refs) > MAX_REFS:
            errors.append(
                FieldError("refs", f"must have at most {MAX_REFS} integers (got {len(refs)})")
            )
        for j, ref in enumerate(refs):
            if not _is_int(ref) or not 0 <= ref <= MAX_PAGE:
                errors.append(
                    FieldError("refs", f"item {j} must be an integer 0..{MAX_PAGE} (got {ref!r})")
                )
    _int_field(errors, frames, "frames", 1, max_frames, "")
    if errors:
        raise ValidationError(errors)


def validate_integrated_input(processes: Sequence[Process], frames: int, allocation: str) -> None:
    """Validate process references, total frames and allocation for integrated mode."""
    errors: list[FieldError] = []
    try:
        validate_processes(processes, need_refs=True)
    except ValidationError as exc:
        errors.extend(exc.errors)

    _int_field(errors, frames, "frames", 1, MAX_INTEGRATED_FRAMES, "")
    if not isinstance(allocation, str) or allocation.lower() not in ("global", "local"):
        errors.append(FieldError("allocation", f"must be 'global' or 'local' (got {allocation!r})"))
    elif allocation.lower() == "local" and isinstance(frames, int) and not isinstance(frames, bool):
        count = len(processes) if isinstance(processes, (list, tuple)) else 0
        if frames < count:
            errors.append(
                FieldError(
                    "frames",
                    f"local allocation needs at least one frame per process "
                    f"({frames} frames for {count} processes)",
                )
            )
    if errors:
        raise ValidationError(errors)


def processes_from_dicts(rows: Sequence[dict]) -> tuple[Process, ...]:
    """Convert the documented JSON row shape to validated Process objects."""
    if not isinstance(rows, (list, tuple)) or isinstance(rows, (str, bytes)):
        raise ValidationError(
            [FieldError("processes", f"must be a list (got {type(rows).__name__})")]
        )
    result: list[Process] = []
    errors: list[FieldError] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(FieldError("processes", f"row {index + 1}: must be an object"))
            continue
        missing = [key for key in ("pid", "arrival", "burst") if key not in row]
        for key in missing:
            errors.append(FieldError(key, f"is required in row {index + 1}"))
        if missing:
            continue
        values = {
            key: row[key] for key in ("pid", "arrival", "burst", "priority", "refs") if key in row
        }
        if isinstance(values.get("refs"), (list, tuple)):
            values["refs"] = tuple(values["refs"])
        result.append(Process(**values))
    if errors:
        raise ValidationError(errors)
    validate_processes(result)
    return tuple(result)
