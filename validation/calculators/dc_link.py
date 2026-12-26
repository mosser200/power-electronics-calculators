"""DC-link RMS current and capacitance.

Buck input capacitor RMS current = Iout √(D(1−D)). Three-phase PWM uses the Kolar–Round expression.
Source: Kolar and Round, RMS current stress, 2006.
Method and input conventions: https://yasser-engineering.com/tools/dc-link-capacitor-calculator/
"""

import math

SQ3 = math.sqrt(3)


def compute(p):
    r = {}
    vdc, fsw, vrip = p["vdc"], p["fsw"] * 1e3, p["vrip"]
    dV = vrip / 100 * vdc
    if p["topo"] == "vsi3":
        M, c = p["m"], p["cosphi"]
        if p.get("load") == "i":
            IN = p["iph"]
        else:
            if c <= 0:
                return {"erreur attendue": "cos φ = 0 avec P imposée : courant infini"}
            Ihat = 4 * p["pkw"] * 1e3 / (3 * M * vdc * c)
            IN = Ihat / math.sqrt(2)
        Ihat = IN * math.sqrt(2)
        Ic = IN * math.sqrt(
            2 * M * (SQ3 / (4 * math.pi) + c * c * (SQ3 / math.pi - 9 * M / 16))
        )
        Cmin = Ihat / (4 * fsw * dV)
        r["I_ph,rms (A)"] = IN
    else:
        D = p["vout"] / vdc
        Iout = p["pkw"] * 1e3 / p["vout"]
        Ic = Iout * math.sqrt(D * (1 - D))
        Cmin = Iout * D * (1 - D) / (fsw * dV)
        r["D"] = D
    film = p["tech"] == "film"
    keep = (0.90 * 0.95) if film else (0.80 * 0.80)
    Cdes = Cmin / keep
    r["I_C,rms (A)"] = Ic
    r["C_min (µF)"] = Cmin * 1e6
    r["C_design (µF)"] = Cdes * 1e6
    r["E_design (J)"] = 0.5 * Cdes * vdc * vdc
    Tref = 70 if film else 85
    ta = p["ta"]
    kT = 1.0 if ta <= Tref else math.sqrt((105 - ta) / (105 - Tref))
    if p.get("cunit") not in ("", None) and p.get("iunit") not in ("", None):
        nC = math.ceil(Cdes * 1e6 / p["cunit"] - 1e-9)
        nI = math.ceil(Ic / (kT * p["iunit"]) - 1e-9)
        r["N_p"] = max(nC, nI)
    return r
