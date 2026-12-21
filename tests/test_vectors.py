"""Replay archived records without regenerating the numerical targets."""

from importlib import import_module
from pathlib import Path
import math
import json
import pytest

DATA = Path(__file__).parent / "data"


def records():
    for path in sorted(DATA.glob("*.json")):
        name = path.stem
        for item in json.loads(path.read_text(encoding="utf-8")):
            yield pytest.param(name, item, id=f"{name}-{item['id']}")


def compare(actual, target, rel):
    if isinstance(target, dict):
        assert isinstance(actual, dict)
        for key, v in target.items():
            assert key in actual
            compare(actual[key], v, rel)
    elif isinstance(target, list):
        assert len(actual) == len(target)
        for item, v in zip(actual, target):
            compare(item, v, rel)
    elif isinstance(target, bool):
        assert bool(actual) is target and type(actual).__name__ in ("bool", "bool_")
    elif isinstance(target, (float, int)):
        assert not isinstance(actual, bool)
        assert math.isfinite(actual) and math.isclose(
            actual, target, rel_tol=rel, abs_tol=1e-10
        ), (actual, target, rel)
    elif target in ("nan", "inf", "-inf") and not isinstance(actual, str):
        assert str(float(actual)) == target
    else:
        assert actual == target


@pytest.mark.parametrize("name,case", list(records()))
def test_replay(name, case):
    path = (
        "independent_" + name.removesuffix("_independent")
        if name.endswith("_independent")
        else "power_electronics_calculators." + name
    )
    compute = import_module(path).compute
    reject = case.get("expect_error") or not case.get("expect_ok", True)
    try:
        result = compute(case["inputs"])
    except ValueError as exc:
        assert reject and str(exc)
        result = {"ok": False, "errors": getattr(exc, "errors", {})}
    if reject:
        assert result["ok"] is False
        assert not result.get("outputs")
        if "error_field" in case:
            assert result["errors"][case["error_field"]]
        if "error_fields" in case:
            assert sorted(result["errors"]) == sorted(case["error_fields"])
        return
    if isinstance(result, dict):
        assert result.get("ok", True) is True
        assert not result.get("errors")
        warnings = " ".join(result.get("warnings", []))
        for word in case.get("warn_contains", []):
            assert word in warnings
        for word in case.get("warn_excludes", []):
            assert word not in warnings
        result = result.get("outputs", result)
    compare(result, case["expected"], case.get("tol_pct", 1e-5) / 100)
    published = case.get("published", {})
    for k, target in published.items():
        if k != "decimals":
            value = result[k]
            if "decimals" in published:
                value = round(value, published["decimals"])
            assert value == target
