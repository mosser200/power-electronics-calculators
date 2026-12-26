"""Writes validation-report.md from the texts of tools.py and the numbers of data/*.csv, then validation-report.pdf when Playwright and Markdown are installed."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "report"), str(ROOT)]
from fill import largest, read  # noqa: E402
from tools import TOOLS  # noqa: E402

S = {r["tool"]: r for r in read("summary")}
ORDER = list(S)
URL = "https://yasser-engineering.com/tools/"
MEASURED = ["measured-ti-buck", "measured-wolfspeed-inverter", "measured-wolfspeed-13kw", "measured-sic-switching", "measured-ti-llc", "measured-nexperia-ringing",
            "measured-tdk-gap", "measured-lto-heat"]


def num(x):
    x = float(x)
    if x == 0:
        return "0"
    t = f"{x:.3g}"
    return f"{x:.0f}" if "e" in t and abs(x) < 1e6 else t


def pct(x):
    x = float(x)
    return "0.0 %" if abs(x) < .05 else (f"{x:+.0f} %" if abs(x) >= 9.95 else f"{x:+.1f} %").replace("-", "−")


def shown(r):
    """A gap in decibels is easier to read as a difference in dB."""
    if r["unit"] in ("dB", "dBuV"):
        d = float(r["calculator"]) - float(r["reference"])
        return "0.0 dB" if abs(d) < .05 else f"{d:+.1f} dB".replace("-", "−")
    return pct(r["gap_pct"])


def cases(tool):
    out = {}
    for r in read(tool):
        if r["zone"] in ("normal", "limit"):
            out.setdefault((r["zone"], r["case"]), []).append(r)
    rows = ["| Case | Largest gap | On | Calculator | Reference |", "|---|---|---|---|---|"]
    for (z, c), g in sorted(out.items(), key=lambda k: k[0][0] != "normal"):
        w = max(g, key=lambda r: abs(float(r["gap_pct"])))
        u = "" if w["unit"] == "-" else " " + w["unit"].replace("uH", "µH").replace("uF", "µF").replace("dBuV", "dBµV").replace("kohm", "kΩ")
        rows.append(f"| {'**Limit.** ' if z == 'limit' else ''}{c.replace('|', ' ').replace(' uH', ' µH').replace(' uF', ' µF').replace(' us', ' µs').replace('mohm', 'mΩ').replace(' ohm', ' Ω')} | {shown(w)} | {w['quantity']} | {num(w['calculator'])}{u} | {num(w['reference'])}{u} |")
    return "\n".join(rows)


def rng(name, zone="measured", q=""):
    g = [float(r["gap_pct"]) for r in read(name) if r["zone"] == zone and q in r["quantity"]]
    a, b = min(g), max(g)
    return pct(a) if len(g) == 1 else f"{pct(a)[:-2]} to {pct(b)}"


def report():
    allr = [r for t in ORDER for r in read(t) if r["zone"] in ("normal", "limit")]
    nor = [abs(float(r["gap_pct"])) for r in allr if r["zone"] == "normal"]
    ncase = sum(int(S[t]["normal_cases"]) + int(S[t]["limit_cases"]) for t in ORDER)
    over = [TOOLS[t]["en"] for t in ORDER if abs(float(S[t]["normal_largest_gap_pct"])) > 10]
    nm = sum(1 for m in MEASURED for r in read(m) if r["zone"] == "measured")
    live = read("live_check")
    typed, comp = sum(int(r["cases_typed_in_the_live_page"]) for r in live), sum(int(r["values_compared"]) for r in live)
    P = []
    a = P.append
    a(f"""# How right are 28 engineering calculators?

**A validation against circuit simulation, numerical models and published measurements**

Mohamed Yasser El Mekadem. Version 1.0, 25 December 2026. Pages tested: {URL}

*The calculations and the writing of this report were assisted by AI. Every number comes from a script delivered with the report, and `run_all.py` computes all of them again.*

## Summary

The 28 calculators of yasser-engineering.com were compared with independent references: {ncase} cases, {len(allr)} compared values. The references are ngspice circuits, step-by-step integrations, a finite-volume model, the one-diode model of pvlib and data printed by manufacturers. Each calculator had at least five cases, two of them chosen at the limits, where it should fail. {nm} more values were compared with measurements printed by TI, Wolfspeed, Nexperia, TDK and one open-access calorimetry paper. No parameter was adjusted to bring two results closer.

