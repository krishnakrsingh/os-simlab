"""OS SimLab public API: pure functions for scheduling, paging and their integration."""

from ossim.analysis import (
    BELADY_STRING,
    THRASH_THRESHOLD,
    belady_demo,
    effective_access_time,
    frame_sweep,
    is_thrashing,
)
from ossim.exporters import integrated_to_csv, paging_to_csv, schedule_to_csv, to_json
from ossim.insights import generate_insights
from ossim.integrated import build_reference_events, compare_integrated, simulate_integrated
from ossim.models import (
    IDLE,
    Allocation,
    FrameStep,
    Insight,
    IntegratedResult,
    PageAlgo,
    PagingResult,
    Process,
    ProcessFaultStats,
    ProcessMetrics,
    RefEvent,
    SchedAlgo,
    ScheduleResult,
    Segment,
)
from ossim.paging import PAGE_LABELS, PAGE_REPLACERS, compare_paging, simulate_paging
from ossim.presets import PRESETS
from ossim.scheduling import SCHED_LABELS, SCHEDULERS, compare_scheduling, schedule
from ossim.validation import (
    FieldError,
    ValidationError,
    parse_ref_string,
    processes_from_dicts,
    validate_integrated_input,
    validate_paging_input,
    validate_processes,
)

__version__ = "1.0.0"

__all__ = [
    "BELADY_STRING",
    "IDLE",
    "PAGE_LABELS",
    "PAGE_REPLACERS",
    "PRESETS",
    "SCHED_LABELS",
    "SCHEDULERS",
    "THRASH_THRESHOLD",
    "Allocation",
    "PageAlgo",
    "SchedAlgo",
    "FieldError",
    "FrameStep",
    "Insight",
    "IntegratedResult",
    "PagingResult",
    "Process",
    "ProcessFaultStats",
    "ProcessMetrics",
    "RefEvent",
    "ScheduleResult",
    "Segment",
    "ValidationError",
    "belady_demo",
    "build_reference_events",
    "compare_integrated",
    "compare_paging",
    "compare_scheduling",
    "effective_access_time",
    "frame_sweep",
    "generate_insights",
    "integrated_to_csv",
    "is_thrashing",
    "paging_to_csv",
    "parse_ref_string",
    "processes_from_dicts",
    "schedule",
    "schedule_to_csv",
    "simulate_integrated",
    "simulate_paging",
    "to_json",
    "validate_integrated_input",
    "validate_paging_input",
    "validate_processes",
]
