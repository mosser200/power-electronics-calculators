"""Cold voltage and MPPT string bounds.

For signed fractional β, Voc,cold = Voc(1 + β ΔT). Bound series count with floor and ceiling.
Source: Holt, NEC 690.7 worked examples.
Method and input conventions: https://yasser-engineering.com/tools/pv-string-sizing-calculator/
"""

import math

TABLE = [
    (24, 20, 1.02),
    (19, 15, 1.04),
    (14, 10, 1.06),
    (9, 5, 1.08),
    (4, 0, 1.10),
    (-1, -5, 1.12),
    (-6, -10, 1.14),
    (-11, -15, 1.16),
    (-16, -20, 1.18),
    (-21, -25, 1.20),
    (-26, -30, 1.21),
    (-31, -35, 1.23),
    (-36, -40, 1.25),
]


def k_table(t):
    if t >= 25:
        return 1.0
    tt = math.floor(t)  # entre deux bandes : la plus froide
    for hi, lo, k in TABLE:
        if lo <= tt <= hi or (tt > hi and hi == 24):
            return k
    raise ValueError


def size(m, site, inv, ns=None, np_=1):
    voc, vmp, isc, imp, pmod = m["voc"], m["vmp"], m["isc"], m["imp"], m["pmod"]
    rel = (lambda c, ref: c / ref) if m["bu"] == "v" else (lambda c, ref: c / 100)
    bv = rel(m["bvoc"], voc)
    if site["meth"] == "coef":
        k = 1 + bv * (site["tmin"] - 25) if site["tmin"] < 25 else 1.0
    elif site["meth"] == "table":
        k = k_table(site["tmin"])
    else:
        k = 1.2
    VocMax = voc * k
    if m.get("bvmp") is not None:
        bvm = rel(m["bvmp"], vmp)
    elif m.get("gpm") is not None:
        bvm = (m["gpm"] - m["aisc"]) / 100
    else:
        bvm = bv
    if site["tcm"] == "noct":
        Tc = site["tmax"] + (m["noct"] - 20) / 80 * site["gmax"] / 10
        G = site["gmax"]
    else:
        Tc = site["tcell"]
        G = 1000
    VmpHot = vmp * (1 + bvm * (Tc - 25))
    if site["meth"] == "ute12":
        VmpCold = 1.2 * vmp
    else:
        VmpCold = vmp * (1 + bvm * (site["tmin"] - 25)) if site["tmin"] < 25 else vmp
    lim = min(inv["vdc"], m["vsys"]) if m.get("vsys") else inv["vdc"]
    NsMax = int(lim // VocMax)
    NsMin = max(1, math.ceil(inv["mpmin"] / VmpHot))
    NsMc = int(inv["mpmax"] // VmpCold)
    Ns = ns or NsMax
    Imx = 1.25 * isc
    return dict(
        k=k,
        VocMax=VocMax,
        Tc=Tc,
        bvm=bvm,
        VmpHot=VmpHot,
        VmpCold=VmpCold,
        NsMax=NsMax,
        NsMin=NsMin,
        NsMc=NsMc,
        Imx=Imx,
        NpMax=int(inv["iscx"] // Imx),
        IscHot=isc * G / 1000 * (1 + m["aisc"] / 100 * (Tc - 25)),
        sVoc=Ns * VocMax,
        sVmpH=Ns * VmpHot,
        sVmpC=Ns * VmpCold,
        Parr=Ns * np_ * inv["nmp"] * pmod,
        Ns=Ns,
    )


def form(m, site, inv, ns, np_):
    d = {}
    d.update(m)
    d.update(site)
    d.update(inv)
    d["ns"] = ns
    d["np"] = np_
    return {k: v for k, v in d.items()}


def add(name, m, s, i, ns, np_, pub=None):
    cases[name] = dict(
        inputs=form(m, s, i, ns, np_), ref=size(m, s, i, ns, np_), pub=pub or {}
    )


def compute(c):
    return size(c, c, c, c["ns"], c["np"])
