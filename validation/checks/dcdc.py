"""dcdc-power-stage-designer against an interleaved switched circuit in ngspice."""
import numpy as np
from calculators import dcdc
from lib.common import Sheet
from lib.spice import run, window, rms, rms_ac, pp, mean

BUCK = dict(topo="buck", vmin=36, vnom=48, vmax=60, vout=12, pout=600, fsw=200, nph=2, rip=30, vrip=.5, virip=1, tonmin=60,
            rds=2.5, rdsk=1.6, qgd=6, qg=25, qoss=30, qrr=40, vf=.8, ig=1.5, vdrv=10, td=30, rth=15, ta=50, dcr=2, pcore=.5,
            cout=220, esr=2)
BOOST = dict(BUCK, topo="boost", vmin=18, vnom=24, vmax=30, vout=48, pout=500, fsw=150)
CASES = [
    ("48 V to 12 V buck, 600 W, 2 phases", "normal", BUCK, 0),
    ("24 V to 48 V boost, 500 W, 2 phases", "normal", BOOST, 0),
    ("620 V to 800 V boost, 21.5 kW, SiC", "normal", dict(BOOST, vmin=500, vnom=620, vmax=730, vout=800, pout=21500, fsw=48, rds=21,
        rdsk=1.45, qgd=50, qg=162, qoss=250, qrr=300, vf=4.5, ig=3, vdrv=19, td=150, rth=.6, dcr=15, pcore=10, cout=30, esr=5), 0),
    ("12 V to 1 V buck, 40 A, 5 mohm in the path", "limit", dict(BUCK, vmin=10, vnom=12, vmax=14, vout=1, pout=40, fsw=500, nph=1,
        rds=3, rdsk=1.3, dcr=2, cout=1000, esr=1, qgd=2, qg=10, qoss=10, qrr=10), 0),
    ("48 V to 12 V buck, inductor losing 30 % at peak current", "limit", BUCK, .30),
]


def netlist(name, p, vin, r, sat):
    """Every phase: two switches, inductor with its resistance; shared output capacitor with ESR; resistive load."""
    N, T, L = int(p["nph"]), 1 / (p["fsw"] * 1e3), r["L"]
    pt = min(r["points"].values(), key=lambda q: abs(q["w"]["D"] - dcdc.duty(p, vin)))
    ron = p["rds"] * 1e-3 * (1 + (p["rdsk"] - 1) * (max(pt["tH"], pt["tL"]) - 25) / 100)
    rs, buck, Io = ron + p["dcr"] * 1e-3, p["topo"] == "buck", p["pout"] / p["vout"]
    if buck:
        iph = Io / N
        D = (p["vout"] + iph * rs) / vin
    else:  # solve Vin - I*rs = (1-D)*Vout with I = Io/N/(1-D)
        d = 1 - vin / p["vout"]
        for _ in range(50):
            iph = Io / N / (1 - d)
            d = 1 - (vin - iph * rs) / p["vout"]
        D = d
    Rl = p["vout"] ** 2 / p["pout"]
    ncyc = int(max(60, 14 * Rl * p["cout"] * 1e-6 / T / (1 if buck else 1)))
    ncyc = min(ncyc, 700)
    s = [f"* {name}, Vin = {vin} V, D = {D:.5f}", f"Vin in 0 {vin}", f".param D={D} T={T}",
         f".model SW SW(ron={ron} roff=1Meg vt=0.5 vh=0.1)"]
    ip = pt["w"]["Ipk"]
    for k in range(N):
        dly = k * T / N
        # phase k: carrier in [0,1), high when below D
        s += [f"Bg{k} g{k} 0 V=((time/T+{1 - k / N}) - floor(time/T+{1 - k / N})) < D ? 1 : 0", f"Bn{k} n{k} 0 V=1-V(g{k})"]
        a, b = (f"in{k}", "0") if buck else ("0", f"o{k}")
        if buck:
            s += [f"Vh{k} in in{k} 0", f"Sh{k} in{k} x{k} g{k} 0 SW", f"Sl{k} x{k} 0 n{k} 0 SW", f"Vl{k} x{k} y{k} 0"]
            n1, n2 = f"y{k}", "out"
        else:
            s += [f"Sl{k} x{k} 0 g{k} 0 SW", f"Sh{k} x{k} o{k} n{k} 0 SW", f"Vh{k} o{k} out 0", f"Vl{k} in y{k} 0"]
            n1, n2 = f"y{k}", f"x{k}"
        # current of phase k at t = 0, on its ideal triangle, so that all phases start balanced
        w, x = pt["w"], (-k / N) % 1
        i0 = iph - w["dI"] / 2 + w["dI"] * (x / D if x < D else (1 - x) / (1 - D))
        if sat:  # L(i) = L0 (1 - sat (i/Ipk)^2): integrate the flux (in uWb), then solve the current
            f0, a = L * 1e6 * (i0 - sat * i0**3 / (3 * ip**2)), sat / (3 * ip**2)
            s += [f"Bf{k} 0 f{k} I=1m*(V({n1})-V(q{k}))", f"Cf{k} f{k} 0 1n IC={f0}", f"Rf{k} f{k} 0 1T",
                  f"Bi{k} w{k} 0 V=V(f{k})/{L * 1e6} + {a}*V(w{k})^3", f"Bl{k} {n1} q{k} I=V(w{k})"]
        else:
            s += [f"L{k} {n1} q{k} {L} IC={i0}"]
        s += [f"Rd{k} q{k} {n2} {p['dcr'] * 1e-3}"]
    s += [f"Rc out c {max(p['esr'], .01) * 1e-3}", f"Co c 0 {p['cout'] * 1e-6} IC={p['vout']}", f"Rl out 0 {Rl}",
          f".tran {T / 400} {ncyc * T} {(ncyc - 6) * T} {T / 400} uic", ".options method=trap reltol=1e-4", ".end"]
    return "\n".join(s), N, T, ncyc, ron


