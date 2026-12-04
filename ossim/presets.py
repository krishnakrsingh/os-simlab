"""Built-in teaching datasets, keyed by the names shown in the UI (doc 04 section 8)."""

from ossim.analysis import BELADY_STRING
from ossim.models import Process

SHORT_STRING = (7, 0, 1, 2, 0, 3, 0, 4, 2, 3)
CLASSIC_STRING = (7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1)

SAMPLE = (
    Process("P1", 0, 5, 2, (1, 2, 3, 1, 2)),
    Process("P2", 1, 3, 1, (4, 5, 4)),
    Process("P3", 2, 8, 3, (1, 2, 6, 7, 6, 1, 2, 7)),
    Process("P4", 3, 6, 2, (3, 8, 3, 9, 8, 3)),
)
IDLE_GAP = (Process("A", 0, 2, 0, (1, 2)), Process("B", 5, 3, 0, (3, 4, 5)))
TIE_BREAK = tuple(Process(pid, 0, 3, 1, (1, 2, 3)) for pid in ("A", "B", "C"))
REFS_NE_BURST = (
    Process("P1", 0, 4, 0, (1, 2, 3, 4, 5, 6)),
    Process("P2", 1, 3, 0, (1, 2)),
)

PRESETS: dict[str, dict] = {
    "sample": {"processes": SAMPLE, "refs": SHORT_STRING, "frames": 6, "quantum": 2},
    "classic_paging": {
        "processes": (Process("P1", 0, 4, 0, ()),),
        "refs": CLASSIC_STRING,
        "frames": 3,
        "quantum": 2,
    },
    "belady": {
        "processes": (Process("P1", 0, 4, 0, ()),),
        "refs": BELADY_STRING,
        "frames": 3,
        "quantum": 2,
    },
    "idle_gap": {"processes": IDLE_GAP, "refs": (1, 2, 3, 4, 5), "frames": 3, "quantum": 2},
    "tie_break": {"processes": TIE_BREAK, "refs": (1, 2, 3), "frames": 3, "quantum": 2},
    "refs_ne_burst": {
        "processes": REFS_NE_BURST,
        "refs": (1, 2, 3, 4, 5, 6),
        "frames": 3,
        "quantum": 2,
    },
}
