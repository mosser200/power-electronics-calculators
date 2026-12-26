"""emi-filter-calculator against a pulsed converter input behind the filter and a line network in ngspice."""
import math
import numpy as np
from calculators import emi_filter
from lib.common import Sheet
from lib.spice import run, window, tone

B = dict(mode="buck_dm", v_in_v=30, v_out_v=3.3, i_out_a=3, v_ripple_p2p_mv=10, c_in_uf=20, f_sw_khz=800, v_max_dbuv=40, l_f_uh=1,
         c_f_uf=47, v_in_max_v="", att_cm_db=0, c_y_nf=0)
CASES = [  # name, zone, inputs, (ESR ohm, ESL H) of the converter capacitor
    ("30 V to 3.3 V, 3 A, 800 kHz", "normal", B, (0, 0)),
    ("48 V to 12 V, 10 A, 300 kHz", "normal", dict(B, v_in_v=48, v_out_v=12, i_out_a=10, c_in_uf=10, f_sw_khz=300, l_f_uh=4.7, v_max_dbuv=50), (0, 0)),
    ("24 V to 12 V, 5 A, 400 kHz", "normal", dict(B, v_in_v=24, v_out_v=12, i_out_a=5, c_in_uf=22, f_sw_khz=400, l_f_uh=2.2, v_max_dbuv=46), (0, 0)),
    ("first case, converter capacitor with 5 mohm and 1.5 nH", "limit", B, (5e-3, 1.5e-9)),
    ("cutoff close to fsw: 1 uH, 0.1 uF at 800 kHz", "limit", dict(B, mode="damped_lc", c_f_uf=.1), (0, 0)),
]


def netlist(name, p, o, par):
    """Line network: 2 x 50 ohm across 2 x 50 uH, differential. The converter draws a rectangular current."""
    T, D, I = 1 / (p["f_sw_khz"] * 1e3), (p["v_out_v"] / p["v_in_v"]), p["i_out_a"]
    cf, lf, cin, cd, rd = o["c_f_rec_uf"] * 1e-6, p["l_f_uh"] * 1e-6, p["c_in_uf"] * 1e-6, o["c_d_min_uf"] * 1e-6, o["r_d_opt_ohm"]
    v = 0  # the circuit is linear: the DC level is left out to keep the numerical noise low
    return "\n".join([f"* {name}", f"Vin s 0 {v}", f"Llisn s a 100u IC={I * D}", "Rlisn a m 100", f"Clisn m 0 10u IC={v}",
        f"Cf a 0 {cf} IC={v}", f"Lf a b {lf} IC={I * D}", f"Rs b c {max(par[0], 1e-7)}", f"Ls c d {max(par[1], 1e-14)}",
        f"Cin d 0 {cin} IC={v}", f"Rd b e {rd}", f"Cd e 0 {cd} IC={v}",
        f"Isw b 0 PULSE(0 {I} 0 5n 5n {D * T - 5e-9} {T})", f".tran {T / 400} {1000 * T} {960 * T} {T / 400} uic",
        ".options reltol=1e-5 method=gear", ".end"]), T


def check():
    s = Sheet("emi-filter-calculator", "ngspice, rectangular converter current, damped filter and line network")
    db = lambda x: 20 * math.log10(x * 1e6)
    for i, (name, zone, p, par) in enumerate(CASES, 1):
        o = emi_filter.compute(p)
        s.case(name, dict(p, cin_esr_ohm=par[0], cin_esl_h=par[1]), zone)
        net, T = netlist(name, p, o, par)
        d = window(run(f"emi/case{i}", net), 962 * T, 998 * T)
        n1, n2 = (tone(d["time"], d[k], 1 / T) for k in ("v(b)", "v(a)"))
        if o["v_noise_dbuv"]:
            s.add("noise at fsw on the converter side", "dBuV", o["v_noise_dbuv"], db(n1))
        fs, f0 = p["f_sw_khz"], o["f_0_lc_khz"]
        s.add("attenuation of the LC section at fsw", "dB", 40 * math.log10(fs / f0), 20 * math.log10(n1 / n2))
        if o["v_noise_dbuv"]:
            s.zone = "bound"
            s.add("noise left at the line network", "dBuV", p["v_max_dbuv"], db(n2), "the page targets this limit")
    return s.save()


if __name__ == "__main__":
    check().show()
