"""Rule engine: every finding quotes the measured numbers that triggered it (doc 03 section 6)."""

from typing import Optional

from ossim.analysis import is_thrashing
from ossim.models import Insight, IntegratedResult, PagingResult, ScheduleResult
from ossim.validation import FieldError, ValidationError


def _gap(value: float, best: float) -> float | str:
    """Return the percentage gap from best, or 'n/a' when best is zero."""
    return round((value - best) / best * 100, 1) if best else "n/a"


def _rule_sched_best_wait(schedules: dict[str, ScheduleResult]) -> Optional[Insight]:
    """Name the scheduler with the lowest average waiting time and the gap to the highest."""
    if len(schedules) < 2:
        return None
    ordered = sorted(schedules.items(), key=lambda item: item[1].avg_waiting)
    best_name, best = ordered[0]
    worst_name, worst = ordered[-1]
    gap = round(worst.avg_waiting - best.avg_waiting, 4)
    return Insight(
        id="SCHED_BEST_WAIT",
        severity="info",
        title="Lowest average waiting time",
        message=(
            f"{best_name} has the lowest average waiting time ({best.avg_waiting}); "
            f"{worst_name} is highest at {worst.avg_waiting}, a gap of {gap}."
        ),
        evidence={
            "algorithm": best_name,
            "avg_waiting": best.avg_waiting,
            "highest_algorithm": worst_name,
            "highest_avg_waiting": worst.avg_waiting,
            "gap": gap,
        },
    )


def _rule_sched_rr_response(schedules: dict[str, ScheduleResult]) -> Optional[Insight]:
    """Report RR's response-time advantage when its waiting time is not the best."""
    if "RR" not in schedules or len(schedules) < 2:
        return None
    rr = schedules["RR"]
    best_response = min(result.avg_response for result in schedules.values())
    best_wait = min(result.avg_waiting for result in schedules.values())
    if rr.avg_response != best_response or rr.avg_waiting == best_wait:
        return None
    best_wait_name = min(schedules, key=lambda name: schedules[name].avg_waiting)
    return Insight(
        id="SCHED_RR_RESPONSE",
        severity="info",
        title="Round Robin response trade-off",
        message=(
            f"RR has the best average response time ({rr.avg_response}) but not the best "
            f"average waiting time ({rr.avg_waiting}); {best_wait_name} waits less "
            f"({schedules[best_wait_name].avg_waiting})."
        ),
        evidence={
            "rr_response": rr.avg_response,
            "rr_waiting": rr.avg_waiting,
            "best_waiting_algorithm": best_wait_name,
            "best_waiting": schedules[best_wait_name].avg_waiting,
        },
    )


def _rule_sched_ctx_cost(schedules: dict[str, ScheduleResult]) -> Optional[Insight]:
    """Compare RR and FCFS context-switch counts."""
    if "RR" not in schedules or "FCFS" not in schedules:
        return None
    rr = schedules["RR"].context_switches
    fcfs = schedules["FCFS"].context_switches
    if rr <= fcfs:
        return None
    return Insight(
        id="SCHED_CTX_COST",
        severity="warn",
        title="Context switch overhead",
        message=(
            f"RR switches context {rr} times versus {fcfs} for FCFS, an extra {rr - fcfs} switches."
        ),
        evidence={"rr_context_switches": rr, "fcfs_context_switches": fcfs, "extra": rr - fcfs},
    )


def _rule_sched_idle(schedules: dict[str, ScheduleResult]) -> list[Insight]:
    """Report utilisation and idle time for every schedule with an idle gap."""
    findings: list[Insight] = []
    for name, result in schedules.items():
        if result.cpu_utilization >= 100:
            continue
        idle_time = sum(segment.duration for segment in result.timeline if segment.pid == "IDLE")
        findings.append(
            Insight(
                id="SCHED_IDLE",
                severity="info",
                title=f"Idle CPU time under {name}",
                message=(
                    f"{name} keeps the CPU {result.cpu_utilization}% busy, leaving "
                    f"{idle_time} time units idle."
                ),
                evidence={
                    "algorithm": name,
                    "cpu_utilization": result.cpu_utilization,
                    "idle_time": idle_time,
                },
            )
        )
    return findings


