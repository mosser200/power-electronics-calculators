"""Current sensing and thermal error.

V = IR, P = I²R. Apply shunt temperature coefficient and input offset.
Source: TI INA228 datasheet.
Method and input conventions: https://yasser-engineering.com/tools/current-sense-shunt-calculator/
"""

import math
import re

RANGES = {
    "i_max_a": [0.000001, 50000],
    "i_rms_a": [0.000001, 50000],
    "i_min_a": [1e-7, 50000],
    "v_sense_max_mv": [1, 5000],
    "r_shunt_mohm": [0.001, 100000000],
    "adc_bits": [8, 24],
    "r_tol_pct": [0, 10],
    "tcr_ppm": [0, 5000],
    "t_amb_c": [-55, 150],
    "rth_shunt": [0, 200],
    "vos_uv": [0, 50000],
    "gain_err_pct": [0, 10],
    "cap_ah": [0.1, 100000],
    "t_cc_h": [0.1, 8760],
}
MODES = []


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
        if key == "r_shunt_mohm":
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                p[key] = None
                continue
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
    if "adc_bits" in p and not p["adc_bits"].is_integer():
        errors["adc_bits"] = "Enter a whole number of bits."
    for key in ("i_rms_a", "i_min_a"):
        if key in p and "i_max_a" in p and p[key] > p["i_max_a"]:
            errors[key] = "Current cannot exceed the maximum."
    return p, mode, errors


def compute(inputs):
    p, mode, errors = validate(inputs)
    if errors:
        return {"ok": False, "error": next(iter(errors.values())), "errors": errors}
    return calculate(p, mode)


def calculate(p, mode):
    limit = p["v_sense_max_mv"] / p["i_max_a"]
    used = limit if p["r_shunt_mohm"] is None else p["r_shunt_mohm"]
    r_shunt_ohm = used / 1000
    warnings = []
    if used > limit:
        warnings.append(
            "ADC saturation at Imax. The nominal voltage exceeds full scale."
        )
    elif used == limit:
        warnings.append(
            "Full-scale boundary only. Select a smaller nominal resistance with margin."
        )

    v_shunt_min_v = p["i_min_a"] * r_shunt_ohm
    v_shunt_rms_v = p["i_rms_a"] * r_shunt_ohm
    p_rms_w = p["i_rms_a"] ** 2 * r_shunt_ohm
    p_peak_w = p["i_max_a"] ** 2 * r_shunt_ohm
    dt_shunt_c = p_rms_w * p["rth_shunt"]
    t_shunt_c = p["t_amb_c"] + dt_shunt_c
    if t_shunt_c > 125:
        warnings.append(
            "High shunt temperature. Check the resistor derating curve and mounting."
        )

    e_tcr = p["tcr_ppm"] * 1e-6 * abs(t_shunt_c - 25)
    r_drift_pct = e_tcr * 100
    i_lsb_a = p["i_max_a"] / 2 ** int(p["adc_bits"])
    e_tol, e_gain = p["r_tol_pct"] / 100, p["gain_err_pct"] / 100
    vos_v = p["vos_uv"] * 1e-6
    e_os_min, e_os_rms = vos_v / v_shunt_min_v, vos_v / v_shunt_rms_v
    # Expand the two signed errors to avoid cancellation for small contributions.
    span = e_tol + e_tcr + e_os_min
    low = span * (1 - e_gain) + e_gain
    high = span * (1 + e_gain) + e_gain
    err_min_wc_pct = 100 * max(abs(low), abs(high))
    err_min_rss_pct = 100 * math.hypot(e_tol, e_tcr, e_gain, e_os_min)
    err_rms_rss_pct = 100 * math.hypot(e_tol, e_tcr, e_gain, e_os_rms)
    if used < limit <= used * (1 + e_tol + e_tcr):
        warnings.append(
            "Full-scale margin exhausted by shunt tolerance and temperature drift."
        )
    if err_min_wc_pct > 5:
        dominant = e_os_min > max(e_tol, e_tcr, e_gain)
        warnings.append(
            "Worst-case error at Imin exceeds 5%."
            + (" Offset is the largest term." if dominant else "")
        )
    i_offset_a = vos_v / r_shunt_ohm
    soc_drift_pct = 100 * i_offset_a * p["t_cc_h"] / p["cap_ah"]
    if soc_drift_pct > 2:
        warnings.append("Integrated offset exceeds two SOC percentage points.")

    return {
        "ok": True,
        "outputs": {
            "r_shunt_max_mohm": limit,
            "r_shunt_used_mohm": used,
            "v_shunt_max_mv": p["v_sense_max_mv"]
            if used == limit
            else used * p["i_max_a"],
            "v_shunt_rms_mv": v_shunt_rms_v * 1e3,
            "p_rms_w": p_rms_w,
            "p_peak_w": p_peak_w,
            "dt_shunt_c": dt_shunt_c,
            "t_shunt_c": t_shunt_c,
            "r_drift_pct": r_drift_pct,
            "i_lsb_ua": i_lsb_a * 1e6,
            "err_min_wc_pct": err_min_wc_pct,
            "err_min_rss_pct": err_min_rss_pct,
            "err_rms_rss_pct": err_rms_rss_pct,
            "i_offset_ma": i_offset_a * 1e3,
            "soc_drift_pct": soc_drift_pct,
        },
        "warnings": warnings,
    }
