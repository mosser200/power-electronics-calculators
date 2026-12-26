"""Runtime, C-rate, pack, data center battery and BESS calculators against separate step-by-step models and published data."""
import math
import numpy as np
import rainflow
from calculators import battery_life, c_rate, battery_pack, data_center_battery, bess
from lib.common import Sheet

# ---------------------------------------------------------------- runtime
VC = "0,3.40\n5,3.33\n20,3.31\n40,3.29\n60,3.27\n80,3.22\n90,3.17\n95,3.05\n100,2.60"  # LFP, % of charge used, V
L0 = dict(chem="li", bmode="cell", cap=2.5, hr=20, npk="", vnom=3.3, vcut=2.5, rint=8, ns=4, np=2, temp=25, dod=100, eol=80, lmode="cp",
          cur=2, pw=30, punit="w", eff=92, target=3, vcurve=VC)
PB = dict(L0, chem="lead", bmode="bat", cap=100, vnom=12, vcut=0, rint=0, npk=1.25, vcurve="", lmode="cc", cur=20, eff=100)
LIFE = [
    ("4S2P LFP, 30 W through a 92 % converter", "normal", L0, {}),
    ("100 Ah lead-acid at 20 A, exponent 1.25", "normal", PB, {}),
    ("12 V 50 Ah LFP, 8 A for 10 min then 1 A for 50 min", "normal", dict(L0, bmode="bat", cap=50, vnom=13.2, vcut=10, rint=15, lmode="prof",
        prof="0,8\n600,1\n3600,1", punit="a", vcurve="\n".join(f"{a.split(',')[0]},{4 * float(a.split(',')[1]):.2f}" for a in VC.split("\n"))), {}),
    ("first pack at -10 C, resistance x 4", "limit", dict(L0, pw=80, temp=-10, tcap="-20,60\n-10,75\n0,85\n25,100"), {"cold_r": 4}),
    ("first pack, cells spread by +/- 4 % in capacity", "limit", dict(L0), {"weak": .96}),
]


PAGE_PROFILE_H = 24.1  # third case, read on the live page on 25 December 2026


def march(c, cold_r=1.0, weak=1.0, dt=1.0):
    """Euler march of the charge used; stops at the cutoff voltage or at the end of the charge."""
    cell = c["bmode"] == "cell"
    S, Pn = (c["ns"], c["np"]) if cell else (1, 1)
    cap = c["cap"] * Pn * weak
    tab = np.array([[float(x) for x in l.split(",")] for l in c["vcurve"].split("\n")]) if c["vcurve"] else None
    R = c["rint"] * 1e-3 * S / Pn * cold_r
    f = np.interp(c["temp"], *np.array([[float(x) for x in l.split(",")] for l in c["tcap"].split("\n")]).T) / 100 if c.get("tcap") else 1.0
    x, t = 0.0, 0.0
    prof = np.array([[float(v) for v in l.split(",")] for l in c["prof"].split("\n")]) if c["lmode"] == "prof" else None
    while x < f * c["dod"] / 100:
        u = np.interp(min(x / f, 1) * 100, tab[:, 0], tab[:, 1]) * S if tab is not None else c["vnom"] * S
        if c["lmode"] == "cp":
            P = c["pw"] / (c["eff"] / 100)
            disc = u * u - 4 * R * P
            if disc < 0:
                break
            i = (u - math.sqrt(disc)) / (2 * R) if R else P / u
        elif c["lmode"] == "cc":
            i = c["cur"]
        else:
            i = prof[np.searchsorted(prof[:, 0], t % prof[-1, 0], side="right") - 1, 1]
        if u - i * R < c["vcut"] * S:
            break
        if c["chem"] == "lead":
            i20 = c["cap"] / c["hr"]
            x += (i / i20) ** c["npk"] / c["hr"] * dt / 3600
        else:
            x += i / cap * dt / 3600
        t += dt
    return t / 3600


def life():
    s = Sheet("battery-life-calculator", "separate Euler march at 1 s, and discharge tables of a lead-acid battery")
    for name, zone, c, o in LIFE:
        s.case(name, dict(c, **o), zone)
        if c["lmode"] == "prof":  # the page steps through the profile with its own routine: value it displays, reproduced by live/runtime_profile.js
            s.add("runtime", "h", PAGE_PROFILE_H, march(c, **o), "fault in the page, see corrections")
        else:
            s.add("runtime", "h", battery_life.simulate(c)["t"] / 3600, march(c, **o))
    return s


