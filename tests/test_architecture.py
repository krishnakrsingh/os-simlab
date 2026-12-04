"""Structural architecture checks (doc 07 section 7)."""

import ast
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import ossim
from ossim import Process

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "ossim"
APP = ROOT / "app"


def _imports(path: Path):
    """Yield (module, names) for each import statement in a Python file."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, None
        elif isinstance(node, ast.ImportFrom):
            yield node.module or "", tuple(alias.name for alias in node.names)


def test_core_is_stdlib_only():
    """A-01: every top-level import in ossim is from the standard library or ossim."""
    for path in CORE.glob("*.py"):
        for module, _ in _imports(path):
            root = module.split(".")[0]
            assert root in sys.stdlib_module_names or root == "ossim", (path.name, module)


def test_no_ui_in_core():
    """A-02: core modules never import Streamlit, Plotly, pandas or app."""
    banned = {"app", "streamlit", "plotly", "pandas"}
    for path in CORE.glob("*.py"):
        for module, _ in _imports(path):
            assert module.split(".")[0] not in banned, (path.name, module)


def test_ui_uses_only_public_api():
    """A-03: app modules import only public names from ossim."""
    for path in list(APP.glob("*.py")) + list((APP / "components").glob("*.py")):
        for module, names in _imports(path):
            if module and module.split(".")[0] == "ossim" and names:
                assert set(names) <= set(ossim.__all__), (path.name, names)


def test_results_are_frozen():
    """A-05: result dataclasses reject attribute assignment."""
    process = Process("P1", 0, 2)
    try:
        process.burst = 5
    except FrozenInstanceError:
        return
    raise AssertionError("Process is not frozen")
