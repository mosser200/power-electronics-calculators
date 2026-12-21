"""Independent cross-check. Sources are listed with the corresponding calculator."""

VOL = {"nc": (500, 800), "200": (150, 250), "500": (80, 150), "1000": (50, 80)}


def solve(p):
    P, N, Ta, Tj, rjc = p["P"], p["N"], p["Ta"], p["Tjmax"], p["rjc"]
    rcs = (
        p["rcs"]
        if p.get("rcs") is not None
        else p["t_mm"] * 1e-3 / (p["k"] * p["A_mm2"] * 1e-6)
    )
    rsa_req = (Tj - Ta - P * (rjc + rcs)) / (N * P)
    vmin, vmax = VOL[p.get("air", "nc")]
    out = dict(
        rcs=rcs,
        rsa_req=rsa_req,
        rise_req=N * P * rsa_req,
        vol=(vmin / rsa_req, vmax / rsa_req) if rsa_req > 0 else None,
    )
    rsa = p.get("rsa")
    if rsa is not None:
        Ts = Ta + N * P * rsa
        Tc = Ts + P * rcs
        Tjj = Tc + P * rjc
        rja = rjc + rcs + N * rsa
        out.update(
            Ts=Ts,
            Tc=Tc,
            Tj=Tjj,
            margin=Tj - Tjj,
            rja_eff=rja,
            Pmax=(Tj - Ta) / rja,
            derating_mW=1000 / rja,
        )
    return out


compute = solve
