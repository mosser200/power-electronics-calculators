"""dc-link-capacitor-calculator against a switched inverter or buck in ngspice."""
import math
import numpy as np
from calculators import dc_link
from checks.three_phase import legs
from lib.common import Sheet
from lib.spice import run, window, rms_ac, mean, pp, harmonic

V = dict(topo="vsi3", vdc=800, load="p", pkw=100, iph=150, m=.9, cosphi=.85, vout=400, fsw=20, vrip=2, tech="film", ta=55,
         cunit="", iunit="", tref=70)
CASES = [  # name, zone, inputs, inductive ripple of the phase current (fraction of peak, pk-pk; 0 = ideal sine)
    ("800 V, 100 kW, M = 0.9, cos phi 0.85", "normal", V, 0),
    ("800 V, 60 A, M = 0.5, cos phi 1", "normal", dict(V, load="i", iph=60, m=.5, cosphi=1), 0),
    ("buck 800 V to 400 V, 50 kW", "normal", dict(V, topo="buck", pkw=50, fsw=50, vout=400), 0),
    ("M = 1.15, cos phi 0.1", "limit", dict(V, load="i", iph=150, m=1.15, cosphi=.1), 0),
    ("phase current with 60 % ripple", "limit", dict(V, load="i", iph=60, m=.7, cosphi=.95), .60),
]


def vsi(i, name, p, r, rip, dc=np.zeros(3), left=10):
    f0, fsw = 50, p["fsw"] * 1e3
    ihat, phi = r["I_ph,rms (A)"] * math.sqrt(2), math.acos(p["cosphi"])
    ph = [0, -2 * math.pi / 3, 2 * math.pi / 3]
    head = legs(p["vdc"], p["m"], "svpwm", fsw, 0, 0, 1e-3, f0)
    head = [x for x in head if not x.startswith("Vdc")]
    if rip:  # inductor sized for the ripple, back-emf in series so that the fundamental is the requested current
        L = p["vdc"] / (6 * fsw * rip * ihat)
        w = 2 * math.pi * f0
        load = []
        for k in range(3):
            # v = m Vdc/2 cos(wt+ph); emf = v - jwL i
            vm = p["m"] * p["vdc"] / 2
            e = vm - 1j * w * L * ihat * np.exp(-1j * phi)
            load += [f"L{k} u{k} e{k} {L} IC={ihat * math.cos(ph[k] - phi) - dc[k]}",
                     f"Be{k} e{k} n V={abs(e)}*cos({w}*time+{ph[k] + np.angle(e)})"]
        load.append("Rn n 0 1Meg")
    else:
        load = [f"Bi{k} u{k} 0 I={ihat}*cos({2 * math.pi * f0}*time+{ph[k] - phi})" for k in range(3)]
    tail = [f".tran {.004 / fsw} 21m 1m {.004 / fsw} uic", ".options reltol=1e-3", ".end"]
    # 1. stiff bus: the alternating part of the bus current is the capacitor current
    d = window(run(f"dc_link/case{i}_current", "\n".join([f"* {name}, stiff bus", f"Vm s 0 {p['vdc']}", "Vb s dc 0"] + head + load + tail)), .001, .021)
    t, ib = d["time"], d["i(vb)"]
    if rip and left:  # no resistance in the phases: a direct current left by the start would stay for ever
        off = np.array([mean(t, d[f"i(l{k})"]) for k in range(3)])
        if abs(off).max() > .2:
            return vsi(i, name, p, r, rip, dc + off, left - 1)
    ic, iav = rms_ac(t, ib), mean(t, ib)
    # 2. same inverter fed with a constant current through the calculated minimum capacitance
    if rip:
        return ic, None
    C = r["C_min (µF)"] * 1e-6
    d = window(run(f"dc_link/case{i}_ripple", "\n".join([f"* {name}, Cmin = {C * 1e6:.1f} uF", f"Ib 0 dc {iav}",
        f"Cb dc 0 {C} IC={p['vdc']}"] + head + load + tail)), .001, .021)
    ts, v = 1 / fsw, d["v(dc)"]
    k = np.searchsorted(d["time"], .001 + ts * np.arange(int(.02 * fsw) + 1))
    # largest peak-to-peak within one switching period, slow drift of the open-loop bus removed
    out = 0
    for a, b in zip(k[:-1], k[1:]):
        y, x = v[a:b], d["time"][a:b]
        if len(y) > 5:
            out = max(out, pp(y - np.interp(x, [x[0], x[-1]], [y[0], y[-1]])))
    return ic, out


def buck(i, name, p, r):
    T, D, io = 1 / (p["fsw"] * 1e3), r["D"], p["pkw"] * 1e3 / p["vout"]
    C = r["C_min (µF)"] * 1e-6
    d = run(f"dc_link/case{i}_buck", "\n".join([f"* {name}", f"Ib 0 dc {io * D}", f"Cb dc 0 {C} IC={p['vdc']}", "Vs dc s 0",
        f"Vg g 0 PULSE(0 1 0 1n 1n {D * T - 1e-9} {T})", "Bn gn 0 V=1-V(g)", ".model SW SW(ron=1m roff=1Meg vt=.5 vh=.1)",
        "S1 s x g 0 SW", "S2 x 0 gn 0 SW", f"Io x 0 {io}", f".tran {T / 500} {10 * T} 0 {T / 500} uic", ".end"]))
    d = window(d, 4 * T, 8 * T)
    return rms_ac(d["time"], d["i(vs)"]), pp(d["v(dc)"])


def check():
    s = Sheet("dc-link-capacitor-calculator", "ngspice, switched inverter with the calculated minimum capacitance")
    for i, (name, zone, p, rip) in enumerate(CASES, 1):
        r = dc_link.compute(p)
        s.case(name, dict(p, phase_ripple=rip), zone)
        ic, dv = buck(i, name, p, r) if p["topo"] == "buck" else vsi(i, name, p, r, rip)
        s.add("capacitor ripple current", "A", r["I_C,rms (A)"], ic)
        if dv:
            tgt = p["vrip"] / 100 * p["vdc"]
            if p["topo"] == "buck":
                s.add("voltage ripple at the minimum capacitance", "V", tgt, dv)
            else:
                s.zone = "bound"
                s.add("voltage ripple at the minimum capacitance", "V", tgt, dv, "the page gives an upper bound for any angle")
    return s.save()


if __name__ == "__main__":
    check().show()
