"""Battery current and nominal duration.

C-rate = current / rated Ah. Ideal hours = Ah / current.
Source: MIT Electric Vehicle Team, A Guide to Understanding Battery Specifications.
Method and input conventions: https://yasser-engineering.com/tools/battery-c-rate-calculator/
"""

import math
import re

FIELDS = {
    "capacity_ah": [0.000001, 1000000, []],
    "rate_c": [0.000001, 1000, ["rate"]],
    "current_a": [0.000001, 1000000, ["current"]],
    "minutes": [0.001, 100000000, ["duration"]],
}
MODES = ["rate", "current", "duration"]
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def evaluate(a, mode):
    q = a["capacity_ah"]
    if mode == "current":
        i = a["current_a"]
    elif mode == "rate":
        i = q * a["rate_c"]
    else:
        i = q * 60 / a["minutes"]
    h = q / i
    return dict(current_a=i, rate_c=i / q, minutes=60 * h, hours=h)


def reject(errors):
    return {
        "ok": False,
        "errors": errors,
        "error": next(iter(errors.values())),
        "outputs": {},
    }


def compute(inputs):
    if not isinstance(inputs, dict):
        return reject({"form": "Expected an object."})
    mode = inputs.get("mode") if MODES else None
    if MODES and mode not in MODES:
        return reject({"mode": "Select an input mode."})
    active = {k: v for k, v in FIELDS.items() if not v[2] or mode in v[2]}
    errors = {}
    if set(inputs) - set(active) - ({"mode"} if MODES else set()):
        errors["form"] = "Unknown or inactive input."
    a = {}
    for key, (low, high, _) in active.items():
        v = inputs.get(key)
        try:
            if isinstance(v, str):
                v = v.strip()
                if not DECIMAL.fullmatch(v):
                    raise ValueError
            elif type(v) not in (int, float):
                raise ValueError
            n = float(v)
            if not math.isfinite(n) or not low <= n <= high:
                raise ValueError
            a[key] = n
        except (ValueError, TypeError, OverflowError):
            errors[key] = f"Enter a number from {low} to {high}."
    if errors:
        return reject(errors)
    outputs = evaluate(a, mode)
    if not all(
        isinstance(v, bool) or (math.isfinite(v) and v >= 0) for v in outputs.values()
    ):
        return reject({"form": "Outside the model range."})
    return {"ok": True, "outputs": outputs, "errors": {}}