# ---------------------------------------------------------------- pack
K0 = dict(vlo=550, vhi=870, ereq=150, ppk=300, pcont=120, pchg=120, chem="lfp", cah=100, cr=.6, cm=2, ccont=1, cpk=3, cchg=1, vmx=3.65, vmn=2.5,
          soclo=5, sochi=95, soh=80, rgrow=60, rcold=2.5, frac=65)
NMC = dict(K0, chem="nmc", cah=60, cr=.8, cm=.9, ccont=2, cpk=4, cchg=1.5, vmx=4.2, vmn=2.8, vlo=280, vhi=420, ereq=60, ppk=150, pcont=60, pchg=60)
PACK = [
    ("LFP, 550 to 870 V, 150 kWh", "normal", K0, 1),
    ("NMC, 280 to 420 V, 60 kWh", "normal", NMC, 1),
    ("LTO, 550 to 870 V, 40 kWh, 300 kW peak", "normal", dict(K0, chem="lto", cah=30, cr=1.0, cm=.9, ccont=4, cpk=10, cchg=4, vmx=2.8, vmn=1.5, ereq=40,
        ppk=300, pcont=80, pchg=80), 1),
    ("NMC at its continuous limit, 2C", "limit", dict(NMC, pcont=115, ppk=150), 1),
    ("LFP discharged cold, resistance x 2.5 all along", "limit", K0, 2.5),
]


def discharge(p, r, kr):
    """Constant pack power from the upper to the lower state of charge at end of life. Returns kWh delivered and mean heat in kW."""
    R, ah = p["cr"] * 1e-3 * (1 + p["rgrow"] / 100) * kr, p["cah"] * p["soh"] / 100
    P, soc, dt, t, q = p["pcont"] * 1e3 / r["n"], p["sochi"], 1.0, 0.0, 0.0
    while soc > p["soclo"]:
        e = battery_pack.ocv(p["chem"], soc)
        i = (e - math.sqrt(e * e - 4 * R * P)) / (2 * R)
        q += i * i * R * dt
        soc -= i * dt / 36 / ah
        t += dt
    return p["pcont"] * t / 3600, q / t * r["n"] / 1e3


def pack():
    s = Sheet("battery-pack-designer", "constant-power discharge of every cell, marched at 1 s along the voltage curve")
    for name, zone, p, kr in PACK:
        r = battery_pack.compute(p)
        s.case(f"{name}: {r['Ns']}S{r['Np']}P", dict(p, resistance_factor=kr), zone)
        E, heat = discharge(p, r, kr)
        s.add("usable energy at end of life", "kWh", r["e_eol"], E)
        s.add("heat at continuous power", "kW", r["heat_e"], heat)
    return s.save()


# ---------------------------------------------------------------- data center
DC0 = dict(it_mw=1, mode="pue", pue=2, other_mw=1, critical_pct=100, minutes=120, dod_pct=95, soh_pct=80, c_max=.5, block_mwh=5.015, block_mw=2.5,
           smoothing="off", swing_mw=.05, period_s=1, hours_year=8760)
CENTER = [
    ("1 MW of IT, 2 h", "normal", DC0),
    ("5 MW of IT, 4 h, PUE 1.3", "normal", dict(DC0, it_mw=5, pue=1.3, minutes=240)),
    ("20 MW, 1 h, 1C containers", "normal", dict(DC0, it_mw=20, pue=1.2, minutes=60, c_max=1, block_mwh=3.7, block_mw=3.7)),
    ("2 MW, 10 min, 6C cabinets, efficiency kept at its 0.5C value", "limit", dict(DC0, it_mw=2, pue=1, minutes=10, c_max=6, block_mwh=.2, block_mw=1.2)),
    ("2 MW, 5 min, 10C cabinets, efficiency kept at its 0.5C value", "limit", dict(DC0, it_mw=2, pue=1, minutes=5, c_max=10, block_mwh=.1, block_mw=1)),
]
CONV, LOSS1C = .975, .03  # converter efficiency; share of the open-circuit energy lost in the cells at 1C, at end of life


