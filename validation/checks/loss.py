"""power-semiconductor-loss-calculator against a switched inverter leg and a Foster network in ngspice."""
import math
import numpy as np
from calculators import semiconductor_loss as sl
from lib.common import Sheet
from lib.spice import run, window, harmonic

SIC = dict(dev="sic", mod="svpwm", vdc=600, fsw=10, td=.3, s_r25=2.83, s_rh=4.33, s_th=150, s_esw=29.5, s_err=0, s_ir=375, s_vr=600, s_tr=150,
           s_tc=-.00054, s_ki=1, s_kv=1, s_vsd=4.3, s_rd=0, s_rjc=.113, s_fr=[.00885, .0612, .0341, .00885], s_ft=[.00317, .0286, .115, 1.12],
           s_rch=.032, ta=40, rha=.03, npos=6)
IGBT = dict(SIC, dev="igbt", g_v25=.8, g_r25=2.5, g_vh=.7, g_rh=3.8, g_f25=1.3, g_q25=2.3, g_fh=.9, g_qh=3.1, g_th=150, g_esw=75, g_err=30.5,
            g_ir=400, g_vr=600, g_tr=150, g_tct=.003, g_kit=1, g_kvt=1.3, g_tcd=.006, g_kid=.6, g_kvd=.6, g_rjt=.072, g_rjd=.14, g_ar=[0] * 4,
            g_at=[1] * 4, g_br=[0] * 4, g_bt=[1] * 4, g_chm="mod", g_rcm=.038, g_npm=2, g_rct=.02, g_rcd=.04)
CASES = [  # name, zone, data, operating point, phase ripple
    ("SiC module, 200 A, 50 Hz, 10 kHz", "normal", SIC, dict(i=200, m=.9, c=.85, f=50), 0),
    ("SiC module, 250 A, 25 Hz, M = 0.5", "normal", SIC, dict(i=250, m=.5, c=.8, f=25), 0),
    ("IGBT module, 200 A, 50 Hz, dead time 1 us", "normal", dict(IGBT, td=1), dict(i=200, m=.9, c=.85, f=50), 0),
    ("SiC module, near standstill, 2 Hz", "limit", SIC, dict(i=250, m=.08, c=.6, f=2), 0),
    ("SiC module, phase ripple of 50 % of the peak", "limit", SIC, dict(i=100, m=.8, c=.95, f=50), .5),
]


def leg(i, name, c, pt, rip, dc=(0, 0, 0)):
    """Leg a of a three-leg inverter, switched by comparators with dead time. Channel and diode currents of the upper device are saved."""
    f0, fsw, vdc, ih, phi = pt["f"], c["fsw"] * 1e3, c["vdc"], pt["i"] * math.sqrt(2), math.acos(pt["c"])
    w, ph, n = 2 * math.pi * f0, [0, -2 * math.pi / 3, 2 * math.pi / 3], (250 if f0 > 10 else 60)
    d, legs3 = 2 * c["td"] * 1e-6 * fsw, range(3) if rip else range(1)
    s = [f"* {name}", ".model SW SW(ron=0.1m roff=10Meg vt=0 vh=1u)", ".model DF D(IS=1e-9 N=0.05 RS=0.1m)", f"Vdc dc 0 {vdc}",
         f"Vcar car 0 PULSE(1 -1 0 {.5 / fsw - 1e-9} {.5 / fsw - 1e-9} 1n {1 / fsw})"]
    s += [f"Br{k} r{k} 0 V={pt['m']}*sin({w}*time+{ph[k]})" for k in range(3)]
    s.append("Bz z 0 V=-0.5*(max(max(V(r0),V(r1)),V(r2))+min(min(V(r0),V(r1)),V(r2)))" if c["mod"] == "svpwm" else "Vz z 0 0")
    for k in legs3:  # 1 V in the diode path keeps the current in the channel while it is on
        s += [f"Bp{k} p{k} 0 V=V(r{k})+V(z)-V(car)-{d}", f"Bn{k} n{k} 0 V=V(car)-V(r{k})-V(z)-{d}",
              f"Vt{k} dc t{k} 0", f"Sp{k} t{k} u{k} p{k} 0 SW", f"Vd{k} dk{k} dc 1", f"Dp{k} u{k} dk{k} DF",
              f"Sn{k} u{k} 0 n{k} 0 SW", f"Dn{k} an{k} u{k} DF", f"Vn{k} 0 an{k} 1"]
    if rip:
        L = vdc / (6 * fsw * rip * ih)
        for k in range(3):
            e = pt["m"] * vdc / 2 - 1j * w * L * ih * np.exp(-1j * phi)
            s += [f"Vi{k} u{k} x{k} 0", f"L{k} x{k} e{k} {L} IC={ih * math.sin(ph[k] - phi) - dc[k]}", f"Be{k} e{k} nn V={abs(e)}*sin({w}*time+{ph[k] + np.angle(e)})"]
        s.append("Rn nn 0 1Meg")
    else:
        s += ["Vi0 u0 x0 0", f"Bi x0 0 I={ih}*sin({w}*time-{phi})"]
    s += [".save v(u0) i(vt0) i(vd0) i(vi0)" + (" i(vi1) i(vi2)" if rip else ""), f".tran {1 / fsw / n} {1.0 / f0 + 2 / fsw} 0 {1 / fsw / n} uic", ".options reltol=1e-3", ".end"]
    return window(run(f"loss/case{i}", "\n".join(s)), 1 / fsw, 1 / f0 + 1 / fsw)


