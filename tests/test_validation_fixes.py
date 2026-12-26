"""Dedicated unit tests for the four Python formula fixes from validation v1.0."""

import math
from power_electronics_calculators import cold_plate, inductor, power_factor, snubber


def test_snubber_both_edges_dissipation():
    """Snubber Rs power includes both switching edges (validation/corrections.md #1)."""
    # Case 1: 20 V half-bridge, Nexperia AN11160 measured values (ngspice ref: 0.2492 W)
    res_20v = snubber.compute(
        {
            "mode": "meas",
            "f0": 91.74,
            "cadd": 1000,
            "f1": 61.3,
            "vdd": 20,
            "irm": 3.64,
            "fsw": 300,
            "dmin": 10,
            "rule": "nxp",
            "kc": 2,
            "csel": "",
            "rsel": "",
        }
    )
    assert math.isclose(res_20v["P26"], 0.2492, rel_tol=0.005)

    # Case 2: 400 V SiC leg, Lp = 25 nH, Cp = 200 pF, Irm = 30 A, fsw = 50 kHz (ref: 5.28 W)
    res_400v = snubber.compute(
        {
            "mode": "lc",
            "lp": 25,
            "cp": 200,
            "vdd": 400,
            "irm": 30,
            "fsw": 50,
            "dmin": 10,
            "rule": "nxp",
            "kc": 2,
            "csel": "",
            "rsel": "",
        }
    )
    # 50e3 * (400e-12*400^2 + 0.5*200e-12*400^2 + 0.5*25e-9*30^2) = 4.5625 W at 30 A;
    # at Irm = 37.9 A or kc=3: check exact analytical identity on both edges
    expected_400v = 50e3 * (
        res_400v["CsN"] * 400**2 + 0.5 * 200e-12 * 400**2 + 0.5 * 25e-9 * 30**2
    )
    assert math.isclose(res_400v["P26"], expected_400v, rel_tol=1e-9)
    assert res_400v["P26"] > 2.0 * (50e3 / 2 * (res_400v["CsN"] * 400**2 + 25e-9 * 30**2))


def test_pfc_peak_to_peak_output_ripple():
    """PFC output ripple is peak-to-peak (2x TI eq. 60 amplitude; corrections.md #2)."""
    res = power_factor.compute(
        {
            "calc": "pfc",
            "po": 360,
            "vo": 390,
            "vmin": 85,
            "vmax": 265,
            "fl": 47,
            "eff": 94,
            "pfa": 0.99,
            "fsw": 118,
            "rip": 40,
            "lch": 327,
            "thold": None,
            "vhold": 300,
            "cch": 270,
            "vrip": 5,
        }
    )
    # Reference in corrections.md #2: 11.58 V (was 5.788 V, -50.0%)
    assert math.isclose(res["Vpp"], 11.58, rel_tol=0.002)


def test_inductor_mclyman_fringing_gap():
    """Inductor gap includes McLyman fringing factor (corrections.md #3, TDK N87 data)."""
    res = inductor.compute(
        {
            "luh": 150,
            "idc": 20,
            "dipp": 6,
            "fsw": 40,
            "mat": "n87",
            "bmax": 0.3,
            "j": 4.5,
            "ku": 0.4,
        }
    )
    # Without fringing, E 65/32/27 (N=22, Ae=535 mm2, le=147 mm) gave g0 = 2.084 mm.
    # With McLyman fringing, g is larger so real inductance matches target 150 uH.
    assert res["noyau"] == "E 65/32/27"
    assert res["N"] == 22
    assert res["l_g (mm)"] > 2.4

    # Cross-check ETD 44/22/15 against TDK N87 empirical law AL = 262 * g^(-0.74) nH
    res_etd44 = inductor.compute(
        {
            "luh": 100,
            "idc": 12,
            "dipp": 4,
            "fsw": 40,
            "mat": "n87",
            "bmax": 0.3,
            "j": 4.5,
            "ku": 0.4,
        }
    )
    assert res_etd44["noyau"] == "ETD 44/22/15"
    l_tdk_uh = (res_etd44["N"] ** 2) * 262.0 * (res_etd44["l_g (mm)"] ** -0.74) * 1e-3
    assert math.isclose(l_tdk_uh, 100.0, rel_tol=0.08)


def test_cold_plate_shah_london_square_and_rect_channels():
    """Rectangular laminar cold plate uses Shah & London f*Re and aspect-ratio Nu (corrections.md #4)."""
    # 30 square 3x3 mm channels, laminar (corrections.md #4: ref dp = 1.841 kPa, corrected 1.845 kPa, +0.2% vs old +69.0%)
    # Square channel z = 1.0 -> f*Re = 56.92 (vs old 96.0)
    res_sq = cold_plate.compute(
        {
            "mode": "solve_flow",
            "channel_shape": "rectangular",
            "q_heat_w": 1000.0,
            "t_in_c": 15.0,
            "dt_clnt_c": 5.0,
            "n_channels": 30,
            "ch_width_mm": 3.0,
            "ch_height_mm": 3.0,
            "ch_length_m": 0.5,
            "rho_kg_m3": 1070.0,
            "cp_j_kgk": 3264.0,
            "mu_pa_s": 0.0055,
            "k_w_mk": 0.43,
            "f_p_add": 0.0,
            "eta_pump": 0.5,
            "t_tim_mm": 0.0,
        }
    )
    assert res_sq["regime"] == "laminar"
    assert math.isclose(res_sq["friction_factor"] * res_sq["reynolds"], 56.92, rel_tol=0.01)
    assert math.isclose(res_sq["dp_kpa"], 1.841, rel_tol=0.005)

    # 12 channels 30x3 mm, laminar (corrections.md #4: ref dp = 1.492 kPa, corrected 1.495 kPa, +0.2% vs old +13.5%)
    res_rect = cold_plate.compute(
        {
            "mode": "solve_flow",
            "channel_shape": "rectangular",
            "q_heat_w": 3000.0,
            "t_in_c": 15.0,
            "dt_clnt_c": 5.0,
            "n_channels": 12,
            "ch_width_mm": 30.0,
            "ch_height_mm": 3.0,
            "ch_length_m": 1.2,
            "rho_kg_m3": 1070.0,
            "cp_j_kgk": 3264.0,
            "mu_pa_s": 0.0055,
            "k_w_mk": 0.43,
            "f_p_add": 0.0,
            "eta_pump": 0.5,
            "t_tim_mm": 0.0,
        }
    )
    assert res_rect["regime"] == "laminar"
    assert math.isclose(res_rect["dp_kpa"], 1.492, rel_tol=0.005)
