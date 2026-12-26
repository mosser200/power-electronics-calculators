"""lcl-filter-designer against a switched inverter, LCL filter and grid in ngspice."""
import math
import numpy as np
from calculators import lcl
from lib.common import Sheet
from lib.spice import run, window, rms, harmonic, pp

D = dict(P=100, Vll=400, fg=50, Vdc=700, scr=20, fsw=10, td=.5, mod="svpwm", upd="double", ripple=20, xc=5, ka=20, hlim=.3,
         lroll=80, ctol=10, damp="rd", fb="ig", mode="auto", L1=300, Cf=40, L2=80, Rd=.5)
CASES = [  # name, zone, inputs, short-circuit ratio of the simulated grid (0 = stiff), 5th harmonic of the grid in %
    ("100 kW, 400 V, 10 kHz", "normal", D, 0, 0),
    ("22 kW, 400 V, 48 kHz, SiC", "normal", dict(D, P=22, Vdc=800, fsw=48, td=.2, xc=2), 0, 0),
    ("250 kW, 690 V, 4 kHz, dead time 2 us", "normal", dict(D, P=250, Vll=690, Vdc=1200, fsw=4, td=2, hlim=.5), 0, 0),
    ("100 kW on its weakest grid, SCR 5", "limit", dict(D, scr=5), 5, 0),
    ("100 kW, grid voltage with 2 % of 5th harmonic", "limit", D, 0, 2),
]
SH = [0, -2 * math.pi / 3, 2 * math.pi / 3]


def netlist(name, p, a, Lg, h5):
    """Gate edges from a sampled reference and an ideal triangle; dead time and diodes are in the circuit."""
    f0, fsw, mf = p["fg"], a["mf"] * p["fg"], a["mf"]
    w, Ts, td, n = 2 * math.pi * f0, 1 / fsw, p["td"] * 1e-6, int(1.35 * mf)
    pk = p["Vll"] * math.sqrt(2 / 3)
    L1, Cf, L2, Rd = a["L1"], a["Cf"], a["L2"] + Lg, a["Rd"]
    # operating point: rated current, unity power factor at the grid terminals, solved for the simulated grid
    Ig = a["Ipk"]
    Vc = pk + 1j * w * L2 * Ig
    I1 = Ig + Vc / (Rd + 1 / (1j * w * Cf))
    Vi = Vc + 1j * w * L1 * I1
    # the modulator adds the fundamental lost in the dead time and cancels the delay of the sampled reference,
    # so that the rated current flows from t = 0; the harmonics of the dead time stay in the circuit
    Vi = Vi + 4 / math.pi * td * fsw * p["Vdc"] * np.exp(1j * np.angle(I1)) + 2e-3 * I1
    lag = Ts / 4 if p["upd"] == "double" else Ts / 2
    m, ph = abs(Vi) / (p["Vdc"] / 2), np.angle(Vi) + w * lag

    def ref(t):
        r = np.array([m * math.cos(w * t + ph + s) for s in SH])
        return np.clip(r - (r.max() + r.min()) / 2 if p["mod"] == "svpwm" else r, -1, 1)

    s = [f"* {name}", f"Vdc dc 0 {p['Vdc']}", ".model SW SW(ron=2m roff=1Meg vt=0.5 vh=0.05)", ".model DF D(IS=1e-9 N=0.02 RS=2m)"]
    tr = min(20e-9, td / 4 if td else 20e-9)
    pts = [[(0, 0)] for _ in range(3)]
    for j in range(n):
        t0 = j * Ts
        r1, r2 = ref(t0), ref(t0 + Ts / 2) if p["upd"] == "double" else ref(t0)
        for k in range(3):  # high side on while the reference is above the triangle (+1 at t0, -1 at mid period)
            pts[k].append((t0 + (1 - r1[k]) * Ts / 4, t0 + Ts / 2 + (1 + r2[k]) * Ts / 4))
    for k in range(3):
        for g, sign in (("p", 1), ("n", 0)):
            pw = [(0, 1 - sign)]
            for on, off in pts[k][1:]:
                e = [(on + td, 1), (off, 0)] if sign else [(on, 0), (off + td, 1)]
                for t, v in e:
                    if t > pw[-1][0] + tr:
                        pw += [(t, pw[-1][1]), (t + tr, v)]
            s.append(f"V{g}{k} {g}{k} 0 PWL(" + "\n+ ".join(" ".join(f"{t:.10g} {v}" for t, v in pw[i:i + 6]) for i in range(0, len(pw), 6)) + ")")
        i1, vc, ig = (x * np.exp(1j * SH[k]) for x in (I1, Vc - Rd * (I1 - Ig), Ig))
        s += [f"Sp{k} dc u{k} p{k} 0 SW", f"Dp{k} u{k} dc DF", f"Sn{k} u{k} 0 n{k} 0 SW", f"Dn{k} 0 u{k} DF",
              f"L1{k} u{k} c{k} {L1} IC={i1.real}", f"Rd{k} c{k} d{k} {max(Rd, 1e-6)}", f"Cf{k} d{k} s {Cf} IC={vc.real}",
              f"L2{k} c{k} e{k} {L2} IC={ig.real}",
              f"Bg{k} e{k} ng V={pk}*cos({w}*time+{SH[k]})+{pk * h5 / 100}*cos({5 * w}*time+{5 * SH[k]})"]
    s += ["Rs s 0 1Meg", "Rn ng 0 1Meg", f".tran {Ts / 200} {1.3 / f0} {.2 / f0} {Ts / 200} uic", ".options reltol=1e-3 method=gear", ".end"]
    return "\n".join(s)