def energies(c, d):
    """Conduction integrals of the upper device and the current at every hard edge, from the simulated waveforms."""
    t, u, it, idd, i = d["time"], d["v(u0)"] > c["vdc"] / 2, d["i(vt0)"], d["i(vd0)"], d["i(vi0)"]
    igbt = c["dev"] == "igbt"
    pos = np.maximum(it, 0)
    rev = np.maximum(-it, 0)   # reverse current in the channel (MOSFET) or carried by the diode (IGBT module)
    dio = np.maximum(idd, 0)
    I = lambda y: np.trapezoid(y, t)
    k = np.where(u[1:] != u[:-1])[0]
    up, cur = u[k + 1], i[k]
    return dict(t=t, T=t[-1] - t[0], sq=I(pos**2), av=I(pos), rsq=I(rev**2), rav=I(rev), dsq=I(dio**2), dav=I(dio),
                on=cur[up & (cur > 0)], off=cur[~up & (cur > 0)], rr=-cur[~up & (cur < 0)], times=t[k], up=up, cur=cur)


def losses(c, e, TA, TB):
    lin = lambda a, b, T, th=150: a + (b - a) * (T - 25) / (th - 25)
    sw = lambda E, x, ir, vr, ki, kv, tc, tr, T: E * 1e-3 * np.sum((x / ir) ** ki) * (c["vdc"] / vr) ** kv * (1 + tc * (T - tr))
    if c["dev"] == "sic":
        R = lin(c["s_r25"], c["s_rh"], TA) * 1e-3
        k = (c["s_ir"], c["s_vr"], c["s_ki"], c["s_kv"], c["s_tc"], c["s_tr"], TA)
        cond = R * (e["sq"] + e["rsq"]) + c["s_vsd"] * e["dav"] + c["s_rd"] * 1e-3 * e["dsq"]
        s = sw(c["s_esw"] / 2, e["on"], *k) + sw(c["s_esw"] / 2, e["off"], *k) + sw(c["s_err"], e["rr"], *k)
        return cond / e["T"], s / e["T"], 0, 0
    kt = (c["g_ir"], c["g_vr"], c["g_kit"], c["g_kvt"], c["g_tct"], c["g_tr"], TA)
    kd = (c["g_ir"], c["g_vr"], c["g_kid"], c["g_kvd"], c["g_tcd"], c["g_tr"], TB)
    ct = lin(c["g_v25"], c["g_vh"], TA) * e["av"] + lin(c["g_r25"], c["g_rh"], TA) * 1e-3 * e["sq"]
    cd = lin(c["g_f25"], c["g_fh"], TB) * (e["rav"] + e["dav"]) + lin(c["g_q25"], c["g_qh"], TB) * 1e-3 * (e["rsq"] + e["dsq"])
    st = sw(c["g_esw"] / 2, e["on"], *kt) + sw(c["g_esw"] / 2, e["off"], *kt)
    return ct / e["T"], st / e["T"], cd / e["T"], sw(c["g_err"], e["rr"], *kd) / e["T"]