def needed(p):
    """Smallest installed energy that carries the load to the end, found by marching a battery with resistance. Loss grows with the C-rate."""
    P, T = p["it_mw"] * p["pue"] / CONV, p["minutes"] * 60
    def ok(E):
        left, dt = E * p["soh_pct"] / 100 * p["dod_pct"] / 100, 1.0
        for _ in range(int(T)):
            c = P / (E * p["soh_pct"] / 100)
            d = 1 - 4 * LOSS1C * c  # terminal share of the open-circuit voltage from u = 1 - loss * i
            if d <= 0:
                return False
            left -= P / ((1 + math.sqrt(d)) / 2) * dt / 3600
            if left < 0:
                return False
        return True
    lo, hi = P * T / 3600 * .5, P * T / 3600 * 10 + P
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if ok(m) else (m, hi)
    return hi


def center():
    s = Sheet("data-center-battery-calculator", "march of the backup discharge with a loss that grows with the C-rate")
    eff = round(100 * CONV * (1 - LOSS1C * .5), 1)  # what a data sheet quotes at 0.5C
    for name, zone, p in CENTER:
        p = dict(p, efficiency_pct=eff)
        o = data_center_battery.compute(p)["outputs"]
        s.case(name, p, zone)
        s.add("energy to install for the backup", "MWh", o["energy_floor_mwh"], needed(p))
    return s.save()


# ---------------------------------------------------------------- BESS
DAY = [62, 60, 58, 58, 60, 66, 78, 92, 104, 112, 118, 120, 116, 114, 116, 118, 112, 104, 98, 92, 86, 78, 72, 66]
SUN = [0, 0, 0, 0, 0, 2, 12, 30, 52, 72, 88, 96, 98, 92, 80, 62, 42, 22, 8, 1, 0, 0, 0, 0]
G0 = dict(app="peak", load=" ".join(map(str, DAY)), pv="", thr=95, cap=100, rte=88, smin=10, smax=90, tc=25, eol=80, yrs=10, aug="no", stp=10)
PV0 = dict(G0, app="pv", load=" ".join(str(round(x * .45, 2)) for x in DAY), pv=" ".join(map(str, SUN)), cap=80)


def rough(x, k, f):
    """f values per hour with the same hourly mean and a ripple of +/- k."""
    return np.repeat(np.array(x, float), f) * np.tile(1 + k * np.cos(2 * np.pi * (np.arange(f) + .5) / f), len(x))


GRID = [
    ("peak shaving above 95 kW, daily profile", "normal", G0, 1, 0),
    ("solar self-consumption, 80 % of the maximum", "normal", PV0, 1, 0),
    ("peak shaving, 35 C, 20 to 80 % window", "normal", dict(G0, tc=35, smin=20, smax=80), 1, 0),
    ("same peaks measured every 15 min, +/- 20 % inside the hour", "limit", G0, 4, .2),
    ("solar self-consumption over a year with cloudy days", "limit", PV0, 1, "clouds"),
]