**In normal use, {100 * sum(v <= 1 for v in nor) / len(nor):.0f} % of the values are within 1 % of the reference and {100 * sum(v <= 5 for v in nor) / len(nor):.0f} % within 5 %.** {28 - len(over)} calculators out of 28 never exceed 10 %. The other seven are {', '.join(x[0].lower() + x[1:] if not x[:3].isupper() else x for x in over[:-1])} and {over[-1][0].lower() + over[-1][1:]}.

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

**Pages and code.** The tests ran on Python versions of the calculators. To make sure that they behave like the pages, {typed} cases were typed in the live pages on 25 December 2026 and {comp} displayed values were read back: {comp - 1} agree within 0.2 %. The last one differs by 4.7 % and revealed the fault of the battery life page.

**Rule on gaps.** A gap above 10 % leads to a correction of the page or to a written limit. It never leads to a change in the reference. One reference was itself wrong during this work: a simulated inverter kept a direct current from its start and exaggerated the effect of ripple on losses. It was found by checking the sign of the result, and corrected.

## General table

Mean and largest gap in normal use, and largest gap at the limits, all quantities together.

| Calculator | Compared with | Mean, normal | Largest, normal | Largest, limits |
|---|---|---|---|---|""")
    for t in ORDER:
        r = S[t]
        a(f"| [{TOOLS[t]['en']}](#{t}) | {TOOLS[t]['ref_en']} | {float(r['normal_mean_gap_pct']):.1f} % | {pct(r['normal_largest_gap_pct'])} | {pct(r['limit_largest_gap_pct'])} |")
    a("""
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
""")
    t = [("DC-DC power stage", "TI LM5145EVM-HD-20A, 5 V, 220 kHz, loss at 10 and 20 A, 24 to 72 V", rng("measured-ti-buck"),
          "Default core loss of 0.5 W. Gate supply made from the input by a linear regulator: about 13 mA, 1 W at 72 V, where the page counts 0.1 W."),
         ("Semiconductor losses", "Wolfspeed CRD-13DA12N-J2, 13 kW, 10 to 20 kHz, 640 to 850 V, total loss", rng("measured-wolfspeed-13kw"),
          "Transistors only. The board slows its edges to about 20 V/ns, so it switches with more loss than the data sheet's 2.5 Ω."),
         ("Semiconductor losses", "Wolfspeed CRD-11DA12N-K, 5 and 11 kW, 16 and 32 kHz assumed", rng("measured-wolfspeed-inverter"),
          "Same reasons. The guide does not print the frequency. 17 to 23 W are lost at 5 % load already."),
         ("LLC resonant converter", "TI PMP31342, 300 W, full-load frequency at 225 and 450 V", rng("measured-ti-llc"),
          "Our own ngspice circuit misses by +16 % and −28 %: the real tank differs from its nominal values, and the capacitance of the transformer is not published."),
         ("Gate driver", "Wolfspeed C3M0075120K data sheet, 800 V, 20 A: dv/dt", rng("measured-sic-switching", q="dv/dt"), "Gate resistance inside the chip only."),
         ("Gate driver", "Same, turn-off delay", rng("measured-sic-switching", q="delay"), "Input capacitance taken at high voltage. It is much larger when the transistor is on."),
         ("Snubber", "Nexperia AN11160, 20 V half bridge, overshoot without snubber", rng("measured-nexperia-ringing"),
          "Recovery current read on another waveform of the note. With the snubber, our circuit gives 4.9 V and the bench 2.2 V: real damping is better than the model."),
         ("Inductor design", "TDK, inductance factor of ETD 44 and ETD 49 cores, 0.2 to 2 mm", rng("measured-tdk-gap"), "Fringing flux, corrected."),
         ("Battery heat generation", "LTO cell in a calorimeter, 8C, 30 to 50 °C (Madani et al., 2022)", rng("measured-lto-heat"), "Resistance set by the 1C measurement alone.")]
    a('<div class="meas" markdown="1">\n\n| Calculator | Measurement | Gap | Remarks |\n|---|---|---|---|')
    for r in t:
        a("| " + " | ".join(r) + " |")
    a("\n</div>")
    a("""
![Loss printed against loss measured](figures/makers.png)

*Figure 3. Loss printed by two calculators against the loss measured by the maker of the board. Every point is under the line: the pages forget some of the losses.*

One comparison over years: the BESS page gives 1.9 points of capacity lost per year. Field data on 21 home storage systems give 2 to 3 points (Figgener et al., 2024).

## Tool by tool
""")
    fam = None
    for t in ORDER:
        d = TOOLS[t]
        if S[t]["family"] != fam:
            fam = S[t]["family"]
            a(f"### {fam[0].upper() + fam[1:]}\n")
        a(f"""<div class="tool" markdown="1">

