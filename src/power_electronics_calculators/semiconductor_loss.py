"""Switched inverter losses and cyclic junction temperature.

Integrate conduction power and switching energies over a fundamental period. Propagate each Foster branch with exp(−Δt/τ).
Source: Infineon, Automotive power IGBT power losses calculation.
Method and input conventions: https://yasser-engineering.com/tools/power-semiconductor-loss-calculator/
"""

import math

import numpy as np

GL_X, GL_W = np.polynomial.legendre.leggauss(12)


def refs(t, M, w, svm):
    va = M * np.sin(w * t)
    if not svm:
        return va
    vb = M * np.sin(w * t - 2 * np.pi / 3)
    vc = M * np.sin(w * t + 2 * np.pi / 3)
    return va - 0.5 * (
        np.maximum(np.maximum(va, vb), vc) + np.minimum(np.minimum(va, vb), vc)
    )


def crossings(M, f, fsw, svm):
    """Instants t_a (porteuse descendante = référence) et t_b (porteuse montante) de chaque période."""
    w = 2 * np.pi * f
    N = int(round(fsw / f))
    Ts = 1.0 / fsw
    n = np.arange(N)
    t0 = n * Ts

    def solve(lo, hi, carrier):
        a, b = lo.copy(), hi.copy()
        for _ in range(60):
            m = 0.5 * (a + b)
            g = refs(m, M, w, svm) - carrier(m)
            # g < 0 au début de la demi-période descendante (porteuse à +1), > 0 à la fin
            ga = refs(a, M, w, svm) - carrier(a)
            same = np.sign(g) == np.sign(ga)
            a = np.where(same, m, a)
            b = np.where(same, b, m)
        return 0.5 * (a + b)

    down = lambda t: 1 - 4 * ((t - t0) / Ts)
    up = lambda t: -1 + 4 * ((t - t0) / Ts - 0.5)
    ta = solve(t0, t0 + Ts / 2, down)
    tb = solve(t0 + Ts / 2, t0 + Ts, up)
    return ta, tb, N, 1.0 / f


def gl(a, b, fun):
    """Intégrale vectorisée de fun sur [a, b] (tableaux)."""
    h = 0.5 * (b - a)
    c = 0.5 * (b + a)
    s = 0.0
    for x, wt in zip(GL_X, GL_W):
        s = s + wt * fun(c + h * x)
    return s * h


def lin(a25, ah, th, T):
    return a25 + (ah - a25) * (T - 25) / (th - 25)


def esw(E, i, V, kc, T):
    i = np.abs(i)
    return np.where(
        i > 0,
        E
        * np.power(np.maximum(i, 1e-300) / kc["ir"], kc["ki"])
        * (V / kc["vr"]) ** kc["kv"]
        * max(0.0, 1 + kc["tc"] * (T - kc["tr"])),
        0.0,
    )


def intervals(case, pt):
    """Liste ordonnée des intervalles d'une période : (début, fin, état) ; état 1 = T1 passant, 2 = T2, 0 = temps mort."""
    ta, tb, N, T0 = crossings(
        pt["m"], pt["f"], case["fsw"] * 1e3, case["mod"] == "svpwm"
    )
    td = case["td"] * 1e-6  # entrées en kHz et µs, comme la page
    tbp = np.concatenate(([tb[-1] - T0], tb[:-1]))  # t_b de la période précédente
    # temps mort 1 : [tbp, tbp+td] ; T2 : [tbp+td, ta] ; temps mort 2 : [ta, ta+td] ; T1 : [ta+td, tb]
    s2 = np.minimum(tbp + td, ta)
    s1 = np.minimum(ta + td, tb)
    segs = [(tbp, s2, 0), (s2, ta, 2), (ta, s1, 0), (s1, tb, 1)]
    ev = {"t1on": s1, "t1off": tb, "t2on": np.concatenate((s2[1:], [s2[0] + T0]))}
    return segs, ev, T0, N


