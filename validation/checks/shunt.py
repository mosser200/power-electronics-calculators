"""current-sense-shunt-calculator against an electrothermal shunt model in ngspice."""
import math
from calculators import shunt
from lib.common import Sheet
from lib.spice import run

D = dict(i_max_a=10, i_rms_a=6, i_min_a=.5, v_sense_max_mv=163.84, adc_bits=19, r_shunt_mohm=16.2, r_tol_pct=.5, tcr_ppm=50, t_amb_c=25,
         rth_shunt=25, vos_uv=10, gain_err_pct=.1, cap_ah=100, t_cc_h=24)
CASES = [  # name, zone, inputs, thermal EMF of the connections in uV/K
    ("10 A, 16.2 mohm", "normal", D, 0),
    ("200 A, 0.2 mohm", "normal", dict(D, i_max_a=200, i_rms_a=120, i_min_a=5, v_sense_max_mv=40.96, r_shunt_mohm=.2, rth_shunt=8, vos_uv=5, tcr_ppm=100), 0),
    ("50 A, 1 mohm, 85 C ambient", "normal", dict(D, i_max_a=50, i_rms_a=35, i_min_a=1, v_sense_max_mv=51.2, r_shunt_mohm=1, t_amb_c=85, rth_shunt=30, tcr_ppm=75), 0),
    ("copper trace as a shunt, 3900 ppm/K", "limit", dict(D, i_max_a=20, i_rms_a=15, i_min_a=1, v_sense_max_mv=81.92, r_shunt_mohm=4, tcr_ppm=3900, rth_shunt=60), 0),
    ("200 A, thermal EMF 3 uV/K at one terminal", "limit", dict(D, i_max_a=200, i_rms_a=120, i_min_a=2, v_sense_max_mv=40.96, r_shunt_mohm=.2, rth_shunt=8, vos_uv=1, tcr_ppm=100), 3),
]


def check():
    s = Sheet("current-sense-shunt-calculator", "ngspice, resistance and temperature solved together, then the reading at low current")
    for i, (name, zone, p, emf) in enumerate(CASES, 1):
        o = shunt.compute(p)["outputs"]
        s.case(name, dict(p, thermal_emf_uv_per_k=emf), zone)
        r0, a = p["r_shunt_mohm"] * 1e-3, p["tcr_ppm"] * 1e-6
        d = run(f"shunt/case{i}", "\n".join([f"* {name}: node h is the shunt temperature in Celsius",
            f"Bh 0 h I={p['i_rms_a'] ** 2 * r0}*(1+{a}*(V(h)-25))", f"Rh h amb {p['rth_shunt']}", f"Va amb 0 {p['t_amb_c']}",
            f"Bs sh 0 V={p['i_min_a'] * r0 * (1 + p['r_tol_pct'] / 100)}*(1+{a}*(V(h)-25))+{emf * 1e-6}*(V(h)-V(amb))",
            f"Bo out 0 V=(V(sh)+{p['vos_uv'] * 1e-6})*{1 + p['gain_err_pct'] / 100}", ".op", ".end"]))
        th, v = float(d["v(h)"][0]), float(d["v(out)"][0])
        s.add("temperature rise of the shunt", "K", o["dt_shunt_c"], th - p["t_amb_c"])
        s.add("worst-case error at the lowest current", "%", o["err_min_wc_pct"], (v / (p["i_min_a"] * r0) - 1) * 100)
        s.add("offset seen as a current", "mA", o["i_offset_ma"], (p["vos_uv"] + emf * (th - p["t_amb_c"])) * 1e-6 / r0 * 1e3)
    return s.save()


if __name__ == "__main__":
    check().show()