def resonance(i, a, Lg):
    d = run(f"lcl/case{i}_ac", "\n".join(["* resonance: grid current for 1 V at the inverter", "V1 u 0 AC 1", f"L1 u c {a['L1']}",
        f"Cf c 0 {a['Cf']}", f"L2 c g {a['L2'] + Lg}", "Vg g 0 0", ".ac dec 20000 200 50000", ".end"]))
    return float(d["frequency"].real[np.argmax(np.abs(d["i(vg)"]))])


def check():
    s = Sheet("lcl-filter-designer", "ngspice, switched inverter with dead time, LCL filter and grid")
    for i, (name, zone, p, scr, h5) in enumerate(CASES, 1):
        a = lcl.compute(p)
        s.case(name, dict(p, simulated_scr=scr, grid_5th_pct=h5), zone)
        Lg = a["Lg"] if scr else 0
        s.add("resonance", "kHz", (a["fres_weak"] if scr else a["fres"]) / 1e3, resonance(i, a, Lg) / 1e3)
        T = 1 / p["fg"]
        d = window(run(f"lcl/case{i}", netlist(name, p, a, Lg, h5)), .25 * T, 1.25 * T)
        t, i1, i2 = d["time"], d["l10#branch"] if "l10#branch" in d else d["i(l10)"], d["i(l20)"] if "i(l20)" in d else d["l20#branch"]
        ic = i1 - i2
        f1 = harmonic(t, i1, p["fg"])
        rip = i1 - (f1 * np.exp(2j * np.pi * p["fg"] * t)).real
        ks = np.searchsorted(t, t[0] + np.arange(a["mf"]) / (a["mf"] * p["fg"]))
        ripple = max(pp(rip[x:y]) for x, y in zip(ks[:-1], ks[1:]) if y > x + 3)
        h = {k: abs(harmonic(t, i2, k * p["fg"])) / a["Ipk"] * 100 for k in list(range(2, 51)) + [a["sw"][2]]}
        if not scr:
            s.add("ripple in L1, peak to peak", "A", a["ripple"], ripple)
            s.add("capacitor current", "A", a["ic_rms"], rms(t, ic))
            s.add("loss in the damping resistors", "W", a["pd"], 3 * a["Rd"] * rms(t, ic) ** 2)
            s.add(f"switching harmonic, h = {a['sw'][2]}", "%", a["sw"][1], h[a["sw"][2]])
        s.add("grid current distortion, h up to 50", "%", a["tdd_weak"] if scr else a["tdd"], math.sqrt(sum(h[k] ** 2 for k in range(2, 51))))
    return s.save()


if __name__ == "__main__":
    check().show()
