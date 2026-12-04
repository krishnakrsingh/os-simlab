"""Every invalid-input row from doc 07 section 5, plus parsing and collection tests."""

from dataclasses import replace

import pytest

from ossim import (
    Process,
    ValidationError,
    parse_ref_string,
    processes_from_dicts,
    simulate_integrated,
    simulate_paging,
    validate_integrated_input,
    validate_paging_input,
    validate_processes,
)

BASE = Process("P1", 0, 5, 1, (1, 2))


def fields(exc: ValidationError) -> set[str]:
    """Return the set of field names carried by a ValidationError."""
    return {error.field for error in exc.errors}


def test_valid_base_input():
    """A normal process set validates cleanly."""
    validate_processes((BASE,))


@pytest.mark.parametrize("count", [0, 13])
def test_process_count(count):
    """Process count must be between 1 and 12."""
    rows = tuple(Process(f"P{i}", 0, 2) for i in range(count))
    with pytest.raises(ValidationError) as exc:
        validate_processes(rows)
    assert "processes" in fields(exc.value)


@pytest.mark.parametrize("pid", ["P1", "IDLE", "idle"])
def test_duplicate_and_reserved_pid(pid):
    """Duplicate and reserved pids are rejected."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((BASE, replace(BASE, pid=pid)))
    assert "pid" in fields(exc.value)


@pytest.mark.parametrize("pid", ["", "1A", "P 1", "ABCDEFGHIJK"])
def test_bad_pid(pid):
    """Pid syntax is enforced."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((replace(BASE, pid=pid),))
    assert "pid" in fields(exc.value)


@pytest.mark.parametrize("arrival", [-1, 1001, 2.5, "3", True, None])
def test_bad_arrival(arrival):
    """Arrival must be an integer 0..1000, never a bool or numeric string."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((replace(BASE, arrival=arrival),))
    assert "arrival" in fields(exc.value)


@pytest.mark.parametrize("burst", [0, 101, -4, 3.0, True])
def test_bad_burst(burst):
    """Burst must be an integer 1..100."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((replace(BASE, burst=burst),))
    assert "burst" in fields(exc.value)


@pytest.mark.parametrize("priority", [-1, 100, 1.5])
def test_bad_priority(priority):
    """Priority must be an integer 0..99."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((replace(BASE, priority=priority),))
    assert "priority" in fields(exc.value)


@pytest.mark.parametrize("ref", [-1, 1000, "a", 2.5, True])
def test_bad_ref(ref):
    """References must be integers 0..999."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((replace(BASE, refs=(ref,)),))
    assert "refs" in fields(exc.value)


def test_too_many_refs():
    """A reference string cannot exceed 200 entries."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((replace(BASE, refs=tuple([1] * 201)),))
    assert "refs" in fields(exc.value)


@pytest.mark.parametrize("quantum", [None, 0, 51, True])
def test_bad_quantum(quantum):
    """Round Robin needs an integer quantum 1..50."""
    with pytest.raises(ValidationError) as exc:
        validate_processes((BASE,), algorithm="RR", quantum=quantum)
    assert "quantum" in fields(exc.value)


@pytest.mark.parametrize(
    "call",
    [
        lambda: validate_processes((BASE,), algorithm="GHOST"),
        lambda: simulate_paging((1, 2), 3, "GHOST"),
    ],
)
def test_unknown_algorithm(call):
    """Unknown algorithm names raise a field error listing valid names."""
    with pytest.raises(ValidationError) as exc:
        call()
    assert "algorithm" in fields(exc.value)
    assert "FIFO" in str(exc.value) or "FCFS" in str(exc.value)


def test_empty_paging_refs():
    """Paging needs a non-empty reference string."""
    with pytest.raises(ValidationError) as exc:
        validate_paging_input((), 3)
    assert "refs" in fields(exc.value)


@pytest.mark.parametrize("frames", [0, 13, True, 2.5])
def test_bad_paging_frames(frames):
    """Standalone frame counts are integers 1..12."""
    with pytest.raises(ValidationError) as exc:
        validate_paging_input((1, 2), frames)
    assert "frames" in fields(exc.value)


@pytest.mark.parametrize("frames", [0, 65])
def test_bad_integrated_frames(frames):
    """Integrated frame counts are integers 1..64."""
    with pytest.raises(ValidationError) as exc:
        validate_integrated_input((BASE,), frames, "global")
    assert "frames" in fields(exc.value)


def test_empty_refs_in_integrated_mode():
    """Integrated mode requires references and names the offending process."""
    with pytest.raises(ValidationError) as exc:
        simulate_integrated((replace(BASE, refs=()),), "FCFS", "FIFO", 3, "global")
    assert "refs" in fields(exc.value)
    assert "P1" in str(exc.value)


def test_local_frames_below_processes():
    """Local allocation needs one frame per process."""
    with pytest.raises(ValidationError) as exc:
        validate_integrated_input((BASE, replace(BASE, pid="P2")), 1, "local")
    assert "frames" in fields(exc.value)


def test_unknown_allocation():
    """Only global and local allocations are accepted."""
    with pytest.raises(ValidationError) as exc:
        validate_integrated_input((BASE,), 4, "somewhere")
    assert "allocation" in fields(exc.value)


def test_parse_ref_string_errors_name_token():
    """Bad tokens are named in the field error."""
    with pytest.raises(ValidationError) as exc:
        parse_ref_string("7 a 1")
    assert "refs" in fields(exc.value)
    assert "a" in str(exc.value)


def test_parse_ref_string_valid():
    """Commas, spaces and empty tokens are ignored."""
    assert parse_ref_string("7 0,1 ,, 2") == (7, 0, 1, 2)


def test_all_errors_collected_together():
    """Three bad fields in one process produce three errors in one exception."""
    bad = Process("1A", -1, 0, 1, (1,))
    with pytest.raises(ValidationError) as exc:
        validate_processes((bad,))
    assert {"pid", "arrival", "burst"} <= fields(exc.value)


def test_processes_from_dicts_missing_keys():
    """Missing JSON keys raise field errors rather than KeyError."""
    with pytest.raises(ValidationError) as exc:
        processes_from_dicts([{"pid": "P1"}, {"pid": "P2", "arrival": 0}])
    assert {"arrival", "burst"} <= fields(exc.value)
    assert processes_from_dicts([{"pid": "P1", "arrival": 0, "burst": 2}]) == (Process("P1", 0, 2),)


def test_error_message_is_readable():
    """The exception string has one readable line per error."""
    try:
        validate_processes(
            (),
        )
    except ValidationError as exc:
        assert str(exc).startswith("processes:")
    else:
        pytest.fail("expected ValidationError")
