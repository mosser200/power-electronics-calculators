"""inductor-design-calculator against the gap data measured by the core maker (TDK).

TDK gives, for gapped N87 cores, the inductance factor AL = K1 * s^K2 (s in mm, AL in nH), fitted to measured cores.
K1, K2 at 25 C from the TDK sheets of each core (B66365, B66367, B66395, B66397)."""
import math
from calculators import inductor
from lib.common import Sheet

TDK = {"ETD 44/22/15": (262, -.74), "ETD 49/25/16": (314, -.741), "ETD 54/28/19": (393, -.779), "ETD 59/31/22": (508, -.708)}
B = dict(luh=150, idc=20, dipp=6, fsw=40, bmax=.3, j=4.5, ku=.4, tw=85, mat="n87")
CASES = [
    ("100 uH, 12 A", "normal", dict(B, luh=100, idc=12, dipp=4)),
    ("47 uH, 20 A", "normal", dict(B, luh=47, idc=20, dipp=8, j=5)),
    ("300 uH, 9 A", "normal", dict(B, luh=300, idc=9, dipp=3)),
    ("330 uH, 5 A, low flux density", "limit", dict(B, luh=330, idc=5, dipp=2, bmax=.15)),
    ("22 uH, 45 A, large gap", "limit", dict(B, luh=22, idc=45, dipp=12, j=6)),
]


def check():
    s = Sheet("inductor-design-calculator", "gapped-core data published by TDK for the same cores (N87)")
    for name, zone, p in CASES:
        r = inductor.compute(p)
        core, N, g = r.get("noyau"), r.get("N"), r.get("l_g (mm)")
        s.case(name, p, zone)
        if core not in TDK:
            print("no TDK data for", name, core, r)
            continue
        k1, k2 = TDK[core]
        L = N * N * k1 * g**k2 * 1e-3
        s.add("inductance obtained with the calculated gap", "uH", p["luh"], L, f"{core}, N = {N}, gap {g:.2f} mm")
        s.add("gap needed for the target inductance", "mm", g, (p["luh"] * 1e3 / N**2 / k1) ** (1 / k2))
        s.add("peak flux density", "T", p["luh"] * 1e-6 * r["I_pk (A)"] / (N * A(core)), L * 1e-6 * r["I_pk (A)"] / (N * A(core)))
    return s.save()


def A(core):
    return next(c[1] for c in inductor.CORES if c[0] == core) * 1e-6


if __name__ == "__main__":
    check().show()