def _rule_page_best(paging: dict[str, PagingResult]) -> Optional[Insight]:
    """Name the best page policy and quote every other policy's gap from Optimal."""
    if len(paging) < 2:
        return None
    best_name, best = min(paging.items(), key=lambda item: item[1].faults)
    reference = paging.get("OPTIMAL", best)
    parts = [
        f"{name} {result.faults} faults ({_gap(result.faults, reference.faults)}% above)"
        for name, result in paging.items()
        if name != best_name
    ]
    return Insight(
        id="PAGE_BEST",
        severity="info",
        title="Fewest page faults",
        message=(
            f"{best_name} has the fewest faults ({best.faults}). "
            f"Optimal has {reference.faults} faults; " + "; ".join(parts) + "."
        ),
        evidence={
            "best_algorithm": best_name,
            "best_faults": best.faults,
            "optimal_faults": reference.faults,
            "gaps_percent": {
                name: _gap(result.faults, reference.faults) for name, result in paging.items()
            },
        },
    )


def _rule_page_belady(sweeps: dict[str, dict[int, int]]) -> list[Insight]:
    """Flag any FIFO sweep where more frames cause more faults."""
    findings: list[Insight] = []
    for name, sweep in sweeps.items():
        for frames in sorted(sweep):
            following = frames + 1
            if following in sweep and sweep[following] > sweep[frames]:
                findings.append(
                    Insight(
                        id="PAGE_BELADY",
                        severity="warn",
                        title="Belady's anomaly",
                        message=(
                            f"{name} faults rise from {sweep[frames]} at {frames} frames "
                            f"to {sweep[following]} at {following} frames."
                        ),
                        evidence={
                            "algorithm": name,
                            "frames_low": frames,
                            "frames_high": following,
                            "faults_low": sweep[frames],
                            "faults_high": sweep[following],
                        },
                    )
                )
                break
    return findings


def _rule_page_thrash(paging: dict[str, PagingResult]) -> list[Insight]:
    """Flag high fault ratios when frames are fewer than distinct pages."""
    findings: list[Insight] = []
    for name, result in paging.items():
        if is_thrashing(result) and result.frames < result.distinct_pages:
            findings.append(
                Insight(
                    id="PAGE_THRASH",
                    severity="warn",
                    title="Thrashing zone",
                    message=(
                        f"{name} has a fault ratio of {result.fault_ratio} with "
                        f"{result.frames} frames for {result.distinct_pages} distinct pages."
                    ),
                    evidence={
                        "algorithm": name,
                        "fault_ratio": result.fault_ratio,
                        "frames": result.frames,
                        "distinct_pages": result.distinct_pages,
                    },
                )
            )
    return findings


def _rule_page_compulsory(paging: dict[str, PagingResult]) -> list[Insight]:
    """Flag runs that have reached the compulsory-miss floor."""
    findings: list[Insight] = []
    for name, result in paging.items():
        if result.faults == result.distinct_pages:
            findings.append(
                Insight(
                    id="PAGE_COMPULSORY",
                    severity="info",
                    title="Only compulsory misses remain",
                    message=(
                        f"{name} has {result.faults} faults, equal to its "
                        f"{result.distinct_pages} distinct pages; more frames cannot help."
                    ),
                    evidence={
                        "algorithm": name,
                        "faults": result.faults,
                        "distinct_pages": result.distinct_pages,
                    },
                )
            )
    return findings


