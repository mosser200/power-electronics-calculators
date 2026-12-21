"""LC damping, peaks and impedance.

Use f0 = 1/(2π√(LC)), evaluate complex impedance and locate the maximum and poles.
Source: Erickson and Maksimović, Fundamentals of Power Electronics, ch. 10.
Method and input conventions: https://yasser-engineering.com/tools/lc-filter-calculator/
"""

import math

import numpy as np

from scipy.optimize import minimize_scalar

LU = {"nH": 1e-9, "µH": 1e-6, "mH": 1e-3, "H": 1}

CU = {"pF": 1e-12, "nF": 1e-9, "µF": 1e-6, "mF": 1e-3}

FU = {"Hz": 1, "kHz": 1e3, "MHz": 1e6}


def peak(fun, f0):
    f = np.logspace(math.log10(f0) - 3, math.log10(f0) + 3, 200001)
    v = np.abs(fun(2j * np.pi * f))
    i = int(np.argmax(v))
    r = minimize_scalar(
        lambda lf: -abs(fun(2j * np.pi * 10**lf)),
        bounds=(math.log10(f[max(i - 1, 0)]), math.log10(f[min(i + 1, len(f) - 1)])),
        method="bounded",
        options={"xatol": 1e-12},
    )
    return 10**r.x, -r.fun


