"""Interleaved synchronous buck or boost power stage. Port of the calculator's own code."""
import math
import numpy as np

LSTD = [1.0, 1.5, 2.2, 3.3, 4.7, 6.8]


def duty(p, vin):
    return p["vout"] / vin if p["topo"] == "buck" else 1 - vin / p["vout"]


def ripple(p, vin, L):
    D, T = duty(p, vin), 1 / (p["fsw"] * 1e3)
    return ((vin - p["vout"]) if p["topo"] == "buck" else vin) * D * T / L


def i_phase(p, vin, frac, eta):
    P = p["pout"] * frac
    return P / p["vout"] / p["nph"] if p["topo"] == "buck" else P / (eta * vin) / p["nph"]


def std_up(x):
    e = math.floor(math.log10(x))
    m = x / 10**e
    return next((v * 10**e for v in LSTD if v >= m * 0.999), 10 * 10**e)


def size_l(p):
    best = (0, p["vmin"])
    for k in range(41):
        vin = p["vmin"] + (p["vmax"] - p["vmin"]) * k / 40
        D = duty(p, vin)
        if 0 < D < 1:
            vs = ((vin - p["vout"]) if p["topo"] == "buck" else vin) * D
            if vs > best[0]:
                best = (vs, vin)
    iref = i_phase(p, p["vnom"] if p["topo"] == "buck" else p["vmin"], 1, 0.95)
    lc = best[0] / (p["fsw"] * 1e3 * p["rip"] / 100 * iref)
    return lc, std_up(lc), best[1]


def waves(p, vin, L, frac, eta, M=720):
    N, T, D = int(p["nph"]), 1 / (p["fsw"] * 1e3), duty(p, vin)
    I, dI = i_phase(p, vin, frac, eta), ripple(p, vin, L)
    iin, iout, il = np.zeros(M), np.zeros(M), np.zeros(M)
    t = np.arange(M) / M
    for k in range(N):
        x = (t - k / N) % 1
        on = x < D
        ii = np.where(on, I - dI / 2 + dI * x / D, I + dI / 2 - dI * (x - D) / (1 - D))
        il += ii
        if p["topo"] == "buck":
            iin += np.where(on, ii, 0)
            iout += ii
        else:
            iin += ii
            iout += np.where(on, 0, ii)
    ci, co, dt = iin - iin.mean(), iout - iout.mean(), T / M
    v = np.cumsum(co) * dt / (p["cout"] * 1e-6) + co * p["esr"] * 1e-3
    return dict(D=D, I=I, dI=dI, Ipk=I + dI / 2, Iv=I - dI / 2, cin_rms=float(np.sqrt(np.mean(ci**2))),
                cout_rms=float(np.sqrt(np.mean(co**2))), vout_pp=float(np.ptp(v)), q_in=float(np.ptp(np.cumsum(ci) * dt)))


def losses(p, vin, L, frac=1):
    eta, buck = 0.95, p["topo"] == "buck"
    for _ in range(3):
        w = waves(p, vin, L, frac, eta)
        D, I, dI, fs = w["D"], w["I"], w["dI"], p["fsw"] * 1e3
        i2, vsw = I * I + dI * dI / 12, vin if buck else p["vout"]
        Psw = 0.5 * vsw * (max(w["Iv"], 0) + w["Ipk"]) * p["qgd"] * 1e-9 / p["ig"] * fs
        Pcoss = p["qoss"] * 1e-9 * vsw * fs
        Prr = (p["qrr"] if w["Iv"] > 0 else 0) * 1e-9 * vsw * fs
        Pdt = 2 * p["td"] * 1e-9 * fs * p["vf"] * abs(I)
        tH = tL = p["ta"] + 30
        run = False
        for _k in range(40):
            rr = [p["rds"] * 1e-3 * (1 + (p["rdsk"] - 1) * (t - 25) / 100) for t in (tH, tL)]
            PH = D * i2 * rr[0] + Psw + Pcoss
            PL = (1 - D) * i2 * rr[1] + Prr + Pdt
            tH, tL = p["ta"] + PH * p["rth"], p["ta"] + PL * p["rth"]
            if max(tH, tL) > 300:
                run = True
                break
        Pl = i2 * p["dcr"] * 1e-3 + p["pcore"] * (dI / ripple(p, p["vnom"], L)) ** 2.3
        Pg = 2 * p["qg"] * 1e-9 * p["vdrv"] * fs
        Pc = w["cout_rms"] ** 2 * p["esr"] * 1e-3 / p["nph"]
        Ptot = (PH + PL + Pl + Pg + Pc) * p["nph"]
        Po = p["pout"] * frac
        eta = Po / (Po + Ptot)
    return dict(w=w, PH=PH, PL=PL, Pl=Pl, Pg=Pg, Pc=Pc, Psw=Psw, Pcoss=Pcoss, Prr=Prr, Pdt=Pdt, tH=tH, tL=tL,
                Ptot=Ptot, eta=eta, run=run, Pcond=D * i2 * rr[0] + (1 - D) * i2 * rr[1])


def compute(p):
    lc, L, vw = size_l(p)
    L = p.get("L_override") or L
    pts = {k: losses(p, p[k], L) for k in ("vmin", "vnom", "vmax")}
    w = [x["w"] for x in pts.values()]
    ds = [duty(p, p["vmin"]), duty(p, p["vmax"])]
    return dict(L_calc_uh=lc * 1e6, L_uh=L * 1e6, eta_pct=pts["vnom"]["eta"] * 100, ptot_w=pts["vnom"]["Ptot"],
                duty_pct=duty(p, p["vnom"]) * 100, ton_min_ns=min(ds) / (p["fsw"] * 1e3) * 1e9,
                ipk_a=max(x["Ipk"] for x in w), vout_pp_mv=max(x["vout_pp"] for x in w) * 1e3,
                cin_rms_a=max(x["cin_rms"] for x in w), tj_max_c=max(max(x["tH"], x["tL"]) for x in pts.values()),
                cin_uf=max(x["q_in"] for x in w) / (p["virip"] / 100 * p["vmin"]) * 1e6, points=pts, L=L)
