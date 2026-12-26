"""Cold plate flow, heat transfer and pressure loss.

Q = ṁ cp ΔT. Evaluate hydraulic diameter and Reynolds number before computing pressure drop.
Source: Argonne ANL/CSE-22/1, §§8.3–8.4.
Method and input conventions: https://yasser-engineering.com/tools/battery-cold-plate-calculator/
"""

from __future__ import annotations

import math
from typing import Any


def _require_finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite number.")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be a finite number.")
    return fval


def _require_range(val: Any, name: str, lo: float, hi: float) -> float:
    fval = _require_finite(val, name)
    if fval < lo or fval > hi:
        raise ValueError(f"{name} must be between {lo} and {hi}.")
    return fval


def _require_int_range(val: Any, name: str, lo: int, hi: int) -> int:
    fval = _require_finite(val, name)
    if fval != math.floor(fval):
        raise ValueError(f"{name} must be an integer.")
    ival = int(fval)
    if ival < lo or ival > hi:
        raise ValueError(f"{name} must be between {lo} and {hi}.")
    return ival


def compute(inputs: dict[str, Any]) -> dict[str, Any]:
    """Compute thermal and hydraulic performance of a liquid cold plate."""
    if not isinstance(inputs, dict):
        raise ValueError("inputs must be a dictionary.")

    mode = inputs.get("mode", "solve_flow")
    if mode not in ("solve_flow", "solve_dt"):
        raise ValueError("mode must be 'solve_flow' or 'solve_dt'.")

    shape = inputs.get("channel_shape", "rectangular")
    if shape not in ("rectangular", "circular"):
        raise ValueError("channel_shape must be 'rectangular' or 'circular'.")

    q_heat_w = _require_range(inputs.get("q_heat_w"), "Heat load Q (W)", 0.1, 500000.0)
    t_in_c = _require_range(
        inputs.get("t_in_c", 15.0), "Coolant inlet temperature T_in (C)", -40.0, 120.0
    )
    n_channels = _require_int_range(
        inputs.get("n_channels", 1), "Number of parallel channels", 1, 500
    )
    ch_width_mm = _require_range(
        inputs.get("ch_width_mm"), "Channel width / diameter (mm)", 0.2, 1000.0
    )
    ch_length_m = _require_range(
        inputs.get("ch_length_m"), "Channel length (m)", 0.02, 50.0
    )

    # Defaults: BatPaC v5.0 50/50 EG/W (pp. 94, 97)
    rho = _require_range(
        inputs.get("rho_kg_m3", 1070.0), "Coolant density rho (kg/m3)", 0.1, 20000.0
    )
    cp = _require_range(
        inputs.get("cp_j_kgk", 3264.0),
        "Coolant specific heat cp (J/kg-K)",
        100.0,
        10000.0,
    )
    mu = _require_range(
        inputs.get("mu_pa_s", 0.0055), "Coolant dynamic viscosity mu (Pa-s)", 1e-6, 1.0
    )
    k_fluid = _require_range(
        inputs.get("k_w_mk", 0.43), "Coolant thermal conductivity k (W/m-K)", 0.01, 50.0
    )

    f_p_add = _require_range(
        inputs.get("f_p_add", 2.0), "Additional pressure drop factor f_P,add", 0.0, 20.0
    )
    eta_pump = _require_range(
        inputs.get("eta_pump", 0.5), "Pump efficiency eta_p", 0.05, 1.0
    )
    t_tim_mm = _require_range(
        inputs.get("t_tim_mm", 0.0), "TIM thickness (mm)", 0.0, 20.0
    )
    k_tim = _require_range(
        inputs.get("k_tim_w_mk", 2.0), "TIM thermal conductivity (W/m-K)", 0.1, 50.0
    )

    # F2: Channel geometry & hydraulic diameter
    w_m = ch_width_mm * 1e-3
    if shape == "circular":
        d_h = w_m
        a_c = math.pi * (d_h**2) / 4.0
        a_conv = n_channels * math.pi * d_h * ch_length_m
    else:
        ch_height_mm = _require_range(
            inputs.get("ch_height_mm"), "Channel height (mm)", 0.2, 1000.0
        )
        h_m = ch_height_mm * 1e-3
        a_c = w_m * h_m
        d_h = (2.0 * w_m * h_m) / (w_m + h_m)
        a_conv = n_channels * w_m * ch_length_m

    # F1: Coolant energy balance
    if mode == "solve_flow":
        dt_clnt_c = _require_range(
            inputs.get("dt_clnt_c"), "Allowable coolant rise dT_clnt (C)", 0.1, 80.0
        )
        m_dot = q_heat_w / (cp * dt_clnt_c)
        v_dot = m_dot / rho
        flow_lpm = v_dot * 60000.0
    else:
        flow_lpm = _require_range(
            inputs.get("flow_lpm"), "Total coolant flow rate (L/min)", 0.001, 10000.0
        )
        v_dot = flow_lpm / 60000.0
        m_dot = rho * v_dot
        dt_clnt_c = q_heat_w / (m_dot * cp)

    # F2 & F3: Velocity, Re, Pr
    u_av = v_dot / (n_channels * a_c)
    re = (rho * u_av * d_h) / mu
    pr = (cp * mu) / k_fluid

    warnings: list[str] = []

    # F4 & F6: Friction factor & Nusselt number
    if re < 2300.0:
        regime = "laminar"
        if shape == "circular":
            nu = 4.364  # MIT AHTT Eq. 7.22
            f_darcy = 64.0 / re  # MIT AHTT Fig. 7.6
        else:
            gz_bp = 2.0 * re * pr * (d_h / ch_length_m)  # BatPaC Eq. 8.22
            n_exp = 3.592
            z = min(w_m / h_m, h_m / w_m)
            n1 = 5.385 - 6.072 * z + 5.852 * (z**2) - 2.481 * (z**3)
            nu = ((n1**n_exp) + ((2.255 * (gz_bp ** (1.0 / 3.0))) ** n_exp)) ** (
                1.0 / n_exp
            )  # Rectangular laminar entrance/developed fit (one broad wall heated)
            f_darcy = (
                96.0
                * (
                    1.0
                    - 1.3553 * z
                    + 1.9467 * (z**2)
                    - 1.7012 * (z**3)
                    + 0.9564 * (z**4)
                    - 0.2537 * (z**5)
                )
                / re
            )  # Shah and London rectangular laminar friction factor
    else:
        regime = "turbulent"
        # MIT AHTT Eq. 7.42 (Filonenko) & Eq. 7.41 (Gnielinski)
        f_darcy = 1.0 / ((1.82 * math.log10(re) - 1.64) ** 2)
        nu = ((f_darcy / 8.0) * (re - 1000.0) * pr) / (
            1.0 + 12.7 * math.sqrt(f_darcy / 8.0) * ((pr ** (2.0 / 3.0)) - 1.0)
        )
        if re <= 4000.0:
            warnings.append(
                "Flow is in the laminar-to-turbulent transition zone (2300 <= Re <= 4000); friction and Nusselt uncertainty is higher."
            )
        if re > 5e6 or pr < 0.6 or pr > 1e5:
            warnings.append(
                "Reynolds or Prandtl number is outside Gnielinski's stated validity range (2300 <= Re <= 5e6, 0.6 <= Pr <= 1e5)."
            )

    h_conv = (nu * k_fluid) / d_h  # BatPaC Eq. 8.20

    # F5: Wall-to-fluid & TIM temperature drops
    dt_w2f_c = q_heat_w / (h_conv * a_conv)  # BatPaC Eq. 8.19
    dt_tim_c = (
        (q_heat_w * (t_tim_mm * 1e-3)) / (k_tim * a_conv) if t_tim_mm > 0.0 else 0.0
    )
    t_out_c = t_in_c + dt_clnt_c
    t_wall_max_c = t_out_c + dt_w2f_c
    t_cell_base_c = t_wall_max_c + dt_tim_c

    # F6: Pressure drop & pumping power
    dp_pa = f_darcy * (ch_length_m / d_h) * (0.5 * rho * (u_av**2)) * (1.0 + f_p_add)
    dp_kpa = dp_pa / 1e3
    p_hyd_w = v_dot * dp_pa
    p_pump_w = p_hyd_w / eta_pump

    if dp_kpa > 50.0:
        warnings.append(
            "Total pressure drop exceeds 50 kPa; consider wider/taller channels or more parallel branches."
        )
    if u_av > 2.5:
        warnings.append(
            "Mean channel velocity exceeds 2.5 m/s; check erosion/corrosion limits for aluminum cold plates."
        )
    if t_cell_base_c > 45.0:
        warnings.append(
            "Estimated peak cell-base temperature exceeds 45 C; verify thermal limits for lithium-ion cycle life."
        )

    return {
        "mode": mode,
        "channel_shape": shape,
        "d_h_mm": round(d_h * 1e3, 3),
        "flow_lpm": round(flow_lpm, 5),
        "m_dot_kg_s": round(m_dot, 5),
        "velocity_m_s": round(u_av, 4),
        "reynolds": round(re, 1),
        "prandtl": round(pr, 3),
        "regime": regime,
        "friction_factor": round(f_darcy, 5),
        "nusselt": round(nu, 3),
        "h_w_m2k": round(h_conv, 2),
        "dt_clnt_c": round(dt_clnt_c, 2),
        "dt_w2f_c": round(dt_w2f_c, 2),
        "dt_tim_c": round(dt_tim_c, 2),
        "t_out_c": round(t_out_c, 2),
        "t_wall_max_c": round(t_wall_max_c, 2),
        "t_cell_base_c": round(t_cell_base_c, 2),
        "dp_kpa": round(dp_kpa, 3),
        "p_hyd_w": round(p_hyd_w, 3),
        "p_pump_w": round(p_pump_w, 3),
        "warnings": warnings,
    }