def losses(case, pt, TA, TB, record=False):
    """Pertes moyennes de la position haute ; si record, renvoie aussi la séquence (dt, P, E_impulse) par composant."""
    w = 2 * np.pi * pt["f"]
    Ih = math.sqrt(2) * pt["i"]
    phi = math.acos(pt["c"])
    V = case["vdc"]
    cur = lambda t: Ih * np.sin(w * t - phi)
    segs, ev, T0, N = intervals(case, pt)
    res = {"cA": 0.0, "cB": 0.0, "dA": 0.0, "sA": 0.0, "sB": 0.0}
    seqA, seqB = [], []
    if case["dev"] == "sic":
        R = lin(case["s_r25"], case["s_rh"], case["s_th"], TA) * 1e-3
        kc = dict(
            ir=case["s_ir"],
            vr=case["s_vr"],
            ki=case["s_ki"],
            kv=case["s_kv"],
            tc=case["s_tc"],
            tr=case["s_tr"],
        )
        vsd, rd = case["s_vsd"], case["s_rd"] * 1e-3
        Eref, Err = case["s_esw"] * 1e-3, case["s_err"] * 1e-3
        for a, b, stt in segs:
            if stt == 1:
                e = gl(a, b, lambda t: R * cur(t) ** 2)
                res["cA"] += e.sum()
            elif stt == 0:
                e = gl(
                    a,
                    b,
                    lambda t: np.where(
                        cur(t) < 0, vsd * np.abs(cur(t)) + rd * cur(t) ** 2, 0.0
                    ),
                )
                res["dA"] += e.sum()
            else:
                e = np.zeros_like(a)
            if record:
                seqA.append((a, b, e))
        i_on, i_off, i_r = cur(ev["t1on"]), cur(ev["t1off"]), cur(ev["t2on"])
        EA_on = np.where(i_on > 0, esw(Eref, i_on, V, kc, TA) / 2, 0.0)
        EA_off = np.where(i_off > 0, esw(Eref, i_off, V, kc, TA) / 2, 0.0)
        EA_rr = np.where(i_r < 0, esw(Err, i_r, V, kc, TA), 0.0)
        res["sA"] = EA_on.sum() + EA_off.sum() + EA_rr.sum()
        imp = [(ev["t1on"], EA_on), (ev["t1off"], EA_off), (ev["t2on"], EA_rr)]
    else:
        vT, rT = (
            lin(case["g_v25"], case["g_vh"], case["g_th"], TA),
            lin(case["g_r25"], case["g_rh"], case["g_th"], TA) * 1e-3,
        )
        vD, rD = (
            lin(case["g_f25"], case["g_fh"], case["g_th"], TB),
            lin(case["g_q25"], case["g_qh"], case["g_th"], TB) * 1e-3,
        )
        kt = dict(
            ir=case["g_ir"],
            vr=case["g_vr"],
            ki=case["g_kit"],
            kv=case["g_kvt"],
            tc=case["g_tct"],
            tr=case["g_tr"],
        )
        kd = dict(
            ir=case["g_ir"],
            vr=case["g_vr"],
            ki=case["g_kid"],
            kv=case["g_kvd"],
            tc=case["g_tcd"],
            tr=case["g_tr"],
        )
        for a, b, stt in segs:
            if stt == 1:
                eA = gl(
                    a,
                    b,
                    lambda t: np.where(cur(t) > 0, vT * cur(t) + rT * cur(t) ** 2, 0.0),
                )
                eB = gl(
                    a,
                    b,
                    lambda t: np.where(
                        cur(t) < 0, vD * np.abs(cur(t)) + rD * cur(t) ** 2, 0.0
                    ),
                )
            elif stt == 0:
                eA = np.zeros_like(a)
                eB = gl(
                    a,
                    b,
                    lambda t: np.where(
                        cur(t) < 0, vD * np.abs(cur(t)) + rD * cur(t) ** 2, 0.0
                    ),
                )
            else:
                eA = np.zeros_like(a)
                eB = np.zeros_like(a)
            res["cA"] += eA.sum()
            res["cB"] += eB.sum()
            if record:
                seqA.append((a, b, eA))
                seqB.append((a, b, eB))
        i_on, i_off, i_r = cur(ev["t1on"]), cur(ev["t1off"]), cur(ev["t2on"])
        EA_on = np.where(i_on > 0, esw(case["g_esw"] * 1e-3, i_on, V, kt, TA) / 2, 0.0)
        EA_off = np.where(
            i_off > 0, esw(case["g_esw"] * 1e-3, i_off, V, kt, TA) / 2, 0.0
        )
        EB_rr = np.where(i_r < 0, esw(case["g_err"] * 1e-3, i_r, V, kd, TB), 0.0)
        res["sA"] = EA_on.sum() + EA_off.sum()
        res["sB"] = EB_rr.sum()
        imp = [(ev["t1on"], EA_on), (ev["t1off"], EA_off)]
        impB = [(ev["t2on"], EB_rr)]
    for k in res:
        res[k] /= T0
    res["PA"] = res["cA"] + res["dA"] + res["sA"]
    res["PB"] = res["cB"] + res["sB"]
    res["N"] = N
    if record:
        fsw = case["fsw"] * 1e3
        EA = sum(x[2] for x in seqA) + sum(x[1] for x in imp)
        res["avgA"] = EA * fsw
        if case["dev"] == "igbt":
            res["avgB"] = (sum(x[2] for x in seqB) + sum(x[1] for x in impB)) * fsw
        res["seqA"] = build_seq(seqA, imp, T0)
        res["seqB"] = build_seq(seqB, impB, T0) if case["dev"] == "igbt" else None
    return res


