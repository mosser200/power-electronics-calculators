"""PV string, MPPT, inverter size and voltage-drop calculators against a one-diode model (pvlib) and published tables."""
import math
import numpy as np
import pvlib
from calculators import pv_string, mppt, inverter_size, voltage_drop
from lib.common import Sheet
from lib.spice import run, window, mean, rms

CEC = pvlib.pvsystem.retrieve_sam("CECMod")
MOD = {"mono": "Jinko_Solar_Co___Ltd_JKM350M_72", "poly": "Canadian_Solar_Inc__CS6U_330P", "cdte": "First_Solar__Inc__FS_4110_3"}


def pick(key):
    want = MOD[key]
    return CEC[want] if want in CEC else CEC[next(c for c in CEC.columns if c.startswith(want[:18]))]


def diode(m, g, tc):
    """One-diode model of the CEC database: returns Voc, Vmp, Isc, Imp, Pmp at irradiance g and cell temperature tc."""
    p = pvlib.pvsystem.calcparams_cec(g, tc, m["alpha_sc"], m["a_ref"], m["I_L_ref"], m["I_o_ref"], m["R_sh_ref"], m["R_s"], m["Adjust"])
    r = pvlib.pvsystem.singlediode(*p)
    return {k: float(r[k]) for k in ("v_oc", "v_mp", "i_sc", "i_mp", "p_mp")}, p


V0 = dict(tcm="noct", tcell=70, gmax=1000, gmin=100, vsys=None, vst=175, vdc=1000, mpmin=250, mpmax=850, imax=25, iscx=40, nmp=2, parr=20000, bu="pct", meth="coef", ns=None, np=1)
STRINGS = [
    ("350 W mono, -10 to 40 C", "normal", "mono", dict(tmin=-10, tmax=40), {}),
    ("330 W poly, 0 to 45 C", "normal", "poly", dict(tmin=0, tmax=45), {}),
    ("CdTe thin film, -5 to 40 C, 1500 V", "normal", "cdte", dict(tmin=-5, tmax=40, vdc=1500, mpmax=1300, mpmin=500), {}),
    ("mono at -35 C with the snow reflecting 1200 W/m2", "limit", "mono", dict(tmin=-35, tmax=35), {"g_cold": 1200}),
    ("mono on a roof with no air gap, 40 C, cell 25 K hotter than NOCT", "limit", "mono", dict(tmin=-10, tmax=40), {"extra": 25}),
]


def strings():
    s = Sheet("pv-string-sizing-calculator", "one-diode model of the CEC module database, run with pvlib (Sandia)")
    for name, zone, key, d, o in STRINGS:
        m = pick(key)
        stc, _ = diode(m, 1000, 25)
        p = dict(V0, pmod=stc["p_mp"], voc=stc["v_oc"], vmp=stc["v_mp"], isc=stc["i_sc"], imp=stc["i_mp"], bvoc=m["beta_oc"] / stc["v_oc"] * 100, bvmp=None,
                 gpm=m["gamma_r"], aisc=m["alpha_sc"] / stc["i_sc"] * 100, noct=m["T_NOCT"], **d)
        o1 = pv_string.compute(p)
        s.case(name, dict(p, module=str(m.name), **o), zone)
        cold, _ = diode(m, o.get("g_cold", 1000), p["tmin"])
        hot, _ = diode(m, p["gmax"], p["tmax"] + (p["noct"] - 20) / 800 * p["gmax"] + o.get("extra", 0))
        s.add("open-circuit voltage, coldest hour", "V", o1["VocMax"], cold["v_oc"])
        s.add("operating voltage, hottest hour", "V", o1["VmpHot"], hot["v_mp"])
        s.add("largest number of modules in series", "-", o1["NsMax"], math.floor(p["vdc"] / cold["v_oc"]))
    return s.save()


