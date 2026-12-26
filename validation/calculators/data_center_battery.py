"""Data center backup battery and optional load-smoothing sizing.

Sizes identical battery containers from critical site load, backup duration,
end-of-life usable window, maximum DC discharge rate and per-container AC
converter rating using exact rational arithmetic before rounding up.
Optional rectangular load-smoothing check estimates annual throughput,
equivalent full cycles and round-trip recharge losses on the same fleet.

Sources:
- DOE / LBNL, Designing and Managing Data Centers for Resilience (2019), slide 21
- Sungrow, ST5015kWh-2500kW-2h / ST5015kWh-1250kW-4h datasheet V3, p. 2
- Power Stabilization for AI Training Datacenters (arXiv:2508.14318), §§II-C, IV-B
- MIT Electric Vehicle Team, A Guide to Understanding Battery Specifications, p. 1
Method and input conventions: https://yasser-engineering.com/tools/data-center-battery-calculator/
"""

from fractions import Fraction
import math
import re

BOUNDS = {
    "it_mw": ("0.001", 10000),
    "pue": (1, 10),
    "other_mw": (0, 10000),
    "critical_pct": ("0.1", 100),
    "minutes": ("0.001", 10080),
    "efficiency_pct": (1, 100),
    "dod_pct": ("0.1", 100),
    "soh_pct": (1, 100),
    "c_max": ("0.01", 100),
    "block_mwh": ("0.001", 1000),
    "block_mw": ("0.001", 1000),
    "swing_mw": ("0.0001", 10000),
    "period_s": ("0.001", 3600),
    "hours_year": ("0.001", 8760),
}

MODES = ("pue", "aux")
SMOOTHING_CHOICES = ("on", "off")
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")


def _reject(errors):
    return {
        "ok": False,
        "errors": errors,
        "error": next(iter(errors.values())),
        "outputs": {},
    }


def _parse_decimal(value):
    """Parse an int, finite float, or decimal string (dot or comma, <= 12 digits)."""
    if isinstance(value, bool) or value is None:
        raise ValueError("Not a decimal number.")
    if isinstance(value, int):
        raw = str(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite float.")
        raw = str(value)
        if "e" in raw.lower():
            raw = f"{value:.12f}".rstrip("0").rstrip(".") or "0"
    elif isinstance(value, str):
        raw = value.strip().replace(",", ".")
    else:
        raise ValueError("Unsupported type.")
    if not DECIMAL.fullmatch(raw) or len(re.sub(r"[^0-9]", "", raw)) > 12:
        raise ValueError("Invalid decimal format.")
    return Fraction(raw)


def compute(inputs):
    """Compute backup battery container count and optional load-smoothing duty.

    Returns an envelope ``{"ok": bool, "outputs": dict, "errors": dict}``.
    Controls hidden by ``mode`` or ``smoothing`` are ignored.
    """
    if not isinstance(inputs, dict):
        return _reject({"form": "Expected a mapping."})

    errors = {}
    parsed = {}

    mode = inputs.get("mode")
    if mode not in MODES:
        errors["mode"] = "Select 'pue' or 'aux'."

    smoothing = inputs.get("smoothing")
    if smoothing not in SMOOTHING_CHOICES:
        errors["smoothing"] = "Select 'on' or 'off'."

    for key, (low, high) in BOUNDS.items():
        if key in ("swing_mw", "period_s", "hours_year") and smoothing != "on":
            continue
        if key == "other_mw" and mode != "aux":
            continue
        if key == "pue" and mode != "pue":
            continue
        try:
            val = _parse_decimal(inputs.get(key))
        except ValueError:
            errors[key] = "Enter a decimal number (up to 12 digits)."
            continue
        if not Fraction(low) <= val <= high:
            errors[key] = f"Enter a number from {low} to {high}."
            continue
        parsed[key] = val

    if not errors.keys() & {"it_mw", "mode", "pue", "other_mw"}:
        site = (
            parsed["it_mw"] * parsed["pue"]
            if mode == "pue"
            else parsed["it_mw"] + parsed["other_mw"]
        )
        if "swing_mw" not in errors and parsed.get("swing_mw", 0) > site:
            errors["swing_mw"] = "Swing exceeds site load."

    if errors:
        return _reject(errors)

    # Exact container ratios before rounding up (equations F1-F7).
    backup_ac = site * parsed["critical_pct"] / 100
    eta = parsed["efficiency_pct"] / 100
    dc_power = backup_ac / eta
    duration_h = parsed["minutes"] / 60
    soh = parsed["soh_pct"] / 100
    usable_window = (parsed["dod_pct"] / 100) * soh
    block_mwh = parsed["block_mwh"]
    block_mw = parsed["block_mw"]
    c_max = parsed["c_max"]

    ratios = {
        "energy": (dc_power * duration_h) / (block_mwh * usable_window),
        "rate": dc_power / (block_mwh * c_max),
        "pcs": backup_ac / block_mw,
    }
    peak_ratio = max(ratios.values())
    containers = math.ceil(peak_ratio)
    installed_mwh = containers * block_mwh
    available_mw = min(containers * block_mw, installed_mwh * c_max * eta)

    outputs = {
        "site_mw": site,
        "backup_mw": backup_ac,
        "dc_mw": dc_power,
        "useful_mwh": backup_ac * duration_h,
        "energy_floor_mwh": ratios["energy"] * block_mwh,
        "rate_floor_mwh": ratios["rate"] * block_mwh,
        "pcs_floor_mwh": ratios["pcs"] * block_mwh,
        "minimum_mwh": peak_ratio * block_mwh,
        "binding": "+".join(k for k, v in ratios.items() if v == peak_ratio),
        "containers": containers,
        "installed_mwh": installed_mwh,
        "available_mw": available_mw,
        "actual_c": dc_power / installed_mwh,
        "eol_rate_h_inv": dc_power / (installed_mwh * soh),
        "pulse_kwh": None,
        "periods_year": None,
        "exchanged_mwh_year": None,
        "discharged_mwh_year": None,
        "efc_year": None,
        "makeup_mwh_year": None,
        "smoothing_check": None,
    }

    # Optional rectangular load-smoothing service (equations F8-F10).
    if smoothing == "on":
        swing = parsed["swing_mw"]
        period = parsed["period_s"]
        hours = parsed["hours_year"]
        pulse_mwh = swing * period / 7200
        periods_year = hours * 3600 / period
        discharged_mwh_year = periods_year * pulse_mwh
        failed = []
        if swing > available_mw:
            failed.append("power")
        if pulse_mwh > installed_mwh * usable_window * eta:
            failed.append("energy")
        outputs.update(
            pulse_kwh=pulse_mwh * 1000,
            periods_year=periods_year,
            exchanged_mwh_year=2 * discharged_mwh_year,
            discharged_mwh_year=discharged_mwh_year,
            efc_year=discharged_mwh_year / (eta * installed_mwh),
            makeup_mwh_year=discharged_mwh_year * (1 / (eta * eta) - 1),
            smoothing_check="+".join(failed) or "within",
        )

    return {
        "ok": True,
        "errors": {},
        "outputs": {
            k: float(v) if isinstance(v, Fraction) else v
            for k, v in outputs.items()
        },
    }