def build_seq(segs, imps, T0):
    """Séquence temporelle triée : intervalles à puissance constante (énergie/durée) et impulsions."""
    starts = np.concatenate([s[0] for s in segs])
    ends = np.concatenate([s[1] for s in segs])
    energ = np.concatenate([s[2] for s in segs])
    ti = np.concatenate([x[0] for x in imps]) if imps else np.zeros(0)
    ei = np.concatenate([x[1] for x in imps]) if imps else np.zeros(0)
    # ramène tout dans [0, T0)
    off = np.floor(starts / T0) * T0
    starts, ends = starts - off, ends - off
    ti = np.mod(ti, T0)
    order = np.argsort(starts, kind="stable")
    return {
        "a": starts[order],
        "b": ends[order],
        "e": energ[order],
        "ti": ti,
        "ei": ei,
        "T0": T0,
    }


def foster_swing(seq, rr, tt):
    """Réponse périodique établie, max et min de la somme des éléments (aux bornes d'intervalles et après impulsions)."""
    a, b, e, T0 = seq["a"], seq["b"], seq["e"], seq["T0"]
    dur = np.maximum(b - a, 0.0)
    pw = np.where(dur > 0, e / np.where(dur > 0, dur, 1), 0.0)
    # événements : on fusionne intervalles et impulsions dans l'ordre chronologique
    # chaque impulsion est placée au début de l'intervalle qui commence à cet instant (ou juste après)
    idx = np.searchsorted(a, seq["ti"] - 1e-15)
    idx = np.clip(idx, 0, len(a) - 1)
    jump = np.zeros(len(a))
    np.add.at(jump, idx, seq["ei"])
    total = None
    for r, t in zip(rr, tt):
        if not r > 0:
            continue
        dec = np.exp(-dur / t)
        # x après impulsion puis intervalle : x' = (x + r·E/t)·dec + r·P·(1 − dec)
        inc = r * pw * (1 - dec)
        kick = r * jump / t

        def run(x0, rec):
            xs = np.empty(2 * len(a)) if rec else None
            x = x0
            for k in range(len(a)):
                x = x + kick[k]
                if rec:
                    xs[2 * k] = x
                x = x * dec[k] + inc[k]
                if rec:
                    xs[2 * k + 1] = x
            return x, xs

        xe, _ = run(0.0, False)
        x0 = xe / (1 - math.exp(-T0 / t))
        _, xs = run(x0, True)
        total = xs if total is None else total + xs
    if total is None:
        return None
    return float(total.max()), float(total.min())


