"""snubber-calculator against ringing and clamp circuits in ngspice."""
import math
import numpy as np
from calculators import snubber
from lib.common import Sheet
from lib.spice import run, window, mean, pp

A = dict(mode="meas", f0=91.74, cadd=1000, f1=61.3, lp=3.73, cp=807, vdd=20, irm=3.64, fsw=300, dmin=10, rule="nxp", kc=2, csel="", rsel="")
F = dict(mode="rcd", nps=15, vo=5, vf=0, llk=150, ipk=.4, fsr=67, ksn=2, rip=10, vin=375)
CASES = [  # name, zone, inputs, options of the simulation
    ("20 V half bridge, Nexperia AN11160 values", "normal", A, {}),
    ("400 V SiC leg, 25 nH and 200 pF", "normal", dict(A, mode="known", lp=25, cp=200, vdd=400, irm=10, fsw=65), {}),
    ("flyback clamp, 150 uH leakage, 0.4 A", "normal", F, {}),
    ("same leg, Coss that varies with voltage", "limit", dict(A, mode="known", lp=25, cp=200, vdd=400, irm=10, fsw=65), {"junction_capacitance": 1}),
    ("flyback clamp, slow diode (500 ns recovery)", "limit", F, {"diode_transit_time_s": 5e-7}),
]


def ring(i, name, c, o, nl):
    """The node charges from 0 to Vdd through Lp, starting with the recovery current, then the lower switch closes."""
    L, C, V, I = o["Lp"], o["Cp"], c["vdd"], c["irm"]
    T0 = 1 / o["f0"]
    # nl: junction capacitance that equals Cp at Vdd and grows as the voltage falls
    cap = f"Cp x 0 {C}" if not nl else f"Dp 0 x DJ\n.model DJ D(IS=1e-18 CJO={C * (1 + V / 2) ** .45} VJ=2 M=0.45)"
    core = [f"Vd s 0 {V}", f"Lp s x {L} IC={I}", cap]
    # bare node: frequency and first peak
    d = run(f"snubber/case{i}_bare", "\n".join([f"* {name}, no snubber"] + core + [f"Rp x 0 {50 * o['Z0p']}",
        f".tran {T0 / 2000} {12 * T0} 0 {T0 / 2000} uic", ".end"]))
    y, t = d["v(x)"] - V, d["time"]
    up = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]
    tc = t[up] - y[up] * (t[up + 1] - t[up]) / (y[up + 1] - y[up])
    f = (len(tc) - 1) / (tc[-1] - tc[0])
    vpk = y.max()
    # with the snubber: overshoot, and heat in Rs over one full cycle (rise, then discharge by the lower switch)
    Cs, Rs, tw = o["CsN"], o["RsN"], max(40 * T0, 12 * o["RsN"] * o["CsN"])
    d = run(f"snubber/case{i}_snubbed", "\n".join([f"* {name}, Rs = {Rs:.3g} ohm, Cs = {Cs * 1e12:.4g} pF"] + core +
        [f"Rs x y {Rs}", f"Cs y 0 {Cs} IC=0", "Sw x 0 g 0 SW", f"Vg g 0 PULSE(0 1 {tw} {T0 / 50} {T0 / 50} {10 * tw} {30 * tw})",
         ".model SW SW(ron=1m roff=100Meg vt=.5 vh=.1)", f".tran {T0 / 500} {2 * tw} 0 {T0 / 500} uic", ".end"]))
    t, p = d["time"], (d["v(x)"] - d["v(y)"]) ** 2 / Rs
    E = np.trapezoid(p, t)
    on = np.trapezoid(np.where(t < tw, p, 0), t)
    return f, vpk, E * c["fsw"] * 1e3, on * c["fsw"] * 1e3


def snubbed_peak(tag, c, o):
    """Highest voltage above Vdd with the snubber fitted, node rising from 0 with the recovery current in Lp."""
    T0 = 1 / o["f0"]
    d = run(f"snubber/{tag}", "\n".join([f"* overshoot with Rs = {o['RsN']} ohm, Cs = {o['CsN'] * 1e12:.4g} pF", f"Vd s 0 {c['vdd']}",
        f"Lp s x {o['Lp']} IC={c['irm']}", f"Cp x 0 {o['Cp']} IC={c['vdd']}", f"Rs x y {o['RsN']}", f"Cs y 0 {o['CsN']} IC={c['vdd']}",
        f".tran {T0 / 1000} {10 * T0} 0 {T0 / 1000} uic", ".end"]))
    return d["v(x)"].max() - c["vdd"]


def clamp(i, name, c, o, tt):
    """Flyback in discontinuous mode: magnetising and leakage inductance, ideal secondary, RCD clamp to the input."""
    T, L, vr, vin, ipk = 1 / (c["fsr"] * 1e3), c["llk"] * 1e-6, o["Vr"], c["vin"], c["ipk"]
    D = .9 * vr / (vin + vr)
    Lm = vin * D * T / ipk - L
    d = run(f"snubber/case{i}_rcd", "\n".join([f"* {name}", f"Vin in 0 {vin}", f"Lk in a {L} IC=0", f"Lm a d {Lm} IC=0",
        "* the ideal secondary clamps the magnetising inductance at the reflected voltage", "Dr d r DS", f"Vr r a {vr}",
        "Sq d 0 g 0 SW", f"Vg g 0 PULSE(0 1 0 5n 5n {D * T} {T})", ".model SW SW(ron=10m roff=100Meg vt=.5 vh=.1)",
        "Dc d k DC", f"Cc k in {o['Csn']} IC={o['Vsn']}", f"Rc k in {o['Rsn']}", f"Cd d 0 {20 if tt else 2}p IC=0", "Rd d in 100k",
        f".model DS D(IS=1e-9 N={1 if tt else .05} RS={.2 if tt else .01})", f".model DC D(IS=1e-9 N=1 RS=0.2 CJO=5p TT={tt})" if tt else ".model DC D(IS=1e-9 N=0.05 RS=10m)",
        f".tran {T / 1000} {60 * T} {40 * T} {T / 1000} uic", ".options reltol=1e-3 method=gear", ".end"]), timeout=120)
    w = window(d, 42 * T, 58 * T)
    v = w["v(k)"] - w["v(in)"]
    return mean(w["time"], v), pp(v[(w["time"] > 50 * T) & (w["time"] < 51 * T)]), mean(w["time"], v**2) / o["Rsn"]


def check():
    s = Sheet("snubber-calculator", "ngspice, parasitic resonance with recovery current, and leakage energy into a clamp")
    for i, (name, zone, c, opt) in enumerate(CASES, 1):
        o = snubber.compute(c)
        s.case(name, dict(c, **opt), zone)
        if c["mode"] == "rcd":
            v, dv, p = clamp(i, name, c, o, opt.get("diode_transit_time_s", 0))
            s.add("clamp voltage", "V", o["Vsn"], v)
            s.add("clamp ripple", "V", o["dVr"], dv)
            s.add("clamp power", "W", o["Psn"], p)
        else:
            f, vpk, pw, pon = ring(i, name, c, o, opt.get("junction_capacitance", 0))
            s.add("ringing frequency", "MHz", o["f0"] / 1e6, f / 1e6)
            s.add("loss in Rs over a full cycle", "W", o["P26"], pw, f"of which {pon / pw * 100:.0f} % while the node rises")
    return s.save()


if __name__ == "__main__":
    check().show()