def compute(c):
    kb = c.get("bias", 100) / 100
    if c["solve"] == "lc":
        L = c["lv"] * LU[c["lu"]]
        Cn = c["cv"] * CU[c["cu"]]
    elif c["solve"] == "c":
        L = c["lv"] * LU[c["lu"]]
        f0 = c["fv"] * FU[c["fu"]]
        Cn = 1 / (L * (2 * math.pi * f0) ** 2) / kb
    elif c["solve"] == "l":
        Cn = c["cv"] * CU[c["cu"]]
        f0 = c["fv"] * FU[c["fu"]]
        L = 1 / (Cn * kb * (2 * math.pi * f0) ** 2)
    else:
        f0 = c["fv"] * FU[c["fu"]]
        L = c["z0"] / (2 * math.pi * f0)
        Cn = 1 / (2 * math.pi * f0 * c["z0"]) / kb
    C = Cn * kb
    rL = (c.get("rl") or 0) * 1e-3
    rC = (c.get("rc") or 0) * 1e-3
    f0 = 1 / (2 * math.pi * math.sqrt(L * C))
    Z0 = math.sqrt(L / C)
    res = dict(
        L=L,
        C=C,
        Cn=Cn,
        f0=f0,
        Z0=Z0,
        Q=(Z0 / (rL + rC) if rL + rC > 0 else float("inf")),
    )
    fsw = c["fsw"] * 1e3
    ZL = lambda s: rL + s * L
    ZC = lambda s: rC + 1 / (s * C)
    if c["app"] == "out":
        R = c.get("rload")
        H = lambda s: (
            (1 / (1 / ZC(s) + 1 / R) if R else ZC(s))
            / (ZL(s) + (1 / (1 / ZC(s) + 1 / R) if R else ZC(s)))
        )
        res["att"] = 20 * math.log10(abs(H(2j * math.pi * fsw)))
        fp, gp = peak(H, f0)
        res["fpk"] = fp
        res["gpk"] = 20 * math.log10(gp)
        res["dvC"] = c["di"] / (8 * fsw * C)
        res["dvE"] = c["di"] * rC
        return res
    Pin = c["pout"] / (c["effc"] / 100)
    RN = c["vin"] ** 2 / Pin
    res["RN"] = RN
    T = c.get("target", 1.0)
    damp = c["damp"]
    R0 = Z0
    # paramètres optimaux, résolus numériquement (pas de formule inverse) puis Q_opt d'Erickson
    if damp == "rc":
        n = float(
            np.real(
                [
                    r
                    for r in np.roots([T * T, -2 * R0 * R0, -4 * R0 * R0])
                    if np.isreal(r) and np.real(r) > 0
                ][0]
            )
        )  # T²n² = 2R0²(2+n)
        Q = math.sqrt((2 + n) * (4 + 3 * n) / (2 * n * n * (4 + n)))
        Rf = Q * R0
        Xb = n * C
    elif damp == "rl":
        n = float(
            np.real(
                [
                    r
                    for r in np.roots([4 * R0 * R0, 2 * R0 * R0, -T * T])
                    if np.isreal(r) and np.real(r) > 0
                ][0]
            )
        )  # T² = R0²·2n(1+2n)
        Q = math.sqrt(n * (3 + 4 * n) * (1 + 2 * n) / (2 * (1 + 4 * n)))
        Rf = Q * R0
        Xb = n * L
    else:
        n = Q = Rf = Xb = float("nan")
    if c.get("rf") not in (None, ""):
        Rf = c["rf"]
    if c.get("nb") not in (None, ""):
        Xb = c["nb"] * (LU[c["lu"]] if damp == "rl" else CU[c["cu"]])
    res.update(n=n, Qopt=Q, Rf=Rf, Xb=Xb)

    def Zs(s):
        return ZL(s) if damp != "rl" else 1 / (1 / ZL(s) + 1 / (Rf + s * Xb))

    def Zp(s):
        return ZC(s) if damp != "rc" else 1 / (1 / ZC(s) + 1 / (Rf + 1 / (s * Xb)))

    Zo = lambda s: 1 / (1 / Zs(s) + 1 / Zp(s))
    fp, zp = peak(Zo, f0) if (damp != "none" or rL + rC > 0) else (f0, float("inf"))
    res["pk"] = zp
    res["fpk"] = fp
    res["marg"] = 20 * math.log10(RN / zp) if math.isfinite(zp) else float("-inf")
    # polynômes (puissances décroissantes) : Z = N/D
    Lp = (np.array([L, rL]), np.array([1.0]))
    Cp = (np.array([rC * C, 1.0]), np.array([C, 0.0]))

    def par(a, b):
        return (
            np.polymul(a[0], b[0]),
            np.polyadd(np.polymul(a[0], b[1]), np.polymul(b[0], a[1])),
        )

    S_ = Lp if damp != "rl" else par(Lp, (np.array([Xb, Rf]), np.array([1.0])))
    P_ = (
        Cp if damp != "rc" else par(Cp, (np.array([Rf * Xb, 1.0]), np.array([Xb, 0.0])))
    )
    N, D = par(S_, P_)
    ch = np.polyadd(N, -RN * D)
    rts = np.roots(np.trim_zeros(ch, "f"))
    res["roots"] = [[float(r.real), float(r.imag)] for r in rts]
    res["unstable"] = bool(any(r.real >= -1e-9 * max(abs(rts)) for r in rts))
    # pertes dans Rf
    if damp != "none":
        Idc = Pin / c["vin"]
        IdcRf = Idc * rL / (rL + Rf) if (damp == "rl" and rL > 0) else 0.0
        P = IdcRf**2 * Rf
        if c.get("iout") not in (None, ""):
            Ih = math.sqrt(2) / math.pi * c["iout"] * math.sin(math.pi * c["duty"])
            s = 2j * math.pi * fsw
            if damp == "rc":
                ish = Ih * Zs(s) / (Zs(s) + Zp(s))
                iRf = ish * ZC(s) / (ZC(s) + Rf + 1 / (s * Xb))
            else:
                ig = Ih * Zp(s) / (Zs(s) + Zp(s))
                iRf = ig * ZL(s) / (ZL(s) + Rf + s * Xb)
            P += abs(iRf) ** 2 * Rf
            res["IacRf"] = abs(iRf)
            res["Ih"] = Ih
        res["PRf"] = P
    s = 2j * math.pi * fsw
    res["attIn"] = 20 * math.log10(abs(Zp(s) / (Zs(s) + Zp(s))))
    return res
