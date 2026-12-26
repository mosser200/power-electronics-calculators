"""bms-isolation-imd-calculator against the measuring bridge with Y capacitors in ngspice."""
import numpy as np
from calculators import insulation_monitor as im
from lib.common import Sheet
from lib.spice import run

D = dict(mode="forward", v_dc_v=400, r_isop_kohm=10000, r_ison_kohm=200, r_st_kohm=68.1, r_sense_ohm=120, c_y_nf=10)
CASES = [  # name, zone, inputs, battery voltage during the second reading
    ("400 V, weak negative pole", "normal", D, None),
    ("800 V, 100 nF per pole", "normal", dict(D, v_dc_v=800, r_ison_kohm=80, c_y_nf=100), None),
    ("800 V, both poles at 500 kohm", "normal", dict(D, v_dc_v=800, r_isop_kohm=500, r_ison_kohm=500, r_st_kohm=250, r_sense_ohm=300, c_y_nf=220), None),
    ("400 V falling to 380 V between the two readings", "limit", dict(D, r_isop_kohm=500, r_ison_kohm=200), 380),
    ("800 V, 2 uF per pole, read after one time constant", "limit", dict(D, v_dc_v=800, r_isop_kohm=2000, r_ison_kohm=400, c_y_nf=2000), "1tau"),
]


def bridge(tag, name, p, pole, vdc, tstop):
    """Floating battery, two insulation resistances and two Y capacitors to chassis (node 0); one branch closes at t = 0."""
    rb = p["r_st_kohm"] * 1e3 + p["r_sense_ohm"]
    ip, in_, cy = p["r_isop_kohm"] * 1e3, p["r_ison_kohm"] * 1e3, p["c_y_nf"] * 1e-9
    v0 = vdc * ip / (ip + in_)  # both branches open
    n = "p" if pole == "p" else "n"
    d = run(f"insulation/{tag}", "\n".join([f"* {name}, branch on pole {pole}", f"Vb p n {vdc}", f"Rp p 0 {ip}", f"Rn n 0 {in_}",
        f"Cp p 0 {cy} IC={v0}", f"Cn n 0 {cy} IC={v0 - vdc}", f"Rst {n} s {rb - p['r_sense_ohm']}", f"Rse s 0 {p['r_sense_ohm']}",
        f".tran {tstop / 5000} {tstop} 0 {tstop / 5000} uic", ".end"]))
    return d["time"], d[f"v({n})"]


def check():
    s = Sheet("bms-isolation-imd-calculator", "ngspice, floating bus with insulation, Y capacitors and switched branch")
    for i, (name, zone, p, second) in enumerate(CASES, 1):
        o = im.compute(p)["outputs"]
        s.case(name, dict(p, second_reading=second), zone)
        tau = o["tau_ms"] * 1e-3
        t, vp = bridge(f"case{i}_p", name, p, "p", p["v_dc_v"], 15 * tau)
        t2, vn = bridge(f"case{i}_n", name, p, "n", second if isinstance(second, int) else p["v_dc_v"], 15 * tau)
        if second is None:
            s.add("bridge voltage on the positive pole", "V", o["v_p_v"], vp[-1])
            s.add("bridge voltage on the negative pole", "V", o["v_n_v"], vn[-1])
            k = np.argmax(np.abs(vp - vp[-1]) <= .05 * abs(vp[0] - vp[-1]))
            s.add("settling to 5 %", "ms", o["t_settle_3tau_ms"], t[k] * 1e3)
        else:  # read back the insulation from the two readings, as a monitor would
            a, b = (vp[-1], vn[-1]) if second != "1tau" else (np.interp(tau, t, vp), np.interp(tau, t2, vn))
            r = im.compute(dict(p, mode="inverse", v_p_v=float(a), v_n_v=float(b)))["outputs"]
            s.add("insulation read back, positive pole", "kohm", r["r_isop_kohm"], p["r_isop_kohm"])
            s.add("insulation read back, negative pole", "kohm", r["r_ison_kohm"], p["r_ison_kohm"])
    return s.save()


if __name__ == "__main__":
    check().show()
