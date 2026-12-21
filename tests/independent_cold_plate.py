"""Independent cross-check. Sources are listed with the corresponding calculator."""

import math


def solve(p):
    Q, Tin = p["Q"], p["Tin"]
    rho, cp, mu, k = p["rho"], p["cp"], p["mu_mPa"] * 1e-3, p["k"]
    N, L = p["N"], p["L"]
    if p["shape"] == "rect":
        W, H = p["W"] * 1e-3, p["H"] * 1e-3
        Ac, Dh, Ah = W * H, 2 * W * H / (W + H), N * W * L
    else:
        D = p["W"] * 1e-3
        Ac, Dh, Ah = math.pi * D * D / 4, D, N * math.pi * D * L
    if p["mode"] == "flow":
        dT = p["dT"]
        mdot = Q / (cp * dT)
        V = mdot / rho
    else:
        V = p["Vlpm"] / 60000.0
        mdot = rho * V
        dT = Q / (mdot * cp)
    Tout = Tin + dT
    u = V / (N * Ac)
    Re = rho * u * Dh / mu
    Pr = cp * mu / k
    if Re < 2300:
        reg = "laminar"
        if p["shape"] == "rect":
            Gz = 2 * Dh / L * Re * Pr
            n = 3.592
            Num = (5.385**n + (2.255 * Gz ** (1 / 3)) ** n) ** (1 / n)
            Nuo = 5.385
            f = 96 / Re
        else:
            Gz = 2 * Dh / L * Re * Pr
            Num = Nuo = 4.364
            f = 64 / Re
    else:
        reg = "turbulent"
        Gz = 2 * Dh / L * Re * Pr
        f = 1 / (1.82 * math.log10(Re) - 1.64) ** 2
        Num = Nuo = (
            (f / 8)
            * (Re - 1000)
            * Pr
            / (1 + 12.7 * math.sqrt(f / 8) * (Pr ** (2 / 3) - 1))
        )
    hm, ho = Num * k / Dh, Nuo * k / Dh
    qf = Q / Ah
    Twmax = Tout + qf / ho
    Twmean = (Tin + Tout) / 2 + qf / hm
    dTtim = (
        qf * p.get("tim", 0) * 1e-3 / p.get("ktim", 1) if p.get("tim", 0) > 0 else 0.0
    )
    dP = f * (L / Dh) * rho * u * u / 2 * (1 + p["fadd"])
    Ph = V * dP
    return dict(
        Dh_mm=Dh * 1e3,
        Ac_mm2=Ac * 1e6,
        Ah_m2=Ah,
        mdot=mdot,
        Vlpm=V * 60000,
        dT=dT,
        Tout=Tout,
        u=u,
        Re=Re,
        Pr=Pr,
        reg=reg,
        Gz=Gz,
        f=f,
        Nu_mean=Num,
        Nu_out=Nuo,
        h_mean=hm,
        h_out=ho,
        qflux=qf,
        dTfilm_out=qf / ho,
        Twall_max=Twmax,
        Twall_mean=Twmean,
        dTtim=dTtim,
        Tbase_max=Twmax + dTtim,
        dP_kPa=dP / 1e3,
        Phyd=Ph,
        Ppump=Ph / p["eta"],
    )


compute = solve
