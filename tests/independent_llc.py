"""Independent cross-check. Sources are listed with the corresponding calculator."""

import math


def gain(fn, lam, Q):  # AN2450 éq. 20
    return 1 / math.sqrt((1 + lam - lam / fn**2) ** 2 + Q**2 * (fn - 1 / fn) ** 2)


def fn_at(Mt, lam, Q):
    """fn sur la branche inductive (au-dessus du pic) où le gain éq. 20 vaut Mt ; None si le pic n'atteint pas Mt."""
    # pic : balayage fin puis affinage
    best = max((gain(f / 10000, lam, Q), f / 10000) for f in range(500, 10001))
    a, b = max(0.05, best[1] - 1e-4), min(1.0, best[1] + 1e-4)
    for _ in range(80):
        m1, m2 = a + (b - a) / 3, b - (b - a) / 3
        if gain(m1, lam, Q) < gain(m2, lam, Q):
            a = m1
        else:
            b = m2
    fpk = (a + b) / 2
    Mpk = gain(fpk, lam, Q)
    if Mt > Mpk:
        return None, fpk, Mpk
    if Mt <= 1:
        return None, fpk, Mpk
    lo, hi = fpk, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if gain(mid, lam, Q) > Mt:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2, fpk, Mpk


def design(p):
    n = p.get("n") or p["vnom"] / (2 * p["vout"])  # éq. 54
    Mmax, Mmin = (
        2 * n * p["vout"] / p["vmin"],
        2 * n * p["vout"] / p["vmax"],
    )  # éq. 55-56
    fnmax = p["fmax"] / p["fr"]  # éq. 57
    Rac = 8 / math.pi**2 * n**2 * p["vout"] ** 2 / p["pout"]  # éq. 58
    lam = p.get("lam") or (1 - Mmin) / Mmin * fnmax**2 / (fnmax**2 - 1)  # éq. 59
    Qmax = lam / Mmax * math.sqrt(1 / lam + Mmax**2 / (Mmax**2 - 1))  # éq. 37
    Q1 = p["kq"] * Qmax  # éq. 46/60
    Q2 = (
        2
        / math.pi
        * lam
        * fnmax
        / ((lam + 1) * fnmax**2 - lam)
        * p["td"]
        / (Rac * p["czvs"])
    )  # éq. 50/61
    Q = p.get("Q") or min(Q1, Q2)  # éq. 62
    fmin = p["fr"] * math.sqrt(
        1 / (1 + 1 / lam * (1 - 1 / Mmax ** (1 + (Q / Qmax) ** 4)))
    )  # éq. 63
    Zo = Q * Rac
    Cr = 1 / (2 * math.pi * p["fr"] * Zo)
    Lr = Zo / (2 * math.pi * p["fr"])
    Lm = Lr / lam  # éq. 64
    fx, fpk, Mpk = fn_at(Mmax, lam, Q)
    return dict(
        n=n,
        Mmax=Mmax,
        Mmin=Mmin,
        fnmax=fnmax,
        Rac=Rac,
        lam=lam,
        Ln=1 / lam,
        Qmax=Qmax,
        Qzvs1=Q1,
        Qzvs2=Q2,
        Q=Q,
        fmin_kHz=fmin / 1e3,
        fmin_eq20_kHz=(fx * p["fr"] / 1e3) if fx else None,
        Zo=Zo,
        Cr_nF=Cr * 1e9,
        Lr_uH=Lr * 1e6,
        Lm_uH=Lm * 1e6,
        Lp_uH=(Lr + Lm) * 1e6,
        f0_kHz=p["fr"] * math.sqrt(lam / (1 + lam)) / 1e3,
        Minf=1 / (1 + lam),
        nt=n * math.sqrt(1 + lam),
        fpk=fpk,
        Mpk=Mpk,
    )


def check(p):
    Lr, Cr, Lm, n = p["Lr"], p["Cr"], p["Lm"], p["n"]
    fr = 1 / (2 * math.pi * math.sqrt(Lr * Cr))
    Zo = math.sqrt(Lr / Cr)
    lam = Lr / Lm
    Rac = 8 / math.pi**2 * n**2 * p["vout"] ** 2 / p["pout"]
    Q = Zo / Rac
    Mmax, Mmin = 2 * n * p["vout"] / p["vmin"], 2 * n * p["vout"] / p["vmax"]
    Qmax = (
        lam / Mmax * math.sqrt(1 / lam + Mmax**2 / (Mmax**2 - 1)) if Mmax > 1 else None
    )
    fnmax = (
        1 / math.sqrt(1 + 1 / lam * (1 - 1 / Mmin))
        if (1 + 1 / lam * (1 - 1 / Mmin)) > 0
        else None
    )  # éq. 38
    fx, fpk, Mpk = fn_at(Mmax, lam, Q)
    return dict(
        fr_kHz=fr / 1e3,
        Zo=Zo,
        lam=lam,
        Ln=1 / lam,
        Rac=Rac,
        Q=Q,
        Mmax=Mmax,
        Mmin=Mmin,
        Qmax=Qmax,
        fnmax=fnmax,
        fmax_kHz=fnmax * fr / 1e3 if fnmax else None,
        fn_at_Mmax=fx,
        fmin_kHz=fx * fr / 1e3 if fx else None,
        fpk=fpk,
        Mpk=Mpk,
        f0_kHz=1 / (2 * math.pi * math.sqrt((Lr + Lm) * Cr)) / 1e3,
        Minf=1 / (1 + lam),
    )


def compute(p):
    return (design if p["mode"] == "design" else check)(p)
