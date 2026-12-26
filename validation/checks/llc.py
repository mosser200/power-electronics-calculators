"""llc-resonant-converter-calculator against a switched half-bridge LLC in ngspice."""
import math
from calculators import llc
from lib.common import Sheet
from lib.spice import run, window, mean

BASE = dict(vdc_min=320, vdc_nom=390, vdc_max=420, vout=200, pout=400, fr_khz=120, fmax_khz=150, td_ns=270, czvs_pf=350, kq=.9)
CASES = [  # name, zone, inputs, rectifier drop in V
    ("390 V to 200 V, 400 W", "normal", BASE, 0),
    ("800 V to 50 V, 6 kW", "normal", dict(BASE, vdc_min=720, vdc_nom=800, vdc_max=850, vout=50, pout=6000, fr_khz=200, fmax_khz=300,
                                          td_ns=150, czvs_pf=400), 0),
    ("400 V to 48 V, 1 kW", "normal", dict(BASE, vdc_min=350, vdc_nom=400, vdc_max=420, vout=48, pout=1000, fr_khz=100, fmax_khz=160,
                                          td_ns=300, czvs_pf=400), 0),
    ("wide input, 250 to 420 V", "limit", dict(BASE, vdc_min=250, vdc_nom=390, vdc_max=420, fmax_khz=200), 0),
    ("12 V output, rectifier drop 0.7 V", "limit", dict(BASE, vdc_min=340, vdc_nom=390, vdc_max=410, vout=12, pout=300, fr_khz=100,
                                                       fmax_khz=150), .7),
]


def netlist(name, o, vin, vout, f, vd, noload=False):
    """Primary-referred circuit: the rectifier clamps the magnetising inductance at +/- n (Vout + Vd).
    noload: the rectifier never conducts; the initial current is the steady-state one, so there is no transient."""
    T, vc, nc = 1 / f, 1e6 if noload else o["n"] * (vout + vd), 12 if noload else 90
    lp = (o["lr_uh"] + o["lm_uh"]) * 1e-6
    z, w2 = math.sqrt(lp / o["cr_nf"] * 1e9), 1 / math.sqrt(lp * o["cr_nf"] * 1e-9)
    i0 = -vin / 2 / z * math.tan(w2 * T / 4) if noload else 0
    return "\n".join([f"* {name}, Vin = {vin} V, f = {f / 1e3:.3f} kHz", f"Vin in 0 {vin}",
        f"Vg g 0 PULSE(0 1 0 {T / 1000} {T / 1000} {T / 2 - T / 1000} {T})", "Bn gn 0 V=1-V(g)",
        ".model SW SW(ron=1m roff=10Meg vt=0.5 vh=0.1)", ".model DI D(IS=1e-9 N=0.02 RS=1m)",
        "Sh in x g 0 SW", "Sl x 0 gn 0 SW", "Vr x a0 0", "Rs a0 a 1m", f"Cr a b {o['cr_nf'] * 1e-9} IC={vin / 2}",
        f"Lr b m {o['lr_uh'] * 1e-6} IC={i0}", f"Lm m 0 {o['lm_uh'] * 1e-6} IC={i0}",
        "D1 m p DI", f"Vp p 0 {vc}", "D2 q m DI", f"Vq 0 q {vc}",
        f".tran {T / 400} {nc * T} {(nc - 8) * T} {T / 400} uic", ".options reltol=1e-4", ".end"])


def power(case, name, o, vin, inp, f, vd, keep=False):
    d = run(f"llc/{case}", netlist(name, o, vin, inp["vout"], f, vd), keep=keep)
    T = 1 / f
    w = window(d, 83 * T, 89 * T)
    i_out = o["n"] * mean(w["time"], w["i(vp)"] + w["i(vq)"])
    return i_out * inp["vout"], w


def find_f(case, name, o, vin, inp, target, vd, f0):
    """Frequency at which the open-loop converter delivers the target power into a fixed output voltage."""
    g = lambda f: power(case, name, o, vin, inp, f, vd)[0] - target
    # scan down from high frequency: power rises as the frequency falls, until the peak-gain point
    f, step, last = f0 * 1.9, .97, None
    while True:
        y = g(f)
        if y > 0:
            break
        last, f = f, f * step
        if f < f0 * .3:
            return None
    lo, hi = f, last
    for _ in range(12):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if g(mid) > 0 else (lo, mid)
    f = (lo + hi) / 2
    p, w = power(case, name, o, vin, inp, f, vd, keep=True)
    T = 1 / f
    k = window(w, 84 * T, 84 * T + T * .002)  # current when the upper switch turns on: negative means ZVS
    return f / 1e3, float(k["i(vr)"][0])


def no_load_f(case, name, o, vin, inp, vd):
    """Frequency at which the open magnetising winding just reaches n (Vout + Vd): the rectifier stops conducting."""
    def peak(f, keep=False):
        d = run(f"llc/{case}", netlist(name, o, vin, inp["vout"], f, vd, True), keep=keep)
        w = window(d, 5 / f, 11 / f)
        return max(abs(w["v(m)"].max()), abs(w["v(m)"].min()))
    target = o["n"] * (inp["vout"] + vd)
    lo, hi = o["fr2_khz"] * 1.6e3, inp["fr_khz"] * 6e3
    if peak(hi) > target:
        return None
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if peak(mid) > target else (lo, mid)
    peak(hi, True)
    return hi / 1e3


def check():
    s = Sheet("llc-resonant-converter-calculator", "ngspice, switched half bridge into a fixed output voltage")
    for i, (name, zone, inp, vd) in enumerate(CASES, 1):
        r = llc.compute(inp)
        o = r["outputs"]
        s.case(name, dict(inp, rectifier_drop_v=vd), zone)
        ref = find_f(f"case{i}_vmin", name, o, inp["vdc_min"], inp, inp["pout"], vd, inp["fr_khz"] * 1e3)
        if ref:
            s.add("lowest frequency, Vmin, full load", "kHz", o["fmin_khz"], ref[0], f"current at turn-on {ref[1]:+.2f} A")
        ref = find_f(f"case{i}_vnom", name, o, inp["vdc_nom"], inp, inp["pout"], vd, inp["fr_khz"] * 1e3)
        if ref:
            s.add("frequency at Vnom, full load (design: fr)", "kHz", inp["fr_khz"], ref[0], f"current at turn-on {ref[1]:+.2f} A")
        ref = no_load_f(f"case{i}_vmax", name, o, inp["vdc_max"], inp, vd)
        if ref:
            s.add("highest frequency, Vmax, no load", "kHz", inp["fmax_khz"], ref)
        else:
            s.cur_note = "no frequency regulates the unloaded converter"
    return s.save()


if __name__ == "__main__":
    check().show()
