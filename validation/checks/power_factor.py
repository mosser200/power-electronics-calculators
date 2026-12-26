"""power-factor-calculator against rectifiers, capacitor banks and a PFC output stage in ngspice."""
import math
import numpy as np
from calculators import power_factor as pf
from lib.common import Sheet
from lib.spice import run, window, rms, mean, harmonic, pp

DI = ".model DI D(IS=1e-9 N=1 RS=5m CJO=100p)"


def line_quantities(d, f, n=40):
    """P, S, displacement and distortion from the simulated voltage and current."""
    t, v, i = d["time"], d["v(g)"], -d["i(vg)"]
    P, S = mean(t, v * i), rms(t, v) * rms(t, i)
    h = np.array([harmonic(t, i, k * f) for k in range(1, n + 1)])
    vh = np.array([harmonic(t, v, k * f) for k in range(1, n + 1)])
    return dict(P=P, S=S, pf=P / S, cos=math.cos(np.angle(vh[0]) - np.angle(h[0])),
                thdi=math.sqrt(np.sum(np.abs(h[1:]) ** 2)) / abs(h[0]) * 100, thdv=math.sqrt(np.sum(np.abs(vh[1:]) ** 2)) / abs(vh[0]) * 100)


def rectifier(tag, name, ls, c, r, flat=0):
    """Single-phase bridge with capacitor. flat = 5 % style distortion of the source voltage (3rd and 5th harmonics)."""
    w, pk = 2 * math.pi * 50, 230 * math.sqrt(2)
    src = f"{pk}*sin({w}*time)" + (f"+{pk * flat * .8}*sin({3 * w}*time)+{pk * flat * .6}*sin({5 * w}*time)" if flat else "")
    d = run(f"power_factor/{tag}", "\n".join([f"* {name}", f"Bg e 0 V={src}", "Vg e g 0", f"Ls g a {ls}", "Rs a a1 0.2",
        "D1 a1 p DI", "D2 n a1 DI", "D3 0 p DI", "D4 n 0 DI", DI, f"Cb p n {c} IC=300", f"Rl p n {r}", "Rn n 0 10Meg",
        ".tran 10u 0.4 0.36 10u uic", ".options reltol=1e-3 method=gear cshunt=1e-11", ".end"]))
    d["i(vg)"] = -d["i(vg)"]
    return line_quantities(window(d, .36, .4), 50)


def bank(tag, name, P, cos1, C, U=400, f=50, sixpulse=0, ls=0):
    """One phase of a star equivalent: resistive-inductive load, capacitor, optional harmonic currents and supply inductance."""
    e, w = U / math.sqrt(3) * math.sqrt(2), 2 * math.pi * f
    Pp, z = P * 1e3 / 3, (U / math.sqrt(3)) ** 2 * cos1 / (P * 1e3 / 3)
    R, X = z * cos1, z * math.sin(math.acos(cos1))
    n = [f"* {name}", f"Bg e 0 V={e}*cos({w}*time)", "Vg e g0 0", f"Ls g0 g {max(ls, 1e-12)}", f"Rl g x {R}", f"Ll x 0 {X / w}", f"Cc g y {C}", "Rc y 0 1m"]
    if sixpulse:
        i1 = math.sqrt(2) * Pp / (U / math.sqrt(3)) * sixpulse
        n.append("Bh g 0 I=" + "+".join(f"{i1 / h}*cos({h * w}*time+{math.pi if h in (5, 7) else 0})" for h in (5, 7, 11, 13)))
    n += [".tran 10u 0.6 0.56 10u", ".options reltol=1e-4", ".end"]
    d = run(f"power_factor/{tag}", "\n".join(n))
    d["i(vg)"] = -d["i(vg)"]
    q = line_quantities(window(d, .56, .6), f)
    q["irms"] = rms(*(window(d, .56, .6)[k] for k in ("time", "i(vg)")))
    return q


def check():
    s = Sheet("power-factor-calculator", "ngspice, waveforms of rectifiers and compensated loads, P/S measured directly")
    for i, (name, zone, ls, c, r, flat) in enumerate([
            ("bridge rectifier, 230 V, 470 uF", "normal", 100e-6, 470e-6, 400, 0),
            ("bridge rectifier with a 10 mH choke", "normal", 10e-3, 470e-6, 200, 0),
            ("same rectifier, supply voltage with 5 % distortion", "limit", 100e-6, 470e-6, 400, .05)], 1):
        q = rectifier(f"case{i}", name, ls, c, r, flat)
        inp = dict(calc="pf", pfin="cos", cosf=q["cos"], thdi=q["thdi"], thdv=q["thdv"] if flat else 0)
        s.case(name, inp, zone)
        s.add("true power factor", "-", pf.compute(inp)["PF"], q["pf"], f"THD of the current {q['thdi']:.0f} %")
    inp = dict(calc="cap", pk=300, pf1=.75, pf2=.9, conn="d", ul=400, fr=50, ssc=10000, tsn=None, tuk=None, thdl=None)
    o = pf.compute(inp)
    s.case("300 kW from 0.75 to 0.90 with capacitors", inp, "normal")
    q = bank("case4", "capacitor bank", 300, .75, o["Cy"])
    s.add("power factor after compensation", "-", .9, q["pf"])
    s.add("line current after compensation", "A", 300e3 / (math.sqrt(3) * 400 * .9), q["irms"])
    inp = dict(calc="pfc", po=360, vo=390, vmin=85, fl=47, eff=94, pfa=.99, fsw=118, rip=40, lch=327, thold=None, vhold=300, cch=270)
    o = pf.compute(inp)
    s.case("360 W PFC output stage, 270 uF", inp, "normal")
    w = 2 * math.pi * 47
    d = run("power_factor/case5", "\n".join(["* PFC output: rectified sine power into the capacitor, constant-power load",
        f"Bi 0 o I=2*360*sin({w}*time)^2/V(o)", "Bl o 0 I=360/V(o)", "Co o 0 270u IC=390", f".tran 5u {4 / 47} {2 / 47} 5u uic", ".end"]))
    s.add("output ripple at twice the line frequency", "V", o["Vpp"], pp(d["v(o)"]))
    d = run("power_factor/case5_hold", "\n".join(["* hold-up", "Bl o 0 I=360/V(o)", "Co o 0 270u IC=390", ".tran 5u 30m 0 5u uic", ".end"]))
    k = int(np.argmax(d["v(o)"] < 300))
    s.add("capacitance for one line period of hold-up", "uF", o["Cmin"] * 1e6, 270 * (1 / 47) / d["time"][k])
    name, inp = "bank on a supply with a six-pulse drive", dict(calc="cap", pk=300, pf1=.75, pf2=.9, conn="d", ul=400, fr=50, ssc=10000,
                                                                 tsn=None, tuk=None, thdl=None)
    s.case(name, inp, "limit")
    o = pf.compute(inp)
    q = bank("case6", name, 300, .75, o["Cy"], sixpulse=.3, ls=400**2 / 10e6 / (2 * math.pi * 50))
    s.add("power factor after compensation", "-", .9, q["pf"], f"resonance at rank {o['h0']:.1f}, THD {q['thdi']:.0f} %")
    return s.save()


if __name__ == "__main__":
    check().show()
