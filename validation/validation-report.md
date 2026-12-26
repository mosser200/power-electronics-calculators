# How right are 28 engineering calculators?

**A validation against circuit simulation, numerical models and published measurements**

Mohamed Yasser El Mekadem. Version 1.0, 25 December 2026. Pages tested: https://yasser-engineering.com/tools/

*The calculations and the writing of this report were assisted by AI. Every number comes from a script delivered with the report, and `run_all.py` computes all of them again.*

## Summary

The 28 calculators of yasser-engineering.com were compared with independent references: 144 cases, 359 compared values. The references are ngspice circuits, step-by-step integrations, a finite-volume model, the one-diode model of pvlib and data printed by manufacturers. Each calculator had at least five cases, two of them chosen at the limits, where it should fail. 42 more values were compared with measurements printed by TI, Wolfspeed, Nexperia, TDK and one open-access calorimetry paper. No parameter was adjusted to bring two results closer.

**In normal use, 67 % of the values are within 1 % of the reference and 80 % within 5 %.** 21 calculators out of 28 never exceed 10 %. The other seven are LLC resonant converter, LCL grid filter, snubber, gate driver, power factor and PFC, inductor design and battery cold plate.

**Six errors were found in the pages.** The corrected formulas are given below, and the exact changes of code are in `live/patches.json`.

| Calculator | What was wrong | Gap before | Gap after |
|---|---|---|---|
| Snubber | Resistor power counted for one edge of the cycle | −59 % | +0.1 % |
| Power factor and PFC | Peak-to-peak output ripple printed at half its value | −50 % | 0.0 % |
| Inductor design | Gap computed without fringing flux: too much inductance | −34 % | −7.8 % |
| Battery cold plate | Friction of flat plates used for every rectangle | +69 % | +0.2 % |
| LCL grid filter | Ripple series cut too early | −11 % | −5.0 % |
| Battery life | Repeated profile: one step in the wrong part of the cycle | +4.7 % | 0.0 % |

**The limits matter more than the average.** At the limits, 24 calculators out of 28 exceed 10 %. Each section says in one sentence when not to use the tool.

**Against measured converters, the pages are optimistic.** The DC-DC page finds 60 to 86 % of the loss measured by TI on a 5 V, 20 A board. The semiconductor page finds 41 to 78 % of the loss of two Wolfspeed inverters, because it counts the transistors only. An efficiency printed by these pages is a ceiling, not a forecast.

This report certifies nothing, and no new measurement was made for it.

## Method

**Cases.** For each calculator, three or more ordinary designs and two designs at the limits: saturation, dead time, light load, cold, high rate, square channels. The inputs of every case are in `data/<tool>_inputs.json`.

**References.**

- *Circuits.* ngspice 42, in steady state, with switches, dead time, voltage drops or parasitic elements when the case is about them. The netlists are in `circuits/`.
- *Heat and batteries.* Time marches written separately from the pages, with a step of 0.05 to 1 s; one-, two- and three-dimensional conduction and flow models; discharge data of Samsung and Yuasa.
- *Solar and cables.* One-diode model of pvlib 0.16.2 with the CEC module database; conductor table of the US National Electrical Code, chapter 9, table 8.

**Gap.** Calculator minus reference, divided by the reference. A minus sign means that the calculator prints too little. For values in decibels, the general table takes the gap on the amplitude and the tables by tool show the difference in dB. When a page prints a safe bound and says so, the bound is checked but left out of the statistics.

**Pages and code.** The tests ran on Python versions of the calculators. To make sure that they behave like the pages, 110 cases were typed in the live pages on 25 December 2026 and 233 displayed values were read back: 232 agree within 0.2 %. The last one differs by 4.7 % and revealed the fault of the battery life page.

**Rule on gaps.** A gap above 10 % leads to a correction of the page or to a written limit. It never leads to a change in the reference. One reference was itself wrong during this work: a simulated inverter kept a direct current from its start and exaggerated the effect of ripple on losses. It was found by checking the sign of the result, and corrected.

## General table

Mean and largest gap in normal use, and largest gap at the limits, all quantities together.

