"""Fills the numbers of tools.py from data/*.csv. {n:text|case} = normal zone, quantity contains text, case contains case; {l:...} = limit zone;
{c} or {c:text} = largest gap after the correction, from data/corrections.csv."""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "report"))
from tools import TOOLS  # noqa: E402

DATA = ROOT / "data"


def read(name):
    with open(DATA / f"{name}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fmt(x, fr=False):
    x = abs(x)
    if x < .095:
        return "sous 0,1 %" if fr else "under 0.1 %"
    s = f"{x:.0f}" if x >= 9.95 else f"{x:.1f}"
    return (s.replace(".", ",") if fr else s) + " %"


def largest(tool, zone, q="", case=""):
    g = [float(r["gap_pct"]) for r in read(tool) if r["zone"] == zone and q.lower() in r["quantity"].lower() and case.lower() in r["case"].lower()]
    if not g:
        raise KeyError((tool, zone, q, case))
    return max(g, key=abs)


def corrected(tool, q=""):
    g = [float(r["gap_after_pct"]) for r in read("corrections") if r["tool"] == tool and q.lower() in r["quantity"].lower() and " 0.2 mm" not in r["case"]]
    return max(g, key=abs)


def fill(tool, text, fr=False):
    def sub(m):
        z, _, a = m.group(1).partition(":")
        if z == "c":
            return fmt(corrected(tool, a), fr)
        q, _, c = a.partition("|")
        return fmt(largest(tool, {"n": "normal", "l": "limit"}[z], q, c), fr)
    return re.sub(r"\{([^}]*)\}", sub, text)


if __name__ == "__main__":
    for t, d in TOOLS.items():
        print(t)
        for k in ("box_en", "box_fr", "after_en", "after_fr"):
            if k in d:
                print("  ", fill(t, d[k], k.endswith("fr")))
