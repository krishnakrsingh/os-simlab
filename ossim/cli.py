"""Thin argparse CLI: text tables, optional CSV/JSON files and documented exit codes."""

import json
import sys
from argparse import ArgumentParser, Namespace
from typing import Sequence

from ossim.analysis import BELADY_STRING, belady_demo, frame_sweep
from ossim.exporters import integrated_to_csv, paging_to_csv, schedule_to_csv, to_json
from ossim.insights import generate_insights
from ossim.integrated import compare_integrated, simulate_integrated
from ossim.models import Process
from ossim.paging import PAGE_REPLACERS, compare_paging, simulate_paging
from ossim.scheduling import SCHEDULERS, compare_scheduling, schedule
from ossim.validation import (
    FieldError,
    ValidationError,
    parse_ref_string,
    processes_from_dicts,
)


def _parser() -> ArgumentParser:
    """Build the parser from the registries so new algorithms appear automatically."""
    parser = ArgumentParser(prog="ossim", description="OS SimLab command line interface")
    commands = parser.add_subparsers(dest="command", required=True)

    sched = commands.add_parser("sched", help="CPU scheduling")
    sched.add_argument("--input", required=True)
    sched.add_argument("--algo", type=str.upper, choices=[*SCHEDULERS, "ALL"], default=None)
    sched.add_argument("--quantum", type=int, default=None)
    sched.add_argument("--csv", default=None)
    sched.add_argument("--json", default=None)

    paging = commands.add_parser("paging", help="Page replacement")
    paging.add_argument("--refs", default=None)
    paging.add_argument("--input", default=None)
    paging.add_argument("--frames", type=int, default=None)
    paging.add_argument("--algo", type=str.upper, choices=[*PAGE_REPLACERS, "ALL"], default=None)
    paging.add_argument("--steps", action="store_true")
    paging.add_argument("--sweep", type=int, default=None)
    paging.add_argument("--csv", default=None)
    paging.add_argument("--json", default=None)

    integrated = commands.add_parser("integrated", help="Scheduling plus paging")
    integrated.add_argument("--input", required=True)
    integrated.add_argument("--frames", type=int, default=None)
    integrated.add_argument("--alloc", type=str.lower, choices=["global", "local"], default=None)
    integrated.add_argument("--page-algo", type=str.upper, choices=[*PAGE_REPLACERS], default=None)
    integrated.add_argument("--sched", type=str.upper, choices=[*SCHEDULERS, "ALL"], default=None)
    integrated.add_argument("--quantum", type=int, default=None)
    integrated.add_argument("--csv", default=None)
    integrated.add_argument("--json", default=None)

    commands.add_parser("belady", help="Show Belady's anomaly")

    insight = commands.add_parser("insights", help="Measurement-driven findings")
    insight.add_argument("--input", required=True)
    return parser