def foster(i, name, c, d, e, TA, f0):
    """Junction swing: loss averaged over each carrier period, injected into the four RC cells."""
    N = int(round(e["T"] * c["fsw"] * 1e3))
    ed = e["t"][0] + np.arange(N + 1) * e["T"] / N
    R = (c["s_r25"] + (c["s_rh"] - c["s_r25"]) * (TA - 25) / 125) * 1e-3
    cum = np.concatenate(([0], np.cumsum(np.diff(e["t"]) * (lambda p: (p[1:] + p[:-1]) / 2)(R * d["i(vt0)"] ** 2 + c["s_vsd"] * np.maximum(d["i(vd0)"], 0)))))
    E = np.diff(np.interp(ed, e["t"], cum))
    k = c["s_esw"] * 1e-3 / 2 * (c["vdc"] / c["s_vr"]) ** c["s_kv"] * (1 + c["s_tc"] * (TA - c["s_tr"])) / c["s_ir"]
    m = e["cur"] > 0
    E += np.histogram(e["times"][m], ed, weights=k * e["cur"][m])[0]
    P, reps = E * N / e["T"], 6
    pts, tb = [], e["T"] / N
    for j in range(reps * N):
        pts += [f"{j * tb:.8g} {P[j % N]:.6g}", f"{(j + .999) * tb:.8g} {P[j % N]:.6g}"]
    s = [f"* {name}, Foster network of the MOSFET", "Bp 0 n1 I=V(p)", "Vp p 0 PWL(" + "\n+ ".join(" ".join(pts[q:q + 6]) for q in range(0, len(pts), 6)) + ")"]
    for q, (r, tau) in enumerate(zip(c["s_fr"], c["s_ft"]), 1):
        nx = f"n{q + 1}" if q < 4 else "0"
        s += [f"R{q} n{q} {nx} {r}", f"C{q} n{q} {nx} {tau / r} IC={P.mean() * r}"]
    r = run(f"loss/case{i}_foster", "\n".join(s + [f".tran {tb / 2} {reps * e['T']} {(reps - 1) * e['T']} {tb / 2} uic", ".end"]))
    return r["v(n1)"].max() - r["v(n1)"].min()


def check():
    s = Sheet("power-semiconductor-loss-calculator", "ngspice, switched leg with dead time, energies counted at every edge, Foster network")
    for i, (name, zone, c, pt, rip) in enumerate(CASES, 1):
        d = leg(i, name, c, pt, rip)
        if rip:  # the phases have no resistance: remove the direct current left by the start, then the dead time shifts the operating point: give the page the current and angle really obtained
            off = np.zeros(3)
            for _ in range(12):
                dc = [np.trapezoid(d[f"i(vi{k})"], d["time"]) / (d["time"][-1] - d["time"][0]) for k in range(3)]
                if max(map(abs, dc)) < .2:
                    break
                off += dc
                d = leg(i, name, c, pt, rip, off)
            a = harmonic(d["time"], d["i(vi0)"], pt["f"]) * np.exp(1j * math.pi / 2)
            pt = dict(pt, i=abs(a) / math.sqrt(2), c=math.cos(np.angle(a)))
        r = sl.compute(dict(c, points=[pt]))[0]
        s.case(name, dict(c, point=pt, phase_ripple=rip), zone)
        e = energies(c, d)
        TA = TB = c["ta"] + 20
        for _ in range(60):
            q = losses(c, e, TA, TB)
            PA, PB = q[0] + q[1], q[2] + q[3]
            Th = c["ta"] + c["rha"] * c["npos"] * (PA + PB)
            if c["dev"] == "sic":
                TA = Th + PA * (c["s_rch"] + sum(c["s_fr"]))
            else:
                Tc = Th + c["g_rcm"] * c["g_npm"] * (PA + PB)
                TA, TB = Tc + PA * c["g_rjt"], Tc + PB * c["g_rjd"]
        s.add("conduction loss per position", "W", r["cA"] + r["dA"] + r["cB"], q[0] + q[2])
        s.add("switching loss per position", "W", r["sA"] + r["sB"], q[1] + q[3])
        s.add("junction above ambient, mean", "K", r["TjA"] - c["ta"], TA - c["ta"])
        if c["dev"] == "sic":
            s.add("junction swing over one period", "K", r["avgTmaxA"] - r["avgTminA"], foster(i, name, c, d, e, TA, pt["f"]))
    return s.save()


if __name__ == "__main__":
    check().show()
