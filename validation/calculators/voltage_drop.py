"""DC voltage drop. IEC 60228 class 2 maximum resistance at 20 °C, linear temperature correction."""
SIZES = [[0.5,36,None],[0.75,24.5,None],[1,18.1,None],[1.5,12.1,None],[2.5,7.41,None],[4,4.61,None],[6,3.08,None],
 [10,1.83,None],[16,1.15,1.91],[25,.727,1.2],[35,.524,.868],[50,.387,.641],[70,.268,.443],[95,.193,.32],[120,.153,.253],
 [150,.124,.206],[185,.0991,.164],[240,.0754,.125],[300,.0601,.1],[400,.047,.0778],[500,.0366,.0605],[630,.0283,.0469]]


def compute(x):
    k = 1 if x["material"] == "cu" else 2
    factor = 1 + (0.00393 if k == 1 else 0.00403) * (x["temp_c"] - 20)
    loop = x["length_m"] * (1 if x["length_type"] == "loop" else 2)
    table = [r for r in SIZES if r[k] is not None]
    r20 = x["r20_ohm_km"] if x["mode"] == "custom" else next(r[k] for r in table if r[0] == x["area_mm2"])
    ohm = r20 * factor * loop / 1000
    i, v = x["current_a"], x["voltage_v"]
    lim = v * x["limit_pct"] / 100
    best = next((r for r in table if r[k] * factor * loop / 1000 * i <= lim * (1 + 1e-12)), None)
    return dict(loop_m=loop, factor=factor, r20_ohm_km=r20, loop_ohm=ohm, drop_v=i * ohm, drop_pct=i * ohm / v * 100,
                loss_w=i * i * ohm, load_v=v - i * ohm, limit_v=lim, min_mm2=best[0] if best else None,
                max_loop_m=1000 * lim / (r20 * factor * i))
