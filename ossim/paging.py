"""Page replacement algorithms and shared step bookkeeping (doc 03 section 4)."""

from typing import Callable, Optional, Sequence

from ossim.models import FrameStep, PagingResult
from ossim.validation import validate_algorithm_name, validate_paging_input

VictimFn = Callable[[list[Optional[int]], int, dict[int, int]], int]
HookFn = Callable[[int, int, dict[int, int]], None]


def _no_op(ref: int, index: int, load_time: dict[int, int]) -> None:
    """Do nothing; used as the default bookkeeping hook."""
    return None


def _run(
    refs: Sequence[int],
    frames: int,
    *,
    on_hit: HookFn,
    on_load: HookFn,
    choose_victim: VictimFn,
) -> list[FrameStep]:
    """Run the shared fault/hit loop with algorithm-specific victim bookkeeping."""
    slots: list[Optional[int]] = [None] * frames
    load_time: dict[int, int] = {}
    steps: list[FrameStep] = []
    for index, ref in enumerate(refs):
        fault = False
        slot: Optional[int] = None
        victim: Optional[int] = None
        if ref in slots:
            on_hit(ref, index, load_time)
        else:
            fault = True
            if None in slots:
                slot = slots.index(None)
            else:
                victim = choose_victim(slots, index, load_time)
                slot = slots.index(victim)
            slots[slot] = ref
            load_time[ref] = index
            on_load(ref, index, load_time)
        steps.append(FrameStep(index, ref, tuple(slots), fault, slot, victim))
    return steps


def _fifo(refs: Sequence[int], frames: int) -> list[FrameStep]:
    """Model FIFO: evict the page loaded longest ago; hits do not change load time."""
    return _run(
        refs,
        frames,
        on_hit=_no_op,
        on_load=_no_op,
        choose_victim=lambda slots, i, load: min(slots, key=lambda p: load[p]),
    )


def _lru(refs: Sequence[int], frames: int) -> list[FrameStep]:
    """Model LRU: evict the page whose most recent use is oldest."""
    last_used: dict[int, int] = {}

    def on_hit(ref: int, index: int, load_time: dict[int, int]) -> None:
        """Refresh recency on a hit."""
        last_used[ref] = index

    def on_load(ref: int, index: int, load_time: dict[int, int]) -> None:
        """Record recency on a load."""
        last_used[ref] = index

    return _run(
        refs,
        frames,
        on_hit=on_hit,
        on_load=on_load,
        choose_victim=lambda slots, i, load: min(slots, key=lambda p: last_used[p]),
    )


def _optimal(refs: Sequence[int], frames: int) -> list[FrameStep]:
    """Model Belady's OPT: evict the page used farthest in the future, ties by load time."""
    sequence = tuple(refs)

    def choose_victim(slots: list[Optional[int]], index: int, load: dict[int, int]) -> int:
        """Pick the page whose next use is farthest away, earliest loaded on a tie."""

        def next_use(page: int) -> float:
            """Return the next reference index of page, or infinity if never again."""
            for j in range(index + 1, len(sequence)):
                if sequence[j] == page:
                    return j
            return float("inf")

        return max(slots, key=lambda p: (next_use(p), -load[p]))

    return _run(refs, frames, on_hit=_no_op, on_load=_no_op, choose_victim=choose_victim)


def _mru(refs: Sequence[int], frames: int) -> list[FrameStep]:
    """Model MRU: evict the most recently used page."""
    last_used: dict[int, int] = {}

    def on_hit(ref: int, index: int, load_time: dict[int, int]) -> None:
        """Refresh recency on a hit."""
        last_used[ref] = index

    def on_load(ref: int, index: int, load_time: dict[int, int]) -> None:
        """Record recency on a load."""
        last_used[ref] = index

    return _run(
        refs,
        frames,
        on_hit=on_hit,
        on_load=on_load,
        choose_victim=lambda slots, i, load: max(slots, key=lambda p: last_used[p]),
    )


def _lfu(refs: Sequence[int], frames: int) -> list[FrameStep]:
    """Model LFU: evict the least frequently used page, ties by earliest load."""
    frequency: dict[int, int] = {}

    def on_hit(ref: int, index: int, load_time: dict[int, int]) -> None:
        """Count a hit."""
        frequency[ref] += 1

    def on_load(ref: int, index: int, load_time: dict[int, int]) -> None:
        """Start the count at one on a load."""
        frequency[ref] = 1

    return _run(
        refs,
        frames,
        on_hit=on_hit,
        on_load=on_load,
        choose_victim=lambda slots, i, load: min(slots, key=lambda p: (frequency[p], load[p])),
    )


def _clock(refs: Sequence[int], frames: int) -> list[FrameStep]:
    """Model Clock: a circular hand clears reference bits and evicts the first zero bit."""
    slots: list[int | None] = [None] * frames
    bits = [False] * frames
    pointer = 0
    steps: list[FrameStep] = []
    for index, ref in enumerate(refs):
        fault = False
        slot: int | None = None
        victim: int | None = None
        if ref in slots:
            bits[slots.index(ref)] = True
        else:
            fault = True
            if None in slots:
                slot = slots.index(None)
            else:
                while bits[pointer]:
                    bits[pointer] = False
                    pointer = (pointer + 1) % frames
                slot = pointer
                victim = slots[slot]
                pointer = (pointer + 1) % frames
            slots[slot] = ref
            bits[slot] = True
        steps.append(FrameStep(index, ref, tuple(slots), fault, slot, victim))
    return steps


PAGE_REPLACERS: dict[str, Callable[[Sequence[int], int], list[FrameStep]]] = {
    "FIFO": _fifo,
    "LRU": _lru,
    "OPTIMAL": _optimal,
    "MRU": _mru,
    "LFU": _lfu,
    "CLOCK": _clock,
}
PAGE_LABELS = {
    "FIFO": "FIFO",
    "LRU": "LRU",
    "OPTIMAL": "Optimal",
    "MRU": "MRU",
    "LFU": "LFU",
    "CLOCK": "Clock",
}


def _simulate_unchecked(refs: Sequence[int], frames: int, algorithm: str) -> PagingResult:
    """Run a replacer without the standalone 12-frame cap; only callers that validated use it."""
    name = algorithm.upper()
    steps = tuple(PAGE_REPLACERS[name](tuple(refs), frames))
    faults = sum(1 for step in steps if step.fault)
    total = len(steps)
    return PagingResult(
        algorithm=name,
        frames=frames,
        steps=steps,
        faults=faults,
        hits=total - faults,
        hit_ratio=round((total - faults) / total, 4) if total else 0.0,
        fault_ratio=round(faults / total, 4) if total else 0.0,
        distinct_pages=len(set(refs)),
    )


def simulate_paging(refs: Sequence[int], frames: int, algorithm: str) -> PagingResult:
    """Validate input, run one page replacer and return steps plus totals."""
    validate_algorithm_name(algorithm, "paging")
    validate_paging_input(refs, frames)
    return _simulate_unchecked(refs, frames, algorithm)


def compare_paging(
    refs: Sequence[int], frames: int, algorithms: Sequence[str] | None = None
) -> dict[str, PagingResult]:
    """Run several page replacers on the same string and key results by algorithm name."""
    validate_paging_input(refs, frames)
    names = tuple(algorithms) if algorithms is not None else tuple(PAGE_REPLACERS)
    for name in names:
        validate_algorithm_name(name, "paging")
    return {name: simulate_paging(refs, frames, name) for name in names}
