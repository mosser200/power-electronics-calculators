"""lc-filter-calculator against small-signal and transient analyses in ngspice."""
import math
import numpy as np
from calculators import lc_filter
from lib.common import Sheet
from lib.spice import run

IN = dict(solve="lc", lv=330, lu="µH", cv=470, cu="µF", rl=0, rc=0, bias=100, app="in", vin=30, pout=75, effc=100, damp="rc",
          target=1, rf="", nb="", fsw=100, iout=5, duty=.5)
CASES = [  # name, zone, inputs, capacitor series inductance in nH
    ("input filter, 30 V, 75 W, RC damping", "normal", IN, 0),
    ("buck output filter, 10 uH and 100 uF", "normal", dict(IN, app="out", lv=10, cv=100, rl=8, rc=5, rload=1, fsw=300, di=3), 0),
    ("input filter, 48 V, 480 W, RL damping", "normal", dict(IN, lv=2.2, cv=47, damp="rl", target=.35, vin=48, pout=480, fsw=250, iout=20,
                                                             duty=.25, rl=2, rc=3), 0),
    ("same first filter, capacitor with 15 nH, 500 kHz", "limit", dict(IN, fsw=500), 15),
    ("undamped filter feeding a constant-power load", "limit", dict(IN, damp="none", rl=60, rc=30, pout=150), 0),
]


def ladder(o, c, esl=0):
    """L (with its series resistance and RL damper) from node s to n, C (ESR, ESL, RC damper) from n to 0."""
    s = [f"Lf s a {o['L']}", f"Rl a n {max((c.get('rl') or 0) * 1e-3, 1e-9)}",
         f"Cf n b {o['C']}", f"Rc b e {max((c.get('rc') or 0) * 1e-3, 1e-9)}", f"Le e 0 {max(esl * 1e-9, 1e-15)}"]
    if c["app"] == "in" and c["damp"] == "rc":
        s += [f"Rf n f {o['Rf']}", f"Cb f 0 {o['Xb']}"]
    if c["app"] == "in" and c["damp"] == "rl":
        s += [f"Rf s f {o['Rf']}", f"Lb f n {o['Xb']}"]
    return s


def check():
    s = Sheet("lc-filter-calculator", "ngspice, AC analysis of the complete network and transient with a constant-power load")
    for i, (name, zone, c, esl) in enumerate(CASES, 1):
        o = lc_filter.compute(c)
        s.case(name, dict(c, capacitor_esl_nh=esl), zone)
        net, f0, fs = ladder(o, c, esl), o["f0"], c["fsw"] * 1e3
        ac = lambda tag, src: run(f"lc_filter/case{i}_{tag}", "\n".join([f"* {name}"] + net + src))
        if c["app"] == "out":
            sweep = f".ac dec 2000 {f0 / 30} {f0 * 30}"
            d = ac("gain", ["Vs s 0 AC 1", f"Rload n 0 {c['rload']}", sweep, ".end"])
            f, g = d["frequency"].real, np.abs(d["v(n)"])
            k = int(np.argmax(g))
            s.add("peak gain", "dB", o["gpk"], 20 * math.log10(g[k]))
            s.add("peak frequency", "kHz", o["fpk"] / 1e3, f[k] / 1e3)
            d = ac("fsw", ["Vs s 0 AC 1", f"Rload n 0 {c['rload']}", f".ac lin 1 {fs} {fs}", ".end"])
            s.add("attenuation at the switching frequency", "dB", o["att"], 20 * math.log10(abs(d["v(n)"][0])))
            continue
        if c["damp"] != "none":
            d = ac("zo", ["Vs s 0 0", "Is 0 n AC 1", f".ac dec 2000 {f0 / 30} {f0 * 30}", ".end"])
            f, g = d["frequency"].real, np.abs(d["v(n)"])
            k = int(np.argmax(g))
            s.add("peak output impedance", "ohm", o["pk"], g[k])
            s.add("frequency of the peak", "Hz", o["fpk"], f[k])
            d = ac("fsw", ["Vs s 0 0", "Is 0 n AC 1", f".ac lin 1 {fs} {fs}", ".end"])
            s.add("attenuation of the input current at fsw", "dB", o["attIn"], 20 * math.log10(abs(d["i(vs)"][0])))
        else:  # growth rate of the oscillation started by a 0.1 % step, against the roots given by the page
            pin = c["pout"] / (c["effc"] / 100)
            r = max(o["roots"], key=lambda z: z[0])
            T = 2 * math.pi / abs(r[1])
            vn = (c["vin"] + math.sqrt(c["vin"] ** 2 - 4 * pin * c["rl"] * 1e-3)) / 2
            d = run(f"lc_filter/case{i}_cpl", "\n".join([f"* {name}", f"Vs s 0 {c['vin']}",
                net[0] + f" IC={pin / vn}", net[1], net[2] + f" IC={vn * 1.001}", net[3], net[4], f"Bp n 0 I={pin}/V(n)",
                f".tran {T / 400} {8 * T} 0 {T / 400} uic", ".options reltol=1e-6 abstol=1e-9 vntol=1e-9", ".end"]))
            t, y = d["time"], d["v(n)"] - vn
            pk = [j for j in range(1, len(y) - 1) if y[j - 1] < y[j] >= y[j + 1] and y[j] > 0 and t[j] > .3 * T]
            pk = [j for j in pk if y[j] < .01 * vn]
            sl = np.polyfit(t[pk], np.log(y[pk]), 1)[0]
            s.add("growth rate of the oscillation", "1/s", r[0], sl, "unstable on the page and in simulation" if o["unstable"] and sl > 0 else "")
            s.add("frequency of the oscillation", "Hz", abs(r[1]) / 2 / math.pi, 1 / np.mean(np.diff(t[pk])))
    return s.save()


if __name__ == "__main__":
    check().show()
