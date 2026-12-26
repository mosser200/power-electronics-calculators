"""Heat generation, cold plate, heatsink and balancing calculators against step-by-step or finite-volume solutions."""
import math
import numpy as np
from scipy.sparse import diags, kron, identity, csr_matrix
from scipy.sparse.linalg import splu, spsolve
from calculators import battery_heat, cold_plate, heatsink, cell_balancing, battery_pack
from lib.common import Sheet
from lib.spice import run


# ---------------------------------------------------------------- heat generation
H = dict(cap=3.0, mass=84.5, cp=1127, r25=28.6, tr=25, acell=63.7, cur=1, dur=60, soc0=100, ta=25, tmax=60, h=0)
ENT = "0,-0.35\n20,-0.30\n40,0.10\n60,0.05\n80,-0.05\n100,-0.02"
HEAT = [
    ("26650 cell, 3 Ah, 1C, no cooling", "normal", H, {}),
    ("same cell, 2C, 10 W/m2K, R(T)", "normal", dict(H, cur=2, dur=28, h=10, t2=45, r2=18), {}),
    ("same cell, 1C with entropy table", "normal", dict(H, ent=ENT, h=5), {}),
    ("100 Ah prismatic, 28 mm, one cooled face", "limit", dict(H, cap=100, mass=2000, cp=1000, r25=.8, acell=520, cur=1, dur=58, h=300), {"slab": (.028, .8)}),
    ("same small cell, resistance x 2.5 below 20 % SOC", "limit", dict(H, cur=2, dur=29), {"knee": 2.5}),
]


def lumped(c, knee=1.0, dt=.05):
    """Explicit march of m cp dT/dt = I2 R(T, SOC) - I T dU/dT - h A (T - Ta)."""
    s = dict(battery_heat.BASE, **c)
    tab = np.array([[float(x) for x in l.split(",")] for l in s["ent"].split("\n")]) if s["ent"] else None
    I, C, hA = s["cur"] * s["cap"], s["mass"] * 1e-3 * s["cp"], s["h"] * s["acell"] * 1e-4
    B = math.log(s["r2"] / s["r25"]) / (1 / (s["t2"] + 273.15) - 1 / (s["tr"] + 273.15)) if s["t2"] != "" else 0
    T = Ta = s["ta"] + 273.15
    soc, E, peak = s["soc0"], 0.0, T
    for _ in range(int(round(s["dur"] * 60 / dt))):
        R = s["r25"] * 1e-3 * math.exp(B * (1 / T - 1 / (s["tr"] + 273.15)))
        if knee > 1 and soc < 20:
            R *= 1 + (knee - 1) * (20 - max(soc, 0)) / 20
        q = I * I * R - (I * T * np.interp(soc, tab[:, 0], tab[:, 1]) * 1e-3 if tab is not None else 0)
        T += dt * (q - hA * (T - Ta)) / C
        E += q * dt
        soc -= I * dt / 36 / s["cap"]
        peak = max(peak, T)
    return E, peak - Ta


def slab(c, L, k, n=60):
    """Same heat, but spread in a slab of thickness L cooled on one face: 1-D implicit conduction, hottest layer."""
    I, A = c["cur"] * c["cap"], c["acell"] * 1e-4
    rho_cp, q = c["mass"] * 1e-3 * c["cp"] / (A * L), I * I * c["r25"] * 1e-3 / (A * L)
    dx, dt, T = L / n, 2.0, np.zeros(n)
    a = k / dx**2
    M = np.zeros((n, n))
    for j in range(n):
        for m in (j - 1, j + 1):
            if 0 <= m < n:
                M[j, j] += a
                M[j, m] -= a
    M[0, 0] += 1 / (1 / c["h"] + dx / 2 / k) / dx
    S = np.linalg.inv(np.eye(n) * rho_cp / dt + M)
    for _ in range(int(c["dur"] * 60 / dt)):
        T = S @ (T * rho_cp / dt + q)
    return T.max()


