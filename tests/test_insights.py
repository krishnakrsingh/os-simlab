"""Rule-engine acceptance tests (doc 06 T07 and doc 03 section 6)."""

import pytest

from ossim import (
    BELADY_STRING,
    belady_demo,
    compare_integrated,
    compare_paging,
    compare_scheduling,
    frame_sweep,
    generate_insights,
)

SHORT = (7, 0, 1, 2, 0, 3, 0, 4, 2, 3)


@pytest.fixture
def measurements(sample_processes):
    """Build the standard comparison set used by the insights acceptance criteria."""
    return {
        "schedules": compare_scheduling(
            sample_processes, algorithms=("FCFS", "SJF", "PRIORITY", "RR")
        ),
        "paging": compare_paging(SHORT, 3),
        "sweeps": {},
        "integrated": {
            **{
                f"global_{name}": result
                for name, result in compare_integrated(
                    sample_processes, 6, "global", "FIFO"
                ).items()
            },
            **{
                f"local_{name}": result
                for name, result in compare_integrated(sample_processes, 8, "local", "FIFO").items()
            },
        },
    }


def test_accepted_ids_present(measurements):
    """The sample data triggers all six required insights."""
    ids = {item.id for item in generate_insights(**measurements)}
    assert {
        "SCHED_BEST_WAIT",
        "SCHED_RR_RESPONSE",
        "SCHED_CTX_COST",
        "PAGE_BEST",
        "INTEG_INTERLEAVE",
        "INTEG_LOCAL_NEUTRAL",
    } <= ids


def test_best_wait_names_sjf_and_number(measurements):
    """The waiting-time insight quotes SJF and 5.25."""
    insights = generate_insights(**measurements)
    best = next(item for item in insights if item.id == "SCHED_BEST_WAIT")
    assert "SJF" in best.message
    assert "5.25" in best.message


def test_interleave_quotes_12_and_20(measurements):
    """The integration insight quotes both FIFO fault totals."""
    insight = next(
        item for item in generate_insights(**measurements) if item.id == "INTEG_INTERLEAVE"
    )
    assert "12" in insight.message and "20" in insight.message and "66.7" in insight.message


def test_belady_only_with_supplied_sweep():
    """PAGE_BELADY appears only when a FIFO sweep with the anomaly is supplied."""
    sweep = frame_sweep(BELADY_STRING, "FIFO", 4)
    demo = belady_demo()
    assert demo["anomaly_detected"] is True
    assert any(item.id == "PAGE_BELADY" for item in generate_insights(sweeps={"FIFO": sweep}))
    assert not any(item.id == "PAGE_BELADY" for item in generate_insights(sweeps={}))


def test_every_insight_has_evidence_and_a_number(measurements):
    """No rule emits generic prose: each finding has evidence and a measured number."""
    for insight in generate_insights(**measurements):
        assert insight.evidence
        assert any(char.isdigit() for char in insight.message)
        assert insight.severity in ("info", "warn")


def test_empty_input_produces_nothing():
    """No measurements mean no findings."""
    assert generate_insights() == []