MPPT = [  # name, zone, irradiance, cell temperature, battery EMF, battery resistance, current limit, PV power typed on the page: real or nameplate
    ("350 W module, 800 W/m2, 48 C, 24 V battery", "normal", 800, 48, 25.6, .02, 20, "real"),
    ("same, 12 V battery, 15 A limit", "normal", 900, 50, 13.0, .02, 15, "real"),
    ("same, 48 V battery, 400 W/m2", "normal", 400, 35, 26.4 * 2, .03, 20, "real"),
    ("nameplate power typed for a summer noon, cell at 68 C", "limit", 950, 68, 25.6, .02, 20, "nameplate"),
    ("nameplate power typed for a hazy day, 300 W/m2", "limit", 300, 35, 25.6, .02, 20, "nameplate"),
]


def tracker():
    s = Sheet("mppt-charge-controller-calculator", "ngspice, one-diode module and averaged converter swept over its duty cycle")
    m = pick("mono")
    for i, (name, zone, g, tc, emf, rb, lim, kind) in enumerate(MPPT, 1):
        op, (il, io, rs, rsh, nvt) = diode(m, g, tc)
        eta = .96
        d = run(f"mppt/case{i}", "\n".join([f"* {name}", f"Iph 0 d {float(il)}", f"Bd d 0 I={float(io)}*(exp(V(d)/{float(nvt)})-1)", f"Rsh d 0 {float(rsh)}",
            f"Rs d p {float(rs)}", "Vp p x 0", "* the converter draws its power at the module voltage and returns it to the battery with 96 % efficiency",
            "Vx x 0 0", f"Bo 0 b I={eta}*V(x)*I(Vp)/max(V(b),1)", f"Rb b e {rb}", f"Ve e 0 {emf}", ".dc Vx 5 50 0.02", ".end"]))
        ib = (d["v(b)"] - emf) / rb
        k = int(np.argmax(ib))
        out = min(ib[k], lim)
        inp = dict(pv_w=op["p_mp"] if kind == "real" else diode(m, 1000, 25)[0]["p_mp"], battery_v=float(emf + rb * out), limit_a=lim, eff_pct=96)
        s.case(name, dict(inp, irradiance=g, cell_c=tc), zone)
        s.add("charge current", "A", mppt.compute(inp)["outputs"]["charge_a"], out)
    return s.save()


SIZE = [  # name, zone, inputs, battery resistance ohm, rms instead of mean current
    ("905 W fridge and lights on 24 V", "normal", dict(run_w=905, run_pf=.9, extra_w=800, start_pf=.7, margin_pct=20, voltage_v=24, efficiency_pct=90), 0, False),
    ("2.2 kW pump on 48 V", "normal", dict(run_w=2200, run_pf=.82, extra_w=4000, start_pf=.55, margin_pct=25, voltage_v=48, efficiency_pct=92), 0, False),
    ("300 W of electronics on 12 V", "normal", dict(run_w=300, run_pf=.98, extra_w=0, start_pf=.98, margin_pct=20, voltage_v=12, efficiency_pct=88), 0, False),
    ("first case, battery and cables of 25 mohm", "limit", dict(run_w=905, run_pf=.9, extra_w=800, start_pf=.7, margin_pct=20, voltage_v=24, efficiency_pct=90), .025, False),
    ("first case, rms battery current for the fuse", "limit", dict(run_w=905, run_pf=.9, extra_w=800, start_pf=.7, margin_pct=20, voltage_v=24, efficiency_pct=90), 0, True),
]