def heat():
    s = Sheet("battery-heat-generation-calculator", "explicit time march at 0.05 s written separately, and 1-D conduction inside the cell")
    for name, zone, c, o in HEAT:
        r = battery_heat.compute(c)
        s.case(name, dict(c, **{k: str(v) for k, v in o.items()}), zone)
        E, dT = lumped(c, o.get("knee", 1))
        s.add("heat of the discharge", "J", r["chaleur_cycle_cellule_J"], E)
        if "slab" in o:
            dT = slab(c, *o["slab"])
        s.add("highest temperature above ambient", "K", r["T_max_C"] - c["ta"], dT, "hottest layer of the cell" if "slab" in o else "")
    return s.save()


# ---------------------------------------------------------------- cold plate
P = dict(mode="solve_flow", channel_shape="rectangular", q_heat_w=3000, t_in_c=15, dt_clnt_c=5, n_channels=12, ch_width_mm=30, ch_height_mm=3,
         ch_length_m=1.2, rho_kg_m3=1070, cp_j_kgk=3264, mu_pa_s=.0055, k_w_mk=.43, f_p_add=0, eta_pump=.5, t_tim_mm=0, k_tim_w_mk=2)
PLATE = [
    ("12 channels 30 x 3 mm, laminar", "normal", P),
    ("20 channels 10 x 1 mm, laminar", "normal", dict(P, n_channels=20, ch_width_mm=10, ch_height_mm=1, ch_length_m=.4, q_heat_w=1500, dt_clnt_c=8)),
    ("6 round tubes of 8 mm, laminar", "normal", dict(P, channel_shape="circular", n_channels=6, ch_width_mm=8, q_heat_w=800, ch_length_m=1)),
    ("30 square channels 3 x 3 mm, laminar", "limit", dict(P, n_channels=30, ch_width_mm=3, ch_height_mm=3, ch_length_m=.5, q_heat_w=1000)),
    ("8 channels 10 x 5 mm, laminar", "limit", dict(P, n_channels=8, ch_width_mm=10, ch_height_mm=5, ch_length_m=.8, q_heat_w=600)),
    ("water, turbulent, milled walls (50 um roughness)", "limit", dict(P, n_channels=2, ch_width_mm=12, ch_height_mm=6, ch_length_m=1.5, q_heat_w=4000,
        dt_clnt_c=5, rho_kg_m3=997, cp_j_kgk=4180, mu_pa_s=.00089, k_w_mk=.606)),
]


def duct(w, h, k, rho, cp, mu, u, L, q1, ny=48, nz=48, nx=160):
    """Laminar flow in a w x h duct heated by one broad wall (uniform wall temperature across the width at each section).
    Velocity from the Poisson equation, temperature marched along the channel. Returns f*Re and wall minus bulk at the outlet."""
    ny = min(200, max(ny, int(24 * w / h)))
    dy, dz = w / ny, h / nz
    # second difference with half a cell to the wall: end coefficient -3 for a wall at zero, -1 for no flux
    lap = lambda n, d, end: diags([np.ones(n - 1), np.r_[end, -2 * np.ones(n - 2), end], np.ones(n - 1)], [-1, 0, 1]) / d**2
    noslip = kron(lap(ny, dy, -3), identity(nz)) + kron(identity(ny), lap(nz, dz, -3))
    v = spsolve(csr_matrix(-noslip), np.ones(ny * nz)).reshape(ny, nz)
    dh = 2 * w * h / (w + h)
    f_re = 2 * dh**2 / v.mean()  # -dp/dx = f rho u2/(2 Dh), Re = rho u Dh/mu
    U = (v / v.mean() * u).ravel()
    adi = kron(lap(ny, dy, -1), identity(nz)) + kron(identity(ny), lap(nz, dz, -1))
    # heated wall at z = 0, temperature Tw uniform over the width, chosen at each step so that the flux is q1 (W per m of channel)
    bottom = np.zeros((ny, nz)); bottom[:, 0] = 1
    b = bottom.ravel()
    g = 2 * k / dz**2  # conductance of the half cell next to the wall, per volume
    x = L * (np.arange(nx + 1) / nx) ** 2  # finer near the inlet
    T = np.zeros(ny * nz)
    for i in range(nx):
        dx = x[i + 1] - x[i]
        m = rho * cp * U / dx
        lu = splu(csr_matrix(diags([m + g * b], [0]) - k * adi).tocsc())
        T0, T1 = lu.solve(m * T), lu.solve(g * b)
        flux = lambda t, tw: np.sum(g * b * (tw - t)) * dy * dz
        a0, a1 = flux(T0, 0), flux(T1, 1)
        tw = (q1 - a0) / a1
        T = T0 + tw * T1
    bulk = np.sum(T * U) / np.sum(U)
    return f_re, tw - bulk


