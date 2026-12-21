"""True power factor, compensation and PFC sizing.

PF = P/S. Capacitor compensation uses P(tan φ1 − tan φ2). Distortion uses harmonic RMS.
Source: Grady and Gilleskie, Harmonics and how they relate to power factor.
Method and input conventions: https://yasser-engineering.com/tools/power-factor-calculator/
"""

import math


def pf_cos(cosf, thd, thdv=0.0):
    return cosf / math.sqrt(1 + thd**2) / math.sqrt(1 + thdv**2)


A_ODD = {3: 2.30, 5: 1.14, 7: 0.77, 9: 0.40, 11: 0.33, 13: 0.21}

A_EVEN = {2: 1.08, 4: 0.43, 6: 0.30}

D_MAW = {3: 3.4, 5: 1.9, 7: 1.0, 9: 0.5, 11: 0.35}


def lim_a(n):
    if n % 2:
        return A_ODD.get(n, 0.15 * 15 / n if 15 <= n <= 39 else None)
    return A_EVEN.get(n, 0.23 * 8 / n if 8 <= n <= 40 else None)


def lim_d(n, P):
    if n % 2 == 0 or not 3 <= n <= 39:
        return None
    maw = D_MAW.get(n, 3.85 / n)
    return min(maw * 1e-3 * P, lim_a(n))


def spectrum(lines, unit, i1=None):
    m = {int(a): float(b) for a, b in (l.split(",") for l in lines.strip().split("\n"))}
    k = 1.0
    if unit == "pct":
        m[1] = 100.0
        k = i1 / 100
    I1 = m[1] * k
    hs = {n: v * k for n, v in m.items() if n > 1}
    thd = math.sqrt(sum(v * v for v in hs.values())) / I1
    return I1, hs, thd


def cap(P, pf1, pf2, conn, U, f, ssc=None, sn=None, uk=None, thdl=None):
    w = 2 * math.pi * f
    t1, t2 = math.tan(math.acos(pf1)), math.tan(math.acos(pf2))
    Qc = P * 1e3 * (t1 - t2)
    Cd = Qc / (3 * w * U * U)
    Cy = 3 * Cd
    if conn == "d":
        C, Icap = Cd, w * Cd * U
    elif conn == "y":
        C, Icap = Cy, w * Cy * U / math.sqrt(3)
    else:
        C = Qc / (w * U * U)
        Icap = w * C * U
    Ssc = ssc * 1e3 if ssc else (sn * 1e3 * 100 / uk if sn else None)
    r = dict(Qc=Qc, K=t1 - t2, C=C, Cd=Cd, Cy=Cy, Icap=Icap)
    if Ssc:
        r.update(Ssc=Ssc, h0=math.sqrt(Ssc / Qc))
    if thdl is not None:
        r["PFafter"] = pf2 / math.sqrt(1 + (thdl / 100) ** 2)
    return r


def pfc(Po, Vo, Vmin, fl, eff, pfa, fsw, rip, L=None, th=None, Vh=None, C=None):
    fsw *= 1e3
    eta = eff / 100
    Iout = Po / Vo
    Iin = Po / (eta * Vmin * pfa)
    Ipk = math.sqrt(2) * Iin
    Irip = rip / 100 * Ipk
    Lmin = Vo * 0.25 / (fsw * Irip)
    Lu = L * 1e-6 if L else Lmin
    Iripa = Vo * 0.25 / (fsw * Lu)
    Vr = math.sqrt(2) * Vmin
    Ids = Po / Vr * math.sqrt(2 - 16 * Vr / (3 * math.pi * Vo))
    t = th * 1e-3 if th else 1 / fl
    Cmin = 2 * Po * t / (Vo**2 - Vh**2)
    Cu = C * 1e-6 if C else Cmin
    Vpp = Iout / (2 * math.pi * 2 * fl * Cu)
    Ic2 = Iout / math.sqrt(2)
    Ichf = Iout * math.sqrt(16 * Vo / (3 * math.pi * Vr) - 1.5)
    Idr = math.sqrt(
        Iout**2 + Ic2**2 + Ichf**2
    )  # i_D = I_OUT + i_C : somme quadratique (éq. 62, 64)
    return dict(
        Iout=Iout,
        Iin=Iin,
        Ipk=Ipk,
        Lmin=Lmin,
        Iripa=Iripa,
        ILpk=Ipk + Iripa / 2,
        D=(Vo - Vr) / Vo,
        Ids=Ids,
        Idr=Idr,
        Cmin=Cmin,
        Vpp=Vpp,
        Ic2=Ic2,
        Ichf=Ichf,
        Ict=math.hypot(Ic2, Ichf),
    )


def compute(c):
    if c["calc"] == "cap":
        return cap(*(c[k] for k in "pk pf1 pf2 conn ul fr ssc tsn tuk thdl".split()))
    if c["calc"] == "pfc":
        return pfc(
            *(c[k] for k in "po vo vmin fl eff pfa fsw rip lch thold vhold cch".split())
        )
    if c["calc"] != "pf":
        raise ValueError("Unknown mode")
    cos = c.get("cosf")
    tv = (c.get("thdv") or 0) / 100
    if c["pfin"] == "cos":
        t = c["thdi"] / 100
        return dict(PF=pf_cos(cos, t, tv), pdist=pf_cos(1, t, tv))
    voltage = c["volt"] * (math.sqrt(3) if c["sys"] == "3" else 1)
    if c["pfin"] == "meas":
        apparent = voltage * c["irms"]
        pf = c["pw"] / apparent
        r = dict(PF=pf, S=apparent)
        if cos:
            pd = pf / cos
            r.update(pdist=pd, THD=math.sqrt(1 / pd**2 - 1))
        return r
    fundamental, hs, t = spectrum(c["spec"], c["sunit"], c.get("i1"))
    limit = {n: (lim_d(n, c["pin"]) if c["iec"] == "d" else lim_a(n)) for n in hs}
    ratios = [v / limit[n] for n, v in hs.items() if limit[n]]
    rms = fundamental * math.sqrt(1 + t * t)
    pf = pf_cos(cos, t, tv)
    r = dict(
        THD=t,
        I1=fundamental,
        Irms=rms,
        S=voltage * rms,
        P=voltage * rms * pf,
        PF=pf,
        worst=max(ratios, default=0),
        nfail=sum(a > 1 for a in ratios),
    )
    r.update({f"lim{n}": v for n, v in limit.items()})
    return r
