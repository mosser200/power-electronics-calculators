# Power electronics calculators

Reproduce a converter, battery or thermal design calculation locally across **22 Python modules**. Each module accepts a mapping through `compute(inputs)`. A matching fixture shows the field names, units and return values for a complete example.

## Install and run

Use Python 3.10 or later in a virtual environment. From the directory containing `pyproject.toml`, run

```sh
python -m pip install -e ".[test]"
python -m pytest -q
```

For example, the first C-rate case checks the current of a 100 Ah battery at 5C.

```python
from power_electronics_calculators import c_rate

result = c_rate.compute({"mode": "rate", "capacity_ah": 100, "rate_c": 5})
assert result["ok"]
assert result["outputs"]["current_a"] == 500
```

## Modules and references

The web links lead to the input conventions, equations and references for each model. Follow the module name to inspect its implementation or open the example data to replay individual cases.

| Module | What it calculates | Web calculator | Selected source |
|---|---|---|---|
| [dc_link](src/power_electronics_calculators/dc_link.py) | DC-link RMS current and capacitance · [cases](tests/data/dc_link.json) | [Open](https://yasser-engineering.com/tools/dc-link-capacitor-calculator/) | Kolar and Round, RMS current stress, 2006 |
| [inductor](src/power_electronics_calculators/inductor.py) | Core area, turns, gap and copper loss · [cases](tests/data/inductor.json) | [Open](https://yasser-engineering.com/tools/inductor-design-calculator/) | McLyman, Transformer and Inductor Design Handbook, ch. 8 |
| [semiconductor_loss](src/power_electronics_calculators/semiconductor_loss.py) | Switched inverter losses and cyclic junction temperature · [cases](tests/data/semiconductor_loss.json) | [Open](https://yasser-engineering.com/tools/power-semiconductor-loss-calculator/) | Infineon, Automotive power IGBT power losses calculation |
| [gate_driver](src/power_electronics_calculators/gate_driver.py) | Gate drive power and switching quantities · [cases](tests/data/gate_driver.json) | [Open](https://yasser-engineering.com/tools/gate-driver-calculator/) | TI SLUA618A |
| [battery_heat](src/power_electronics_calculators/battery_heat.py) | Cell heat and transient temperature · [cases](tests/data/battery_heat.json) | [Open](https://yasser-engineering.com/tools/battery-heat-generation-calculator/) | Bernardi et al., J. Electrochem. Soc. 132, pp. 5–12 |
| [bess](src/power_electronics_calculators/bess.py) | Storage dispatch, cycle counts and aging · [cases](tests/data/bess.json) | [Open](https://yasser-engineering.com/tools/bess-sizing-calculator/) | Naumann, TUM dissertation, ch. 5 and ASTM E1049 |
| [battery_life](src/power_electronics_calculators/battery_life.py) | Battery runtime and inverse capacity · [cases](tests/data/battery_life.json) | [Open](https://yasser-engineering.com/tools/battery-life-calculator/) | Peukert, Elektrotechnische Zeitschrift, 1897 |
| [lc_filter](src/power_electronics_calculators/lc_filter.py) | LC damping, peaks and impedance · [cases](tests/data/lc_filter.json) | [Open](https://yasser-engineering.com/tools/lc-filter-calculator/) | Erickson and Maksimović, Fundamentals of Power Electronics, ch. 10 |
| [power_factor](src/power_electronics_calculators/power_factor.py) | True power factor, compensation and PFC sizing · [cases](tests/data/power_factor.json) | [Open](https://yasser-engineering.com/tools/power-factor-calculator/) | Grady and Gilleskie, Harmonics and how they relate to power factor |
| [pv_string](src/power_electronics_calculators/pv_string.py) | Cold voltage and MPPT string bounds · [cases](tests/data/pv_string.json) | [Open](https://yasser-engineering.com/tools/pv-string-sizing-calculator/) | Holt, NEC 690.7 worked examples |
| [cell_balancing](src/power_electronics_calculators/cell_balancing.py) | Equalization time and bypass power · [cases](tests/data/cell_balancing.json) | [Open](https://yasser-engineering.com/tools/cell-balancing-calculator/) | TI SLUAA81A |
| [snubber](src/power_electronics_calculators/snubber.py) | RC and RCD clamp sizing · [cases](tests/data/snubber.json) | [Open](https://yasser-engineering.com/tools/snubber-calculator/) | Nexperia AN11160 |
| [cold_plate](src/power_electronics_calculators/cold_plate.py) | Cold plate flow, heat transfer and pressure loss · [cases](tests/data/cold_plate.json) | [Open](https://yasser-engineering.com/tools/battery-cold-plate-calculator/) | Argonne ANL/CSE-22/1, §§8.3–8.4 |
| [insulation_monitor](src/power_electronics_calculators/insulation_monitor.py) | HV isolation and sensing bridge · [cases](tests/data/insulation_monitor.json) | [Open](https://yasser-engineering.com/tools/bms-isolation-imd-calculator/) | TI TIDA-010232, TIDUEZ8D |
| [shunt](src/power_electronics_calculators/shunt.py) | Current sensing and thermal error · [cases](tests/data/shunt.json) | [Open](https://yasser-engineering.com/tools/current-sense-shunt-calculator/) | TI INA228 datasheet |
| [emi_filter](src/power_electronics_calculators/emi_filter.py) | Differential-mode input filter attenuation · [cases](tests/data/emi_filter.json) | [Open](https://yasser-engineering.com/tools/emi-filter-calculator/) | TI SNVA489C |
| [heatsink](src/power_electronics_calculators/heatsink.py) | Heatsink resistance budget and temperature · [cases](tests/data/heatsink.json) | [Open](https://yasser-engineering.com/tools/heatsink-thermal-calculator/) | International Rectifier AN-1057 |
| [llc](src/power_electronics_calculators/llc.py) | LLC tank design and gain checks · [cases](tests/data/llc.json) | [Open](https://yasser-engineering.com/tools/llc-resonant-converter-calculator/) | ST AN2450 |
| [c_rate](src/power_electronics_calculators/c_rate.py) | Battery current and nominal duration · [cases](tests/data/c_rate.json) | [Open](https://yasser-engineering.com/tools/battery-c-rate-calculator/) | MIT Electric Vehicle Team, A Guide to Understanding Battery Specifications |
| [mppt](src/power_electronics_calculators/mppt.py) | MPPT output current and clipping · [cases](tests/data/mppt.json) | [Open](https://yasser-engineering.com/tools/mppt-charge-controller-calculator/) | Morningstar, TriStar MPPT Wind Charging Control Info, p. 5 |
| [inverter](src/power_electronics_calculators/inverter.py) | PWM conversion between bus and line voltage · [cases](tests/data/inverter.json) | [Open](https://yasser-engineering.com/tools/three-phase-inverter-calculator/) | Sabry, JESA, equations 14–15 |
| [data_center_battery](src/power_electronics_calculators/data_center_battery.py) | Data center backup battery and load-smoothing sizing · [cases](tests/data/data_center_battery.json) | [Open](https://yasser-engineering.com/tools/data-center-battery-calculator/) | DOE/LBNL PUE slide 21; Sungrow ST5015kWh-2500kW-2h |

## Working with the models

The independent references retain the input units and conventions of each calculator. Use the complete `inputs` mapping from a case for the desired mode. For example, the DC-link reference takes switching frequency in kHz and returns capacitance in µF. The LC filter reference accepts explicit unit selectors. Some older output keys and fixture descriptions are in French.

```python
import json
from pathlib import Path
from power_electronics_calculators import dc_link

case = json.loads(Path("tests/data/dc_link.json").read_text(encoding="utf-8"))[0]
print(case["id"], dc_link.compute(case["inputs"]))
```

Newer calculators may return an envelope with `ok`, `outputs` and errors. Older functions return a mapping or a list of operating points directly. See the [replay code](tests/test_vectors.py) for the distinction. An invalid input can raise `ValueError`. Prevalidate user input before using a numerical reference as an interactive tool.

## What the tests check

Each recorded value is compared against a saved target. Where a fixture specifies a percentage tolerance the test uses it. Otherwise the relative tolerance is 1e-7. An absolute floor of 1e-10 covers floating-point cancellation near zero. The tests also check declared error fields, exclusions, warnings and rounded published results. The separate cold plate, LLC and heatsink implementations under `tests/` have independent input conventions and separate regression vectors.

Run `python -m pytest -q -k shunt` for one model. Battery runtime and semiconductor switching tests include numerical integration and take longer. Numerical agreement establishes regression coverage. Check assumptions, limits and component ratings before using a result in a design.

## Validation

The [`validation/`](validation/) folder reproduces the independent validation of all **28 web calculators** (including the 22 Python modules here) against ngspice circuit simulations, step-by-step ODE integrations, a finite-volume cold-plate model, pvlib one-diode PV calculations and manufacturer measurements ([`validation-report.pdf`](validation/validation-report.pdf), [`validation-report.md`](validation/validation-report.md)).

- **Coverage:** 144 test cases and **359 compared values** (plus 42 additional comparisons against published measurements by TI, Wolfspeed, Nexperia, TDK and one calorimetry paper), with two boundary/limit cases per calculator designed to show where simplified models break down.
- **Accuracy in normal use:** **67 %** of values are within **1 %** of the independent reference and **80 %** within **5 %**. Seven calculators exceed 10 % on at least one quantity in normal use, and 24 exceed 10 % at the limits.
- **Errors found and fixed (v1.1):** Six formula/implementation errors were identified across the web calculators; the four affecting the Python modules (`snubber.py`, `power_factor.py`, `inductor.py`, `cold_plate.py`) are fixed in v1.1 (see [`CHANGELOG.md`](CHANGELOG.md)).
- **Limits:** Analytical design calculators rely on idealized assumptions (e.g., lossless duty cycle above 2 V, no PCB stray inductance above ~5 nH in gate-driver turn-off dv/dt, IEC 60228 maximum conductor resistance, single-sided cooling limits on thick cells). Read the domain-of-validity table in the validation report before using a result in hardware design.
- **Disclosure:** No new physical measurement was made. The calculations and the writing were assisted by AI.

## License

[MIT](LICENSE). References and their supporting publications remain with their respective rights holders.

## Open technical notes and author

- **Interactive web calculators (28 calculators, no login, free):** [yasser-engineering.com/tools/](https://yasser-engineering.com/tools/)
- **Structured reading path (batteries, power electronics and HIL):** [yasser-engineering.com/reading-path/](https://yasser-engineering.com/reading-path/)
- **Companion worked benchmarks (MIT):** [power-electronics-calculators-examples](https://github.com/mosser200/power-electronics-calculators-examples) (HV precharge RK4 ODE, weak-grid LCL SCR shift, BESS POI-to-BOL, 48 V BMS stage)
- **Open-access technical notes (Zenodo / CERN, CC BY 4.0):**
  - LCL filter weak-grid resonance & HV precharge adiabatic energy: [DOI 10.5281/zenodo.25230478](https://doi.org/10.5281/zenodo.25230478)
  - Utility-scale LFP BESS (POI to BOL) & 48 V BMS power stage: [DOI 10.5281/zenodo.25349057](https://doi.org/10.5281/zenodo.25349057)
  - LFP cell heat generation & hot-climate thermal headroom (Bernardi balance, 45 °C BESS): [DOI 10.5281/zenodo.25535399](https://doi.org/10.5281/zenodo.25535399)
- **Author:** Mohamed Yasser El Mekadem — [ORCID 0009-0009-9745-8483](https://orcid.org/0009-0009-9745-8483)
