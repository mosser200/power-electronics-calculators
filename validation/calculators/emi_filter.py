"""Differential-mode input filter attenuation.

Use the LC transfer function and 20 log10 of amplitude ratio. Include damping where selected.
Source: TI SNVA489C.
Method and input conventions: https://yasser-engineering.com/tools/emi-filter-calculator/
"""

import sys
import math
import re

RANGES = {
    "v_in_v": [1, 1500],
    "v_in_max_v": [1, 1500],
    "v_out_v": [0.5, 1400, "buck_dm"],
    "i_out_a": [0.05, 500, "buck_dm"],
    "v_ripple_p2p_mv": [0.01, 50000, "ripple_dm"],
    "c_in_uf": [0.1, 50000, "buck_dm", "ripple_dm"],
    "f_sw_khz": [10, 10000],
    "v_max_dbuv": [0, 140, "buck_dm", "ripple_dm"],
    "l_f_uh": [0.1, 10000],
    "c_f_uf": [0.1, 50000, "damped_lc"],
    "att_cm_db": [0, 100],
    "c_y_nf": [0, 1000],
}
MODES = ["buck_dm", "ripple_dm", "damped_lc"]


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
        raw = inputs.get(key, 0 if key in ("att_cm_db", "c_y_nf") else None)
        if key == "v_in_max_v" or (mode == "damped_lc" and key == "v_in_v"):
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
    if (
        mode == "buck_dm"
        and "v_out_v" in p
        and "v_in_v" in p
        and p["v_out_v"] >= p["v_in_v"]
    ):
        errors["v_out_v"] = "Buck output must be less than the operating input."
    if (
        p.get("v_in_max_v") is not None
        and p.get("v_in_v") is not None
        and p["v_in_max_v"] < p["v_in_v"]
    ):
        errors["v_in_max_v"] = "Maximum voltage must cover the operating voltage."
    if "att_cm_db" in p and "c_y_nf" in p and bool(p["att_cm_db"]) != bool(p["c_y_nf"]):
        errors["att_cm_db"] = errors["c_y_nf"] = (
            "Use two positive values or set both to zero."
        )
    if not errors and mode != "damped_lc" and denominator(p) <= 0:
        errors["l_f_uh"] = errors["c_in_uf"] = errors["f_sw_khz"] = (
            "No positive Cfa at fs/10. Increase Lf, Cin or fs."
        )
    if p.get("c_y_nf") and p["c_y_nf"] * 1e-9 < 1000 / sys.float_info.max:
        errors["c_y_nf"] = "Capacitance is too small for a finite inductance."
    return p, mode, errors


def compute(inputs):
    p, mode, errors = validate(inputs)
    if errors:
        exc = ValueError(next(iter(errors.values())))
        exc.errors = errors
        raise exc
    return calculate(p, mode)


def calculate(p, mode):
    fs, lf = p["f_sw_khz"] * 1000, p["l_f_uh"] * 1e-6
    warnings = []
    duty = noise = ca = cb = fres = None
    if mode == "damped_lc":
        cf = base = p["c_f_uf"] * 1e-6
    else:
        base = p["c_in_uf"] * 1e-6
        if mode == "buck_dm":
            duty = p["v_out_v"] / p["v_in_v"]
            volts = p["i_out_a"] * math.sin(math.pi * duty) / (math.pi**2 * fs * base)
        else:
            volts = p["v_ripple_p2p_mv"] / 1000
        noise = 20 * math.log10(volts * 1e6)
        att = max(0, noise - p["v_max_dbuv"])
        ca = base / denominator(p)
        if att > 0:
            cb = 10 ** (att / 20) / (lf * (math.tau * fs) ** 2)
        else:
            warnings.append("Attenuation criterion inactive at fs.")
        cf = max(ca, cb or 0)
        fres = 1 / (math.tau * math.sqrt(lf * cf * base / (cf + base)))
        if p["l_f_uh"] > 10:
            warnings.append("Check inductor self-resonance and saturation above 10 µH.")
    f0 = 1 / (math.tau * math.sqrt(lf * cf))
    if mode == "damped_lc":
        att = max(0, 40 * math.log10(fs / f0))
        if f0 >= fs:
            warnings.append(
                "At or below cutoff the asymptote cannot predict attenuation."
            )
    cm = p["att_cm_db"] > 0 and p["c_y_nf"] > 0
    cy = 2 * p["c_y_nf"] if cm else None
    fc = fs / 10 ** (p["att_cm_db"] / 40) if cm else None
    leq = 1000 / ((math.tau * fc) ** 2 * (cy * 1e-9)) if cm else None
    if cm and leq > 50:
        warnings.append(
            "Estimated equivalent inductance exceeds 50 mH. Check self-resonance."
        )
    if p["c_y_nf"] > 10:
        warnings.append("Above 10 nF per line, review leakage current.")
    return dict(
        mode=mode,
        duty_cycle=duty,
        v_noise_dbuv=noise,
        att_dm_db=att,
        c_fa_uf=None if ca is None else ca * 1e6,
        c_fb_uf=None if cb is None else cb * 1e6,
        c_f_rec_uf=cf * 1e6,
        f_res_dm_khz=None if fres is None else fres / 1000,
        f_0_lc_khz=f0 / 1000,
        c_d_min_uf=4 * base * 1e6,
        r_d_opt_ohm=math.sqrt(lf / base),
        v_cd_min_v=None if p["v_in_max_v"] is None else 1.25 * p["v_in_max_v"],
        c_cm_nf=cy,
        f_c_cm_khz=fc / 1000 if cm else None,
        l_cm_mh=leq,
        warnings=warnings,
    )


def denominator(p):
    return (
        p["c_in_uf"]
        * 1e-6
        * (p["l_f_uh"] * 1e-6)
        * (math.tau * p["f_sw_khz"] * 1000 / 10) ** 2
        - 1
    )
