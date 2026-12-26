"""PWM conversion between bus and line voltage.

For sinusoidal modulation, VLL,rms = √3 m Vdc/(2√2). Check the modulation convention.
Source: Sabry, JESA, equations 14–15.
Method and input conventions: https://yasser-engineering.com/tools/three-phase-inverter-calculator/
"""

import math
import re

FIELDS = {
    "dc_v": [0.1, 100000, []],
    "line_v": [0.01, 100000, ["voltage"]],
    "m": [0.0001, 5, ["index"]],
}
MODES = ["voltage", "index"]
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def evaluate(a, mode):
    v = a["dc_v"]
    k = math.sqrt(3 / 8)
    line = a["line_v"] if mode == "voltage" else v * k * a["m"]
    idx = a["m"] if mode == "index" else line / (v * k)
    lim = 2 / math.sqrt(3)

    def fits(x):
        return idx <= x or math.isclose(idx, x, rel_tol=1e-12)

    return dict(
        line_v=line,
        m=idx,
        spwm_v=k * v,
        svpwm_v=v / math.sqrt(2),
        spwm_dc_v=line / k,
        svpwm_dc_v=line * math.sqrt(2),
        spwm_ok=fits(1),
        svpwm_ok=fits(lim),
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
