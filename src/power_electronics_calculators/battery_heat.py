"""Cell heat and transient temperature.

Bernardi heat balance with Joule heating I²R and signed reversible heat. Integrate the lumped thermal balance.
Source: Bernardi et al., J. Electrochem. Soc. 132, pp. 5–12.
Method and input conventions: https://yasser-engineering.com/tools/battery-heat-generation-calculator/
"""

import math

import numpy as np

from scipy.integrate import solve_ivp

T0K = 273.15

BASE = dict(
    cap=3.0,
    mass=84.5,
    cp=1127,
    r25=28.6,
    tr=25,
    t2="",
    r2="",
    acell=63.7,
    ent="",
    mode="cc",
    iu="c",
    cur=1,
    dur=60,
    prof="",
    rep=1,
    soc0=100,
    socx=50,
    ns=16,
    np=2,
    dr=2.83,
    ta=25,
    t0="",
    tmax=60,
    h=0,
    cool="none",
    rcell="",
    acon="",
    tim="",
    ktim="",
    tpl="",
    kpl="",
    nfl="",
    flow="",
    cpc=4187,
    rhoc=998.8,
    tin="",
    dtc=5,
)


def cfg(c):
    s = dict(BASE)
    s.update(c)
    return s


def ent_tab(s):
    if not s["ent"]:
        return None
    rows = [
        tuple(float(v) for v in l.split(",")) for l in s["ent"].split("\n") if l.strip()
    ]
    return np.array(rows)


def dudt(tab, soc):
    if tab is None:
        return 0.0
    return float(np.interp(soc, tab[:, 0], tab[:, 1])) * 1e-3


def segments(s):
    if s["mode"] == "cc":
        I = s["cur"] * s["cap"] if s["iu"] == "c" else s["cur"] / s["np"]
        return [(s["dur"] * 60.0, I)]
    pts = []
    for l in s["prof"].split("\n"):
        v = [float(x) for x in l.split(",")]
        pts.append(v)
    seg = []
    for i in range(len(pts) - 1):
        seg.append((pts[i + 1][0] - pts[i][0], pts[i][1] / s["np"]))
    return seg * int(s["rep"])


def model(s, conv=True, plate=None):
    """Renvoie la fonction dérivée et les paramètres pour n cellules nominales + 2 variantes."""
    C = s["mass"] * 1e-3 * s["cp"]
    hA = s["h"] * s["acell"] * 1e-4 if conv else 0.0
    TrK = s["tr"] + T0K
    B = (
        math.log(s["r2"] / s["r25"]) / (1 / (s["t2"] + T0K) - 1 / TrK)
        if s["t2"] != ""
        else 0.0
    )
    R = lambda TK: s["r25"] * 1e-3 * math.exp(B * (1 / TK - 1 / TrK))
    tab = ent_tab(s)
    x = s["dr"] / 100.0
    P = int(s["np"])
    # courant de la cellule à R(1−x) parmi P−1 cellules à R : diviseur de courant, OCV égales
    G = [1 / (1 - x)] + [1.0] * (P - 1)
    kIlow = P * G[0] / sum(G) if P > 1 else 1.0
    pl = plate if plate is not None else (s["cool"] == "plate")
    if pl:
        A = s["acon"] * 1e-4
        Rp = (
            (s["rcell"] if s["rcell"] != "" else 0)
            + s["tim"] * 1e-3 / (s["ktim"] * A)
            + s["tpl"] * 1e-3 / (s["kpl"] * A)
        )
        mc = s["flow"] / 60000 * s["rhoc"] * s["cpc"]
        n = int(s["nfl"])
        Tin = (s["tin"] if s["tin"] != "" else s["ta"]) + T0K
    else:
        Rp = mc = 0.0
        n = 1
        Tin = s["ta"] + T0K
    kR = [1.0] * n + [1 + x, 1 - x]
    kI = [1.0] * n + [1.0, kIlow]
    Ta = s["ta"] + T0K

    def flows(T, I, soc):
        q = []
        up = Tin
        up_last = Tin
        for j in range(n + 2):
            Ij = I * kI[j]
            qi = Ij * Ij * R(T[j]) * kR[j]
            qr = -Ij * T[j] * dudt(tab, soc)
            qc = hA * (T[j] - Ta)
            qp = 0.0
            if pl:
                if j < n:
                    if j == n - 1:
                        up_last = up
                    # chaleur vers le fluide : (T − T_f)/Rp avec T_f = T_amont + q/(2ṁcp), résolu exactement
                    qp = (T[j] - up) / (Rp + 1 / (2 * mc))
                    up = up + qp / mc
                else:
                    qp = (T[j] - up_last) / (Rp + 1 / (2 * mc))
            q.append((qi, qr, qc, qp))
        return q

    return dict(
        C=C,
        hA=hA,
        R=R,
        B=B,
        tab=tab,
        kIlow=kIlow,
        n=n,
        flows=flows,
        Rp=Rp,
        mc=mc,
        Ta=Ta,
    )


