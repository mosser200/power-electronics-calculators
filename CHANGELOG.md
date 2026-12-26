# Changelog

All notable changes to `power-electronics-calculators` are documented in this file.

## [1.1.0] - 2026-12-26

### Fixed (from independent validation v1.0)
- **`snubber.py` (RC snubber resistor dissipation `P26`)**: Previously applied Nexperia AN11160 eq. 26 on a single switching edge (`fs/2 * (Cu*V^2 + L*I^2)`), underestimating full-cycle dissipation by **−58.2 % to −59.1 %** (−2.4×) compared to ngspice (0.1042 W vs 0.2492 W on the 20 V half-bridge benchmark; 2.161 W vs 5.28 W on the 400 V SiC leg). Updated to count both edges of the cycle (`fs * (Cu*V^2 + 0.5*C*V^2 + 0.5*L*I^2)`), reducing the gap to **0.0 % to +0.1 %**.
- **`power_factor.py` (PFC output voltage ripple `Vpp`)**: Previously computed `Iout / (2*pi*2*fl*Cu)` (TI eq. 60 amplitude) and reported it as peak-to-peak ripple, underestimating peak-to-peak ripple by **−50.0 %** (5.788 V vs 11.58 V on the 360 W / 270 µF benchmark). Updated to `Iout / (2*pi*fl*Cu)` (twice the 2f amplitude), reducing the gap to **0.0 %**.
- **`inductor.py` (gapped ferrite air gap `l_g (mm)`)**: Previously ignored fringing flux, underestimating the required air gap and yielding **−16.4 % to −33.7 %** error on inductance factor `A_L` versus TDK N87 gapped-core data (ETD 44/22/15 and ETD 49/25/16, 0.2–2.0 mm). Updated to solve `g = g0 * (1 + g/sqrt(Ae) * ln(max(0.62*le/g, 1)))` iteratively (McLyman fringing factor), reducing the gap to **−7.8 % to +0.9 %** from 0.5 to 2.0 mm.
- **`cold_plate.py` (laminar rectangular channel friction factor and Nusselt number)**: Previously treated rectangular laminar channels as infinite parallel plates (`f = 96/Re`, `Nu_inf = 5.385`), overestimating pressure drop by **+13.5 % to +69.0 %** (e.g., 3.111 kPa vs 1.841 kPa on 30 square 3×3 mm channels) and underestimating outlet wall ΔT by up to **−25.3 %**. Updated with the Shah and London aspect-ratio friction polynomial and an aspect-ratio laminar Nusselt fit (`n1 = 5.385 - 6.072*z + 5.852*z^2 - 2.481*z^3`), reducing pressure-drop error to **+0.1 % to +0.2 %** across all four laminar rectangular benchmarks.

### Added
- `validation/`: Full independent validation suite, ngspice circuits, finite-volume checks, raw CSV results, and 20-page PDF/Markdown report (`validation-1.0`).
- `tests/test_validation_fixes.py`: Four dedicated unit tests checking the corrected formulas against the validation v1.0 reference values.
- `data_center_battery.py` (22nd module, added on `main` since v1.0.0) and updated repository metadata to 22 modules.

## [1.0.0] - 2026-12-23

- Initial release with 21 Python reference modules, regression fixtures (`tests/data/`), `CITATION.cff`, and companion Zenodo technical notes.
