"""Golden and edge tests for page replacement (doc 07 sections 3 and 4)."""

import pytest

from ossim import compare_paging, simulate_paging

ALGO_MAP = {"FIFO": "FIFO", "LRU": "LRU", "Optimal": "OPTIMAL"}


def _assert_paging(result, expected, check_steps=False):
    """Compare a paging result to a golden entry, optionally including every step."""
    assert result.faults == expected["faults"]
    assert result.hits == expected["hits"]
    assert result.hit_ratio == pytest.approx(expected["hit_ratio"], abs=1e-4)
    assert result.fault_ratio == pytest.approx(expected["fault_ratio"], abs=1e-4)
    if check_steps and "steps" in expected:
        assert [(s.ref, list(s.frames), s.fault, s.slot, s.victim) for s in result.steps] == [
            (
                s["ref"],
                s["frames"],
                s["fault"],
                s["slot"],
                s["victim"],
            )
            for s in expected["steps"]
        ]


@pytest.mark.parametrize(
    "key",
    [
        "classic20_f3",
        "short10_f3",
        "belady_f3",
        "belady_f4",
        "short10_f1",
        "short10_f5",
    ],
)
def test_paging_goldens(golden, key):
    """All golden strings and frame counts match for all three algorithms."""
    entry = golden["paging"][key]
    for golden_name, algo in ALGO_MAP.items():
        result = simulate_paging(entry["refs"], entry["frames"], algo)
        _assert_paging(result, entry[golden_name], check_steps=True)


def test_headline_paging_numbers(golden):
    """The classic string produces 15, 12 and 9 faults at three frames."""
    refs = golden["paging"]["classic20_f3"]["refs"]
    results = compare_paging(refs, 3)
    assert [results[name].faults for name in ("FIFO", "LRU", "OPTIMAL")] == [15, 12, 9]


def test_short_string_headline(golden):
    """The short string produces 9, 8 and 6 faults at three frames."""
    refs = golden["paging"]["short10_f3"]["refs"]
    results = compare_paging(refs, 3)
    assert [results[name].faults for name in ("FIFO", "LRU", "OPTIMAL")] == [9, 8, 6]


def test_one_frame_faults_every_time():
    """With one frame every reference faults, for every policy."""
    refs = (7, 0, 1, 2, 0, 3, 0, 4, 2, 3)
    assert all(simulate_paging(refs, 1, algo).faults == 10 for algo in ALGO_MAP.values())


def test_frames_above_distinct_pages():
    """Unused slots stay empty and faults equal distinct pages."""
    result = simulate_paging((1, 2, 1, 3), 12, "LRU")
    assert result.faults == result.distinct_pages == 3
    assert all(None in step.frames for step in result.steps)


def test_single_reference():
    """A one-item string has one fault and no hits."""
    result = simulate_paging((4,), 3, "FIFO")
    assert (result.faults, result.hits, result.hit_ratio) == (1, 0, 0.0)


def test_all_references_same_page():
    """A repeated page faults once and hits on every later reference."""
    result = simulate_paging((2,) * 8, 3, "LRU")
    assert (result.faults, result.hits) == (1, 7)


def test_optimal_tie_breaks_by_earliest_load():
    """Pages never used again are evicted in load order."""
    result = simulate_paging((1, 2, 3, 4), 3, "OPTIMAL")
    assert [step.victim for step in result.steps if step.fault] == [None, None, None, 1]


def test_lru_and_fifo_differ_on_hit():
    """A hit refreshes LRU recency but not FIFO load time."""
    refs = (1, 2, 1, 3)
    assert simulate_paging(refs, 2, "FIFO").steps[3].victim == 1
    assert simulate_paging(refs, 2, "LRU").steps[3].victim == 2


def test_lowest_empty_slot_used():
    """Faults with free frames write into the lowest-numbered empty slot."""
    result = simulate_paging((1, 2, 3), 4, "FIFO")
    assert [step.slot for step in result.steps] == [0, 1, 2]
    assert all(step.victim is None for step in result.steps)
