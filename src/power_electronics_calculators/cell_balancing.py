"""Equalization time and bypass power.

Charge difference is capacity times SOC difference. Integrate bypass or flyback current.
Source: TI SLUAA81A.
Method and input conventions: https://yasser-engineering.com/tools/cell-balancing-calculator/
"""

import math


def flyback_avg(ipk_on, v_cell, s, t, lp=10e-6, cell_side_on=True):
    """Simulation temporelle d'un cycle de flyback à conduction limite (LTC3300) :
    rampe de courant sur l'enroulement qui conduit d'abord, puis démagnétisation sur l'autre.
    Rapport 1:T (primaire = cellule, secondaire = T spires, sur S cellules en série).
    Renvoie (courant moyen côté cellule, courant moyen côté pile), sans pertes."""
    ls = lp * t * t
    vs = s * v_cell
    dt = 1e-10
    q_cell = q_stack = 0.0
    if cell_side_on:  # décharge d'une cellule : la cellule magnétise, la pile reçoit
        i, time = 0.0, 0.0
        while i < ipk_on:
            i += v_cell / lp * dt
            q_cell += i * dt
            time += dt
        isec = ipk_on / t
        while isec > 0:
            q_stack += isec * dt
            isec -= vs / ls * dt
            time += dt
    else:  # charge d'une cellule : la pile magnétise, la cellule reçoit
        i, time = 0.0, 0.0
        while i < ipk_on:
            i += vs / ls * dt
            q_stack += i * dt
            time += dt
        ip = ipk_on * t
        while ip > 0:
            q_cell += ip * dt
            ip -= v_cell / lp * dt
            time += dt
    return q_cell / time, q_stack / time


def model(c):
    cap, gap, gu = c["cap"], c["gap"], c.get("gu", "pct")
    dQ = gap / 100 * cap * 1000 if gu == "pct" else gap
    v = c["vcell"]
    if c.get("top", "int") == "int":
        rt = 2 * c["rn"] + c["rcb"]
        rsw = c["rcb"]
        rres = c["rn"]
    else:
        rsw = c.get("rds") or 0.0
        rt = c["rbal"] + rsw
        rres = c["rbal"]
    i_ma = v / rt * 1000
    d = c["duty"] / 100 if c.get("duty") not in (None, "") else 1.0
    low = c.get("scen", "high") == "low"
    m = c["ncell"] - 1 if low else 1
    k = min(c["kmax"], m)
    rounds = -(-m // k)
    t_p = rounds * dQ / (i_ma * d)
    i_a = i_ma / 1000
    pcell, psw, pres = i_a**2 * rt, i_a**2 * rsw, i_a**2 * rres
    out = dict(
        dQ=dQ,
        Rt=rt,
        I=i_ma,
        Iav=i_ma * d,
        m=m,
        rounds=rounds,
        tP=t_p,
        Pcell=pcell,
        Psw=psw,
        Pres=pres,
        Pboard=k * pcell * d,
        EP=m * dQ / 1000 * v,
    )
    if c.get("top", "int") == "int":
        out["dT"] = c["thic"] * k * psw * d
    act = c.get("act", "ind")
    if act == "ind":
        eta = c["eta"] / 100
        if c.get("asrc", "ent") == "pk":
            ipp, ips = 0.05 / (c["rsp"] / 1000), 0.05 / (c["rss"] / 1000)
            # simulation : courants idéaux, puis rendement sur le côté qui reçoit (LTC3300 p. 19)
            idis, isd = flyback_avg(ipp, v, c["sc"], c["tr"], cell_side_on=True)
            ichg, isc_ = flyback_avg(ips, v, c["sc"], c["tr"], cell_side_on=False)
            out.update(Ipp=ipp, Ips=ips, Idis=idis, Ichg=ichg * eta)
            ia = ichg * eta if low else idis
        else:
            ia = c["ichg"] if low else c["idis"]
        out["Ia"] = ia
        out["tA"] = dQ / 1000 / ia
        out["EA"] = dQ / 1000 * v * ((1 / eta - 1) if low else (1 - eta))
    if c.get("twin") not in (None, ""):
        tw = c["twin"] / 60
        sd = c.get("sd") or 0.0
        dI = sd * cap if c.get("sdu", "pah") == "pah" else sd
        qd = dI / 1000 * 24 / c["cpd"]
        qc = i_ma * d * tw / rounds
        out["Qc"], out["Qd"] = qc, qd
        out["n"] = math.ceil(dQ / (qc - qd) - 1e-9) if qc > qd else float("inf")
        share = tw * c["cpd"] / 24
    else:
        share = 1.0
    if c.get("sd") not in (None, ""):
        dI = c["sd"] * cap if c.get("sdu", "pah") == "pah" else c["sd"]
        imin = dI / 1000 * rounds / (share * d)
        out.update(dIsd=dI, Imin=imin, Rmax=v / (imin / 1000))
    return out


def case(**kw):
    c = dict(BASE)
    c.update(kw)
    return c


def compute(c):
    return model({k: (None if v == "" else v) for k, v in c.items()})
