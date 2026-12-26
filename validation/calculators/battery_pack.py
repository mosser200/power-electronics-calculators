"""Series and parallel count of a battery pack. Port of the calculator's own code."""
import math

SOC = [0, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100]
OCV = {"lfp": [2.50,3.00,3.18,3.22,3.25,3.27,3.28,3.29,3.30,3.32,3.33,3.35,3.45],
       "nmc": [3.00,3.40,3.48,3.56,3.62,3.67,3.73,3.81,3.90,3.98,4.07,4.12,4.18],
       "lto": [1.70,2.10,2.17,2.22,2.25,2.27,2.29,2.31,2.34,2.39,2.47,2.53,2.65]}


def ocv(chem, s):
    t = OCV[chem]
    if s <= 0: return t[0]
    if s >= 100: return t[-1]
    for i in range(1, len(SOC)):
        if s <= SOC[i]:
            return t[i-1] + (t[i] - t[i-1]) * (s - SOC[i-1]) / (SOC[i] - SOC[i-1])


def ocv_int(chem, a, b, n=200):
    return sum(ocv(chem, a + (b - a) * (i + .5) / n) for i in range(n)) * (b - a) / n / 100


def v_term(E, P, R):
    d = E * E - 4 * P * R
    return float("nan") if d < 0 else (E + math.sqrt(d)) / 2


def evaluate(p, Ns, Np, iw, inn):
    Rb = p["cr"] * 1e-3
    Re = Rb * (1 + p["rgrow"] / 100)
    Rec, Ah, n = Re * p["rcold"], p["cah"], Ns * Np
    Elo, Emid = ocv(p["chem"], p["soclo"]), ocv(p["chem"], (p["soclo"] + p["sochi"]) / 2)
    Ppk, Pc, Pch = (p[k] * 1e3 / n for k in ("ppk", "pcont", "pchg"))
    vd, vm = v_term(Elo, Ppk, Rec), v_term(Emid, Pc, Re)
    Ipk, Ic, Ich = Ppk / vd, Pc / vm, Pch / Emid
    eta = vm / Emid
    r = dict(Ns=Ns, Np=Np, n=n, v_dis=vd, e_eol=n * Ah * p["soh"] / 100 * iw * eta / 1000, e_bol=n * Ah * iw * eta / 1000,
             e_nom=n * Ah * inn / 1000, pack_max=Ns * p["vmx"], pack_dis=Ns * vd, ipk=Ipk * Np, c_pk=Ipk / Ah, c_c=Ic / Ah,
             c_ch=Ich / Ah, heat_b=n * (Pc / v_term(Emid, Pc, Rb)) ** 2 * Rb / 1000, heat_e=n * Ic * Ic * Re / 1000,
             p_max_cold=n * Elo * Elo / (4 * Rec) / 1000, mass=n * p["cm"] / (p["frac"] / 100))
    r["fail"] = (r["pack_max"] > p["vhi"] or not vd >= p["vmn"] or r["pack_dis"] < p["vlo"] or r["e_eol"] < p["ereq"]
                 or r["c_pk"] > p["cpk"] or r["c_c"] > p["ccont"] or r["c_ch"] > p["cchg"])
    return r


def compute(p):
    iw, inn = ocv_int(p["chem"], p["soclo"], p["sochi"]), ocv_int(p["chem"], 0, 100)
    rows = []
    for Ns in range(max(1, math.ceil(p["vlo"] / ocv(p["chem"], p["soclo"]))), math.floor(p["vhi"] / p["vmx"]) + 1):
        for Np in range(1, 401):
            r = evaluate(p, Ns, Np, iw, inn)
            if not r["fail"]:
                rows.append(r)
                break
    rows.sort(key=lambda r: (r["n"], -r["Ns"]))
    return rows[0] if rows else None
