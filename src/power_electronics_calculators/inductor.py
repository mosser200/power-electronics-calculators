"""Core area, turns, gap and copper loss.

W = L Ipk²/2 and Pcu = Irms² R. Uses effective core dimensions.
Source: McLyman, Transformer and Inductor Design Handbook, ch. 8.
Method and input conventions: https://yasser-engineering.com/tools/inductor-design-calculator/
"""

import math

SQ3 = math.sqrt(3)
MU0 = 4e-7 * math.pi

# Table TDK vérifiée (fiches officielles 10/22 et 10/24) : Ae, Amin, le, AL N87, AN, lN
CORES = [
    ("ETD 29/16/10", 76.0, 71.0, 70.4, 2200, 97.0, 52.8),
    ("ETD 34/17/11", 97.1, 91.6, 78.6, 2600, 122.0, 60.5),
    ("ETD 39/20/13", 125.0, 123.0, 92.2, 2700, 178.0, 69.0),
    ("ETD 44/22/15", 173.0, 172.0, 103.0, 3500, 210.0, 77.7),
    ("ETD 49/25/16", 211.0, 209.0, 114.0, 3800, 269.4, 86.0),
    ("ETD 54/28/19", 280.0, 280.0, 127.0, 4450, 315.6, 96.0),
    ("E 55/28/21", 354.0, 351.0, 124.0, 6400, 280.0, 113.0),
    ("ETD 59/31/22", 368.0, 368.0, 139.0, 5300, 365.6, 106.1),
    ("E 65/32/27", 535.0, 529.0, 147.0, 7900, 426.0, 188.0),
]


def compute(p):
    r = {}
    L = p["luh"] * 1e-6
    Ipk = p["idc"] + p["dipp"] / 2
    Irms = math.sqrt(p["idc"] ** 2 + p["dipp"] ** 2 / 12)
    W = 0.5 * L * Ipk * Ipk
    Jcm = p["j"] * 100  # A/cm²
    Ap = 2 * W * 1e4 / (p["bmax"] * Jcm * p["ku"])  # cm⁴ (McLyman)
    r["I_pk (A)"] = Ipk
    r["E (mJ)"] = W * 1e3
    r["A_p (cm⁴)"] = Ap
    if p["mat"] != "n87":
        return r
    Acu = Irms / p["j"]
    chosen = None
    for name, Ae, Amin, le, AL, AN, lN in CORES:
        N = max(
            1,
            math.ceil(L * Ipk / (p["bmax"] * Ae * 1e-6) - 1e-12),
            math.ceil(math.sqrt(L / (AL * 1e-9)) - 1e-12),
        )
        ku_act = N * Acu / AN
        if Ae * AN * 1e-4 >= Ap and ku_act <= p["ku"]:
            chosen = (name, Ae, le, AL, AN, lN, N)
            break
    if not chosen:
        r["noyau"] = "aucun (hors table)"
        return r
    name, Ae, le, AL, AN, lN, N = chosen
    # entrefer, forme McLyman en cm : 0,4π·N²·Ac·1e-8/L − MPL/µm, µm = AL·le/(µ0·Ae)
    mu_m = AL * 1e-9 * le * 1e-3 / (MU0 * Ae * 1e-6)
    lg_cm = 0.4 * math.pi * N * N * (Ae / 100) * 1e-8 / L - (le / 10) / mu_m
    rho85 = 1.7241e-8 * (1 + 0.00393 * 65)
    R = rho85 * N * lN * 1e-3 / (Acu * 1e-6)
    r["noyau"] = name
    r["N"] = N
    g0 = max(0.0, lg_cm * 10)
    g = g0
    for _ in range(60):
        g = (
            g0 * (1 + g / math.sqrt(Ae) * math.log(max(0.62 * le / g, 1)))
            if g0
            else 0.0
        )
    r["l_g (mm)"] = g
    r["A_cu (mm²)"] = Acu
    r["P_cu (W)"] = Irms * Irms * R
    return r
