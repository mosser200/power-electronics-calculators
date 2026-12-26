"""precharge-calculator against the complete charging and contactor circuit in ngspice."""
import numpy as np
from calculators import precharge
from lib.common import Sheet
from lib.spice import run

D = dict(vmax=850, vmin=650, cap=2000, ctol=20, rleak=100, pcpl=0, von=400, thr=97, acc=1, tmax=1.5, tout=2, ipre=20, nrep=3,
         rloop=40, lloop=3, imake=600, mode="auto", rman=47, rtol=5)
CASES = [  # name, zone, inputs, resistor heating (TCR 1/K, heat capacity J/K)
    ("850 V, 2 mF", "normal", D, None),
    ("824 V, 360 uF", "normal", dict(D, vmax=824, vmin=776, cap=360, ctol=10, tmax=.5, tout=1, ipre=10, rloop=10, lloop=5, imake=200), None),
    ("420 V, 500 uF, 40 W load starting at 200 V", "normal", dict(D, vmax=420, vmin=300, cap=500, pcpl=40, von=200, tmax=1), None),
    ("850 V, 2 mF, 300 W load during the charge", "limit", dict(D, pcpl=300, mode="manual", rman=47), None),
    ("850 V, 2 mF, resistor drifting 400 ppm/K", "limit", D, (4e-4, 3.0)),
]


def charge(tag, name, Vb, R, C, p, vstop, tend, heat):
    rl = p["rleak"] * 1e3 or 1e12
    if heat:  # self-heating: temperature rise = energy / heat capacity, in node h (kelvin)
        res = [f"Br a v I=(V(a)-V(v))/({R}*(1+{heat[0]}*V(h)))", f"Bh 0 h I=(V(a)-V(v))*(V(a)-V(v))/({R}*(1+{heat[0]}*V(h)))", f"Ch h 0 {heat[1]} IC=0"]
    else:
        res = [f"R1 a v {R}"]
    d = run(f"precharge/{tag}", "\n".join([f"* {name}", f"Vb b 0 {Vb}", "Vi b a 0"] + res + [f"C1 v 0 {C} IC=0", f"Rl v 0 {rl}",
        f"Bp v 0 I=V(v)>={p['von']} ? {p['pcpl']}/max(V(v),1) : 0", f".tran {tend / 20000} {tend} 0 {tend / 20000} uic", ".end"]))
    t, v, i = d["time"], d["v(v)"], d["i(vi)"]
    if v.max() < vstop:
        return None, None
    k = int(np.argmax(v >= vstop))
    th = np.interp(vstop, v[k - 1:k + 1], t[k - 1:k + 1])
    m = t <= th
    return th, np.trapezoid(((Vb - v) * i)[m], t[m])


def closing(tag, name, dv, C, p):
    d = run(f"precharge/{tag}", "\n".join([f"* {name}, main contactor", f"Vb b 0 {p['vmax']}", "Vi b a 0", "S1 a c g 0 SW",
        "Vg g 0 PWL(0 0 1u 0 1.01u 1)", ".model SW SW(ron=1u roff=100Meg vt=.5 vh=.1)", f"R1 c d {p['rloop'] * 1e-3}", f"L1 d v {p['lloop'] * 1e-6}",
        f"C1 v 0 {C} IC={p['vmax'] - dv}", ".tran 0.1u 3m 0 0.2u uic", ".end"]))
    return d["i(vi)"].max()


def check():
    s = Sheet("precharge-calculator", "ngspice, resistor charge with leakage and load, then contactor closing")
    for i, (name, zone, p, heat) in enumerate(CASES, 1):
        r = precharge.compute(p)
        s.case(name, dict(p, resistor_heating=heat), zone)
        C, R = p["cap"] * 1e-6, r["R"]
        Cw, top, tend = C * (1 + p["ctol"] / 100), min(.999, (p["thr"] + p["acc"]) / 100), 12 * R * C * 1.3
        th, _ = charge(f"case{i}_nominal", name, p["vmax"], R, C, p, p["thr"] / 100 * p["vmax"], tend, heat)
        s.add("nominal time", "s", r["t_nom"], th)
        slow = [charge(f"case{i}_slow_{v}", name, p[v], R * (1 + p["rtol"] / 100), Cw, p, top * p[v], tend, heat)[0] for v in ("vmin", "vmax")]
        if r["t_worst"] and None not in slow:
            s.add("worst-case time", "s", r["t_worst"], max(slow))
        _, E = charge(f"case{i}_hot", name, p["vmax"], R * (1 - p["rtol"] / 100), Cw, p, top * p["vmax"], tend, heat)
        s.add("energy in the resistor", "J", r["E"], E)
        s.add("inrush at closing", "A", r["inrush"], closing(f"case{i}_closing", name, r["dv"], Cw, p))
    return s.save()


if __name__ == "__main__":
    check().show()
