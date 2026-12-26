"""Pre-charge resistor, time, energy and contactor inrush. Port of the calculator's own code."""
import math

E24 = [1.0,1.1,1.2,1.3,1.5,1.6,1.8,2.0,2.2,2.4,2.7,3.0,3.3,3.6,3.9,4.3,4.7,5.1,5.6,6.2,6.8,7.5,8.2,9.1]


def sim(Vb, R, C, Rl, P, Von, vstop, tend):
    tau = R * C
    dt = min(tau / 400, tend / 4000)
    t = v = E = 0.0
    hit = None
    f = lambda x: ((Vb - x) / R - (x / Rl if Rl > 0 else 0) - (P / max(x, 1) if P > 0 and x >= Von else 0)) / C
    while t < tend:
        k1 = f(v); k2 = f(v + dt * k1 / 2); k3 = f(v + dt * k2 / 2); k4 = f(v + dt * k3)
        vn = v + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if hit is None:
            E += (((Vb - v) / R) ** 2 + ((Vb - vn) / R) ** 2) / 2 * R * dt
            if vn >= vstop:
                hit = t + dt * (vstop - v) / max(vn - v, 1e-12)
        v, t = vn, t + dt
        if hit is not None and t > max(hit * 1.25, 5 * tau) and t > tend * 0.2:
            break
    return dict(t=hit, E=E, v=v)


def inrush(dV, Rl, L, C):
    if dV <= 0:
        return 0.0
    a, w0 = Rl / (2 * L), 1 / math.sqrt(L * C)
    if a < w0:
        wd = math.sqrt(w0 * w0 - a * a)
        tp = math.atan(wd / a) / wd
        return dV / (wd * L) * math.exp(-a * tp) * math.sin(wd * tp)
    q = math.sqrt(a * a - w0 * w0)
    s1, s2 = -a + q, -a - q
    if abs(s1 - s2) < 1e-9:
        return dV / L / (a * math.e)
    tp = math.log(s2 / s1) / (s1 - s2)
    return dV / (L * (s1 - s2)) * (math.exp(s1 * tp) - math.exp(s2 * tp))


def eval_r(p, R):
    C = p["cap"] * 1e-6
    Cw, Rl = C * (1 + p["ctol"] / 100), p["rleak"] * 1e3
    acc, thr = p["acc"] / 100, p["thr"] / 100
    Rw, Rlo = R * (1 + p["rtol"] / 100), R * (1 - p["rtol"] / 100)
    tend, top = max(8 * Rw * Cw, p["tmax"] * 3), min(0.999, thr + acc)
    nom = sim(p["vmax"], R, C, Rl, p["pcpl"], p["von"], thr * p["vmax"], tend)
    slow = [sim(v, Rw, Cw, Rl, p["pcpl"], p["von"], top * v, tend) for v in (p["vmin"], p["vmax"])]
    hot = sim(p["vmax"], Rlo, Cw, Rl, p["pcpl"], p["von"], top * p["vmax"], tend)
    stall = any(s["t"] is None for s in slow)
    dV = p["vmax"] * max(0, 1 - thr + acc)
    return dict(R=R, stall=stall, t_worst=None if stall else max(s["t"] for s in slow), t_nom=nom["t"], E=hot["E"],
                ipk=p["vmax"] / Rlo, dv=dV, inrush=inrush(dV, p["rloop"] * 1e-3, p["lloop"] * 1e-6, Cw))


def compute(p):
    if p["mode"] == "manual":
        return eval_r(p, max(0.01, p["rman"]))
    rmin = p["vmax"] / p["ipre"] / (1 - p["rtol"] / 100)
    ok = [r for r in (round(m * 10.0**d, 3) for d in range(-1, 6) for m in E24) if r >= rmin]
    for R in reversed(ok):
        if R * p["cap"] * 1e-6 > p["tmax"]:  # one time constant already exceeds the limit
            continue
        e = eval_r(p, R)
        if not e["stall"] and e["t_worst"] <= p["tmax"]:
            return e
    return eval_r(p, ok[0] if ok else rmin)
