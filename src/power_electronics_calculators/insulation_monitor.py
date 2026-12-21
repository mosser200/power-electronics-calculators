"""HV isolation and sensing bridge.

Solve the resistive divider under switched measurement loads. RC settling follows exp(−t/RC).
Source: TI TIDA-010232, TIDUEZ8D.
Method and input conventions: https://yasser-engineering.com/tools/bms-isolation-imd-calculator/
"""

import math
import re

RANGES = {
    "v_dc_v": [60, 2000],
    "r_st_kohm": [1, 10000],
    "r_sense_ohm": [1, 100000],
    "c_y_nf": [0.1, 100000],
    "r_isop_kohm": [0.1, 1000000, "forward"],
    "r_ison_kohm": [0.1, 1000000, "forward"],
    "v_p_v": [0.01, 2000, "inverse"],
    "v_n_v": [-2000, -0.01, "inverse"],
}
MODES = ["forward", "inverse"]


def validate(inputs):
    p, errors = {}, {}
    if not isinstance(inputs, dict):
        return p, None, {"form": "Enter the input fields."}
    mode = inputs.get("mode", MODES[0] if MODES else None)
    if MODES and mode not in MODES:
        return p, mode, {"mode": "Choose a listed mode."}
    for key, (lo, hi, *active) in RANGES.items():
        if active and mode not in active:
            continue
        raw = inputs.get(key)
        try:
            if type(raw) not in (int, float) and not (
                isinstance(raw, str)
                and re.fullmatch(
                    r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",
                    raw.strip(),
                )
            ):
                raise ValueError
            value = float(raw)
            if not math.isfinite(value):
                raise ValueError
        except (ValueError, OverflowError):
            errors[key] = "Enter a finite number in the unit shown."
            continue
        if not lo <= value <= hi:
            errors[key] = f"Enter a value from {lo} to {hi}."
        else:
            p[key] = value
    if mode == "inverse" and "v_dc_v" in p:
        if p.get("v_p_v", 0) >= p["v_dc_v"]:
            errors["v_p_v"] = "VP must be less than the bus voltage."
        if -p.get("v_n_v", 0) >= p["v_dc_v"]:
            errors["v_n_v"] = "VN must be above the negative bus voltage."
        if "v_p_v" in p and "v_n_v" in p and p["v_p_v"] - p["v_n_v"] >= p["v_dc_v"]:
            if not ("v_p_v" in errors or "v_n_v" in errors):
                errors["v_p_v"] = errors["v_n_v"] = (
                    "VP + |VN| must be less than the bus voltage."
                )
    return p, mode, errors


def compute(inputs):
    p, mode, errors = validate(inputs)
    if errors:
        return {"ok": False, "error": next(iter(errors.values())), "errors": errors}
    return calculate(p, mode)


def calculate(p, mode):
    v_dc = p["v_dc_v"]
    r_sense = p["r_sense_ohm"]
    r_branch = p["r_st_kohm"] * 1000 + r_sense
    if mode == "forward":
        r_isop = p["r_isop_kohm"] * 1000
        r_ison = p["r_ison_kohm"] * 1000
        v_p = v_dc / (1 + r_ison * (1 / r_isop + 1 / r_branch))
        v_n = -v_dc / (1 + r_isop * (1 / r_ison + 1 / r_branch))
    else:
        v_p = p["v_p_v"]
        v_n = p["v_n_v"]
        delta = v_dc - (v_p - v_n)
        r_isop = -r_branch * delta / v_n
        r_ison = r_branch * delta / v_p

    r_warn_ohm = 500.0 * v_dc
    r_fault_ohm = 100.0 * v_dc
    r_iso_min = min(r_isop, r_ison)
    r_iso_par = (r_isop * r_ison) / (r_isop + r_ison)
    r_spec = r_iso_min / v_dc
    i_leak_a = v_dc / r_iso_min

    # Divider & branch stress (TIDA-010232 Eq. 16 & 17)
    v_sense_max_v = v_dc * (r_sense / r_branch)
    v_sense_p_v = v_p * (r_sense / r_branch)
    v_sense_n_v = v_n * (r_sense / r_branch)
    i_branch_max_a = v_dc / r_branch
    p_branch_max_w = (v_dc * v_dc) / r_branch

    # TIDUEZ8D Fig. 1-7. Ideal bus, equal pole capacitors, one branch on.
    tau_s = 2 * p["c_y_nf"] * 1e-9 / (1 / r_isop + 1 / r_ison + 1 / r_branch)
    t_settle_3tau_s = 3 * tau_s
    warnings = []
    if r_spec < 100:
        warnings.append("FAULT below 100 ohms/V in this profile.")
    elif r_spec < 500:
        warnings.append("WARNING from 100 to below 500 ohms/V in this profile.")
    if v_sense_max_v > 1:
        warnings.append("Full-bus sense exceeds the 1 V reference range.")
    if t_settle_3tau_s > 1:
        warnings.append(
            "Slow RC settling. Estimated 3τ exceeds the 1 s review threshold."
        )

    return {
        "ok": True,
        "outputs": {
            "r_warn_kohm": r_warn_ohm / 1e3,
            "r_fault_kohm": r_fault_ohm / 1e3,
            "r_isop_kohm": r_isop / 1e3,
            "r_ison_kohm": r_ison / 1e3,
            "r_iso_min_kohm": r_iso_min / 1e3,
            "r_iso_par_kohm": r_iso_par / 1e3,
            "r_spec_ohm_per_v": r_spec,
            "i_leak_ma": i_leak_a * 1e3,
            "v_p_v": v_p,
            "v_n_v": v_n,
            "v_sense_p_mv": v_sense_p_v * 1e3,
            "v_sense_n_mv": v_sense_n_v * 1e3,
            "v_sense_max_mv": v_sense_max_v * 1e3,
            "i_branch_max_ma": i_branch_max_a * 1e3,
            "p_branch_max_w": p_branch_max_w,
            "tau_ms": tau_s * 1e3,
            "t_settle_3tau_ms": t_settle_3tau_s * 1e3,
        },
        "warnings": warnings,
    }
