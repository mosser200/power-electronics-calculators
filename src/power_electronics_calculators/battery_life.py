"""Battery runtime and inverse capacity.

Solve V = Voc − IR with the load constraint, then integrate to cutoff. Includes Peukert discharge.
Source: Peukert, Elektrotechnische Zeitschrift, 1897.
Method and input conventions: https://yasser-engineering.com/tools/battery-life-calculator/
"""

import math

import numpy as np

from scipy.integrate import solve_ivp


def interp(tab, x):
    if not tab:
        return None
    xs = [a for a, b in tab]
    ys = [b for a, b in tab]
    return float(np.interp(x, xs, ys))


def parse(txt):
    out = []
    for L in txt.strip().splitlines():
        L = L.strip()
        if not L:
            continue
        v = [float(x) for x in L.replace(";", " ").replace(",", " ").split()]
        out.append((v[0], v[1] if len(v) > 1 else float("nan")))
    return out


def model(c, age=False, scale=1.0, flags=None):
    fl = (
        flags
        if flags is not None
        else dict(rate=1, temp=1, dod=1, eff=1, volt=1, age=age)
    )
    lead = c["chem"] == "lead"
    cell = c["bmode"] == "cell"
    S = c.get("ns", 1) if cell else 1
    P = c.get("np", 1) if cell else 1
    Cb = c["cap"] * (P if cell else 1) * scale
    Vn = c["vnom"] * (S if cell else 1)
    Vc = c["vcut"] * (S if cell else 1)
    R = (c.get("rint", 0) or 0) * 1e-3 * ((S / P) if cell else 1) / scale
    if not fl.get("volt"):
        R = 0.0
    tc = parse(c.get("tcap", "")) if c.get("tcap") else []
    fT = (interp(tc, c["temp"]) / 100 if tc else 1.0) if fl.get("temp") else 1.0
    avail = fT * ((c["eol"] / 100) if fl.get("age") else 1.0)
    xEnd = avail * ((c["dod"] / 100) if fl.get("dod") else 1.0)
    vc = parse(c["vcurve"]) if c.get("vcurve") else []

    def Voc(x):
        if not fl.get("volt") or not vc:
            return Vn
        return interp(vc, min(x / avail, 1.0) * 100) * (S if cell else 1)

    rt = parse(c["rate"]) if c.get("rate") else []
    eff = (
        (c.get("eff", 100) / 100)
        if fl.get("eff")
        and (c["lmode"] == "cp" or (c["lmode"] == "prof" and c.get("punit") == "w"))
        else 1.0
    )
    IH = Cb / (c["hr"] if lead else 1)

    def load(t):
        if c["lmode"] == "cc":
            return ("a", c["cur"])
        if c["lmode"] == "cp":
            return ("w", c["pw"])
        prof = parse(c["prof"])
        T = prof[-1][0]
        u = t % T
        for i in range(len(prof) - 1):
            if u < prof[i + 1][0] - 1e-9:
                return (c["punit"], prof[i][1])
        return (c["punit"], prof[-2][1])

    def IV(t, x):
        k, v = load(t)
        u0 = Voc(x)
        if k == "a":
            return v, u0 - v * R
        Pb = v / eff
        if Pb == 0:
            return 0.0, u0
        if R == 0:
            return Pb / u0, u0
        D = u0 * u0 - 4 * R * Pb
        if D < 0:
            return float("nan"), float("nan")
        I = (u0 - math.sqrt(D)) / (2 * R)
        return I, u0 - I * R

    def dx(I):
        if not I > 0:
            return 0.0
        if lead and fl.get("rate"):
            return (I / IH) ** c["npk"] / (c["hr"] * 3600)
        f = interp(rt, I / Cb) / 100 if (rt and fl.get("rate") and not lead) else 1.0
        return I / (Cb * f * 3600)

    return dict(
        Voc=Voc,
        IV=IV,
        dx=dx,
        xEnd=xEnd,
        Vc=Vc,
        Vn=Vn,
        R=R,
        Cb=Cb,
        load=load,
        volt=fl.get("volt"),
        eff=eff,
        lead=lead,
        S=S,
        P=P,
    )


def model_voc(m, x):
    return m["Voc"](x)