def tube(d, k, rho, cp, u, L, q1, n=200, nx=400):
    """Round tube with uniform heat flux: radial finite volumes marched along the axis."""
    R, r = d / 2, (np.arange(n) + .5) * d / 2 / n
    dr, U = R / n, 2 * u * (1 - (r / R) ** 2)
    A = np.zeros((n, n))
    for j in range(n):
        for m, rf in ((j - 1, j * dr), (j + 1, (j + 1) * dr)):
            if 0 <= m < n:
                A[j, j] += k * rf / dr / (r[j] * dr)
                A[j, m] -= k * rf / dr / (r[j] * dr)
    s = np.zeros(n); s[-1] = q1 / (2 * math.pi * R) * R / (r[-1] * dr)
    x, T = L * (np.arange(nx + 1) / nx) ** 2, np.zeros(n)
    for i in range(nx):
        m = rho * cp * U / (x[i + 1] - x[i])
        T = np.linalg.solve(np.diag(m) + A, m * T + s)
    tw = T[-1] + q1 / (2 * math.pi * R) * dr / 2 / k
    return 64.0, tw - np.sum(T * U * r) / np.sum(U * r)


def plate():
    s = Sheet("battery-cold-plate-calculator", "finite-volume solution of the flow and heat equations in one channel")
    for name, zone, p in PLATE:
        r = cold_plate.compute(p)
        s.case(name, p, zone)
        w, L, u, n = p["ch_width_mm"] * 1e-3, p["ch_length_m"], p["q_heat_w"] / (p["cp_j_kgk"] * p["dt_clnt_c"]) / p["rho_kg_m3"], p["n_channels"]
        if p["channel_shape"] == "circular":
            u = u / n / (math.pi * w * w / 4)
            dh = w
            fre, dT = tube(w, p["k_w_mk"], p["rho_kg_m3"], p["cp_j_kgk"], u, L, p["q_heat_w"] / n / L)
        else:
            h = p["ch_height_mm"] * 1e-3
            u, dh = u / n / (w * h), 2 * w * h / (w + h)
        re = p["rho_kg_m3"] * u * dh / p["mu_pa_s"]
        if re < 2300 and p["channel_shape"] != "circular":
            fre, dT = duct(w, h, p["k_w_mk"], p["rho_kg_m3"], p["cp_j_kgk"], p["mu_pa_s"], u, L, p["q_heat_w"] / n / L)
        if re < 2300:
            f = fre / re
        else:  # Colebrook-White with the roughness of a milled channel, solved by iteration
            f, dT = .02, None
            for _ in range(60):
                f = (-2 * math.log10(50e-6 / dh / 3.7 + 2.51 / (re * math.sqrt(f)))) ** -2
        s.add("pressure drop in the channels", "kPa", r["dp_kpa"], f * L / dh * p["rho_kg_m3"] * u * u / 2 / 1e3, f"Re = {re:.0f}")
        if dT:
            s.add("wall above coolant at the outlet", "K", r["dt_w2f_c"], dT)
            s.add("coolant flow", "L/min", r["flow_lpm"], u * n * (math.pi * w * w / 4 if p["channel_shape"] == "circular" else w * h) * 6e4)
    return s.save()