def measure(p, d, N, T, ncyc, ron):
    d = window(d, (ncyc - 5) * T, (ncyc - 1) * T)
    t, buck = d["time"], p["topo"] == "buck"
    il = [d[f"i(vl{k})"] for k in range(N)]
    ih = [d[f"i(vh{k})"] for k in range(N)]
    iin = sum(ih) if buck else sum(il)
    vo = d["v(out)"]
    pcond = sum(rms(t, i) ** 2 * ron for i in il)
    return dict(ripple=pp(il[0]), ipk=max(i.max() for i in il), vpp=pp(vo) * 1e3, cin=rms_ac(t, iin), vavg=mean(t, vo), pcond=pcond)


def check():
    s = Sheet("dcdc-power-stage-designer", "ngspice, switched interleaved stage in steady state")
    for i, (name, zone, p, sat) in enumerate(CASES, 1):
        r = dcdc.compute(p)
        s.case(name, p, zone)
        m = {}
        for key in ("vmin", "vnom", "vmax"):
            net, N, T, nc, ron = netlist(name, p, p[key], r, sat)
            m[key] = measure(p, run(f"dcdc/case{i}_{key}", net), N, T, nc, ron)
            assert abs(m[key]["vavg"] / p["vout"] - 1) < .02, (name, key, m[key])
        nom = r["points"]["vnom"]
        s.add("inductor ripple, nominal input", "A", nom["w"]["dI"], m["vnom"]["ripple"])
        s.add("peak inductor current, worst input", "A", r["ipk_a"], max(x["ipk"] for x in m.values()))
        s.add("output ripple, worst input", "mV", r["vout_pp_mv"], max(x["vpp"] for x in m.values()))
        s.add("input capacitor current, worst input", "A", r["cin_rms_a"], max(x["cin"] for x in m.values()))
        s.add("MOSFET conduction loss, nominal", "W", nom["Pcond"] * N, m["vnom"]["pcond"])
    return s.save()


if __name__ == "__main__":
    check().show()