def simulate(s, conv=True, plate=None, stop_T=None):
    m = model(s, conv, plate)
    n = m["n"]
    C = m["C"]
    T0 = (s["t0"] if s["t0"] != "" else s["ta"]) + T0K
    y = np.array(
        [T0] * (n + 2) + [s["soc0"], 0, 0, 0, 0]
    )  # T..., SOC, E_irr, E_rev, E_conv, E_pl (cellule n−1)
    t = 0.0
    Tpk = y[: n + 2].copy()
    thit = None
    qpk = -1e30
    for L, I in segments(s):

        def f(tt, yy, I=I):
            T = yy[: n + 2]
            soc = yy[n + 2]
            q = m["flows"](T, I, soc)
            dT = [(a + b - c - d) / C for (a, b, c, d) in q]
            qq = q[n - 1]
            return dT + [-I * 100 / (3600 * s["cap"]), qq[0], qq[1], qq[2], qq[3]]

        ev = None
        if stop_T is not None:

            def ev(tt, yy, I=I):
                return yy[n - 1] - stop_T

            ev.terminal = True
            ev.direction = 1
        sol = solve_ivp(
            f,
            (0, L),
            y,
            method="LSODA",
            rtol=1e-10,
            atol=1e-10,
            max_step=max(L / 200, 0.5),
            events=ev,
            dense_output=True,
        )
        # pic de chaleur et de température sur une grille fine
        tt = np.linspace(0, sol.t[-1], 400)
        Y = sol.sol(tt)
        for k in range(len(tt)):
            Tpk = np.maximum(Tpk, Y[: n + 2, k])
            q = m["flows"](Y[: n + 2, k], I, Y[n + 2, k])[n - 1]
            qpk = max(qpk, q[0] + q[1])
        if stop_T is not None and sol.status == 1:
            return dict(thit=t + sol.t_events[0][0])
        y = sol.y[:, -1]
        t += L
    T = y[: n + 2]
    E = dict(irr=y[n + 3], rev=y[n + 4], conv=y[n + 5], pl=y[n + 6])
    return dict(t=t, T=T, Tpk=Tpk, soc=y[n + 2], E=E, qpk=qpk, m=m, T0=T0, thit=None)


def compute(c):
    s = cfg(c)
    r = simulate(s)
    m = r["m"]
    n = m["n"]
    reps = 1 if s["mode"] == "cc" else int(s["rep"])
    Eg = r["E"]["irr"] + r["E"]["rev"]
    Est = m["C"] * (r["T"][n - 1] - r["T0"])
    bal = (Eg - Est - r["E"]["conv"] - r["E"]["pl"]) / abs(Eg) * 100
    out = {
        "Q_moyenne_W": Eg / r["t"],
        "Q_pic_W": r["qpk"],
        "chaleur_cycle_cellule_J": Eg / reps,
        "chaleur_cycle_pack_J": Eg / reps * s["ns"] * s["np"],
        "E_irr_J": r["E"]["irr"],
        "E_rev_J": r["E"]["rev"],
        "T_max_C": r["Tpk"][n - 1] - T0K,
        "T_fin_C": r["T"][n - 1] - T0K,
        "T_max_Rplus_C": r["Tpk"][n] - T0K,
        "T_max_Rmoins_parallele_C": r["Tpk"][n + 1] - T0K,
        "facteur_courant_Rmoins": m["kIlow"],
        "bilan_energie_pct": bal,
        "E_stockee_J": Est,
    }
    # temps jusqu'à T_max sans refroidissement (même charge, adiabatique)
    a = simulate(s, conv=False, plate=False, stop_T=s["tmax"] + T0K)
    out["t_Tmax_adiab_s"] = a["thit"]
    # part réversible au SOC choisi, à T_a, courant de référence (CC : courant de cellule ; profil : valeur efficace)
    if s["mode"] == "cc":
        Iref = abs(s["cur"] * s["cap"] if s["iu"] == "c" else s["cur"] / s["np"])
    else:
        segs = segments(s)
        Iref = math.sqrt(sum(L * I * I for L, I in segs) / sum(L for L, I in segs))
    TaK = s["ta"] + T0K
    qi = Iref**2 * m["R"](TaK)
    qr = -Iref * TaK * dudt(m["tab"], s["socx"])
    out["part_rev_decharge_pct"] = qr / (qi + qr) * 100
    out["part_rev_charge_pct"] = -qr / (qi - qr) * 100
    if s["cool"] == "plate":
        Qch = m["n"] * max(Eg / r["t"], 0)
        out["debit_L_min"] = Qch / (s["cpc"] * s["dtc"]) / s["rhoc"] * 60000
        out["montee_fluide_K"] = Qch / m["mc"]
        out["ecart_premiere_derniere_K"] = r["Tpk"][n - 1] - r["Tpk"][0]
    # solution analytique (CC, R constant, sans entropie, sans plaque)
    if s["mode"] == "cc" and s["t2"] == "" and not s["ent"] and s["cool"] != "plate":
        I = s["cur"] * s["cap"]
        Q = I * I * s["r25"] * 1e-3
        C = m["C"]
        hA = m["hA"]
        te = s["dur"] * 60
        T0 = s["ta"] if s["t0"] == "" else s["t0"]
        out["T_fin_analytique_C"] = (
            (
                s["ta"]
                + (T0 - s["ta"]) * math.exp(-te * hA / C)
                + Q / hA * (1 - math.exp(-te * hA / C))
            )
            if hA > 0
            else T0 + Q * te / C
        )
        out["t_Tmax_adiab_analytique_s"] = (
            (s["tmax"] - T0) * C / Q if Q * te / C > s["tmax"] - T0 else None
        )
    return out
