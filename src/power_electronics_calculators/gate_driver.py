"""Gate drive power and switching quantities.

Gate charge energy per cycle is Qg ΔV. Power scales with switching frequency.
Source: TI SLUA618A.
Method and input conventions: https://yasser-engineering.com/tools/gate-driver-calculator/
"""

import math


def compute(c):
    """Calcul à la main, équation par équation, sans partager de code avec la page."""
    E = {}
    f = c["fsw"] * 1e3
    dV = c["von"] - c["voff"]
    C1 = c["qgs"] * 1e-9 / (c["vpl"] - c["vgl"])
    C3 = (c["qg"] - c["qgs"] - c["qgd"]) * 1e-9 / (c["vgh"] - c["vpl"])
    Q = C1 * (c["vpl"] - c["voff"]) + c["qgd"] * 1e-9 + C3 * (c["von"] - c["vpl"])
    E["Q"] = Q * 1e9
    R1 = c["roh"] + c["rgon"] + c["rgi"]
    R2 = c["rol"] + c["rgoff"] + c["rgi"]
    E["Ion"] = dV / R1
    E["Ioff"] = dV / R2
    E["PG"] = Q * dV * f
    E["Pdrv"] = E["PG"] / 2 * (c["roh"] / R1 + c["rol"] / R2)
    tfv = c["qgd"] * 1e-9 / ((c["von"] - c["vpl"]) / R1)
    trv = c["qgd"] * 1e-9 / ((c["vpl"] - c["voff"]) / R2)
    E["dvon"] = c["vdc"] / tfv * 1e-9
    E["dvoff"] = c["vdc"] / trv * 1e-9
    E["tfv"] = tfv * 1e9
    E["trv"] = trv * 1e9
    E["tdon"] = R1 * C1 * math.log(dV / (c["von"] - c["vth"])) * 1e9
    E["tdoff"] = R2 * C3 * math.log(dV / (c["vpl"] - c["voff"])) * 1e9
    S = (c["dvx"] if c["dvx"] != "" else E["dvon"]) * 1e9
    Cgd = c["crss"] * 1e-12
    Ci = c["ciss"] * 1e-12
    ind = lambda R: R * Cgd * S * (1 - math.exp(-(c["vdc"] / S) / (R * Ci)))
    E["Vpk"] = c["voff"] + ind(R2)
    if c["rcl"] != "":
        E["Vpkc"] = c["voff"] + ind(c["rcl"] + c["rgi"])
    E["Voffreq"] = c["vthm"] - ind(R2)
    if c["boot"] == "yes":
        Iq, Il, Qls, Qrr, D = (
            c["iq"] * 1e-6,
            c["ilk"] * 1e-6,
            c["qls"] * 1e-9,
            c["qrr"] * 1e-9,
            c["dmax"] / 100,
        )
        E["an978"] = (
            2
            * (2 * Q + Iq / f + Qls + Il / f)
            / (c["vdd"] - c["vfb"] - c["vls"] - c["vmin"])
            * 1e9
        )
        E["slua887"] = (
            (Q + Il * D / f + Iq / f) / (c["vdd"] - c["vfb"] - c["vmin"]) * 1e9
        )
        E["slua618"] = (Q + Qrr + (Il + Iq) * D / f) / c["dvb"] * 1e9
        E["thumb"] = 10 * Q / (c["vdd"] - c["vfb"]) * 1e9
        Cb = max(E["an978"], E["slua887"], E["slua618"], E["thumb"]) * 1e-9
        E["Crec"] = Cb * 1e9
        E["hold_us"] = (
            (Cb * (c["vdd"] - c["vfb"] - c["vls"] - c["vmin"]) - Q - Qls - Qrr)
            / (Iq + Il)
            * 1e6
        )
        E["IF_mA"] = Q * f * 1e3
    E["tdead"] = (c["tdoff"] - c["tdon"] + c["dtpd"]) * c["kdt"]
    E["dVerr"] = c["tset"] * 1e-9 * f * c["vdc"]
    E["Pdt"] = (
        0
        if c["dev"] == "igbt"
        else (
            c["vsd"] * c["ild"] * 2 * c["tset"] * 1e-9 * f
            if c["wav"] == "dc"
            else 2 * c["tset"] * 1e-9 * f * c["vsd"] * c["ild"] / math.pi
        )
    )
    return E
