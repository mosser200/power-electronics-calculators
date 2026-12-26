"""MPPT output current and clipping.

Battery power is limited by both PV power times efficiency and Vbat Imax.
Source: Morningstar, TriStar MPPT Wind Charging Control Info, p. 5.
Method and input conventions: https://yasser-engineering.com/tools/mppt-charge-controller-calculator/
"""

import math
import re

FIELDS = {
    "pv_w": [0.001, 10000000, []],
    "battery_v": [0.1, 2000, []],
    "limit_a": [0.001, 10000, []],
    "eff_pct": [0.1, 100, []],
}
MODES = []
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def evaluate(a, mode):
    pv, v, cap, eta = a["pv_w"], a["battery_v"], a["limit_a"], a["eff_pct"] / 100
    ceiling = v * cap
    bound = ceiling / eta
    limited = pv > bound and not math.isclose(pv, bound, rel_tol=1e-12)
    used = min(pv, bound)
    delivered = min(used * eta, ceiling)
    return dict(
        charge_a=min(delivered / v, cap),
        battery_w=delivered,
        ceiling_w=ceiling,
        pv_cap_w=bound,
        used_w=used,
        heat_w=used * (1 - eta),
        curtailed_w=max(0.0, pv - used) if limited else 0.0,
        limited=limited,
    )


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
