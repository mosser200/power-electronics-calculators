"""Storage dispatch, cycle counts and aging.

Integrate dispatched power. Nominal energy = usable energy / SOC window. Count excursions by rainflow.
Source: Naumann, TUM dissertation, ch. 5 and ASTM E1049.
Method and input conventions: https://yasser-engineering.com/tools/bess-sizing-calculator/
"""

import math

import numpy as np


def cfg(c):
    s = dict(BASE)
    s.update(c)
    return s


def year(txt):
    v = [float(x) for x in txt.split()]
    return [v[h % len(v)] for h in range(8760)]


def rainflow_astm(x):
    """ASTM E1049-85 §5.4.4.1, d'après le texte : X plage courante, Y plage précédente, S point de départ."""
    pk = [x[0]]
    for v in x[1:]:
        if v == pk[-1]:
            continue
        if len(pk) >= 2 and (pk[-1] - pk[-2]) * (v - pk[-1]) > 0:
            pk[-1] = v
        else:
            pk.append(v)
    pts, out, S = [], [], 0  # S : indice du point de départ dans pts
    for v in pk:
        pts.append(v)  # étape 1 : lire le pic ou la vallée suivant
        while len(pts) - S >= 3:  # étape 2 : au moins trois points non écartés
            Y = abs(pts[-2] - pts[-3])
            X = abs(pts[-1] - pts[-2])
            if X < Y:  # étape 3a
                break
            if (
                len(pts) - 3 == S
            ):  # étape 4 : Y contient S → étape 5, demi-cycle, S avance
                out.append((Y, 0.5))
                S += 1
            else:  # cycle complet, on écarte les deux points de Y
                out.append((Y, 1.0))
                del pts[-3:-1]
    for i in range(S, len(pts) - 1):  # étape 6 : plages restantes, demi-cycles
        out.append((abs(pts[i + 1] - pts[i]), 0.5))
    return out


def dispatch(s):
    L = np.array(year(s["load"]))
    eta = math.sqrt(s["rte"] / 100)
    H = 8760
    if s["app"] == "peak":
        Pd = np.maximum(0, L - s["thr"])
        Pc = np.maximum(0, s["thr"] - L)
        Preq = Pd.max()
        D = 0.0
        Dmax = 0.0
        for _ in range(2):
            for k in range(H):
                D += Pd[k] / eta
                D = max(0.0, D - min(Pc[k], Preq) * eta)
                Dmax = max(Dmax, D)
        Eu = Dmax
        e = []
        pw = []
        D = 0.0
        dis = 0.0
        for k in range(H):
            d1 = Pd[k] / eta
            c1 = min(min(Pc[k], Preq) * eta, D + d1)
            D += d1 - c1
            e.append(Eu - D)
            pw.append(d1 + c1)
            dis += Pd[k]
        return dict(Eu=Eu, Preq=Preq, e=e, pw=pw, dis=dis)
    PV = np.array(year(s["pv"]))
    Sur = np.maximum(0, PV - L)
    Def = np.maximum(0, L - PV)

    def run(E, rec=False):
        x = 0.0
        e = []
        pw = []
        pac = []
        dis = 0.0
        for p in range(2):
            dis = 0.0
            e = []
            pw = []
            pac = []
            for k in range(H):
                c2 = min(Sur[k] * eta, E - x)
                x += c2
                d2 = min(Def[k] / eta, x)
                x -= d2
                dis += d2 * eta
                e.append(x)
                pw.append(c2 + d2)
                pac.append(max(c2 / eta, d2 * eta))
        return dis, e, pw, pac

    Einf = Sur.sum() * eta
    Dinf = run(Einf)[0]
    tgt = Dinf * s["cap"] / 100 * (1 - 1e-6)
    lo, hi = 0.0, Einf
    for _ in range(60):
        m = (lo + hi) / 2
        if run(m)[0] >= tgt:
            hi = m
        else:
            lo = m
    dis, e, pw, pac = run(hi)
    return dict(Eu=hi, Preq=max(pac), e=e, pw=pw, dis=dis)


