"""Inverter size from the running load, the starting load and the headroom."""


def compute(x):
    p, k = x["run_w"], 1 + x["margin_pct"] / 100
    start, eta = p + x["extra_w"], x["efficiency_pct"] / 100
    run_va, start_va = p / x["run_pf"], start / x["start_pf"]
    return dict(run_va=run_va, start_w=start, start_va=start_va, continuous_w=p * k, continuous_va=run_va * k,
                peak_w=start * k, peak_va=max(run_va, start_va) * k, run_dc_w=p / eta, start_dc_w=start / eta,
                run_a=p / eta / x["voltage_v"], start_a=start / eta / x["voltage_v"], loss_w=p * (1 / eta - 1))