def size():
    s = Sheet("inverter-size-calculator", "ngspice, 230 V inductive load supplied from the battery through a lossy single-phase stage")
    for i, (name, zone, p, rb, use_rms) in enumerate(SIZE, 1):
        o = inverter_size.compute(p)
        s.case(name, dict(p, battery_resistance=rb, rms_current=use_rms), zone)
        got = {}
        for tag, w, pf in (("run", p["run_w"], p["run_pf"]), ("start", p["run_w"] + p["extra_w"], p["start_pf"])):
            sva = w / pf
            z = 230**2 / sva
            r, x = z * pf, z * math.sqrt(1 - pf * pf)
            d = run(f"inverter_size/case{i}_{tag}", "\n".join([f"* {name}, {tag}", "Vac a 0 SIN(0 325.27 50)", f"Rl a m {r}", f"Ll m 0 {max(x, 1e-9) / 314.159}",
                f"Vb e 0 {p['voltage_v']}", f"Rb e b {max(rb, 1e-6)}", f"Bdc b 0 I=-V(a)*I(Vac)/{p['efficiency_pct'] / 100}/V(b)",
                ".tran 20u 0.3 0.28 20u", ".end"]))
            q = window(d, .28, .3)
            t, idc = q["time"], -q["i(vb)"]
            got[tag] = (rms(t, q["v(a)"]) * rms(t, q["i(vac)"]), rms(t, idc) if use_rms else mean(t, idc))
        s.add("apparent power while running", "VA", o["run_va"], got["run"][0])
        s.add("apparent power at start", "VA", o["start_va"], got["start"][0])
        s.add("battery current while running", "A", o["run_a"], got["run"][1])
        s.add("battery current at start", "A", o["start_a"], got["start"][1])
    return s.save()


# NEC (NFPA 70) chapter 9, table 8: uncoated copper, stranded, dc resistance at 75 C, ohm per 1000 ft
NEC8 = {"10 AWG": (5.261, 1.24), "2 AWG": (33.62, .194), "4/0 AWG": (107.2, .0608)}


def drop():
    s = Sheet("dc-voltage-drop-calculator", "conductor table of the US National Electrical Code, and ngspice for loads that hold their power")
    for name, (mm2, ohm) in NEC8.items():
        # the page's own IEC 60228 value of the nearest section, brought to the American section by the area ratio
        near = min(voltage_drop.SIZES, key=lambda r: abs(math.log(r[0] / mm2)))
        p = dict(mode="custom", material="cu", length_type="loop", length_m=20, voltage_v=48, current_a=round(3 * mm2**.8), temp_c=75, limit_pct=3,
                 r20_ohm_km=near[1] * near[0] / mm2)
        o = voltage_drop.compute(p)
        s.case(f"{name} copper at 75 C, 20 m loop", dict(p, nearest_iec_section_mm2=near[0]), "normal")
        s.add("voltage drop", "V", o["drop_v"], p["current_a"] * ohm / .3048 * p["length_m"] / 1000)
    p = dict(mode="table", material="cu", length_type="loop", length_m=40, voltage_v=48, current_a=5000 / 48, temp_c=60, limit_pct=10, area_mm2=25)
    o = voltage_drop.compute(p)
    d = run("voltage_drop/constant_power", "\n".join(["* 5 kW converter at the end of the cable, 48 V source", "V1 s 0 48", f"Rc s l {o['loop_ohm']}",
        "Bl l 0 I=5000/V(l)", ".nodeset v(l)=44", ".op", ".end"]))
    s.case("48 V feeding a 5 kW converter that holds its power", p, "limit")
    s.add("voltage drop", "V", o["drop_v"], 48 - float(d["v(l)"][0]))
    p = dict(mode="table", material="cu", length_type="loop", length_m=2, voltage_v=48, current_a=250, temp_c=70, limit_pct=1, area_mm2=95)
    o = voltage_drop.compute(p)
    d = run("voltage_drop/contacts", "\n".join(["* 2 m loop with four bolted lugs and a fuse", "V1 s 0 48", f"Rc s a {o['loop_ohm']}", "Rl a b 80u", "Rf b l 200u",
        "I1 l 0 250", ".op", ".end"]))
    s.case("2 m link at 250 A with four lugs (20 uohm each) and a fuse (0.2 mohm)", p, "limit")
    s.add("voltage drop", "V", o["drop_v"], 48 - float(d["v(l)"][0]))
    return s.save()


def check():
    return [strings(), tracker(), size(), drop()]


if __name__ == "__main__":
    for x in check():
        x.show()
