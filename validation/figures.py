"""Figures of the report, drawn from data/*.csv only (plain matplotlib)."""
import csv
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "report"))
from tools import TOOLS  # noqa: E402

BLUE, ORANGE, GREY, INK = "#1F5FA8", "#C8641B", "#8A8A8A", "#222222"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans"], "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
                     "legend.fontsize": 7.5, "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "savefig.dpi": 300,
                     "axes.edgecolor": "#555555", "xtick.color": INK, "ytick.color": INK})


def read(name):
    with open(ROOT / "data" / f"{name}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def overview():
    """Largest gap of each calculator, normal cases and limits, on a log axis."""
    R = read("summary")
    n, floor = len(R), .05
    fig, ax = plt.subplots(figsize=(6.7, 6.3), layout="constrained")
    for k, r in enumerate(R):
        y = n - 1 - k
        a, b = abs(float(r["normal_largest_gap_pct"])), abs(float(r["limit_largest_gap_pct"]))
        xa, xb = max(a, floor), max(b, floor)
        ax.plot([xa, xb], [y, y], color="#C9C9C9", lw=1.2, zorder=1)
        ax.plot(xb, y, marker="D", ms=5, mfc="white", mec=ORANGE, mew=1.4, ls="none", zorder=3, label="at the limits" if not k else None)
        ax.plot(xa, y, marker="o", ms=5.5, color=BLUE, ls="none", zorder=4, label="normal use" if not k else None)
    ax.axvline(10, color=INK, lw=.8, ls=(0, (4, 3)), zorder=0)
    ax.set_xscale("log")
    ax.set_xlim(.035, 4000)
    ax.set_xticks([.05, .1, 1, 10, 100, 1000], ["≤ 0.05", "0.1", "1", "10", "100", "1000"])
    ax.minorticks_off()
    ax.set_ylim(-.8, n - .2)
    ax.set_yticks(range(n), [TOOLS[r["tool"]]["en"] for r in R][::-1])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#ECECEC", lw=.7)
    ax.set_axisbelow(True)
    ax.set_xlabel("Largest gap between the calculator and its reference (%), log scale. Dashed line: 10 %")
    h, t = ax.get_legend_handles_labels()
    fig.legend(h[::-1], t[::-1], loc="outside upper left", ncols=2)
    return fig


def makers():
    """Loss computed by the page against loss measured by the maker."""
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 2.9), layout="constrained")
    b = read("measured-ti-buck")
    for k, (amp, m, c) in enumerate((("10 A", "o", BLUE), ("20 A", "s", ORANGE))):
        q = [r for r in b if r["case"].endswith(amp)]
        ax[0].plot([float(r["reference"]) for r in q], [float(r["calculator"]) for r in q], marker=m, ms=5, ls="none", color=c, label=f"{amp}, 24 to 72 V in")
    ax[0].set(xlabel="Loss measured by TI (W)", ylabel="Loss printed by the calculator (W)", xlim=(0, 12), ylim=(0, 12))
    ax[0].set_title("5 V buck, LM5145EVM-HD-20A", loc="left", fontsize=8)
    w = read("measured-wolfspeed-13kw")
    for v, m, c in (("850", "o", BLUE), ("700", "s", ORANGE), ("640", "^", "#3E7D4C")):
        q = [r for r in w if r["case"].startswith(v)]
        ax[1].plot([float(r["reference"]) for r in q], [float(r["calculator"]) for r in q], marker=m, ms=5, ls="none", color=c, label=f"{v} V, 10 to 20 kHz")
    ax[1].set(xlabel="Loss measured by Wolfspeed (W)", ylabel="Semiconductor loss printed (W)", xlim=(0, 260), ylim=(0, 260))
    ax[1].set_title("13 kW inverter, CRD-13DA12N-J2", loc="left", fontsize=8)
    for a in ax:
        m = a.get_xlim()[1]
        a.plot([0, m], [0, m], color=GREY, lw=.9, ls=(0, (4, 3)), zorder=0)
        a.text(m * .70, m * .76, "equal", rotation=45, rotation_mode="anchor", color="#6B6B6B", fontsize=7.5, ha="center", va="bottom")
        a.set_aspect("equal")
        a.grid(color="#EFEFEF", lw=.6)
        a.set_axisbelow(True)
        a.legend(loc="upper left", handletextpad=.2)
    return fig


NAMES = [("power-factor-calculator", "output ripple", "PFC output ripple"), ("snubber-calculator", "loss in Rs", "Snubber resistor power"),
         ("inductor-design-calculator", "inductance factor", "Inductance of a gapped core"), ("battery-cold-plate-calculator", "pressure drop", "Cold plate pressure drop"),
         ("battery-cold-plate-calculator", "bound", "Cold plate outlet wall, bound"), ("lcl-filter-designer", "ripple in L1", "LCL converter-side ripple"),
         ("battery-life-calculator", "runtime", "Battery life, repeated profile"), ("dcdc-power-stage-designer", "inductor ripple", "DC-DC ripple at 1 V, 40 A")]


def corrections():
    """Every reference point before and after the corrected formula."""
    R = read("corrections")
    fig, ax = plt.subplots(figsize=(6.7, 3.4), layout="constrained")
    for k, (t, q, name) in enumerate(NAMES):
        y = len(NAMES) - 1 - k
        g = [r for r in R if r["tool"] == t and q in r["quantity"]]
        for j, (f, m, c, d, face) in enumerate((("gap_before_pct", "D", ORANGE, .17, "white"), ("gap_after_pct", "o", BLUE, -.17, BLUE))):
            x = [float(r[f]) for r in g]
            ax.plot(x, [y + d] * len(x), marker=m, ms=5, mfc=face, mec=c, mew=1.3, ls="none", label=("before", "after")[j] if not k else None, zorder=3)
    ax.axvline(0, color=INK, lw=.8)
    ax.axvspan(-10, 10, color="#EEF3F9", zorder=0, lw=0)
    ax.set_yticks(range(len(NAMES)), [n[2] for n in NAMES][::-1])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(-66, 76)
    ax.set_xlabel("Gap to the reference (%). Shaded band: ± 10 %")
    ax.grid(axis="x", color="#ECECEC", lw=.7)
    ax.set_axisbelow(True)
    fig.legend(*ax.get_legend_handles_labels(), loc="outside upper left", ncols=2)
    return fig


if __name__ == "__main__":
    (ROOT / "figures").mkdir(exist_ok=True)
    for f in (overview, makers, corrections):
        fig = f()
        fig.savefig(ROOT / "figures" / f"{f.__name__}.png")
        plt.close(fig)