# ---------------------------------------------------------------- heatsink
S0 = dict(tim_mode="direct", pd_w=4, n_dev=1, ta_c=50, tj_max_c=150, rth_jc=3, rth_cs=1.13, rvol_cm3=500, rth_sa_cand="")
SINK = [
    ("one TO-220, 4 W", "normal", S0, None),
    ("six SiC devices, 50 W each, 0.15 K/W sink", "normal", dict(S0, pd_w=50, n_dev=6, ta_c=45, tj_max_c=125, rth_jc=.27, rth_cs=.25, rth_sa_cand=.15), None),
    ("grease layer computed, two devices", "normal", dict(S0, tim_mode="calc", tim_t_mm=.1, tim_k=2, tim_a_mm2=200, pd_w=20, n_dev=2, ta_c=40, rth_jc=.8, rth_sa_cand=1.2), None),
    ("60 W on a 200 x 200 x 6 mm aluminium base, source 20 x 15 mm", "limit", dict(S0, pd_w=60, ta_c=40, rth_jc=.3, rth_cs=.2, rth_sa_cand=.5), (.2, .2, .006, .020, .015)),
    ("same on a 3 mm base", "limit", dict(S0, pd_w=60, ta_c=40, rth_jc=.3, rth_cs=.2, rth_sa_cand=.5), (.2, .2, .003, .020, .015)),
]


def spread(P, Rsa, g, k=200, n=60, nz=6):
    """Temperature under a small source on a finned base: 3-D conduction, uniform film on the finned side equivalent to Rsa."""
    a, b, t, sx, sy = g
    dx, dy, dz = a / 2 / n, b / 2 / n, t / nz  # one quarter by symmetry
    one = lambda m: diags([np.ones(m - 1), np.r_[-1, -2 * np.ones(m - 2), -1], np.ones(m - 1)], [-1, 0, 1])
    I = identity
    K = k * (dy * dz / dx * kron(kron(one(n), I(n)), I(nz)) + dx * dz / dy * kron(kron(I(n), one(n)), I(nz)) + dx * dy / dz * kron(kron(I(n), I(n)), one(nz)))
    film = np.zeros((n, n, nz)); film[:, :, -1] = dx * dy / (Rsa * a * b)
    X, Y = np.meshgrid((np.arange(n) + .5) * dx, (np.arange(n) + .5) * dy, indexing="ij")
    src = (X < sx / 2) & (Y < sy / 2)
    q = np.zeros((n, n, nz)); q[:, :, 0] = src * P / 4 / src.sum()
    T = spsolve(csr_matrix(diags([film.ravel()], [0]) - K), q.ravel()).reshape(n, n, nz)
    return T[:, :, 0][src].mean()


def sink():
    s = Sheet("heatsink-thermal-calculator", "thermal network in ngspice, and 3-D conduction in the base for concentrated sources")
    for i, (name, zone, p, geo) in enumerate(SINK, 1):
        o = heatsink.compute(p)["outputs"]
        s.case(name, dict(p, base=geo), zone)
        n, rsa = p["n_dev"], p["rth_sa_cand"] or o["rth_sa_req"]
        rcs = p["rth_cs"] if p["tim_mode"] == "direct" else p["tim_t_mm"] * 1e-3 / (p["tim_k"] * p["tim_a_mm2"] * 1e-6)
        if geo:
            tj = p["ta_c"] + spread(p["pd_w"], rsa, geo) + p["pd_w"] * (rcs + p["rth_jc"])
        else:
            net = [f"* {name}: 1 V = 1 K, 1 A = 1 W", f"Va amb 0 {p['ta_c']}", f"Rsa s amb {rsa}"]
            for k in range(n):
                net += [f"I{k} 0 j{k} {p['pd_w']}", f"Rjc{k} j{k} c{k} {p['rth_jc']}", f"Rcs{k} c{k} s {rcs}"]
            tj = float(run(f"heatsink/case{i}", "\n".join(net + [".op", ".end"]))["v(j0)"][0])
        s.add("junction above ambient", "K", o["tj_c"] - p["ta_c"], tj - p["ta_c"])
    return s.save()