def avg_swing(pn, rr, tt, T0):
    """Même calcul avec la puissance moyennée sur chaque période de découpage (modèle de l'outil)."""
    N = len(pn)
    dt = T0 / N
    tot = np.zeros(N + 1)
    used = False
    for r, t in zip(rr, tt):
        if not r > 0:
            continue
        used = True
        a = math.exp(-dt / t)
        b = r * (1 - a)
        x = 0.0
        for k in range(N):
            x = a * x + b * pn[k]
        x = x / (1 - math.exp(-T0 / t))
        tot[0] += x
        for k in range(N):
            x = a * x + b * pn[k]
            tot[k + 1] += x
    return (float(tot.max()), float(tot.min())) if used else None


def thermal(case, PA, PB):
    Pp = PA + PB
    Th = case["ta"] + case["rha"] * case["npos"] * Pp
    if case["dev"] == "sic":
        RA = sum(case["s_fr"]) if sum(case["s_fr"]) > 0 else case["s_rjc"]
        TcA = Th + PA * case["s_rch"]
        return Th, TcA, TcA, TcA + PA * RA, TcA + PA * RA
    RA = sum(case["g_ar"]) if sum(case["g_ar"]) > 0 else case["g_rjt"]
    RB = sum(case["g_br"]) if sum(case["g_br"]) > 0 else case["g_rjd"]
    if case["g_chm"] == "mod":
        TcA = TcB = Th + case["g_rcm"] * case["g_npm"] * Pp
    else:
        TcA, TcB = Th + PA * case["g_rct"], Th + PB * case["g_rcd"]
    return Th, TcA, TcB, TcA + PA * RA, TcB + PB * RB


def run_point(case, pt):
    TA = TB = case["ta"] + 20
    for it in range(500):
        L = losses(case, pt, TA, TB)
        Th, TcA, TcB, nA, nB = thermal(case, L["PA"], L["PB"])
        if abs(nA - TA) < 1e-5 and abs(nB - TB) < 1e-5:
            break
        TA, TB = nA, nB
    L = losses(case, pt, TA, TB, record=True)
    Th, TcA, TcB, TjA, TjB = thermal(case, L["PA"], L["PB"])
    out = {k: L[k] for k in ("cA", "cB", "dA", "sA", "sB", "PA", "PB", "N")}
    out.update(Th=Th, TcA=TcA, TcB=TcB, TjA=TjA, TjB=TjB, iters=it)
    rA, tA = (
        (case["s_fr"], case["s_ft"])
        if case["dev"] == "sic"
        else (case["g_ar"], case["g_at"])
    )
    zA = foster_swing(L["seqA"], rA, tA)
    if zA:
        out["TmaxA"], out["TminA"] = TcA + zA[0], TcA + zA[1]
    zz = avg_swing(L["avgA"], rA, tA, 1.0 / pt["f"])
    if zz:
        out["avgTmaxA"], out["avgTminA"] = TcA + zz[0], TcA + zz[1]
    if case["dev"] == "igbt":
        zz = avg_swing(L["avgB"], case["g_br"], case["g_bt"], 1.0 / pt["f"])
        if zz:
            out["avgTmaxB"], out["avgTminB"] = TcB + zz[0], TcB + zz[1]
        zB = foster_swing(L["seqB"], case["g_br"], case["g_bt"])
        if zB:
            out["TmaxB"], out["TminB"] = TcB + zB[0], TcB + zB[1]
    return out


def compute(c):
    return [run_point(c, p) for p in c["points"]]
