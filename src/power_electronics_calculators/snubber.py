"""RC and RCD clamp sizing.

Infer parasitics from the resonant frequency shift and compute clamp dissipation.
Source: Nexperia AN11160.
Method and input conventions: https://yasser-engineering.com/tools/snubber-calculator/
"""

import math

TWO_PI = 2 * math.pi


def rc(c):
    if c["mode"] == "meas":
        f0, f1, ca = c["f0"] * 1e6, c["f1"] * 1e6, c["cadd"] * 1e-12
        # résolution directe du système f0 = 1/(2π√(LC)), f1 = 1/(2π√(L(C+Ca))) par bissection sur C
        lo, hi = 1e-18, 1e-3
        for _ in range(300):
            C = math.sqrt(lo * hi)
            L = 1 / ((TWO_PI * f0) ** 2 * C)
            f1c = 1 / (TWO_PI * math.sqrt(L * (C + ca)))
            if f1c < f1:
                lo = C  # C trop petit : l'ajout de Ca abaisse trop la fréquence
            else:
                hi = C
        x = f0 / f1
    else:
        L, C = c["lp"] * 1e-9, c["cp"] * 1e-12
        f0 = 1 / (TWO_PI * math.sqrt(L * C))
        x = None
    k = c.get("kc", 2) if c.get("rule", "nxp") == "nxp" else 2
    CsN = k * C
    RsN = 1.5 * math.sqrt(L / CsN)
    CsT = 3 * C
    RsT = math.sqrt(L / C)
    Cs, Rs = (CsN, RsN) if c.get("rule", "nxp") == "nxp" else (CsT, RsT)
    Cu = c["csel"] * 1e-12 if c.get("csel") else Cs
    Ru = c["rsel"] if c.get("rsel") else Rs
    fs = c["fsw"] * 1e3
    ton = c["dmin"] / 100 / fs
    V, I = c["vdd"], c["irm"]
    out = dict(
        Cp=C,
        Lp=L,
        f0=f0,
        Z0p=math.sqrt(L / C),
        CsN=CsN,
        RsN=RsN,
        CsT=CsT,
        RsT=RsT,
        zeta=Ru / 2 * math.sqrt(Cu / L),
        Z0s=math.sqrt(L / Cu),
        Cmin=L * I * I / V / V,
        ton=ton,
        Cmax=ton / (10 * Ru),
        P26=fs * (Cu * V * V + 0.5 * C * V * V + 0.5 * L * I * I),
        P3=Cu * V * V * fs,
        dV0=I * math.sqrt(L / C),
        dVc=I * math.sqrt(L / (C + Cu)),
    )
    if x:
        out["x"] = x
    return out


def rcd(c):
    vr = c["nps"] * (c["vo"] + (c.get("vf") or 0))
    vsn = c["ksn"] * vr
    L = c["llk"] * 1e-6
    f = c["fsr"] * 1e3
    # temps de démagnétisation de L_lk dans le clamp, puis énergie fournie au clamp par intégration
    ts = L * c["ipk"] / (vsn - vr)
    n = 20000
    e = 0.0
    for i in range(n):
        t = (i + 0.5) * ts / n
        e += vsn * (c["ipk"] - (vsn - vr) / L * t) * ts / n
    psn = e * f
    rsn = vsn**2 / psn
    csn = vsn / (c["rip"] / 100 * vsn * rsn * f)
    out = dict(
        Vr=vr,
        Vsn=vsn,
        Ej=0.5 * L * c["ipk"] ** 2,
        Psn=psn,
        Rsn=rsn,
        Csn=csn,
        dVr=c["rip"] / 100 * vsn,
    )
    if c.get("vin"):
        out["Vds"] = c["vin"] + vsn
    return out


def c(base, **kw):
    d = dict(base)
    d.update(kw)
    return d


def compute(c):
    return rcd(c) if c["mode"] == "rcd" else rc(c)