def storage(c, f, k):
    """Dispatch at f steps per hour, cycle count by the public 'rainflow' package, ageing with the published Naumann equations."""
    days = 365
    load = np.array([float(x) for x in c["load"].split()])
    pv = np.array([float(x) for x in c["pv"].split()]) if c["pv"] else np.zeros(24)
    if k == "clouds":
        g = np.random.default_rng(1)
        L, S = np.tile(load, days), np.concatenate([pv * m for m in np.clip(g.beta(1.6, 1.0, days) * 1.25, .05, 1)])
    else:
        L, S = (np.tile(rough(load, k, f), days) if k else np.tile(load, days)), np.tile(pv, days)
    h, eta = 1 / f, math.sqrt(c["rte"] / 100)
    if c["app"] == "peak":
        out, room = np.maximum(L - c["thr"], 0), np.maximum(c["thr"] - L, 0)
        pmax = out.max()
        room = np.minimum(room, pmax)
        d = worst = 0.0
        trace = []
        for _ in range(2):
            trace = []
            for o, r in zip(out, room):
                d = d + o * h / eta
                worst = max(worst, d)
                d = max(0.0, d - r * h * eta)
                trace.append(d)
        E, soc = worst, 1 - np.array(trace) / worst
    else:
        sur, need = np.maximum(S - L, 0), np.maximum(L - S, 0)
        def year(E):
            x, got, tr = 0.0, 0.0, []
            for _ in range(2):
                got, tr = 0.0, []
                for a, b in zip(sur, need):
                    x = min(E, x + a * h * eta)
                    y = min(x, b * h / eta)
                    x -= y
                    got += y * eta
                    tr.append(x)
            return got, np.array(tr)
        lo, hi, goal = 0.0, float(sur.sum() * h / (days if k != "clouds" else 60)), c["cap"] / 100 * year(1e9)[0]
        while year(hi)[0] < goal:
            hi *= 1.5
        for _ in range(22):
            m = (lo + hi) / 2
            lo, hi = (lo, m) if year(m)[0] >= goal else (m, hi)
        E, soc = hi, year(hi)[1] / hi
    win = (c["smax"] - c["smin"]) / 100
    soc = c["smin"] / 100 + soc * win
    cyc = [(r, n) for r, _, n, _, _ in rainflow.extract_cycles(np.r_[soc, soc[0]]) if r > 1e-6]
    fec = sum(r * n for r, n in cyc)
    # Naumann et al.: calendar and cycle loss of an LFP cell, square-root laws, constants as published
    T, En = c["tc"] + 273.15, E / win
    kc = 1.2571e-5 * 100 * math.exp(-17126 / 8.314 * (1 / T - 1 / 298.15)) * (2.8575 * (soc.mean() - .5) ** 3 + .60225)
    step = np.abs(np.diff(np.r_[soc[-1], soc])) * f
    crate = step[step > 1e-9].mean() * c["eol"] / 100  # rates and depths are relative to the capacity installed on day one
    cal = kc * math.sqrt(c["yrs"] * 365 * 86400)
    x = sum((.0630 * crate + .0971) ** 2 * (4.0253 * (r - .6) ** 3 + 1.0923) ** 2 * r * n for r, n in ((q * c["eol"] / 100, m) for q, m in cyc))
    return dict(E=E, En=En / (c["eol"] / 100), fec=fec, soh=100 - cal - math.sqrt(x * c["yrs"]))


def grid():
    s = Sheet("bess-sizing-calculator", "separate dispatch, public rainflow package, published ageing equations")
    for name, zone, c, f, k in GRID:
        r, q = bess.compute(c), storage(c, f, k)
        s.case(name, dict(c, steps_per_hour=f, inside_hour=k), zone)
        s.add("usable energy", "kWh", r["E_utile_kWh"], q["E"])
        s.add("cycles per year", "-", r["FEC_an"], q["fec"])
        s.add("capacity lost after the last year", "%", 100 - r["SOH_fin_sans_ajout_pct"], 100 - q["soh"])
    return s.save()


# ---------------------------------------------------------------- C-rate: see data/published/discharge.csv
def published():
    """Discharge figures printed by the manufacturers: file, one row per battery and rate."""
    import csv
    from lib.common import DATA
    with open(DATA / "published" / "discharge.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rates(s_life):
    s = Sheet("battery-c-rate-calculator", "discharge data printed by cell and battery manufacturers")
    for r in published():
        cap, i, hours = float(r["rated_ah"]), float(r["current_a"]), float(r["hours"])
        inp = dict(mode="current", capacity_ah=cap, current_a=i)
        s.case(f"{r['battery']}, {i / cap:.2g}C", dict(inp, source=r["source"]), r["zone"])
        s.add("duration", "min", c_rate.compute(inp)["outputs"]["minutes"], hours * 60)
        if r["peukert"]:  # the same table checks the lead-acid mode of the runtime calculator, exponent fitted on two slow rates
            c = dict(PB, cap=cap, cur=i, npk=float(r["peukert"]), hr=float(r["rated_h"]))
            s_life.case(f"{r['battery']} at {i:g} A, exponent from the 20 h and 5 h rates", c, r["zone"])
            s_life.add("runtime against the maker's table", "h", battery_life.simulate(c)["t"] / 3600, hours)
    s_life.save()
    return s.save()


def check():
    a = life()
    return [rates(a), a, pack(), center(), grid()]


if __name__ == "__main__":
    for x in check():
        x.show()
