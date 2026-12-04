"""Palette and chart defaults shared by every UI component."""

PALETTE = (
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#6250d6",
    "#eda100",
    "#e87ba4",
    "#008300",
    "#e34948",
)
IDLE_COLOR = "#b4b2a9"
FAULT_COLOR = "#d03b3b"
HIT_COLOR = "#0ca30c"
ACCENT = "#2a78d6"


def color_for_index(index: int) -> str:
    """Return a stable colour for a process by its input position."""
    return PALETTE[index % len(PALETTE)]


def color_for_pid(pid: str, order: tuple[str, ...]) -> str:
    """Return the fixed colour assigned to a pid in input order."""
    return IDLE_COLOR if pid == "IDLE" else color_for_index(order.index(pid))
