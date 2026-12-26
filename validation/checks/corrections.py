"""Errors found by the checks, corrected formula, and the gap before and after against the same references."""
import csv
import math
import numpy as np
from calculators import cold_plate, inductor, lcl, power_factor, snubber, gate_driver, dcdc
from checks import thermal, snubber as cs, lcl_filter, gate_driver as cg, dcdc as cd
from checks.manufacturers import table
from lib.common import DATA, gap

ROWS = []


def row(tool, case, quantity, unit, before, after, ref):
    ROWS.append(dict(tool=tool, case=case, quantity=quantity, unit=unit, before=before, after=after, reference=ref,
                     gap_before_pct=gap(before, ref), gap_after_pct=gap(after, ref)))


def saved(tool, case, quantity):
    with open(DATA / f"{tool}.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["case"] == case and r["quantity"].startswith(quantity):
                return float(r["calculator"]), float(r["reference"]), r["unit"]
    raise KeyError((tool, case, quantity))


def pfc_ripple():
    c, ref, u = saved("power-factor-calculator", "360 W PFC output stage, 270 uF", "output ripple")
    row("power-factor-calculator", "360 W PFC, 270 uF", "output ripple, peak to peak", u, c, 360 / 390 / (2 * math.pi * 47 * 270e-6), ref)


def snubber_loss():
    for name, zone, c, opt in cs.CASES:
        if c["mode"] == "rcd" or opt:
            continue
        o = snubber.compute(c)
        b, ref, u = saved("snubber-calculator", name, "loss in Rs")
        new = c["fsw"] * 1e3 * (o["CsN"] * c["vdd"] ** 2 + .5 * o["Cp"] * c["vdd"] ** 2 + .5 * o["Lp"] * c["irm"] ** 2)
        row("snubber-calculator", name, "loss in Rs", u, b, new, ref)


def fringing(g_mm, ae_mm2, le_mm):
    """McLyman fringing factor; the winding window is taken as 0.31 le, true within 5 % for ETD and E cores."""
    return 1 + g_mm / math.sqrt(ae_mm2) * math.log(max(.62 * le_mm / g_mm, 1))


def inductor_gap():
    for r in table("tdk_gap.csv"):
        _, ae, le = next(c for c in inductor.CORES if c[0] == r["core"])[:3]
        b, ref, u = saved("measured-tdk-gap", f"{r['core']}, {r['gap_mm']} mm", "inductance factor")
        mue = {"ETD 44/22/15": 1690, "ETD 49/25/16": 3800e-9 * 114e-3 / (4e-7 * math.pi * 211e-6)}[r["core"]]
        new = 4e2 * math.pi * ae * 1e-6 / (r["gap_mm"] / fringing(r["gap_mm"], ae, le) + le / mue) * 1e3
        row("inductor-design-calculator", f"{r['core']}, {r['gap_mm']} mm", "inductance factor", u, b, new, ref)


POLY = lambda a: 96 * (1 - 1.3553 * a + 1.9467 * a**2 - 1.7012 * a**3 + .9564 * a**4 - .2537 * a**5)  # Shah and London
NU = lambda a: 5.385 - 6.072 * a + 5.852 * a**2 - 2.481 * a**3  # one broad wall heated, fitted on our own finite-volume runs


def plate():
    for name, zone, p in thermal.PLATE:
        if p["channel_shape"] == "circular" or "turbulent" in name:
            continue
        r = cold_plate.compute(p)
        a = min(p["ch_height_mm"] / p["ch_width_mm"], p["ch_width_mm"] / p["ch_height_mm"])
        b, ref, u = saved("battery-cold-plate-calculator", name, "pressure drop")
        row("battery-cold-plate-calculator", name, "pressure drop", u, b, b * POLY(a) / 96, ref)
        b, ref, u = saved("battery-cold-plate-calculator", name, "wall above coolant")
        w, h = p["ch_width_mm"] * 1e-3, p["ch_height_mm"] * 1e-3
        flux = p["q_heat_w"] / (p["n_channels"] * w * p["ch_length_m"])
        row("battery-cold-plate-calculator", name, "wall above coolant at the outlet, bound", u, flux * 2 * w * h / (w + h) / p["k_w_mk"] / 5.385,
            flux * 2 * w * h / (w + h) / p["k_w_mk"] / NU(a), ref)


def lcl_ripple():
    for name, zone, p, scr, h5 in lcl_filter.CASES[:3:2]:
        a = lcl.compute(p)
        b, ref, u = saved("lcl-filter-designer", name, "ripple in L1")
        lcl.CARRIERS = 16
        try:
            new = lcl.compute(dict(p, mode="manual", L1=a["L1"] * 1e6, Cf=a["Cf"] * 1e6, L2=a["L2"] * 1e6, Rd=a["Rd"]))["ripple"]
        finally:
            lcl.CARRIERS = 4
        row("lcl-filter-designer", name, "ripple in L1, peak to peak", u, b, new, ref)


def turn_off():
    for name, zone, q, vdc, il, c, lg in cg.CASES:
        if q is cg.SI:
            continue
        b, ref, u = saved("gate-driver-calculator", name, "dv/dt at turn-off")
        co = q["cjo"] * q["vj"] / (1 - q["m"]) * ((1 + vdc / q["vj"]) ** (1 - q["m"]) - 1) / vdc  # time-related Coss, as in a data sheet
        row("gate-driver-calculator", name, "dv/dt at turn-off", u, b, min(b, il / co * 1e-9), ref)


def runtime():
    with open(DATA / "runtime_profile.csv", encoding="utf-8") as f:
        r = next(csv.DictReader(f))
    row("battery-life-calculator", r["case"], "runtime with a repeated profile", "h", float(r["page_h"]), float(r["corrected_h"]), float(r["exact_h"]))


def duty():
    name, zone, p, sat = cd.CASES[3]
    r = dcdc.compute(p)
    b, ref, u = saved("dcdc-power-stage-designer", name, "inductor ripple")
    rs = (p["rds"] + p["dcr"]) * 1e-3
    vo = p["vout"] + p["pout"] / p["vout"] * rs
    D = vo / p["vnom"]
    row("dcdc-power-stage-designer", name, "inductor ripple, nominal input", u, b, (p["vnom"] - vo) * D / (p["fsw"] * 1e3) / r["L"], ref)


def check():
    ROWS.clear()
    for f in (pfc_ripple, snubber_loss, inductor_gap, plate, lcl_ripple, turn_off, duty, runtime):
        f()
    with open(DATA / "corrections.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ROWS[0].keys())
        w.writeheader()
        for r in ROWS:
            w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})
    return ROWS


if __name__ == "__main__":
    for r in check():
        print(f"{r['tool'][:28]:28} {r['case'][:44]:44} {r['quantity'][:30]:30} {r['before']:9.4g} {r['after']:9.4g} {r['reference']:9.4g} {r['gap_before_pct']:+7.1f} {r['gap_after_pct']:+7.1f}")
