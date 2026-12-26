"""three-phase-inverter-calculator against a switched two-level inverter in ngspice."""
import math
from calculators import inverter
from lib.common import Sheet
from lib.spice import run, window, harmonic

# name, zone, Vdc, m, modulation, fsw, dead time, device drop, on resistance
CASES = [
    ("SPWM, 700 V, M = 0.80", "normal", 700, .80, "spwm", 10e3, 0, 0, 5e-3),
    ("SPWM ceiling, 565 V, M = 1", "normal", 565, 1.0, "spwm", 8e3, 0, 0, 5e-3),
    ("SVPWM ceiling, 800 V, M = 1.1547", "normal", 800, 2 / math.sqrt(3), "svpwm", 20e3, 0, 0, 5e-3),
    ("IGBT, 565 V, dead time 2 us at 16 kHz, 1.6 V drop", "limit", 565, .90, "svpwm", 16e3, 2e-6, 1.6, 8e-3),
    ("overmodulation, SPWM, M = 1.40", "limit", 700, 1.40, "spwm", 10e3, 0, 0, 5e-3),
]


def legs(vdc, m, mod, fsw, td, vd, ron, f0=50, start=0):
    """Three legs with gate comparators. td > 0 separates the two comparators by the dead time."""
    s = [f".model SW SW(ron={ron} roff=1Meg vt=0 vh=1u)", ".model DF D(IS=1e-9 N=0.05 RS=1m)", f"Vdc dc 0 {vdc}",
         f"Vcar car 0 PULSE(-1 1 0 {.5 / fsw - 1e-9} {.5 / fsw - 1e-9} 1n {1 / fsw})"]
    ph = [0, -2 * math.pi / 3, 2 * math.pi / 3]
    for k in range(3):
        s.append(f"Br{k} r{k} 0 V={m}*cos({2 * math.pi * f0}*time+{ph[k]})")
    z = "0" if mod == "spwm" else "-0.5*(max(max(V(r0),V(r1)),V(r2))+min(min(V(r0),V(r1)),V(r2)))"
    s.append(f"Bz z 0 V={z}")
    d = 2 * max(td, 20e-9) * fsw  # half of the dead time on each comparator, carrier slope 4 fsw
    for k in range(3):
        s += [f"Bp{k} p{k} 0 V=V(r{k})+V(z)-V(car)-{d}", f"Bn{k} n{k} 0 V=V(car)-V(r{k})-V(z)-{d}",
              f"Sp{k} dc a{k} p{k} 0 SW", f"Vdp{k} a{k} u{k} {vd}", f"Dp{k} u{k} dc DF",
              f"Sn{k} u{k} b{k} n{k} 0 SW", f"Vdn{k} b{k} 0 {vd}", f"Dn{k} 0 u{k} DF"]
    return s


def check():
    s = Sheet("three-phase-inverter-calculator", "ngspice, six switches with a sine-triangle comparator")
    k = math.sqrt(3 / 8)
    for i, (name, zone, vdc, m, mod, fsw, td, vd, ron) in enumerate(CASES, 1):
        inp = dict(mode="index", dc_v=vdc, m=m)
        o = inverter.compute(inp)["outputs"]
        s.case(name, dict(inp, modulation=mod, fsw_khz=fsw / 1e3, dead_time_us=td * 1e6, device_drop_v=vd), zone)
        z = 3.0 if vdc > 100 else .3
        net = [f"* {name}"] + legs(vdc, m, mod, fsw, td, vd, ron)
        for q in range(3):
            net += [f"R{q} u{q} l{q} {z}", f"L{q} l{q} n {3e-3 * z / 3}"]
        net += [f".tran {.004 / fsw} 25m 5m {.004 / fsw}", ".options reltol=1e-3", ".end"]
        d = window(run(f"three_phase/case{i}", "\n".join(net)), .005, .025)
        v1 = abs(harmonic(d["time"], d["v(u0)"] - d["v(u1)"], 50)) / math.sqrt(2)
        s.add("fundamental line voltage", "V", o["line_v"], v1, "" if o["svpwm_ok"] else "the page flags M above 1.1547")
    return s.save()


if __name__ == "__main__":
    check().show()
