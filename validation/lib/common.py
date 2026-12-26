"""Rows, gaps and CSV output shared by every check."""
import csv, json, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIG = ROOT / "figures"
FIELDS = ["tool", "case", "zone", "quantity", "unit", "calculator", "reference", "gap_pct", "note"]


def gap(calc, ref, unit=""):
    """Calculator against reference, in %. For dB the gap is taken on the linear amplitude."""
    if unit in ("dB", "dBuV"):
        return (10 ** ((calc - ref) / 20) - 1) * 100
    return (calc - ref) / abs(ref) * 100 if ref else (0.0 if calc == ref else math.inf)


class Sheet:
    """Collects the comparisons of one calculator. zone = 'normal' or 'limit'."""

    def __init__(self, tool, method):
        self.tool, self.method, self.rows, self.inputs = tool, method, [], {}

    def case(self, name, inputs, zone="normal"):
        self.cur, self.zone = name, zone
        self.inputs[name] = {"zone": zone, "inputs": inputs}

    def add(self, quantity, unit, calc, ref, note=""):
        calc, ref = float(calc), float(ref)
        self.rows.append(dict(tool=self.tool, case=self.cur, zone=self.zone, quantity=quantity, unit=unit,
                              calculator=calc, reference=ref, gap_pct=gap(calc, ref, unit), note=note))

    def save(self):
        DATA.mkdir(exist_ok=True)
        with open(DATA / f"{self.tool}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FIELDS)
            w.writeheader()
            for r in self.rows:
                w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
        (DATA / f"{self.tool}_inputs.json").write_text(
            json.dumps({"method": self.method, "cases": self.inputs}, indent=1, ensure_ascii=False), encoding="utf-8")
        return self

    def stats(self, zone=None):
        g = [abs(r["gap_pct"]) for r in self.rows if zone in (None, r["zone"])]
        return (sum(g) / len(g), max(g)) if g else (float("nan"),) * 2

    def show(self):
        last = None
        for r in self.rows:
            if r["case"] != last:
                last = r["case"]
                print(f"[{r['zone']}] {last}")
            print(f"   {r['quantity'][:40]:40} {r['calculator']:10.5g} {r['reference']:10.5g} {r['unit']:5} {r['gap_pct']:+7.2f} % {r['note']}")
        return self
