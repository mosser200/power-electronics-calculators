"""gate-driver-calculator against a clamped inductive switching circuit in ngspice.

The transistor is a VDMOS model with a gate-drain capacitance that varies with voltage. Its "datasheet" (Qg, Qgs, Qgd, plateau) is
measured first in a simulated gate-charge test, as a manufacturer does; the calculator only receives those numbers."""
import numpy as np
from calculators import gate_driver
from lib.common import Sheet
from lib.spice import run

D = dict(rgi=1.7, vthm=1.8, crss=6.5, von=20, voff=-5, roh=1.365, rol=.26, ipks=5, ipkk=5, rgon=4.7, rgoff=4.7, rcl="", fsw=100, dvx="",
         boot="no", tdoff=22, tdon=13, dtpd=25, kdt=1.2, tset=100, wav="dc", vsd=4, dev="sic")
SIC = dict(vto=3.0, kp=1.6, cgs=1.1e-9, cgdmax=.6e-9, cgdmin=5e-12, a=.5, cjo=.9e-9, vj=2, m=.45, rd=.05)
SI = dict(vto=3.0, kp=40, cgs=1.8e-9, cgdmax=.6e-9, cgdmin=30e-12, a=1, cjo=1.5e-9, vj=.8, m=.45, rd=.003)
CASES = [  # name, zone, transistor, bus, current, calculator inputs, gate loop inductance
    ("SiC, 800 V, 20 A, Rg 4.7 ohm", "normal", SIC, 800, 20, D, 0),
    ("SiC, 800 V, 30 A, Rg 10 and 5 ohm", "normal", SIC, 800, 30, dict(D, rgon=10, rgoff=5), 0),
    ("Si, 48 V, 20 A, 10 V drive", "normal", SI, 48, 20, dict(D, rgi=1, von=10, voff=0, roh=2, rol=1, rgon=4, rgoff=2, fsw=250), 0),
    ("SiC with 15 nH in the gate loop", "limit", SIC, 800, 20, dict(D, rgon=2, rgoff=2), 15e-9),
    ("SiC turning off only 1 A", "limit", SIC, 800, 1, D, 0),
]


def device(q, rg):
    return (f".model MT VDMOS(nchan vto={q['vto']} kp={q['kp']} cgs={q['cgs']} cgdmax={q['cgdmax']} cgdmin={q['cgdmin']} a={q['a']} "
            f"cjo={q['cjo']} vj={q['vj']} m={q['m']} rd={q['rd']} rs=0.1m rg={rg} is=1e-12 rb=10m)")


def datasheet(i, name, q, vdc, il, c):
    """Constant gate current: read Qgs, Qgd, plateau voltage and Qg between the two drive levels."""
    ig, qt = 5e-3, 1.5 * (q["cgs"] + q["cgdmax"]) * (c["von"] - c["voff"]) + vdc * 6e-11
    T = qt / ig
    d = run(f"gate_driver/case{i}_charge", "\n".join([f"* {name}: gate charge at 5 mA", f"Vd dd 0 {vdc}", f"IL dd d {il}", "Df d dd DF",
        "M1 d g 0 MT", device(q, 1), ".model DF D(IS=1e-12 N=1 RS=20m CJO=20p)", f"Ig 0 g {ig}", "Rgg g 0 1G", "Cgg g 0 1p", f".ic v(g)={c['voff']} v(d)={vdc + .8}",
        f".tran {T / 4000} {T} 0 {T / 4000}", ".options reltol=2e-3 abstol=1e-7 vntol=1e-5 itl4=100", ".end"]))
    t, vg, vd = d["time"], d["v(g)"], d["v(d)"]
    k1, k2 = int(np.argmax(vd < .95 * vdc)), int(np.argmax(vd < .05 * vdc))
    ke = int(np.argmax(vg >= c["von"]))
    q0 = ig * np.interp(c["voff"], vg[:k1], t[:k1]) if vg[0] < c["voff"] else 0
    return dict(qgs=(ig * t[k1] - q0) * 1e9, qgd=ig * (t[k2] - t[k1]) * 1e9, qg=(ig * t[ke] - q0) * 1e9, vpl=float(np.mean(vg[k1:k2])),
                vgl=c["voff"], vgh=c["von"], vth=q["vto"], ciss=(q["cgs"] + q["cgdmin"]) * 1e12, vdc=vdc, ild=il)


def switching(i, name, q, vdc, il, c, lg):
    r1, r2 = c["roh"] + c["rgon"], c["rol"] + c["rgoff"]
    T = max(.6e-6, 12 * (r1 + c["rgi"]) * (q["cgs"] + q["cgdmax"]))
    tail = 6 * vdc * 1.2e-10 / il + T
    d = run(f"gate_driver/case{i}", "\n".join([f"* {name}", f"Vd dd 0 {vdc}", f"IL dd d {il}", "Df d dd DF", "M1 d g 0 MT", device(q, c["rgi"]),
        ".model DF D(IS=1e-12 N=1 RS=20m CJO=20p)", f"Vc c 0 PULSE(0 1 {.1 * T} 0.5n 0.5n {T} 1)",
        f"Bdr k 0 V={c['voff']}+{c['von'] - c['voff']}*V(c)-I(Vg)*(V(c)>0.5 ? {r1} : {r2})", "Vg k k1 0", "Rgg g 0 1G", "Cgg g 0 1p",
        f"Lg k1 g {lg}" if lg else "Rgl k1 g 1m",
        f".tran {T / 10000} {1.1 * T + tail} 0 {T / 5000}", ".options reltol=2e-3 abstol=1e-7 vntol=1e-5 itl4=100 gmin=1e-9", ".end"]))
    return d, T


def slope(t, v, vdc):
    a, b = (np.where(np.diff((v > x * vdc).astype(int)))[0] for x in (.9, .1))
    return .8 * vdc / abs(t[a[0]] - t[b[-1] if len(b) else -1]) * 1e-9


def check():
    s = Sheet("gate-driver-calculator", "ngspice, VDMOS transistor in clamped inductive switching, datasheet values from a simulated charge test")
    for i, (name, zone, q, vdc, il, c, lg) in enumerate(CASES, 1):
        c = dict(c, **datasheet(i, name, q, vdc, il, c))
        e = gate_driver.compute(c)
        s.case(name, dict(c, gate_loop_inductance_h=lg, transistor=q), zone)
        d, T = switching(i, name, q, vdc, il, c, lg)
        t, ig, vd, vg = d["time"], d["i(vg)"], d["v(d)"], d["v(g)"]
        on, off = (t > .05 * T) & (t < 1.1 * T), t >= 1.1 * T
        s.add("peak gate current, turn-on", "A", e["Ion"], ig[on].max())
        s.add("peak gate current, turn-off", "A", e["Ioff"], -ig[off].min())
        s.add("dv/dt at turn-on, 90 to 10 %", "V/ns", e["dvon"], slope(t[on], vd[on], vdc))
        s.add("dv/dt at turn-off, 10 to 90 %", "V/ns", e["dvoff"], slope(t[off], vd[off], vdc))
        s.add("gate drive power", "W", e["PG"], np.trapezoid(np.where(on, ig, 0), t) * (c["von"] - c["voff"]) * c["fsw"] * 1e3)
        k = int(np.argmax(off & (vd > .02 * vdc + vd[on][-1])))
        s.add("turn-off delay", "ns", e["tdoff"], (t[k] - 1.1 * T) * 1e9)
    return s.save()


if __name__ == "__main__":
    check().show()
