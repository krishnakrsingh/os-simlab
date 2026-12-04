"""CLI exit codes, output and registry-driven choices (doc 07 section 8)."""

from ossim.cli import _parser, main


def test_sched_all_prints_four_rows(capsys):
    """The sched comparison table has one row per registered scheduler."""
    code = main(["sched", "--input", "examples/sample_processes.json", "--algo", "all"])
    out = capsys.readouterr().out
    assert code == 0
    assert all(name in out for name in ("FCFS", "SJF", "PRIORITY", "RR"))


def test_invalid_json_returns_two(capsys, tmp_path):
    """A malformed input file produces a field error on stderr and exit code 2."""
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    code = main(["sched", "--input", str(path)])
    captured = capsys.readouterr()
    assert code == 2
    assert "input" in captured.err


def test_paging_all_prints_headline_numbers(capsys):
    """Paging comparison prints 9, 8 and 6 for the short string."""
    code = main(["paging", "--refs", "7 0 1 2 0 3 0 4 2 3", "--frames", "3", "--algo", "all"])
    out = capsys.readouterr().out
    assert code == 0
    assert "9" in out and "8" in out and "6" in out


def test_belady_command(capsys):
    """The belady command prints both fault counts and the flag."""
    assert main(["belady"]) == 0
    out = capsys.readouterr().out
    assert "9" in out and "10" in out


def test_integrated_all_prints_headline(capsys):
    """The integrated comparison shows FCFS 12 and RR 20 for the sample."""
    code = main(
        [
            "integrated",
            "--input",
            "examples/sample_processes.json",
            "--frames",
            "6",
            "--alloc",
            "global",
            "--page-algo",
            "fifo",
            "--sched",
            "all",
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "FCFS" in out and "12" in out and "RR" in out and "20" in out


def test_cli_writes_exports(tmp_path):
    """CSV and JSON export flags write non-empty files."""
    csv_path = tmp_path / "out.csv"
    json_path = tmp_path / "out.json"
    code = main(
        [
            "sched",
            "--input",
            "examples/sample_processes.json",
            "--algo",
            "fcfs",
            "--csv",
            str(csv_path),
            "--json",
            str(json_path),
        ]
    )
    assert code == 0
    assert csv_path.read_text(encoding="utf-8").startswith("# timeline")
    assert '"algorithm": "FCFS"' in json_path.read_text(encoding="utf-8")


def test_registry_drives_cli_choices(monkeypatch):
    """A new registry key appears automatically in --algo choices."""
    from ossim.scheduling import SCHEDULERS

    monkeypatch.setitem(SCHEDULERS, "DEMO", lambda processes, quantum: [])
    parser = _parser()
    args = parser.parse_args(["sched", "--input", "x.json", "--algo", "DEMO"])
    assert args.algo == "DEMO"