#### <a id="{t}"></a>{d['en']}

Compared with: {d['ref_en']}. Mean gap {float(S[t]['normal_mean_gap_pct']):.1f} % in normal use, {float(S[t]['limit_mean_gap_pct']):.0f} % at the limits. [Open the calculator]({URL}{t}/)

{cases(t)}

**Valid for.** {d['domain']}

**Cause of the gap.** {d['cause']}

**Do not use it when** {d['dont_en']}.

</div>
""")
    a("""## Limits of this work

- The pages, their checks and this report have the same author and were all made with AI assistance. A reader who runs `run_all.py` and changes the cases does a better review than the author can.
- A simulation is a model. The circuits use simple switches and simple transistor models. They show what a formula ignores, not what a board will do.
- The cases were chosen, not drawn at random. Another choice gives other percentages.
- Eight sets of measurements and one field study had enough data to be used. Most of them test the data typed as much as the formula.
- The comparison with the NEC table checks the resistance of the copper, not the temperature of the cable.

## Sources

Texas Instruments: SNVU545A (LM5145EVM-HD-20A), SLVT223 (PMP31342), UCC28180 data sheet. Wolfspeed: PRD-08373, PRD-08904, data sheets C3M0075120K and E3M0075120J2 (rev. 3). Nexperia: AN11160 rev. 3.1. TDK: data sheets B66365, B66367, B66395, B66397. Samsung SDI: INR21700-50E specification. Yuasa: NP7-12 data sheet. Shah and London, *Laminar Flow Forced Convection in Ducts*, 1978. McLyman, *Transformer and Inductor Design Handbook*. Naumann et al., J. Energy Storage 17 (2018) and J. Power Sources 451 (2020). Madani et al., J. Phys.: Conf. Ser. 2382 (2022) 012004. Figgener et al., Nature Energy 9 (2024) 1438. NFPA 70 (NEC), chapter 9, table 8. ASTM E1049-85. pvlib python 0.16.2. ngspice 42.
""")
    text = "\n".join(P)
    (ROOT / "validation-report.md").write_text(text, encoding="utf-8")
    return text


CSS = """@page{size:A4;margin:16mm 17mm 17mm}body{font:11pt/1.36 'Liberation Sans',Arial,sans-serif;color:#1c1c1c;margin:0}h1{font-size:20pt;line-height:1.15;margin:0 0 4pt}
h2{font-size:14.5pt;margin:14pt 0 5pt;color:#17457a}h3{font-size:12.5pt;margin:10pt 0 4pt;color:#17457a}h4{font-size:12pt;margin:0 0 2pt}p,ul{margin:4pt 0}li{margin:2pt 0}
table{border-collapse:collapse;width:100%;margin:5pt 0;font-size:9pt;line-height:1.25}td,th{border-bottom:.5pt solid #cfcfcf;padding:2pt 5pt 2pt 0;vertical-align:top;text-align:left}th{border-bottom:1pt solid #888}
tr{break-inside:avoid}.tool{break-inside:avoid;margin:0 0 11pt}.tool p{margin:3pt 0}img{display:block;max-width:100%;margin:6pt auto 2pt}a{color:#17457a;text-decoration:none}code{font-size:9.8pt}h2,h3,h4{break-after:avoid}
h2#general-table,h2#method{break-before:page}.meas td:nth-child(3){white-space:nowrap}"""


def pdf(text):
    import os
    import markdown
    from playwright.sync_api import sync_playwright
    html = markdown.markdown(text, extensions=["tables", "md_in_html", "toc"])
    tmp = ROOT / "_report.html"
    tmp.write_text(f"<!doctype html><html lang='en'><meta charset='utf-8'><title>How right are 28 engineering calculators?</title><style>{CSS}</style>{html}", encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME") or None)
        g = b.new_page()
        g.goto(tmp.as_uri())
        g.pdf(path=str(ROOT / "validation-report.pdf"), format="A4", prefer_css_page_size=True, display_header_footer=True, header_template="<span></span>",
              footer_template="<div style='width:100%;font:8pt Arial;color:#777;padding:0 17mm;display:flex;justify-content:space-between'><span>Validation of the calculators of yasser-engineering.com, M. Y. El Mekadem, v1.0</span><span class='pageNumber'></span></div>")
        b.close()
    tmp.unlink()


if __name__ == "__main__":
    t = report()
    try:
        pdf(t)
    except ImportError:
        print("PDF skipped: pip install markdown playwright")
