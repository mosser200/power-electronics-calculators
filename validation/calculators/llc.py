"""LLC tank design and gain checks.

First harmonic approximation with normalized frequency f/fr and fr = 1/(2π√(Lr Cr)).
Source: ST AN2450.
Method and input conventions: https://yasser-engineering.com/tools/llc-resonant-converter-calculator/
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


def fha_gain(fn, lam, q):
    """ST AN2450 Eq. 20: normalized FHA voltage gain M(fn, lambda, Q)."""
    a = 1.0 + lam - lam / (fn * fn)
    b = q * (fn - 1.0 / fn)
    return 1.0 / math.sqrt(a * a + b * b)


def compute(inputs):
    """Evaluate a single input mapping, including range checks."""
    req_fields = [
        ("vdc_min", 10.0, 1999.0, "Minimum DC input voltage Vdc,min"),
        ("vdc_nom", 10.0, 2000.0, "Nominal DC input voltage Vdc,nom"),
        ("vdc_max", 10.0, 2000.0, "Maximum DC input voltage Vdc,max"),
        ("vout", 1.0, 1500.0, "Regulated output voltage Vout"),
        ("pout", 1.0, 200000.0, "Maximum output power Pout"),
        ("fr_khz", 10.0, 2000.0, "Series resonant frequency fr"),
        ("fmax_khz", 10.0, 5000.0, "Maximum operating frequency fmax"),
        ("td_ns", 10.0, 5000.0, "Half-bridge dead time TD"),
        ("czvs_pf", 10.0, 50000.0, "Half-bridge node stray capacitance Czvs"),
        ("kq", 0.5, 0.98, "ZVS Q margin factor kQ"),
    ]
    p = {}
    for key, lo, hi, label in req_fields:
        raw = inputs.get(key)
        if not _is_num(raw):
            return {"ok": False, "error": f"{label} must be a finite number."}
        v = float(raw)
        if v < lo or v > hi:
            return {"ok": False, "error": f"{label} must be between {lo:g} and {hi:g}."}
        p[key] = v

    if not (p["vdc_min"] < p["vdc_nom"] < p["vdc_max"]):
        return {
            "ok": False,
            "error": "Input voltages must satisfy Vdc,min < Vdc,nom < Vdc,max.",
        }
    if p["fmax_khz"] <= p["fr_khz"]:
        return {
            "ok": False,
            "error": "Maximum frequency fmax must be strictly above resonant frequency fr.",
        }

    # Optional manual overrides (used for verification / custom tank analysis)
    opt_specs = [
        ("n_override", 0.05, 100.0, "Transformer turns ratio override n"),
        ("q_override", 0.02, 5.0, "Quality factor override Q"),
        ("lam_override", 0.02, 2.0, "Inductance ratio override lambda"),
    ]
    opt = {}
    for key, lo, hi, label in opt_specs:
        raw = inputs.get(key, "")
        if raw is None or (isinstance(raw, str) and raw.strip() == ""):
            opt[key] = None
        else:
            if not _is_num(raw):
                return {
                    "ok": False,
                    "error": f"{label} must be empty or a valid number.",
                }
            v = float(raw)
            if v < lo or v > hi:
                return {
                    "ok": False,
                    "error": f"{label} must be between {lo:g} and {hi:g}.",
                }
            opt[key] = v

    warnings = []
    # Step 1: turns ratio (AN2450 Eq. 54)
    n = (
        opt["n_override"]
        if opt["n_override"] is not None
        else p["vdc_nom"] / (2.0 * p["vout"])
    )

    # Step 2: required gains (AN2450 Eq. 55-56)
    m_max = (2.0 * n * p["vout"]) / p["vdc_min"]
    m_min = (2.0 * n * p["vout"]) / p["vdc_max"]
    if m_max <= 1.0:
        return {
            "ok": False,
            "error": "Maximum required gain Mmax must exceed 1.0 (check Vdc,min and turns ratio n).",
        }

    # Step 3: max normalized frequency (AN2450 Eq. 57)
    fn_max = p["fmax_khz"] / p["fr_khz"]

    # Step 4: reflected AC load resistance (AN2450 Eq. 58 / TI SLUAAL2 Eq. 26)
    r_ac = (8.0 / (math.pi * math.pi)) * (n * n) * (p["vout"] * p["vout"]) / p["pout"]

    # Step 5: inductance ratio lambda = Lr / Lm (AN2450 Eq. 59)
    if opt["lam_override"] is not None:
        lam = opt["lam_override"]
    else:
        if m_min >= 1.0:
            return {
                "ok": False,
                "error": "Minimum required gain Mmin must be below 1.0 for auto lambda sizing (check Vdc,max and n).",
            }
        lam = ((1.0 - m_min) / m_min) * (fn_max * fn_max) / (fn_max * fn_max - 1.0)

    # Step 6: max Q at full load / Vdc,min ZVS boundary (AN2450 Eq. 37, 60)
    q_max = (lam / m_max) * math.sqrt(
        1.0 / lam + (m_max * m_max) / (m_max * m_max - 1.0)
    )
    q_zvs1 = p["kq"] * q_max

    # Step 7: max Q at no-load / Vdc,max ZVS constraint (AN2450 Eq. 50, 61)
    td = p["td_ns"] * 1e-9
    czvs = p["czvs_pf"] * 1e-12
    denom_q2 = (lam + 1.0) * (fn_max * fn_max) - lam
    q_zvs2 = (2.0 / math.pi) * (lam * fn_max / denom_q2) * (td / (r_ac * czvs))

    # Step 8: chosen Q (AN2450 Eq. 62)
    q_zvs = opt["q_override"] if opt["q_override"] is not None else min(q_zvs1, q_zvs2)

    if q_zvs2 < q_zvs1 and opt["q_override"] is None:
        warnings.append(
            "No-load ZVS constraint (Qzvs,2) is tighter than full-load ZVS (Qzvs,1): magnetizing current is raised to discharge Czvs within TD."
        )
    if lam > 0.5:
        warnings.append(
            f"High inductance ratio lambda = {lam:.3f} (Ln = {1.0 / lam:.2f} < 2): circulating magnetizing current and light-load losses will be high."
        )
    if m_min <= 1.0 / (1.0 + lam):
        warnings.append(
            "Minimum required gain Mmin is at or below the no-load asymptote 1/(1+lambda): burst mode is required to regulate at zero load."
        )
    if q_zvs > q_max:
        warnings.append(
            "Selected Q exceeds the inductive-region boundary Qmax at Vdc,min: converter may lose ZVS under full load."
        )

    # Step 9: minimum operating frequency at full load / Vdc,min (AN2450 Eq. 63)
    ratio_q = min(q_zvs / q_max, 1.5)
    exp_m = 1.0 + (ratio_q**4)
    inner = 1.0 + (1.0 / lam) * (1.0 - 1.0 / (m_max**exp_m))
    fmin_khz = p["fr_khz"] / math.sqrt(inner)

    # Step 10: resonant tank components (AN2450 Eq. 64)
    fr = p["fr_khz"] * 1e3
    z0 = q_zvs * r_ac
    cr = 1.0 / (2.0 * math.pi * fr * z0)
    lr = z0 / (2.0 * math.pi * fr)
    lm = lr / lam
    lp_open = lr + lm
    fr2_khz = p["fr_khz"] * math.sqrt(lam / (1.0 + lam))
    k_coupling = math.sqrt(1.0 - lr / lp_open)
    m_at_fmin = fha_gain(fmin_khz / p["fr_khz"], lam, q_zvs)

    return {
        "ok": True,
        "outputs": {
            "n": n,
            "m_max": m_max,
            "m_min": m_min,
            "fn_max": fn_max,
            "r_ac_ohm": r_ac,
            "lambda": lam,
            "ln_ratio": 1.0 / lam,
            "q_max": q_max,
            "q_zvs1": q_zvs1,
            "q_zvs2": q_zvs2,
            "q_zvs": q_zvs,
            "fmin_khz": fmin_khz,
            "fr2_khz": fr2_khz,
            "z0_ohm": z0,
            "cr_nf": cr * 1e9,
            "lr_uh": lr * 1e6,
            "lm_uh": lm * 1e6,
            "lp_open_uh": lp_open * 1e6,
            "k_coupling": k_coupling,
            "m_at_fmin": m_at_fmin,
        },
        "warnings": warnings,
    }
