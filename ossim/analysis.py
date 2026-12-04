"""Frame sweeps, thrashing, Belady's anomaly and effective access time."""

from typing import Sequence

from ossim.models import PagingResult
from ossim.paging import simulate_paging
from ossim.validation import (
    FieldError,
    ValidationError,
    validate_algorithm_name,
    validate_paging_input,
)

THRASH_THRESHOLD = 0.5
BELADY_STRING = (1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5)


def frame_sweep(refs: Sequence[int], algorithm: str, max_frames: int = 12) -> dict[int, int]:
    """Return a {frames: faults} map for every frame count from 1 to max_frames."""
    validate_algorithm_name(algorithm, "paging")
    validate_paging_input(refs, max_frames)
    return {
        frames: simulate_paging(refs, frames, algorithm).faults
        for frames in range(1, max_frames + 1)
    }


def is_thrashing(result: PagingResult) -> bool:
    """Return True when the fault ratio meets the teaching threshold of 0.5."""
    if not isinstance(result, PagingResult):
        raise ValidationError(
            [FieldError("result", f"must be a PagingResult (got {type(result).__name__})")]
        )
    return result.fault_ratio >= THRASH_THRESHOLD


def belady_demo(low: int = 3, high: int = 4) -> dict:
    """Compare FIFO on the Belady string at two frame counts and flag the anomaly."""
    errors = []
    for name, value in (("low", low), ("high", high)):
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 12:
            errors.append(FieldError(name, f"must be an integer between 1 and 12 (got {value!r})"))
    if errors:
        raise ValidationError(errors)
    low_result = simulate_paging(BELADY_STRING, low, "FIFO")
    high_result = simulate_paging(BELADY_STRING, high, "FIFO")
    return {
        "refs": BELADY_STRING,
        "low": low_result,
        "high": high_result,
        "anomaly_detected": high_result.faults > low_result.faults,
    }


def effective_access_time(
    fault_ratio: float,
    mem_access_ns: float = 100.0,
    fault_service_ns: float = 8_000_000.0,
) -> float:
    """Compute EAT = (1 - p) * memory access + p * fault service time, in nanoseconds."""
    errors = []
    for name, value in (
        ("fault_ratio", fault_ratio),
        ("mem_access_ns", mem_access_ns),
        ("fault_service_ns", fault_service_ns),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(FieldError(name, f"must be a number (got {value!r})"))
    if not errors and not 0.0 <= fault_ratio <= 1.0:
        errors.append(FieldError("fault_ratio", f"must be between 0 and 1 (got {fault_ratio})"))
    if errors:
        raise ValidationError(errors)
    return round((1 - fault_ratio) * mem_access_ns + fault_ratio * fault_service_ns, 2)
