"""The examples must run against teef as published on PyPI, never a local checkout."""

import tomllib
from pathlib import Path

import teef

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_teef_comes_from_pypi() -> None:
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
    (teef_entry,) = [p for p in lock["package"] if p["name"] == "teef"]
    assert teef_entry["source"] == {"registry": "https://pypi.org/simple"}
    version = tuple(int(part) for part in teef.__version__.split(".")[:3])
    assert version >= (0, 1, 3)
