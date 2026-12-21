"""Heatsink resistance budget and temperature.

Steady state temperature rise ΔT = P Rθ. Distinguish shared sink from individual interfaces.
Source: International Rectifier AN-1057.
Method and input conventions: https://yasser-engineering.com/tools/heatsink-thermal-calculator/
"""

import math


def _is_num(val):
    if isinstance(val, bool) or val is None:
        return False
    try:
        x = float(val)
    except (TypeError, ValueError):
        return False
    return math.isfinite(x)


def compute(inputs):
    """Evaluate a single input mapping, including range checks."""
    tim_mode = str(inputs.get("tim_mode", "direct")).strip().lower()
    if tim_mode not in ("direct", "calc"):
        return {"ok": False, "error": "TIM mode must be 'direct' or 'calc'."}

    req = [
        ("pd_w", 0.01, 50000.0, "Power dissipation per device PD"),
        ("n_dev", 1.0, 48.0, "Number of devices N"),
        ("ta_c", -55.0, 200.0, "Ambient temperature TA"),
        ("tj_max_c", 25.0, 250.0, "Max junction temperature TJ,max"),
        ("rth_jc", 0.0, 500.0, "Junction-to-case resistance Rth,jc"),
        ("rvol_cm3", 20.0, 2000.0, "Volumetric resistance Rvol"),
    ]
    p = {}
    for key, lo, hi, label in req:
        raw = inputs.get(key)
        if not _is_num(raw):
            return {"ok": False, "error": f"{label} must be a finite number."}
        v = float(raw)
        if v < lo or v > hi:
            return {"ok": False, "error": f"{label} must be between {lo:g} and {hi:g}."}
        p[key] = v

    if abs(p["n_dev"] - round(p["n_dev"])) > 1e-9:
        return {"ok": False, "error": "Number of devices N must be a whole integer."}
    n_dev = int(round(p["n_dev"]))

    if p["ta_c"] >= p["tj_max_c"]:
        return {
            "ok": False,
            "error": "Ambient temperature TA must be strictly below TJ,max.",
        }

    # Interface resistance Rth,cs
    if tim_mode == "direct":
        raw_cs = inputs.get("rth_cs")
        if not _is_num(raw_cs):
            return {
                "ok": False,
                "error": "Case-to-sink resistance Rth,cs must be a finite number.",
            }
        rth_cs = float(raw_cs)
        if rth_cs < 0.0 or rth_cs > 100.0:
            return {
                "ok": False,
                "error": "Case-to-sink resistance Rth,cs must be between 0 and 100 C/W.",
            }
    else:
        for k_name, lo, hi, lbl in [
            ("tim_t_mm", 0.005, 20.0, "TIM thickness t"),
            ("tim_k", 0.05, 500.0, "TIM thermal conductivity k"),
            ("tim_a_mm2", 1.0, 100000.0, "Contact area Ac"),
        ]:
            raw_v = inputs.get(k_name)
            if not _is_num(raw_v):
                return {"ok": False, "error": f"{lbl} must be a finite number."}
            val = float(raw_v)
            if val < lo or val > hi:
                return {
                    "ok": False,
                    "error": f"{lbl} must be between {lo:g} and {hi:g}.",
                }
            p[k_name] = val
        # Rth,cs = t [m] / (k [W/(m*K)] * Ac [m^2])
        rth_cs = (p["tim_t_mm"] * 1e-3) / (p["tim_k"] * (p["tim_a_mm2"] * 1e-6))

    # Optional candidate heatsink Rth,sa
    raw_cand = inputs.get("rth_sa_cand", "")
    if raw_cand is None or (isinstance(raw_cand, str) and raw_cand.strip() == ""):
        rth_sa_cand = None
    else:
        if not _is_num(raw_cand):
            return {
                "ok": False,
                "error": "Candidate heatsink Rth,sa must be empty or a finite number.",
            }
        rth_sa_cand = float(raw_cand)
        if rth_sa_cand < 0.0 or rth_sa_cand > 500.0:
            return {
                "ok": False,
                "error": "Candidate heatsink Rth,sa must be between 0 and 500 C/W.",
            }

    pd = p["pd_w"]
    ta = p["ta_c"]
    tj_max = p["tj_max_c"]
    rth_jc = p["rth_jc"]
    p_total = n_dev * pd
    warnings = []

    # Required max heatsink Rth,sa (TI SLVA462 Eq. 4 / AN-1057 p. 12)
    rth_sa_req = (tj_max - ta - pd * (rth_jc + rth_cs)) / p_total
    dt_sa_req = rth_sa_req * p_total

    if rth_sa_req <= 0.0:
        warnings.append(
            "Internal junction-to-sink rise exceeds TJ,max - TA: no passive heatsink can meet TJ,max without lowering PD, Rth,jc, Rth,cs, or TA."
        )
        vol_est_cm3 = 0.0
    else:
        vol_est_cm3 = p["rvol_cm3"] / rth_sa_req

    # Evaluate temperatures using candidate Rth,sa if given, else required Rth,sa (clamped >= 0)
    rth_sa_used = rth_sa_cand if rth_sa_cand is not None else max(0.0, rth_sa_req)
    rth_ja_eff = rth_jc + rth_cs + n_dev * rth_sa_used
    if rth_ja_eff <= 0.0:
        return {
            "ok": False,
            "error": "Total effective thermal resistance Rth,ja must be strictly above 0 C/W.",
        }

    ts_c = ta + p_total * rth_sa_used
    tc_c = ts_c + pd * rth_cs
    tj_c = tc_c + pd * rth_jc
    tj_margin_c = tj_max - tj_c
    pd_max_w = (tj_max - ta) / rth_ja_eff
    derating_mw_c = 1000.0 / rth_ja_eff

    if rth_sa_cand is not None:
        if tj_c > tj_max:
            warnings.append(
                f"Candidate heatsink is undersized: TJ = {tj_c:.1f} C exceeds TJ,max = {tj_max:.1f} C."
            )
        elif tj_margin_c < 15.0:
            warnings.append(
                f"Low thermal safety margin ({tj_margin_c:.1f} C < 15 C): consider a lower-Rth heatsink or forced airflow."
            )

    return {
        "ok": True,
        "outputs": {
            "rth_cs_eff": rth_cs,
            "p_total_w": p_total,
            "rth_sa_req": rth_sa_req,
            "dt_sa_req": dt_sa_req,
            "vol_est_cm3": vol_est_cm3,
            "rth_ja_eff": rth_ja_eff,
            "ts_c": ts_c,
            "tc_c": tc_c,
            "tj_c": tj_c,
            "tj_margin_c": tj_margin_c,
            "pd_max_w": pd_max_w,
            "derating_mw_c": derating_mw_c,
        },
        "warnings": warnings,
    }