def simulate(c, **kw):
    m = model(c, **kw)
    bounds = [0.0]
    if c["lmode"] == "prof":
        prof = parse(c["prof"])
        T = prof[-1][0]
        seg = [a for a, b in prof]
    t0 = 0.0
    y = [0.0, 0.0, 0.0]
    Ipk = 0.0
    why = None
    if not math.isfinite(m["IV"](0.0, 0.0)[0]):
        return dict(
            t=0.0, Ah=0.0, E=0.0, Ipk=float("nan"), Vend=float("nan"), why="pmax"
        )
    while True:
        if c["lmode"] == "prof":
            k = math.floor(t0 / T + 1e-12)
            u = t0 - k * T
            nxt = [k * T + s for s in seg if k * T + s > t0 + 1e-9]
            t1 = nxt[0] if nxt else (k + 1) * T + seg[1]
        else:
            t1 = t0 + 1e9
        tm = (t0 + t1) / 2

        def f(t, yy):
            I, V = m["IV"](tm if c["lmode"] == "prof" else t, yy[0])
            if not math.isfinite(I):
                return [0, 0, 0]
            return [m["dx"](I), I / 3600, V * I]

        def ev_x(t, yy):
            return yy[0] - m["xEnd"]

        ev_x.terminal = True
        ev_x.direction = 1

        def ev_v(t, yy):
            I, V = m["IV"](tm if c["lmode"] == "prof" else t, yy[0])
            if not math.isfinite(V):
                return 1.0
            return V - m["Vc"] if (m["volt"] and I > 0) else 1.0

        ev_v.terminal = True
        ev_v.direction = -1

        def ev_p(t, yy):
            k_, v_ = m["load"](tm if c["lmode"] == "prof" else t)
            if k_ == "a" or v_ == 0 or m["R"] == 0:
                return 1.0
            Pb = v_ / m["eff"]
            x = yy[0]
            # discriminant U_oc² − 4·R·P/η, continu
            return model_voc(m, x) ** 2 - 4 * m["R"] * Pb

        ev_p.terminal = True
        ev_p.direction = -1
        span = (t0, min(t1, t0 + 1e9))
        maxstep = 30.0 if c["lmode"] != "prof" else max((t1 - t0) / 50, 1e-3)
        sol = solve_ivp(
            f,
            span,
            y,
            method="LSODA",
            rtol=1e-11,
            atol=[1e-13, 1e-11, 1e-6],
            events=[ev_x, ev_v, ev_p],
            max_step=maxstep,
            dense_output=True,
        )
        # pic de courant sur le segment
        ts = np.linspace(sol.t[0], sol.t[-1], 200)
        for tt in ts:
            I, _ = m["IV"](tm if c["lmode"] == "prof" else tt, float(sol.sol(tt)[0]))
            if math.isfinite(I):
                Ipk = max(Ipk, I)
        y = list(sol.y[:, -1])
        t0 = sol.t[-1]
        if sol.status == 1:
            for k, name in enumerate(["x", "cutoff", "power"]):
                if len(sol.t_events[k]):
                    why = name
                    break
            break
        if t0 > 1e5 * 3600:
            why = "never"
            break
    I, V = m["IV"](t0 - 1e-9 if c["lmode"] != "prof" else t0 - 1e-9, y[0])
    if c["lmode"] == "prof":
        k = math.floor((t0 - 1e-9) / T)
        u = (t0 - 1e-9) - k * T
    # At the terminal double root, rounding can put the discriminant below zero.
    # Recover the physical limit analytically instead of using the previous grid point.
    if why == "power":
        _, demand = m["load"](tm if c["lmode"] == "prof" else t0)
        I = math.sqrt(demand / (m["eff"] * m["R"]))
        V = m["R"] * I
        Ipk = max(Ipk, I)
    return dict(t=t0, Ah=y[1], E=y[2], Ipk=Ipk, Vend=V, why=why)


def inverse(c, need_h):
    t = lambda k: simulate(c, age=True, scale=k)["t"]
    k0 = need_h * 3600 / t(1.0)
    lo, hi = k0 / 1.6, k0 * 1.6
    while t(lo) >= need_h * 3600:
        lo /= 1.6
    while t(hi) < need_h * 3600:
        hi *= 1.6
    for _ in range(34):
        m = math.sqrt(lo * hi)
        if t(m) >= need_h * 3600:
            hi = m
        else:
            lo = m
    return hi


def waterfall(c):
    keys = ["rate", "temp", "dod", "eff", "volt", "age"]
    if not (c["lmode"] == "cp" or (c["lmode"] == "prof" and c.get("punit") == "w")):
        keys.remove("eff")
    fl = {}
    res = [simulate(c, flags=dict(fl))["t"]]
    for k in keys:
        fl[k] = 1
        res.append(simulate(c, flags=dict(fl))["t"])
    return res


def compute(c):
    return dict(
        bol=simulate(c),
        eol=simulate(c, age=True),
        naive=simulate(c, flags={})["t"],
        wf=waterfall(c),
        capNeed=inverse(c, c["target"]) * model(c)["Cb"],
    )