def _load_json(path: str) -> dict:
    """Load a JSON file or raise a ValidationError naming the bad input file."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValidationError([FieldError("input", f"cannot read {path}: {exc}")]) from exc
    if not isinstance(data, dict):
        raise ValidationError([FieldError("input", f"{path} must contain a JSON object")])
    return data


def _processes(data: dict) -> tuple[Process, ...]:
    """Extract and validate the processes list from a JSON payload."""
    if "processes" not in data:
        raise ValidationError([FieldError("processes", "is missing from the input file")])
    return processes_from_dicts(data["processes"])


def _config(data: dict) -> dict:
    """Return the optional config object, defaulting to an empty dict."""
    config = data.get("config", {})
    return config if isinstance(config, dict) else {}


def _print_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> None:
    """Print a fixed-width text table with one header and one line per row."""
    columns = list(zip(*rows)) if rows else [[] for _ in headers]
    widths = [
        max([len(str(header))] + [len(str(value)) for value in column])
        for header, column in zip(headers, columns)
    ]
    print("  ".join(str(header).ljust(width) for header, width in zip(headers, widths)))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(str(value).ljust(width) for value, width in zip(row, widths)))


def _write_outputs(args: Namespace, csv_text: str, json_text: str) -> None:
    """Write optional CSV and JSON exports requested on the command line."""
    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as handle:
            handle.write(csv_text)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(json_text)


def _run_sched(args: Namespace) -> int:
    """Handle the sched command and print a comparison or a single result."""
    data = _load_json(args.input)
    processes = _processes(data)
    config = _config(data)
    name = (args.algo or config.get("sched_algorithm", "FCFS")).lower()
    quantum = args.quantum if args.quantum is not None else config.get("quantum", 2)
    if name != "all":
        result = schedule(processes, name, quantum)
        _print_table(
            ["pid", "start", "end"],
            [(s.pid, s.start, s.end) for s in result.timeline],
        )
        print()
        _print_table(
            ["pid", "AT", "BT", "FS", "CT", "TAT", "WT", "RT"],
            [
                (
                    m.pid,
                    m.arrival,
                    m.burst,
                    m.first_start,
                    m.completion,
                    m.turnaround,
                    m.waiting,
                    m.response,
                )
                for m in result.per_process
            ],
        )
        print(
            f"averages: waiting {result.avg_waiting}, turnaround {result.avg_turnaround}, "
            f"response {result.avg_response}; switches {result.context_switches}; "
            f"total time {result.total_time}"
        )
        _write_outputs(args, schedule_to_csv(result), to_json(result))
        return 0
    results = compare_scheduling(processes, quantum)
    _print_table(
        ["algorithm", "avg_waiting", "avg_turnaround", "avg_response", "switches", "total_time"],
        [
            (
                name,
                r.avg_waiting,
                r.avg_turnaround,
                r.avg_response,
                r.context_switches,
                r.total_time,
            )
            for name, r in results.items()
        ],
    )
    _write_outputs(
        args, "\n\n".join(schedule_to_csv(r) for r in results.values()), to_json(results)
    )
    return 0


def _run_paging(args: Namespace) -> int:
    """Handle the paging command, including steps and frame sweeps."""
    if args.input:
        data = _load_json(args.input)
        refs_value = data.get("refs")
        if refs_value is None:
            raise ValidationError([FieldError("refs", "is missing from the input file")])
        if not isinstance(refs_value, (list, tuple)):
            raise ValidationError([FieldError("refs", "must be a list of integers")])
        refs = tuple(refs_value)
        config = _config(data)
        frames = args.frames if args.frames is not None else config.get("frames", 3)
        name = (args.algo or config.get("page_algorithm", "FIFO")).lower()
    else:
        if not args.refs:
            raise ValidationError([FieldError("refs", "provide --refs or --input")])
        refs = parse_ref_string(args.refs)
        frames = args.frames if args.frames is not None else 3
        name = (args.algo or "FIFO").lower()
    if name != "all":
        result = simulate_paging(refs, frames, name)
        if args.steps:
            _print_table(
                ["index", "ref", "frames", "fault", "victim"],
                [(s.index, s.ref, s.frames, int(s.fault), s.victim) for s in result.steps],
            )
            print()
        print(
            f"{result.algorithm}: faults {result.faults}, hits {result.hits}, "
            f"hit ratio {result.hit_ratio}, fault ratio {result.fault_ratio}, "
            f"distinct pages {result.distinct_pages}"
        )
        if args.sweep is not None:
            sweep = frame_sweep(refs, name, args.sweep)
            print(
                "sweep: "
                + ", ".join(f"{f} frames = {faults} faults" for f, faults in sweep.items())
            )
        _write_outputs(args, paging_to_csv(result), to_json(result))
        return 0
    results = compare_paging(refs, frames)
    _print_table(
        ["algorithm", "faults", "hits", "hit_ratio", "fault_ratio"],
        [(n, r.faults, r.hits, r.hit_ratio, r.fault_ratio) for n, r in results.items()],
    )
    if args.sweep is not None:
        for algorithm, result in results.items():
            sweep = frame_sweep(refs, algorithm, args.sweep)
            print(f"sweep {algorithm}: " + ", ".join(str(sweep[f]) for f in sorted(sweep)))
    _write_outputs(args, "\n\n".join(paging_to_csv(r) for r in results.values()), to_json(results))
    return 0


def _run_integrated(args: Namespace) -> int:
    """Handle the integrated command for one scheduler or all schedulers."""
    data = _load_json(args.input)
    processes = _processes(data)
    config = _config(data)
    frames = args.frames if args.frames is not None else config.get("frames", 6)
    alloc = args.alloc or config.get("allocation", "global")
    page_name = (args.page_algo or config.get("page_algorithm", "FIFO")).lower()
    name = (args.sched or config.get("sched_algorithm", "FCFS")).lower()
    quantum = args.quantum if args.quantum is not None else config.get("quantum", 2)
    if name != "all":
        result = simulate_integrated(processes, name, page_name, frames, alloc, quantum)
        _print_table(
            ["pid", "refs", "faults", "fault_ratio"],
            [(p.pid, p.refs, p.faults, p.fault_ratio) for p in result.per_process],
        )
        print(
            f"total faults {result.total_faults} of {result.total_refs} references "
            f"(ratio {result.fault_ratio}), {alloc} allocation, {result.page_algorithm}"
        )
        _write_outputs(args, integrated_to_csv(result), to_json(result))
        return 0
    results = compare_integrated(processes, frames, alloc, page_name, quantum)
    _print_table(
        ["scheduler", "total_faults", "total_refs", "fault_ratio"],
        [(n, r.total_faults, r.total_refs, r.fault_ratio) for n, r in results.items()],
    )
    _write_outputs(
        args, "\n\n".join(integrated_to_csv(r) for r in results.values()), to_json(results)
    )
    return 0


def _run_insights(args: Namespace) -> int:
    """Compute the documented comparisons and print every triggered insight."""
    data = _load_json(args.input)
    processes = _processes(data)
    schedules = compare_scheduling(processes)
    refs = tuple(data.get("refs", (7, 0, 1, 2, 0, 3, 0, 4, 2, 3)))
    paging = compare_paging(refs, 3)
    sweeps = {"FIFO": frame_sweep(BELADY_STRING, "FIFO", 4)}
    integrated = {
        **compare_integrated(processes, 6, "global", "FIFO"),
        **compare_integrated(processes, 8, "local", "FIFO"),
    }
    findings = generate_insights(
        schedules=schedules, paging=paging, sweeps=sweeps, integrated=integrated
    )
    for insight in findings:
        print(f"[{insight.severity}] {insight.title}: {insight.message}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Dispatch a CLI command; return 0 on success, 2 for bad input and 1 for bugs."""
    args = _parser().parse_args(argv)
    try:
        if args.command == "sched":
            return _run_sched(args)
        if args.command == "paging":
            return _run_paging(args)
        if args.command == "integrated":
            return _run_integrated(args)
        if args.command == "belady":
            demo = belady_demo()
            print(
                f"FIFO faults: {demo['low'].faults} at {demo['low'].frames} frames, "
                f"{demo['high'].faults} at {demo['high'].frames} frames. "
                f"Anomaly detected: {demo['anomaly_detected']}"
            )
            return 0
        return _run_insights(args)
    except ValidationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - unexpected errors are reported, not leaked
        print(f"unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