# ---------------------------------------------------------------- balancing
B0 = dict(cap=5, gap=5, gu="pct", scen="high", ncell=16, vcell=4.2, top="int", rn=20, rcb=25, duty="", kmax=5, thic=66, act="ind", asrc="ent",
          idis=4.3, ichg=4, eta=90, twin=60, cpd=.5, sdu="pah", sd=120)
BAL = [
    ("5 Ah cell 5 % too high, internal switches", "normal", B0, "nmc", 0),
    ("100 Ah LFP cell 2 % too high, external 33 ohm", "normal", dict(B0, cap=100, gap=2, top="ext", rbal=33, rds=.5, vcell=3.32, ncell=16), "lfp", 0),
    ("one low cell out of 12, 3 %, two at once", "normal", dict(B0, cap=50, gap=3, scen="low", ncell=12, top="ext", rbal=20, rds=.2, kmax=2, vcell=4.0), "nmc", 0),
    ("5 Ah NMC cell 30 % too high", "limit", dict(B0, gap=30), "nmc", 0),
    ("two adjacent cells bled together, internal switches", "limit", B0, None, 2),
]


def bleed(c, chem):
    """March the state of charge of the high cell while the resistor follows its open-circuit voltage."""
    rt = 2 * c["rn"] + c["rcb"] if c["top"] == "int" else c["rbal"] + c["rds"]
    m = c["ncell"] - 1 if c["scen"] == "low" else 1
    rounds = math.ceil(m / min(c["kmax"], m))
    # start where the open-circuit voltage equals the voltage entered on the page
    soc = np.interp(c["vcell"], battery_pack.OCV[chem], battery_pack.SOC) if chem == "nmc" else 80.0
    end, t, dt, E = soc - c["gap"], 0.0, 5.0, 0.0
    while soc > end:
        v = battery_pack.ocv(chem, soc) if chem == "nmc" else c["vcell"] - 3.32 + battery_pack.ocv(chem, soc)
        soc -= v / rt * dt / 36 / c["cap"]
        E += v * v / rt * dt
        t += dt
    return t * rounds / 3600, E / 3600 * m


def balance():
    s = Sheet("cell-balancing-calculator", "time march of the bled cell along its voltage curve, and ngspice for neighbouring cells")
    for i, (name, zone, c, chem, adj) in enumerate(BAL, 1):
        r = cell_balancing.compute(c)
        s.case(name, c, zone)
        if chem:
            t, E = bleed(c, chem)
            s.add("time to close the gap", "h", r["tP"], t)
            s.add("energy burnt", "Wh", r["EP"], E)
        else:  # three cells, cell-input resistors shared by neighbours, two switches closed
            net = [f"* {name}"] + [f"V{k} c{k} {'c' + str(k - 1) if k > 1 else '0'} {c['vcell']}" for k in (1, 2, 3)]
            net += [f"R{k} {'c' + str(k) if k else '0'} a{k} {c['rn']}" for k in (0, 1, 2, 3)]
            net += [f"S1 a1 a0 on 0 SW", "S2 a2 a1 on 0 SW", "Von on 0 1", f".model SW SW(ron={c['rcb']} roff=1G vt=.5 vh=.1)", ".op", ".end"]
            d = run(f"balancing/case{i}", "\n".join(net))
            sw = float(d["v(a1)"][0] - d["v(a0)"][0]) / c["rcb"] * 1e3
            s.add("current in each switch", "mA", r["I"], sw)
            s.add("heat in each switch", "mW", r["Psw"] * 1e3, sw**2 * c["rcb"] * 1e-3)
    return s.save()


def check():
    return [heat(), plate(), sink(), balance()]


if __name__ == "__main__":
    for x in check():
        x.show()