| Calculator | Compared with | Mean, normal | Largest, normal | Largest, limits |
|---|---|---|---|---|
| [DC-DC power stage](#dcdc-power-stage-designer) | ngspice, switched buck and boost | 0.7 % | +1.5 % | −25 % |
| [LLC resonant converter](#llc-resonant-converter-calculator) | ngspice, half bridge, frequency searched for the right power | 7.9 % | −15 % | +40 % |
| [Three-phase inverter](#three-phase-inverter-calculator) | ngspice, six switches, dead time and drops | 0.4 % | +0.4 % | +22 % |
| [LCL grid filter](#lcl-filter-designer) | ngspice, inverter, filter and grid at 4, 10 and 48 kHz | 7.9 % | +38 % | −85 % |
| [LC filter](#lc-filter-calculator) | ngspice, AC analysis and constant-power load | 0.0 % | 0.0 % | −98 % |
| [EMI filter](#emi-filter-calculator) | ngspice, converter input current and filter | 0.3 % | +0.8 % | +84 % |
| [Snubber](#snubber-calculator) | ngspice, ringing node over a full cycle, flyback clamp | 17.6 % | −59 % | −67 % |
| [Precharge](#precharge-calculator) | ngspice, resistor, capacitor, contactor and load | 0.0 % | 0.0 % | −9.4 % |
| [DC link capacitor](#dc-link-capacitor-calculator) | ngspice, inverter and buck converter | 0.3 % | +0.6 % | −4.4 % |
| [Gate driver](#gate-driver-calculator) | ngspice, inductive switching, SiC and Si transistors | 16.6 % | +80 % | +2080 % |
| [Power factor and PFC](#power-factor-calculator) | ngspice, rectifier, capacitor bank, boost PFC output | 8.3 % | −50 % | +1.3 % |
| [Current shunt](#current-sense-shunt-calculator) | ngspice, electro-thermal circuit of shunt and amplifier | 0.2 % | −0.7 % | −99 % |
| [Isolation monitoring](#bms-isolation-imd-calculator) | ngspice, unbalanced bridge with Y capacitors | 0.0 % | +0.1 % | −77 % |
| [Semiconductor losses](#power-semiconductor-loss-calculator) | ngspice, inverter leg edge by edge, thermal network | 0.0 % | −0.1 % | −2.1 % |
| [Inductor design](#inductor-design-calculator) | inductance factors measured by TDK on gapped cores | 29.6 % | −38 % | −48 % |
| [Battery heat generation](#battery-heat-generation-calculator) | separate time march, conduction inside the cell | 0.0 % | 0.0 % | −84 % |
| [Battery cold plate](#battery-cold-plate-calculator) | finite volumes in one channel; Colebrook when turbulent | 15.4 % | −42 % | +69 % |
| [Heatsink](#heatsink-thermal-calculator) | resistor network, 3-D conduction in the base | 0.0 % | 0.0 % | −34 % |
| [Cell balancing](#cell-balancing-calculator) | separate time march, circuit of two adjacent cells | 0.5 % | −1.2 % | −52 % |
| [Battery life](#battery-life-calculator) | separate march at 1 s; Yuasa discharge table | 1.4 % | +4.7 % | +20 % |
| [C-rate](#battery-c-rate-calculator) | discharge data of Samsung and Yuasa | 5.3 % | +7.7 % | +67 % |
| [Battery pack](#battery-pack-designer) | separate discharge at constant power, LFP, NMC, LTO | 0.5 % | +1.2 % | −62 % |
| [Data center battery](#data-center-battery-calculator) | separate discharge with a battery model | 0.8 % | −1.3 % | −33 % |
| [BESS sizing](#bess-sizing-calculator) | separate dispatch, rainflow package, published ageing laws | 0.0 % | 0.0 % | +81 % |
| [PV string sizing](#pv-string-sizing-calculator) | one-diode model (pvlib, CEC database) | 1.6 % | +5.6 % | +12 % |
| [MPPT charge controller](#mppt-charge-controller-calculator) | one-diode model (pvlib), battery with a resistance | 0.0 % | 0.0 % | +253 % |
| [Inverter size](#inverter-size-calculator) | ngspice, battery, cables and inverter at constant power | 0.0 % | 0.0 % | −30 % |
| [DC voltage drop](#dc-voltage-drop-calculator) | NEC conductor table (chapter 9, table 8), ngspice | 4.5 % | +5.0 % | −38 % |

![Largest gap of each calculator](figures/overview.png)

*Figure 1. Largest gap of each calculator, in normal use and at the limits. The gate driver reaches 2,080 % on the turn-off dv/dt at 1 A.*

## Errors found and corrected

![Gap before and after each correction](figures/corrections.png)

*Figure 2. Each point is one case, compared with the same reference before and after the corrected formula. The last line is a proposed improvement and not an error. The wall temperature of the cold plate is a bound: a positive gap is on the safe side.*

- **Snubber.** Corrected power: f·(Cs·V² + ½·Cp·V² + ½·L·I²). The page had half of the first and last terms, and no term for the parasitic capacitance.
- **PFC ripple.** Corrected peak-to-peak value: I/(2π·f_line·C). The page printed I/(2π·2f_line·C), which is the amplitude.
- **Inductor gap.** The gap is now multiplied by McLyman's fringing factor, 1 + g/√Ae·ln(2G/g). Against TDK's data the inductance is right within 8 % from 0.5 to 2 mm, and 11 % too low at 0.2 mm. From 2.4 to 6 mm the corrected gap is still 1 to 17 % too long.
- **Cold plate.** Friction of a rectangle by Shah and London's polynomial; heat transfer at the outlet by a cubic fitted on our own finite-volume runs, so its check is not independent.
- **LCL ripple.** Series kept up to 16 times the switching frequency instead of 4. The page takes 98 ms instead of 35 ms.
- **Battery life.** The remainder of the time by the period is set to zero when it is within a nanosecond of the period.

## Against measurements

Every input is a data-sheet value, or the page's default when the document is silent.

<div class="meas" markdown="1">

| Calculator | Measurement | Gap | Remarks |
|---|---|---|---|
| DC-DC power stage | TI LM5145EVM-HD-20A, 5 V, 220 kHz, loss at 10 and 20 A, 24 to 72 V | −40 to −14 % | Default core loss of 0.5 W. Gate supply made from the input by a linear regulator: about 13 mA, 1 W at 72 V, where the page counts 0.1 W. |
| Semiconductor losses | Wolfspeed CRD-13DA12N-J2, 13 kW, 10 to 20 kHz, 640 to 850 V, total loss | −38 to −22 % | Transistors only. The board slows its edges to about 20 V/ns, so it switches with more loss than the data sheet's 2.5 Ω. |
| Semiconductor losses | Wolfspeed CRD-11DA12N-K, 5 and 11 kW, 16 and 32 kHz assumed | −59 to −27 % | Same reasons. The guide does not print the frequency. 17 to 23 W are lost at 5 % load already. |
| LLC resonant converter | TI PMP31342, 300 W, full-load frequency at 225 and 450 V | −20 to +11 % | Our own ngspice circuit misses by +16 % and −28 %: the real tank differs from its nominal values, and the capacitance of the transformer is not published. |
| Gate driver | Wolfspeed C3M0075120K data sheet, 800 V, 20 A: dv/dt | −27 to −5.6 % | Gate resistance inside the chip only. |
| Gate driver | Same, turn-off delay | −72 % | Input capacitance taken at high voltage. It is much larger when the transistor is on. |
| Snubber | Nexperia AN11160, 20 V half bridge, overshoot without snubber | −0.9 % | Recovery current read on another waveform of the note. With the snubber, our circuit gives 4.9 V and the bench 2.2 V: real damping is better than the model. |
| Inductor design | TDK, inductance factor of ETD 44 and ETD 49 cores, 0.2 to 2 mm | −34 to −16 % | Fringing flux, corrected. |
| Battery heat generation | LTO cell in a calorimeter, 8C, 30 to 50 °C (Madani et al., 2022) | +0.9 to +9.4 % | Resistance set by the 1C measurement alone. |

</div>

![Loss printed against loss measured](figures/makers.png)

*Figure 3. Loss printed by two calculators against the loss measured by the maker of the board. Every point is under the line: the pages forget some of the losses.*

One comparison over years: the BESS page gives 1.9 points of capacity lost per year. Field data on 21 home storage systems give 2 to 3 points (Figgener et al., 2024).

## Tool by tool

### Circuits

<div class="tool" markdown="1">

#### <a id="dcdc-power-stage-designer"></a>DC-DC power stage

Compared with: ngspice, switched buck and boost. Mean gap 0.7 % in normal use, 9 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/dcdc-power-stage-designer/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 48 V to 12 V buck, 600 W, 2 phases | +1.1 % | output ripple, worst input | 11.5 mV | 11.3 mV |
| 24 V to 48 V boost, 500 W, 2 phases | +1.5 % | MOSFET conduction loss, nominal | 0.671 W | 0.661 W |
| 620 V to 800 V boost, 21.5 kW, SiC | +1.5 % | output ripple, worst input | 1581 mV | 1557 mV |
| **Limit.** 12 V to 1 V buck, 40 A, 5 mΩ in the path | −17 % | inductor ripple, nominal input | 8.33 A | 10 A |
| **Limit.** 48 V to 12 V buck, inductor losing 30 % at peak current | −25 % | inductor ripple, nominal input | 6.62 A | 8.8 A |

**Valid for.** Continuous conduction, voltage drops below about 2 % of the output voltage, inductance entered at the peak current.

**Cause of the gap.** The page uses the ideal duty cycle and ignores the drop in the transistors and the inductor. At 1 V and 40 A that drop is 0.2 V, and the real ripple is 20 % higher than printed. An inductor that loses 30 % of its value at the peak gives a third more ripple.

**Do not use it when** the output is below 2 V at high current, or you typed the zero-current inductance of a core that saturates softly.

</div>

<div class="tool" markdown="1">

#### <a id="llc-resonant-converter-calculator"></a>LLC resonant converter

Compared with: ngspice, half bridge, frequency searched for the right power. Mean gap 7.9 % in normal use, 15 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/llc-resonant-converter-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 390 V to 200 V, 400 W | −12 % | lowest frequency, Vmin, full load | 79 kHz | 90 kHz |
| 800 V to 50 V, 6 kW | −14 % | lowest frequency, Vmin, full load | 128 kHz | 149 kHz |
| 400 V to 48 V, 1 kW | −15 % | lowest frequency, Vmin, full load | 54.1 kHz | 63.7 kHz |
| **Limit.** wide input, 250 to 420 V | −11 % | lowest frequency, Vmin, full load | 51.9 kHz | 58.4 kHz |
| **Limit.** 12 V output, rectifier drop 0.7 V | +40 % | highest frequency, Vmax, no load | 150 kHz | 107 kHz |

**Valid for.** Half bridge working near its resonance. The nominal frequency is right within 0.3 %.

**Cause of the gap.** First-harmonic approximation. Below resonance the converter gives more gain than it predicts, so the lowest frequency printed is 12 to 15 % too low. Without load the real frequency is about 10 % above the maximum you entered. A rectifier drop of 0.7 V on a 12 V output moves the nominal frequency by 23 %.

**Do not use it when** you need the frequency without load, or the output is a low voltage with diodes: add the diode drop to the output voltage first.

</div>

<div class="tool" markdown="1">

#### <a id="three-phase-inverter-calculator"></a>Three-phase inverter

Compared with: ngspice, six switches, dead time and drops. Mean gap 0.4 % in normal use, 16 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/three-phase-inverter-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| SPWM, 700 V, M = 0.80 | +0.3 % | fundamental line voltage | 343 V | 342 V |
| SPWM ceiling, 565 V, M = 1 | +0.4 % | fundamental line voltage | 346 V | 345 V |
| SVPWM ceiling, 800 V, M = 1.1547 | +0.4 % | fundamental line voltage | 566 V | 563 V |
| **Limit.** IGBT, 565 V, dead time 2 µs at 16 kHz, 1.6 V drop | +11 % | fundamental line voltage | 311 V | 282 V |
| **Limit.** overmodulation, SPWM, M = 1.40 | +21 % | fundamental line voltage | 600 V | 494 V |

**Valid for.** Linear modulation, dead time below 1 % of the switching period.

**Cause of the gap.** The page has no dead time and no device drop: 2 µs at 16 kHz with 1.6 V of drop take 10 % off the voltage. Above the linear limit it prints the linear result with a warning, 22 % too high at M = 1.4.

**Do not use it when** the page flags overmodulation, or dead time multiplied by switching frequency exceeds 1 %.

</div>

<div class="tool" markdown="1">

#### <a id="lcl-filter-designer"></a>LCL grid filter

Compared with: ngspice, inverter, filter and grid at 4, 10 and 48 kHz. Mean gap 7.9 % in normal use, 15 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/lcl-filter-designer/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 100 kW, 400 V, 10 kHz | +25 % | grid current distortion, h up to 50 | 1.1 % | 0.884 % |
| 22 kW, 400 V, 48 kHz, SiC | +38 % | grid current distortion, h up to 50 | 12.8 % | 9.27 % |
| 250 kW, 690 V, 4 kHz, dead time 2 µs | +26 % | grid current distortion, h up to 50 | 0.696 % | 0.552 % |
| **Limit.** 100 kW on its weakest grid, SCR 5 | +20 % | grid current distortion, h up to 50 | 0.262 % | 0.218 % |
| **Limit.** 100 kW, grid voltage with 2 % of 5th harmonic | −85 % | grid current distortion, h up to 50 | 1.1 % | 7.34 % |

**Valid for.** Component values, resonance, damping loss, first switching harmonic.

**Cause of the gap.** The ripple is a Fourier series cut at four times the switching frequency: cut at 16 times, the gap falls from 10 % to 4 %. The page overestimates the harmonics made by dead time, because it ignores the ripple at the zero crossing of the current. It counts the harmonics of the inverter only: 2 % of fifth harmonic in the grid voltage takes the current distortion from 1.1 to 7.3 %.

**Do not use it when** you need a compliance figure on a grid whose voltage is already distorted.

</div>

<div class="tool" markdown="1">

#### <a id="lc-filter-calculator"></a>LC filter

Compared with: ngspice, AC analysis and constant-power load. Mean gap 0.0 % in normal use, 21 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/lc-filter-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| input filter, 30 V, 75 W, RC damping | 0.0 % | frequency of the peak | 269 Hz | 269 Hz |
| buck output filter, 10 µH and 100 µF | 0.0 % | peak frequency | 4.88 kHz | 4.88 kHz |
| input filter, 48 V, 480 W, RL damping | 0.0 % | frequency of the peak | 21166 Hz | 21163 Hz |
| **Limit.** same first filter, capacitor with 15 nH, 500 kHz | −36.7 dB | attenuation of the input current at fsw | -124 dB | -87 dB |
| **Limit.** undamped filter feeding a constant-power load | −8.1 % | growth rate of the oscillation | 41.6 1/s | 45.3 1/s |

**Valid for.** Linear parts, frequencies below the capacitor's own resonance.

**Cause of the gap.** No field for the series inductance of the capacitor. With 15 nH the attenuation at 500 kHz is 87 dB, not 124 dB. The growth rate of an unstable input filter is 8 % too low, because the page uses the source voltage and not the voltage of the node; its verdict stays right.

**Do not use it when** the frequency of interest is above the resonance of the capacitor itself.

</div>

<div class="tool" markdown="1">

#### <a id="emi-filter-calculator"></a>EMI filter

Compared with: ngspice, converter input current and filter. Mean gap 0.3 % in normal use, 51 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/emi-filter-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 30 V to 3.3 V, 3 A, 800 kHz | +0.1 dB | attenuation of the LC section at fsw | 41.9 dB | 41.8 dB |
| 48 V to 12 V, 10 A, 300 kHz | 0.0 dB | noise at fsw on the converter side | 108 dBµV | 108 dBµV |
| 24 V to 12 V, 5 A, 400 kHz | 0.0 dB | attenuation of the LC section at fsw | 49.2 dB | 49.2 dB |
| **Limit.** first case, converter capacitor with 5 mΩ and 1.5 nH | +5.3 dB | noise at fsw on the converter side | 76.2 dBµV | 70.8 dBµV |
| **Limit.** cutoff close to fsw: 1 µH, 0.1 µF at 800 kHz | +4.4 dB | attenuation of the LC section at fsw | 8.05 dB | 3.62 dB |

**Valid for.** Differential noise at the switching frequency, ceramic input capacitor, cutoff well below the switching frequency.

**Cause of the gap.** Capacitor parasitics are not in the noise estimate: 5 mΩ and 1.5 nH change it by 5.3 dB at 800 kHz. The attenuation is the 40·log asymptote: 8 dB printed and 3.6 dB real when the cutoff is at 63 % of the switching frequency. The level is the peak of the fundamental; a receiver calibrated in rms reads 3 dB less.

**Do not use it when** the cutoff of the filter is above a third of the switching frequency, or for the common-mode noise.

</div>

<div class="tool" markdown="1">

#### <a id="snubber-calculator"></a>Snubber

Compared with: ngspice, ringing node over a full cycle, flyback clamp. Mean gap 17.6 % in normal use, 15 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/snubber-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 20 V half bridge, Nexperia AN11160 values | −58 % | loss in Rs over a full cycle | 0.104 W | 0.249 W |
| 400 V SiC leg, 25 nH and 200 pF | −59 % | loss in Rs over a full cycle | 2.16 W | 5.28 W |
| flyback clamp, 150 µH leakage, 0.4 A | +5.7 % | clamp ripple | 15 V | 14.2 V |
| **Limit.** same leg, Coss that varies with voltage | −67 % | loss in Rs over a full cycle | 2.16 W | 6.5 W |
| **Limit.** flyback clamp, slow diode (500 ns recovery) | +3.7 % | clamp power | 1.61 W | 1.55 W |

**Valid for.** Values of R and C, ringing frequency, RCD clamp.

**Cause of the gap.** Error in the page. The power tile counts the energy of one edge of the cycle (equation 26 of the application note). The resistor also absorbs the discharge of the snubber capacitor and the charge of the parasitic one: it dissipates 2.4 times more.

**Do not use it when** you choose the resistor wattage from the power tile, until the correction is online: multiply it by 2.5.

</div>

<div class="tool" markdown="1">

#### <a id="precharge-calculator"></a>Precharge

Compared with: ngspice, resistor, capacitor, contactor and load. Mean gap 0.0 % in normal use, 2 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/precharge-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 850 V, 2 mF | 0.0 % | energy in the resistor | 868 J | 868 J |
| 824 V, 360 µF | 0.0 % | energy in the resistor | 135 J | 135 J |
| 420 V, 500 µF, 40 W load starting at 200 V | 0.0 % | energy in the resistor | 53.6 J | 53.6 J |
| **Limit.** 850 V, 2 mF, 300 W load during the charge | 0.0 % | energy in the resistor | 896 J | 896 J |
| **Limit.** 850 V, 2 mF, resistor drifting 400 ppm/K | −9.4 % | worst-case time | 1.3 s | 1.44 s |

**Valid for.** Resistor of constant value, with or without a constant-power load.

**Cause of the gap.** A resistor that drifts by 400 ppm/K heats up during the charge and slows it: 1.44 s instead of 1.30 s in the worst case.

**Do not use it when** the resistor is a PTC, or its value changes a lot with temperature.

</div>

<div class="tool" markdown="1">

#### <a id="dc-link-capacitor-calculator"></a>DC link capacitor

Compared with: ngspice, inverter and buck converter. Mean gap 0.3 % in normal use, 3 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/dc-link-capacitor-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 800 V, 100 kW, M = 0.9, cos phi 0.85 | +0.6 % | capacitor ripple current | 85.3 A | 84.8 A |
| 800 V, 60 A, M = 0.5, cos phi 1 | +0.6 % | capacitor ripple current | 38.3 A | 38.1 A |
| buck 800 V to 400 V, 50 kW | 0.0 % | voltage ripple at the minimum capacitance | 16 V | 16 V |
| **Limit.** M = 1.15, cos phi 0.1 | +0.6 % | capacitor ripple current | 84.2 A | 83.6 A |
| **Limit.** phase current with 60 % ripple | −4.4 % | capacitor ripple current | 37.6 A | 39.3 A |

**Valid for.** Inverters with an inductive load, buck converters.

**Cause of the gap.** The page takes a smooth phase current: a ripple of 60 % adds 5 % to the capacitor current. For inverters the capacitance is a safe bound: the simulated ripple stays below the ripple asked for. For a buck it is exact.

**Do not use it when** the inductance of the machine is very low, or for the ripple at a few times the mains frequency on an unbalanced load.

</div>

<div class="tool" markdown="1">

#### <a id="gate-driver-calculator"></a>Gate driver

Compared with: ngspice, inductive switching, SiC and Si transistors. Mean gap 16.6 % in normal use, 216 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/gate-driver-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| SiC, 800 V, 20 A, Rg 4.7 Ω | +80 % | dv/dt at turn-off, 10 to 90 % | 309 V/ns | 172 V/ns |
| SiC, 800 V, 30 A, Rg 10 and 5 Ω | +62 % | dv/dt at turn-off, 10 to 90 % | 320 V/ns | 198 V/ns |
| Si, 48 V, 20 A, 10 V drive | −17 % | dv/dt at turn-on, 90 to 10 % | 13.3 V/ns | 16 V/ns |
| **Limit.** SiC with 15 nH in the gate loop | +163 % | dv/dt at turn-off, 10 to 90 % | 520 V/ns | 198 V/ns |
| **Limit.** SiC turning off only 1 A | +2083 % | dv/dt at turn-off, 10 to 90 % | 221 V/ns | 10.1 V/ns |

**Valid for.** Peak currents and gate power, gate loop of a few nanohenries at most.

**Cause of the gap.** The dv/dt depends on the gate current alone. At turn-off the load current must also charge the output capacitance, and it sets the ceiling: at 1 A the slope is 10 V/ns, not 221 V/ns. The turn-off delay uses the input capacitance at high voltage, while it is several times larger at the start of turn-off. A gate loop of 15 nH takes a third off the peak currents.

**Do not use it when** you need the dv/dt at light load, or the gate loop exceeds about 5 nH.

</div>

<div class="tool" markdown="1">

#### <a id="power-factor-calculator"></a>Power factor and PFC

Compared with: ngspice, rectifier, capacitor bank, boost PFC output. Mean gap 8.3 % in normal use, 1 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/power-factor-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| bridge rectifier, 230 V, 470 µF | +0.1 % | true power factor | 0.391 | 0.391 |
| bridge rectifier with a 10 mH choke | 0.0 % | true power factor | 0.719 | 0.719 |
| 300 kW from 0.75 to 0.90 with capacitors | 0.0 % | line current after compensation | 481 A | 481 A |
| 360 W PFC output stage, 270 µF | −50 % | output ripple at twice the line frequency | 5.79 V | 11.6 V |
| **Limit.** same rectifier, supply voltage with 5 % distortion | +1.3 % | true power factor | 0.38 | 0.376 |
| **Limit.** bank on a supply with a six-pulse drive | +0.9 % | power factor after compensation | 0.9 | 0.892 |

**Valid for.** Displacement and distortion, compensation, hold-up time.

**Cause of the gap.** Error in the page. The PFC output ripple is labelled peak to peak, but equation 60 of the TI UCC28180 data sheet, which the page quotes, gives the amplitude. The peak-to-peak value is twice as large. The capacitance for the hold-up time is right.

**Do not use it when** you size the PFC output capacitor from the ripple tile, until the correction is online: double the ripple.

</div>

<div class="tool" markdown="1">

#### <a id="current-sense-shunt-calculator"></a>Current shunt

Compared with: ngspice, electro-thermal circuit of shunt and amplifier. Mean gap 0.2 % in normal use, 39 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/current-sense-shunt-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 10 A, 16.2 mΩ | −0.1 % | temperature rise of the shunt | 14.6 K | 14.6 K |
| 200 A, 0.2 mΩ | −0.2 % | temperature rise of the shunt | 23 K | 23.1 K |
| 50 A, 1 mΩ, 85 C ambient | −0.7 % | temperature rise of the shunt | 36.8 K | 37 K |
| **Limit.** copper trace as a shunt, 3900 ppm/K | −21 % | temperature rise of the shunt | 54 K | 68.4 K |
| **Limit.** 200 A, thermal EMF 3 uV/K at one terminal | −99 % | offset seen as a current | 5 mA | 351 mA |

**Valid for.** Metal-strip shunt, drift below a few hundred ppm/K, both terminals at the same temperature.

**Cause of the gap.** Heat raises the resistance, which raises the heat: the page does not close that loop, and a copper trace runs at 68 K of rise, not 54 K. A temperature difference between the terminals adds a voltage that the page does not know: 3 µV/K turns 5 mA of offset into 351 mA.

**Do not use it when** the shunt is a copper trace, or one terminal is hotter than the other.

</div>

<div class="tool" markdown="1">

#### <a id="bms-isolation-imd-calculator"></a>Isolation monitoring

Compared with: ngspice, unbalanced bridge with Y capacitors. Mean gap 0.0 % in normal use, 40 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/bms-isolation-imd-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 400 V, weak negative pole | +0.1 % | settling to 5 % | 3.04 ms | 3.03 ms |
| 800 V, 100 nF per pole | +0.1 % | settling to 5 % | 22 ms | 22 ms |
| 800 V, both poles at 500 kohm | +0.1 % | settling to 5 % | 165 ms | 165 ms |
| **Limit.** 400 V falling to 380 V between the two readings | +6.0 % | insulation read back, positive pole | 530 kΩ | 500 kΩ |
| **Limit.** 800 V, 2 µF per pole, read after one time constant | −77 % | insulation read back, positive pole | 452 kΩ | 2000 kΩ |

**Valid for.** Battery voltage steady between the two readings, settling time respected.

**Cause of the gap.** The method takes one reading after the other. A bus that falls from 400 to 380 V in between moves the result by 6 %. Reading after one time constant, and not after the settling time printed, makes a healthy pack look four times worse than it is.

**Do not use it when** the bus voltage moves during the measurement, in traction for example.

</div>

<div class="tool" markdown="1">

#### <a id="power-semiconductor-loss-calculator"></a>Semiconductor losses

Compared with: ngspice, inverter leg edge by edge, thermal network. Mean gap 0.0 % in normal use, 1 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/power-semiconductor-loss-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| SiC module, 200 A, 50 Hz, 10 kHz | +0.1 % | junction swing over one period | 6 K | 6 K |
| SiC module, 250 A, 25 Hz, M = 0.5 | −0.1 % | conduction loss per position | 122 W | 122 W |
| IGBT module, 200 A, 50 Hz, dead time 1 µs | 0.0 % | conduction loss per position | 142 W | 142 W |
| **Limit.** SiC module, near standstill, 2 Hz | +2.1 % | conduction loss per position | 122 W | 120 W |
| **Limit.** SiC module, phase ripple of 50 % of the peak | −2.1 % | switching loss per position | 34.1 W | 34.8 W |

**Valid for.** Sinusoidal phase current, switching energies measured with your own gate resistor.

**Cause of the gap.** The arithmetic holds: 2 % with 50 % of phase ripple or at 2 Hz. The real gap is in the data typed. On two inverters measured by their maker, the page explains 41 to 78 % of the total loss, and the rest is in the capacitors, the copper, the supply and in energies measured with a smaller gate resistor.

**Do not use it when** you want the efficiency of a complete inverter: the page counts the semiconductors only.

</div>

<div class="tool" markdown="1">

#### <a id="inductor-design-calculator"></a>Inductor design

Compared with: inductance factors measured by TDK on gapped cores. Mean gap 29.6 % in normal use, 38 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/inductor-design-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 100 µH, 12 A | −36 % | gap needed for the target inductance | 1.52 mm | 2.4 mm |
| 47 µH, 20 A | −38 % | gap needed for the target inductance | 1.76 mm | 2.84 mm |
| 300 µH, 9 A | −29 % | gap needed for the target inductance | 1.61 mm | 2.27 mm |
| **Limit.** 330 µH, 5 A, low flux density | −48 % | gap needed for the target inductance | 3.12 mm | 6.01 mm |
| **Limit.** 22 µH, 45 A, large gap | −39 % | gap needed for the target inductance | 3.06 mm | 5 mm |

**Valid for.** Choice of the core, number of turns, copper loss.

**Cause of the gap.** Error in the page. The gap is computed without the fringing flux and comes out 29 to 38 % too short. The part built from it has 30 to 43 % more inductance than asked and works at 0.39 to 0.42 T, not 0.30 T. The page says it in words, without a number.

**Do not use it when** you order a ground core from the gap printed, until the correction is online.

</div>

### Thermal and batteries

<div class="tool" markdown="1">

#### <a id="battery-heat-generation-calculator"></a>Battery heat generation

Compared with: separate time march, conduction inside the cell. Mean gap 0.0 % in normal use, 26 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/battery-heat-generation-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 26650 cell, 3 Ah, 1C, no cooling | 0.0 % | highest temperature above ambient | 9.73 K | 9.73 K |
| same cell, 2C, 10 W/m2K, R(T) | 0.0 % | highest temperature above ambient | 9.32 K | 9.32 K |
| same cell, 1C with entropy table | 0.0 % | heat of the discharge | 1180 J | 1180 J |
| **Limit.** 100 Ah prismatic, 28 mm, one cooled face | −84 % | highest temperature above ambient | 0.513 K | 3.19 K |
| **Limit.** same small cell, resistance x 2.5 below 20 % SOC | −9.7 % | heat of the discharge | 1792 J | 1985 J |

**Valid for.** Heat of any cell. Temperature of small cells, or of thick cells cooled gently.

**Cause of the gap.** One temperature for the whole cell. A 28 mm prismatic cell cooled hard on one face is 3.2 K above the coolant on the far side, and the page says 0.5 K. The heat stays right. A resistance that rises below 20 % of charge adds 10 % of heat.

**Do not use it when** a cell thicker than about 15 mm is cooled on one face.

</div>

<div class="tool" markdown="1">

#### <a id="battery-cold-plate-calculator"></a>Battery cold plate

Compared with: finite volumes in one channel; Colebrook when turbulent. Mean gap 15.4 % in normal use, 36 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/battery-cold-plate-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 12 channels 30 x 3 mm, laminar | −42 % | wall above coolant at the outlet | 9.38 K | 16.1 K |
| 20 channels 10 x 1 mm, laminar | −37 % | wall above coolant at the outlet | 9.87 K | 15.7 K |
| 6 round tubes of 8 mm, laminar | +33 % | wall above coolant at the outlet | 22.6 K | 17.1 K |
| **Limit.** 30 square channels 3 x 3 mm, laminar | +69 % | pressure drop in the channels | 3.11 kPa | 1.84 kPa |
| **Limit.** 8 channels 10 x 5 mm, laminar | +55 % | pressure drop in the channels | 0.408 kPa | 0.264 kPa |
| **Limit.** water, turbulent, milled walls (50 um roughness) | −22 % | pressure drop in the channels | 4.97 kPa | 6.34 kPa |

**Valid for.** Coolant flow, always. Pressure drop of round tubes and of channels at least 20 times wider than high.

**Cause of the gap.** Error in the page. Every rectangle gets the friction of two infinite plates: 13 % too much at a ratio of 10, 69 % too much for a square. The main wall temperature uses the average heat transfer of the channel, while the hottest point is at the outlet, where it is lowest: the main tile is up to 42 % too low in normal use. The page also prints a bound for that point: right within 7 % for flat channels, 25 % too low for a square.

**Do not use it when** you size the pump of a plate with square channels, until the correction is online; for the hottest wall, read the bound and not the main tile, and add a third for square channels.

</div>

<div class="tool" markdown="1">

#### <a id="heatsink-thermal-calculator"></a>Heatsink

Compared with: resistor network, 3-D conduction in the base. Mean gap 0.0 % in normal use, 28 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/heatsink-thermal-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| one TO-220, 4 W | 0.0 % | junction above ambient | 100 K | 100 K |
| six SiC devices, 50 W each, 0.15 K/W sink | 0.0 % | junction above ambient | 71 K | 71 K |
| grease layer computed, two devices | 0.0 % | junction above ambient | 69 K | 69 K |
| **Limit.** 60 W on a 200 x 200 x 6 mm aluminium base, source 20 x 15 mm | −22 % | junction above ambient | 60 K | 77 K |
| **Limit.** same on a 3 mm base | −34 % | junction above ambient | 60 K | 91.4 K |

**Valid for.** Heat spread over the base, or a sink resistance measured with your own footprint.

**Cause of the gap.** The page adds resistances. A 20 × 15 mm source on a 200 × 200 mm base adds a spreading resistance: 77 K of rise on 6 mm of aluminium and 91 K on 3 mm, where the page says 60 K.

**Do not use it when** the component covers less than a tenth of the base, unless the sink's data sheet already includes spreading.

</div>

<div class="tool" markdown="1">

#### <a id="cell-balancing-calculator"></a>Cell balancing

Compared with: separate time march, circuit of two adjacent cells. Mean gap 0.5 % in normal use, 23 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/cell-balancing-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 5 Ah cell 5 % too high, internal switches | −1.2 % | time to close the gap | 3.87 h | 3.92 h |
| 100 Ah LFP cell 2 % too high, external 33 Ω | −0.1 % | time to close the gap | 20.2 h | 20.2 h |
| one low cell out of 12, 3 %, two at once | −0.3 % | time to close the gap | 45.5 h | 45.6 h |
| **Limit.** 5 Ah NMC cell 30 % too high | +4.2 % | energy burnt | 6.3 Wh | 6.04 Wh |
| **Limit.** two adjacent cells bled together, internal switches | −52 % | heat in each switch | 104 mW | 218 mW |

**Valid for.** Cells that are not neighbours, imbalance below 10 %.

**Cause of the gap.** Two neighbours bled together with internal switches share a filter resistor whose two currents cancel: each switch carries 45 % more current and heats twice as much as printed.

**Do not use it when** a chip with internal switches bleeds two neighbouring cells at the same time.

</div>

<div class="tool" markdown="1">

#### <a id="battery-life-calculator"></a>Battery life

Compared with: separate march at 1 s; Yuasa discharge table. Mean gap 1.4 % in normal use, 9 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/battery-life-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 4S2P LFP, 30 W through a 92 % converter | 0.0 % | runtime | 1.99 h | 1.99 h |
| 100 Ah lead-acid at 20 A, exponent 1.25 | 0.0 % | runtime | 3.54 h | 3.54 h |
| 12 V 50 Ah LFP, 8 A for 10 min then 1 A for 50 min | +4.7 % | runtime | 24.1 h | 23 h |
| Yuasa NP7-12 lead-acid at 0.65 A, exponent from the 20 h and 5 h rates | −0.8 % | runtime against the maker's table | 9.92 h | 10 h |
| **Limit.** first pack at -10 C, resistance x 4 | +3.0 % | runtime | 0.556 h | 0.539 h |
| **Limit.** first pack, cells spread by +/- 4 % in capacity | +4.2 % | runtime | 1.99 h | 1.91 h |
| **Limit.** Yuasa NP7-12 lead-acid at 4.2 A, exponent from the 20 h and 5 h rates | +20 % | runtime against the maker's table | 1.2 h | 1 h |

**Valid for.** Constant current or power. Lead-acid with an exponent taken at rates close to yours.

**Cause of the gap.** Error in the page with a repeated profile. The time step sometimes lands a hair before the end of the period and starts the next one with the wrong current: 24.1 h printed for 23.0 h. Of 225 profiles in round numbers, 10 are off by more than 1 %, the worst by 5.3 %. Peukert's law, fitted at 20 h and 5 h, gives 20 % too much at 1 h.

**Do not use it when** you extrapolate a lead-acid battery to a discharge several times faster than the data behind the exponent.

</div>

<div class="tool" markdown="1">

#### <a id="battery-c-rate-calculator"></a>C-rate

Compared with: discharge data of Samsung and Yuasa. Mean gap 5.3 % in normal use, 42 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/battery-c-rate-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| Samsung INR21700-50E, 1C | +3.1 % | duration | 60 min | 58.2 min |
| Samsung INR21700-50E, 2C | +5.3 % | duration | 30 min | 28.5 min |
| Yuasa NP7-12 lead-acid, 0.093C | +7.7 % | duration | 646 min | 600 min |
| **Limit.** Yuasa NP7-12 lead-acid, 0.17C | +18 % | duration | 353 min | 300 min |
| **Limit.** Yuasa NP7-12 lead-acid, 0.6C | +67 % | duration | 100 min | 60 min |

**Valid for.** Lithium cells up to 1C, lead-acid at the rate of its rating.

**Cause of the gap.** Capacity divided by current. A real cell gives less at high rate: 3 % less at 1C for the lithium cell, 40 % less at 0.6C for the lead-acid battery.

**Do not use it when** the battery is lead-acid and empties faster than its rating: use the battery life calculator.

</div>

<div class="tool" markdown="1">

#### <a id="battery-pack-designer"></a>Battery pack

Compared with: separate discharge at constant power, LFP, NMC, LTO. Mean gap 0.5 % in normal use, 17 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/battery-pack-designer/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| LFP, 550 to 870 V, 150 kWh: 217S3P | −0.9 % | heat at continuous power | 2.04 kW | 2.06 kW |
| NMC, 280 to 420 V, 60 kWh: 95S4P | +1.2 % | heat at continuous power | 0.898 kW | 0.887 kW |
| LTO, 550 to 870 V, 40 kWh, 300 kW peak: 308S7P | +0.8 % | heat at continuous power | 0.927 kW | 0.919 kW |
| **Limit.** NMC at its continuous limit, 2C: 96S4P | +1.2 % | heat at continuous power | 3.36 kW | 3.32 kW |
| **Limit.** LFP discharged cold, resistance x 2.5 all along: 217S3P | −62 % | heat at continuous power | 2.04 kW | 5.44 kW |

**Valid for.** Cells in series and parallel, energy, heat at room temperature.

**Cause of the gap.** The heat tile uses the warm resistance. Cold, with 2.5 times more resistance, the pack makes 2.7 times more heat and gives 3 % less energy.

**Do not use it when** you size the thermal system for a cold start from the heat tile.

</div>

<div class="tool" markdown="1">

#### <a id="data-center-battery-calculator"></a>Data center battery

Compared with: separate discharge with a battery model. Mean gap 0.8 % in normal use, 24 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/data-center-battery-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 1 MW of IT, 2 h | +0.1 % | energy to install for the backup | 5.48 MWh | 5.48 MWh |
| 5 MW of IT, 4 h, PUE 1.3 | +0.8 % | energy to install for the backup | 35.6 MWh | 35.3 MWh |
| 20 MW, 1 h, 1C containers | −1.3 % | energy to install for the backup | 32.9 MWh | 33.3 MWh |
| **Limit.** 2 MW, 10 min, 6C cabinets, efficiency kept at its 0.5C value | −16 % | energy to install for the backup | 0.457 MWh | 0.543 MWh |
| **Limit.** 2 MW, 5 min, 10C cabinets, efficiency kept at its 0.5C value | −33 % | energy to install for the backup | 0.228 MWh | 0.342 MWh |

**Valid for.** Discharges of one hour or more.

**Cause of the gap.** One efficiency for every duration. The 96 % of a two-hour discharge does not hold for ten minutes: the energy to install is 19 % above the page at 6C, 50 % above at 10C.

**Do not use it when** the autonomy is under 30 minutes, unless you enter the efficiency at that rate.

</div>

<div class="tool" markdown="1">

#### <a id="bess-sizing-calculator"></a>BESS sizing

Compared with: separate dispatch, rainflow package, published ageing laws. Mean gap 0.0 % in normal use, 20 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/bess-sizing-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| peak shaving above 95 kW, daily profile | 0.0 % | capacity lost after the last year | 18.8 % | 18.8 % |
| solar self-consumption, 80 % of the maximum | 0.0 % | usable energy | 170 kWh | 170 kWh |
| peak shaving, 35 C, 20 to 80 % window | 0.0 % | capacity lost after the last year | 21.4 % | 21.4 % |
| **Limit.** same peaks measured every 15 min, +/- 20 % inside the hour | −7.8 % | cycles per year | 292 | 317 |
| **Limit.** solar self-consumption over a year with cloudy days | +81 % | cycles per year | 292 | 161 |

**Valid for.** One typical day that repeats, hourly profile.

**Cause of the gap.** One day repeated 365 times. With cloudy days the battery cycles 45 % less and loses less capacity. With the peaks measured every 15 minutes it needs 3 % more energy. The page gives 1.9 points of capacity lost a year; 21 home systems followed for years lost 2 to 3 (Figgener et al., 2024).

**Do not use it when** the profile changes a lot from one day to the next, or demand is billed over 10 or 15 minutes.

</div>

### Solar and cables

<div class="tool" markdown="1">

#### <a id="pv-string-sizing-calculator"></a>PV string sizing

Compared with: one-diode model (pvlib, CEC database). Mean gap 1.6 % in normal use, 4 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/pv-string-sizing-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 350 W mono, -10 to 40 C | +5.6 % | largest number of modules in series | 19 | 18 |
| 330 W poly, 0 to 45 C | −2.4 % | operating voltage, hottest hour | 28.9 V | 29.6 V |
| CdTe thin film, -5 to 40 C, 1500 V | +1.9 % | open-circuit voltage, coldest hour | 95.7 V | 93.9 V |
| **Limit.** mono at -35 C with the snow reflecting 1200 W/m2 | −2.3 % | operating voltage, hottest hour | 31.5 V | 32.2 V |
| **Limit.** mono on a roof with no air gap, 40 C, cell 25 K hotter than NOCT | +12 % | operating voltage, hottest hour | 30.6 V | 27.3 V |

**Valid for.** Open racks, irradiance up to 1000 W/m², crystalline silicon and CdTe.

**Cause of the gap.** Straight-line coefficients. The coldest voltage is up to 1.1 % too low, enough to accept 19 modules where the model accepts 18. On a roof without air gap the modules run hotter than NOCT says and the voltage is 11 % lower.

**Do not use it when** the coldest string voltage is within 2 % of the inverter's limit, or the modules lie flat on a roof.

</div>

<div class="tool" markdown="1">

#### <a id="mppt-charge-controller-calculator"></a>MPPT charge controller

Compared with: one-diode model (pvlib), battery with a resistance. Mean gap 0.0 % in normal use, 141 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/mppt-charge-controller-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 350 W module, 800 W/m2, 48 C, 24 V battery | 0.0 % | charge current | 9.43 A | 9.43 A |
| same, 12 V battery, 15 A limit | 0.0 % | charge current | 15 A | 15 A |
| same, 48 V battery, 400 W/m2 | 0.0 % | charge current | 2.42 A | 2.42 A |
| **Limit.** nameplate power typed for a summer noon, cell at 68 C | +28 % | charge current | 13 A | 10.1 A |
| **Limit.** nameplate power typed for a hazy day, 300 W/m2 | +253 % | charge current | 13.1 A | 3.7 A |

**Valid for.** Choice of the controller. Charge current, if you enter the PV power of the real sun and temperature.

**Cause of the gap.** The page converts the power you type. Nameplate power hardly ever appears: the current is 28 % too high on a hot noon and 253 % too high under a hazy sky. For choosing the controller, that is the safe side.

**Do not use it when** you estimate the energy of a day from the nameplate power.

</div>

<div class="tool" markdown="1">

#### <a id="inverter-size-calculator"></a>Inverter size

Compared with: ngspice, battery, cables and inverter at constant power. Mean gap 0.0 % in normal use, 10 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/inverter-size-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 905 W fridge and lights on 24 V | 0.0 % | battery current at start | 78.9 A | 78.9 A |
| 2.2 kW pump on 48 V | 0.0 % | battery current at start | 140 A | 140 A |
| 300 W of electronics on 12 V | 0.0 % | battery current while running | 28.4 A | 28.4 A |
| **Limit.** first case, battery and cables of 25 mΩ | −22 % | battery current at start | 78.9 A | 101 A |
| **Limit.** first case, rms battery current for the fuse | −30 % | battery current at start | 78.9 A | 112 A |

**Valid for.** Apparent power, always. Battery current with a stiff battery, average value.

**Cause of the gap.** The battery voltage falls and the current rises: 25 mΩ on 24 V add 27 % at start-up. The current of a single-phase inverter also pulses at twice the mains frequency: its rms value is 27 % above the average in steady state, 42 % at start-up.

**Do not use it when** you choose the fuse or the cable from the average battery current: take 1.3 times the value.

</div>

<div class="tool" markdown="1">

#### <a id="dc-voltage-drop-calculator"></a>DC voltage drop

Compared with: NEC conductor table (chapter 9, table 8), ngspice. Mean gap 4.5 % in normal use, 23 % at the limits. [Open the calculator](https://yasser-engineering.com/tools/dc-voltage-drop-calculator/)

| Case | Largest gap | On | Calculator | Reference |
|---|---|---|---|---|
| 10 AWG copper at 75 C, 20 m loop | +5.0 % | voltage drop | 0.94 V | 0.895 V |
| 2 AWG copper at 75 C, 20 m loop | +4.2 % | voltage drop | 0.663 V | 0.636 V |
| 4/0 AWG copper at 75 C, 20 m loop | +4.4 % | voltage drop | 0.525 V | 0.503 V |
| **Limit.** 48 V feeding a 5 kW converter that holds its power | −7.9 % | voltage drop | 3.51 V | 3.81 V |
| **Limit.** 2 m link at 250 A with four lugs (20 uohm each) and a fuse (0.2 mΩ) | −38 % | voltage drop | 0.115 V | 0.185 V |

**Valid for.** Resistive load, link longer than a few metres.

**Cause of the gap.** The page uses the maximum resistances of IEC 60228, 4 to 5 % above the NEC values: safe side. A converter that holds its power draws more current as the voltage falls, 8 % more drop here. On a 2 m link, lugs and fuse make 38 % of the drop.

**Do not use it when** the link is shorter than 3 m, or a converter hangs at the end and the drop exceeds 5 %.

</div>

## Limits of this work

- The pages, their checks and this report have the same author and were all made with AI assistance. A reader who runs `run_all.py` and changes the cases does a better review than the author can.
- A simulation is a model. The circuits use simple switches and simple transistor models. They show what a formula ignores, not what a board will do.
- The cases were chosen, not drawn at random. Another choice gives other percentages.
- Eight sets of measurements and one field study had enough data to be used. Most of them test the data typed as much as the formula.
- The comparison with the NEC table checks the resistance of the copper, not the temperature of the cable.

## Sources

Texas Instruments: SNVU545A (LM5145EVM-HD-20A), SLVT223 (PMP31342), UCC28180 data sheet. Wolfspeed: PRD-08373, PRD-08904, data sheets C3M0075120K and E3M0075120J2 (rev. 3). Nexperia: AN11160 rev. 3.1. TDK: data sheets B66365, B66367, B66395, B66397. Samsung SDI: INR21700-50E specification. Yuasa: NP7-12 data sheet. Shah and London, *Laminar Flow Forced Convection in Ducts*, 1978. McLyman, *Transformer and Inductor Design Handbook*. Naumann et al., J. Energy Storage 17 (2018) and J. Power Sources 451 (2020). Madani et al., J. Phys.: Conf. Ser. 2382 (2022) 012004. Figgener et al., Nature Energy 9 (2024) 1438. NFPA 70 (NEC), chapter 9, table 8. ASTM E1049-85. pvlib python 0.16.2. ngspice 42.
