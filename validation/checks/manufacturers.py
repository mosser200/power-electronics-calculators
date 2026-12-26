"""Calculators against measurements printed by manufacturers and by one calorimetry paper.

No parameter is adjusted. Every input is a data-sheet value, or the value that the page proposes by default when the document is silent."""
import csv
import math
import numpy as np
from calculators import dcdc, semiconductor_loss, gate_driver, llc, inductor, battery_heat, snubber
from checks import snubber as ringing
from checks.llc import find_f
from lib.common import Sheet, DATA


def table(name):
    with open(DATA / "published" / name, encoding="utf-8") as f:
        return [{k: (v if k in ("source", "core", "condition") else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]


def buck():
    """TI LM5145EVM-HD-20A: 5 V, 20 A, 220 kHz, 3.3 uH / 3.75 mohm, BSC117N08NS5 above, BSC037N08NS5 below, 7.5 V gate supply."""
    s = Sheet("measured-ti-buck", "efficiency table of the TI LM5145EVM-HD-20A user's guide (SNVU545A)")
    hi, lo = 11.7, 3.95  # mohm: data-sheet maximum at 10 V; interpolation of the typical values at 6 and 10 V
    for r in table("ti_lm5145evm_efficiency.csv"):
        D = 5 / r["vin_v"]
        p = dict(topo="buck", vmin=24, vnom=48, vmax=72, vout=5, pout=100, fsw=220, nph=1, rip=30, vrip=.5, virip=1, tonmin=60,
                 rds=D * hi + (1 - D) * lo, rdsk=1.6, qgd=3, qg=(15 + 46) / 2, qoss=(19 + 56) / 2, qrr=36, vf=.9, ig=1.5, vdrv=7.5, td=14,
                 rth=15, ta=25, dcr=3.75, pcore=.5, cout=549, esr=5)
        q = dcdc.losses(p, r["vin_v"], 3.3e-6, r["iout_a"] / 20)
        pout = 5 * r["iout_a"]
        s.case(f"{r['vin_v']:.0f} V in, {r['iout_a']:.0f} A", p, "measured")
        s.add("total loss", "W", q["Ptot"], pout * (100 / r["efficiency_pct"] - 1), f"efficiency {q['eta'] * 100:.1f} % against {r['efficiency_pct']:.1f} % measured")
    return s.save()


def inverter():
    """Wolfspeed CRD-11DA12N-K: six C3M0075120K, resistive or electronic load, cooling plate at 65 C. The guide gives 16 to 32 kHz."""
    s = Sheet("measured-wolfspeed-inverter", "efficiency table of the Wolfspeed CRD-11DA12N-K user guide (PRD-08373)")
    rows = table("wolfspeed_crd11da12n_efficiency.csv")
    for v in (700, 850):
        base = next(r for r in rows if r["vdc_v"] == v)
        for r in [x for x in rows if x["vdc_v"] == v][1:]:
            for f in (16, 32):
                p = dict(dev="sic", mod="svpwm", vdc=v, fsw=f, td=.3, s_r25=75, s_rh=100, s_th=150, s_esw=.347, s_err=0, s_ir=20, s_vr=800, s_tr=150,
                         s_tc=0, s_ki=1, s_kv=1.4, s_vsd=4.0, s_rd=0, s_rjc=1.1, s_fr=[], s_ft=[], s_rch=.5, ta=65, rha=0, npos=6)
                i, m = r["pout_w"] / math.sqrt(3) / r["vac_v"], r["vac_v"] * math.sqrt(2 / 3) / (v / 2)
                q = semiconductor_loss.compute(dict(p, points=[dict(i=i, m=m, c=1.0, f=50)]))[0]
                semi = 6 * (q["cA"] + q["dA"] + q["sA"])
                loss, light = r["pin_w"] - r["pout_w"], base["pin_w"] - base["pout_w"]
                s.case(f"{v} V, {r['pout_w'] / 1e3:.1f} kW, {f} kHz assumed", dict(p, i=i, m=m), "measured")
                s.add("semiconductor loss against total loss", "W", semi, loss, f"{light:.0f} W are lost at 5 % load already")
    return s.save()


def inverter_13kw():
    """Wolfspeed CRD-13DA12N-J2: six E3M0075120J2, resistive load, frequency given for every row.

    Data sheet rev. 3: 366 + 72 uJ at 800 V, 17.9 A, 175 C, RG(ext) 2.5 ohm. The board slows its edges to about 20 V/ns with a larger resistor."""
    s = Sheet("measured-wolfspeed-13kw", "efficiency tables of the Wolfspeed CRD-13DA12N-J2 user guide (PRD-08904), 13 kW")
    for r in table("wolfspeed_crd13da12n_efficiency.csv"):
        v, f = r["vdc_v"], r["fsw_khz"]
        i, m = r["pout_w"] / math.sqrt(3) / r["vac_v"], r["vac_v"] * math.sqrt(2 / 3) / (v / 2)
        p = dict(dev="sic", mod="svpwm", vdc=v, fsw=f, td=.3, s_r25=75, s_rh=135, s_th=175, s_esw=.438, s_err=0, s_ir=17.9, s_vr=800, s_tr=175,
                 s_tc=0, s_ki=1, s_kv=1.4, s_vsd=4.2, s_rd=0, s_rjc=.67, s_fr=[], s_ft=[], s_rch=.5, ta=65, rha=0, npos=6)
        q = semiconductor_loss.compute(dict(p, points=[dict(i=i, m=m, c=1.0, f=50)]))[0]
        s.case(f"{v:.0f} V, {f:.0f} kHz, 13 kW", dict(p, i=i, m=m), "measured")
        s.add("semiconductor loss against total loss", "W", 6 * (q["cA"] + q["dA"] + q["sA"]), r["pin_w"] - r["pout_w"],
              f"efficiency {100 * (1 - 6 * (q['cA'] + q['dA'] + q['sA']) / r['pin_w']):.2f} % against {100 * r['pout_w'] / r['pin_w']:.2f} %")
    return s.save()


def overshoot():
    """Nexperia AN11160: the peak of a real 20 V half bridge, before and after its snubber."""
    s = Sheet("measured-nexperia-ringing", "oscilloscope readings of Nexperia AN11160, figure 6")
    bare, fitted = table("nexperia_overshoot.csv")
    c = ringing.A
    o = snubber.compute(c)
    s.case("20 V half bridge, no snubber", c, "measured")
    s.add("overshoot", "V", o["dV0"], bare["overshoot_v"], "I sqrt(L/C) of the page")
    o2 = snubber.compute(dict(c, csel=1600, rsel=2.2))
    s.case("same, 2.2 ohm and 1.6 nF", dict(c, csel=1600, rsel=2.2), "simulation")
    y = ringing.snubbed_peak("nexperia", c, dict(o2, CsN=1600e-12, RsN=2.2))
    s.add("overshoot in our ngspice circuit", "V", y, fitted["overshoot_v"], "checks the simulation itself")
    return s.save()


def gate():
    """Wolfspeed C3M0075120K data sheet: switching times at 800 V, 20 A, -4/15 V, no external resistor."""
    s = Sheet("measured-sic-switching", "switching times of the Wolfspeed C3M0075120K data sheet")
    vpl = -4 + 17e-9 / 1390e-12  # plateau from Qgs and Ciss
    c = dict(dev="sic", qg=53, qgs=17, qgd=18, vgl=-4, vgh=15, vpl=vpl, vth=2.5, vthm=1.8, rgi=9, ciss=1390, crss=2, von=15, voff=-4, roh=0, rol=0,
             rgon=0, rgoff=0, rcl="", vdc=800, fsw=100, dvx="", boot="no", tdoff=22, tdon=13, dtpd=25, kdt=1.2, tset=100, wav="dc", ild=20, vsd=4)
    e = gate_driver.compute(c)
    s.case("C3M0075120K, 800 V, 20 A, Rg = 0", c, "measured")
    s.add("dv/dt at turn-on, from the 14 ns rise time", "V/ns", e["dvon"], .8 * 800 / 14)
    s.add("dv/dt at turn-off, from the 10 ns fall time", "V/ns", e["dvoff"], .8 * 800 / 10)
    s.add("turn-off delay", "ns", e["tdoff"], 38)
    return s.save()


def resonant():
    """TI PMP31342: 300 W half-bridge LLC, 225 to 450 V to 48 V, frequency range printed in the test report."""
    s = Sheet("measured-ti-llc", "TI test report PMP31342 (SLVT223): 123 kHz resonance, 70 to 222 kHz at full load")
    lr, lm, n, fr, vd = 18 + 6.57, 90.2 - 6.57, 4, 123.0, .8
    vo, po = 47.6 + vd, 297 * (47.6 + vd) / 47.6
    rac = 8 / math.pi**2 * n * n * vo * vo / po
    q = 2 * math.pi * fr * 1e3 * lr * 1e-6 / rac
    inp = dict(vdc_min=225, vdc_nom=387, vdc_max=450, vout=vo, pout=po, fr_khz=fr, fmax_khz=222, td_ns=200, czvs_pf=300, kq=.9,
               n_override=n, q_override=q, lam_override=lr / lm)
    o = llc.compute(inp)["outputs"]

    def curve(vin, lo, hi):  # frequency where the page's gain curve meets the required gain
        need = 2 * n * vo / vin
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if llc.fha_gain(m / fr, lr / lm, q) > need else (lo, m)
        return (lo + hi) / 2
    # peak of the curve first, then the inductive side
    f = np.linspace(.3, 1, 2000) * fr
    pk = f[int(np.argmax([llc.fha_gain(x / fr, lr / lm, q) for x in f]))]
    for vin, meas in ((225, 70), (450, 222)):
        s.case(f"{vin} V in, 297 W", inp, "measured")
        c = curve(vin, pk, 600)
        s.add("switching frequency at full load", "kHz", c, meas, "read on the page's gain curve")
        sim = find_f(f"pmp31342_{vin}", f"TI PMP31342 at {vin} V", dict(o, n=n, lr_uh=lr, lm_uh=lm, cr_nf=o["cr_nf"]), vin, dict(vout=vo), po, 0, fr * 1e3)
        if sim:
            s.zone = "simulation"
            s.add("same point in our ngspice circuit", "kHz", sim[0], meas, "checks the simulation itself")
    return s.save()


def gap():
    """TDK gapped ETD cores: AL measured for four gaps, against the fringing-free equation of the page."""
    s = Sheet("measured-tdk-gap", "AL values printed by TDK for gapped N87 cores")
    for r in table("tdk_gap.csv"):
        _, ae, le = next(c for c in inductor.CORES if c[0] == r["core"])[:3]
        mue = {"ETD 44/22/15": 1690, "ETD 49/25/16": 3800e-9 * 114e-3 / (4e-7 * math.pi * 211e-6)}[r["core"]]
        al = 4e-7 * math.pi * ae * 1e-6 / (r["gap_mm"] * 1e-3 + le * 1e-3 / mue) * 1e9
        s.case(f"{r['core']}, {r['gap_mm']} mm", dict(ae_mm2=ae, le_mm=le, mu_e=mue), "measured")
        s.add("inductance factor", "nH", al, r["al_nh"])
    return s.save()


def calorimetry():
    """Resistance taken from the heat measured at 1C, heat at 8C predicted by the calculator."""
    s = Sheet("measured-lto-heat", "isothermal calorimeter, Madani et al. 2022, open access")
    for r in table("lto_calorimetry.csv"):
        cap, c = 13.0, None
        R = r["heat_1c_j"] / (cap**2 * 3600) * 1e3
        c = dict(cap=cap, mass=390, cp=1000, r25=R, tr=r["cell_c"], acell=300, cur=8, dur=7.5, soc0=100, ta=r["cell_c"], tmax=80, h=1000)
        q = battery_heat.compute(c)["chaleur_cycle_cellule_J"]
        s.case(f"LTO cell, {r['cell_c']:.0f} C, 8C discharge", c, "measured")
        s.add("heat of the discharge", "J", q, r["heat_8c_j"], "resistance set by the 1C measurement alone")
    return s.save()


def check():
    return [buck(), inverter(), inverter_13kw(), overshoot(), gate(), resonant(), gap(), calorimetry()]


if __name__ == "__main__":
    for x in check():
        x.show()