KREF, EA, RG, TREF, CS, DS = 0.0012571, 17126, 8.314, 298.15, 2.8575, 0.60225

A_, B_, CD, DD = 0.0630, 0.0971, 4.0253, 1.0923

kcal = lambda TK, soc: (
    KREF * math.exp(-EA / RG * (1 / TK - 1 / TREF)) * (CS * (soc - 0.5) ** 3 + DS)
)

kcyc = lambda c, d: (A_ * c + B_) * (CD * (d - 0.6) ** 3 + DD)


def compute(c):
    s = cfg(c)
    d = dispatch(s)
    win = (s["smax"] - s["smin"]) / 100
    En = d["Eu"] / win
    soc = [s["smin"] / 100 + x / En for x in d["e"]]
    socm = sum(soc) / len(soc)
    cyc = [(r, n) for r, n in rainflow_astm([soc[-1]] + soc) if r > 1e-6]
    fec = sum(r * n for r, n in cyc)
    act = [x for x in d["pw"] if x > 1e-9]
    crate = sum(act) / len(act) / En
    TK = s["tc"] + 273.15
    Tyear = 365 * 86400

    def plan(E0, augment):
        coh = [dict(E=E0, qc=0.0, qy=0.0)]
        rows = [(0, 100.0, E0 * win, E0, 0.0)]
        added = 0.0
        for y in range(1, int(s["yrs"]) + 1):
            Etot = sum(h["E"] for h in coh)
            sc = En / Etot
            kc = kcal(TK, socm)
            for h in coh:
                h["qc"] = math.sqrt(h["qc"] ** 2 + kc**2 * Tyear)
                h["qy"] = math.sqrt(
                    h["qy"] ** 2
                    + sum(kcyc(crate * sc, r * sc) ** 2 * n * r * sc for r, n in cyc)
                )
            cap = sum(h["E"] * (1 - (h["qc"] + h["qy"]) / 100) for h in coh)
            soh = cap / Etot * 100
            use = cap * win
            add = 0.0
            if augment and use < d["Eu"] * (1 - 1e-9):
                stepE = s["stp"] / 100 * E0
                add = math.ceil((d["Eu"] - use) / win / stepE - 1e-9) * stepE
                coh.append(dict(E=add, qc=0.0, qy=0.0))
                added += add
            rows.append((y, soh, use, Etot, add))
        return rows, added, coh[0]

    E0 = En / (s["eol"] / 100)
    rowsA, added, _ = plan(E0, s["aug"] == "yes")
    rowsN, _, c0 = plan(E0, False)
    ok = lambda k: plan(En * k, False)[0][-1][2] >= d["Eu"] * (1 - 1e-9)
    kOv = None
    if ok(4):
        if ok(1):
            kOv = 1.0
        else:
            lo, hi = 1.0, 4.0
            for _ in range(50):
                m = (lo + hi) / 2
                if ok(m):
                    hi = m
                else:
                    lo = m
            kOv = hi
    out = dict(
        E_utile_kWh=d["Eu"],
        P_kW=d["Preq"],
        E_nominale_debut_kWh=E0,
        FEC_an=fec,
        SOC_moyen_pct=socm * 100,
        C_moyen=crate,
        SOH_fin_sans_ajout_pct=rowsN[-1][1],
        perte_cal_pct=c0["qc"],
        perte_cyc_pct=c0["qy"],
        ajouts_kWh=added if s["aug"] == "yes" else None,
        demarrage_sans_augmentation_kWh=En * kOv if kOv else None,
        decharge_cumulee_MWh=d["dis"] * s["yrs"] / 1000,
        SOH_par_annee=[r[1] for r in rowsA],
        utile_par_annee=[r[2] for r in rowsA],
    )
    return out


BASE = {}