def _rule_integ_interleave(integrated: dict[str, IntegratedResult]) -> list[Insight]:
    """Quantify how much global allocation changes faults between schedulers."""
    findings: list[Insight] = []
    groups: dict[tuple[str, str], dict[str, IntegratedResult]] = {}
    for name, result in integrated.items():
        if result.allocation != "global":
            continue
        groups.setdefault((result.page_algorithm, result.allocation), {})[name] = result
    for (page_name, _), runs in groups.items():
        if len(runs) < 2:
            continue
        high_name, high = max(runs.items(), key=lambda item: item[1].total_faults)
        low_name, low = min(runs.items(), key=lambda item: item[1].total_faults)
        if high.total_faults == low.total_faults:
            continue
        extra = high.total_faults - low.total_faults
        findings.append(
            Insight(
                id="INTEG_INTERLEAVE",
                severity="warn",
                title="Scheduling changes paging faults",
                message=(
                    f"With global {page_name} frames, {high_name} caused {extra} more faults "
                    f"({_gap(high.total_faults, low.total_faults)}%) than {low_name}: "
                    f"{high.total_faults} versus {low.total_faults}."
                ),
                evidence={
                    "page_algorithm": page_name,
                    "high_algorithm": high_name,
                    "low_algorithm": low_name,
                    "high_faults": high.total_faults,
                    "low_faults": low.total_faults,
                    "extra_faults": extra,
                },
            )
        )
    return findings


def _rule_integ_local_neutral(integrated: dict[str, IntegratedResult]) -> list[Insight]:
    """State that local frames make the scheduler irrelevant to fault counts."""
    groups: dict[tuple[str, str], set[int]] = {}
    for result in integrated.values():
        if result.allocation == "local":
            groups.setdefault((result.page_algorithm, "local"), set()).add(result.total_faults)
    findings: list[Insight] = []
    for (page_name, _), totals in groups.items():
        if not totals:
            continue
        total = next(iter(totals))
        findings.append(
            Insight(
                id="INTEG_LOCAL_NEUTRAL",
                severity="info",
                title="Local allocation is scheduler-neutral",
                message=(
                    f"With local {page_name} frames the scheduler does not change faults; "
                    f"every scheduler has {total} total faults."
                ),
                evidence={"page_algorithm": page_name, "total_faults": total},
            )
        )
    return findings


def generate_insights(
    *,
    schedules: dict[str, ScheduleResult] | None = None,
    paging: dict[str, PagingResult] | None = None,
    sweeps: dict[str, dict[int, int]] | None = None,
    integrated: dict[str, IntegratedResult] | None = None,
) -> list[Insight]:
    """Evaluate every rule against the supplied measurements and return the findings."""
    schedules = schedules or {}
    paging = paging or {}
    sweeps = sweeps or {}
    integrated = integrated or {}
    for name, value, expected in (
        ("schedules", schedules, ScheduleResult),
        ("paging", paging, PagingResult),
        ("integrated", integrated, IntegratedResult),
    ):
        if not isinstance(value, dict) or not all(
            isinstance(item, expected) for item in value.values()
        ):
            raise ValidationError(
                [FieldError(name, f"must be a dict of {expected.__name__} values")]
            )
    if not isinstance(sweeps, dict) or not all(
        isinstance(key, str) and isinstance(value, dict) for key, value in sweeps.items()
    ):
        raise ValidationError([FieldError("sweeps", "must be a dict of frame-to-fault dicts")])
    findings: list[Insight] = []
    for rule in (
        lambda: _rule_sched_best_wait(schedules),
        lambda: _rule_sched_rr_response(schedules),
        lambda: _rule_sched_ctx_cost(schedules),
    ):
        result = rule()
        if result is not None:
            findings.append(result)
    findings.extend(_rule_sched_idle(schedules))
    best = _rule_page_best(paging)
    if best is not None:
        findings.append(best)
    findings.extend(_rule_page_belady(sweeps))
    findings.extend(_rule_page_thrash(paging))
    findings.extend(_rule_page_compulsory(paging))
    findings.extend(_rule_integ_interleave(integrated))
    findings.extend(_rule_integ_local_neutral(integrated))
    return findings
