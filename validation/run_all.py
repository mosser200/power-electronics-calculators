#!/usr/bin/env python3
"""Runs every check again and rebuilds data/summary.csv.

    python run_all.py                    everything, about four minutes on two cores
    python run_all.py --only llc emi     some checks, by the name of their file in checks/
    python run_all.py --summary          only rebuild the summary from data/*.csv
    python run_all.py --figures          only redraw the figures

Needs ngspice 42 (in the PATH, or in the NGSPICE variable), Python 3.10 or later and requirements.txt. Node is used once, for live/runtime_profile.js."""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
CHECKS = ["dcdc", "llc", "three_phase", "lcl_filter", "lc_filter", "emi", "snubber", "precharge", "dc_link", "gate_driver", "power_factor", "shunt",
          "insulation", "loss", "inductor", "thermal", "batteries", "solar", "manufacturers"]
FAMILY = {
    "circuits": ["dcdc-power-stage-designer", "llc-resonant-converter-calculator", "three-phase-inverter-calculator", "lcl-filter-designer",
                 "lc-filter-calculator", "emi-filter-calculator", "snubber-calculator", "precharge-calculator", "dc-link-capacitor-calculator",
                 "gate-driver-calculator", "power-factor-calculator", "current-sense-shunt-calculator", "bms-isolation-imd-calculator",
                 "power-semiconductor-loss-calculator", "inductor-design-calculator"],
    "thermal and batteries": ["battery-heat-generation-calculator", "battery-cold-plate-calculator", "heatsink-thermal-calculator",
                              "cell-balancing-calculator", "battery-life-calculator", "battery-c-rate-calculator", "battery-pack-designer",
                              "data-center-battery-calculator", "bess-sizing-calculator"],
    "solar and cables": ["pv-string-sizing-calculator", "mppt-charge-controller-calculator", "inverter-size-calculator", "dc-voltage-drop-calculator"],
}


def one(name):
    t = time.time()
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-m", f"checks.{name}"], cwd=ROOT, env=env, capture_output=True, text=True)
    print(f"{name:15} {'done' if r.returncode == 0 else 'FAILED'} in {time.time() - t:.0f} s", flush=True)
    if r.returncode:
        print(r.stderr[-2000:])
    return r.returncode


def runtime_profile():
    if shutil.which("node"):
        out = subprocess.run(["node", "live/runtime_profile.js"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        (ROOT / "data" / "runtime_profile.csv").write_text("\n".join(l for l in out.split("\n") if l.startswith(('"', "case"))) + "\n", encoding="utf-8")


def summary():
    rows = []
    for fam, tools in FAMILY.items():
        for t in tools:
            with open(ROOT / "data" / f"{t}.csv", encoding="utf-8") as f:
                R = list(csv.DictReader(f))
            method = json.loads((ROOT / "data" / f"{t}_inputs.json").read_text(encoding="utf-8"))["method"]
            r = dict(family=fam, tool=t, reference=method)
            for z in ("normal", "limit"):
                g = [x for x in R if x["zone"] == z]
                w = max(g, key=lambda x: abs(float(x["gap_pct"])))
                r |= {f"{z}_cases": len({x["case"] for x in g}), f"{z}_values": len(g), f"{z}_mean_gap_pct": f"{sum(abs(float(x['gap_pct'])) for x in g) / len(g):.3g}",
                      f"{z}_largest_gap_pct": f"{float(w['gap_pct']):.3g}", f"{z}_largest_gap_on": f"{w['quantity']} ({w['case']})"}
            b = [x for x in R if x["zone"] == "bound"]
            r["conservative_bounds"] = len(b)
            rows.append(r)
    with open(ROOT / "data" / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--only", nargs="+", choices=CHECKS + ["corrections"])
    a.add_argument("--summary", action="store_true")
    a.add_argument("--figures", action="store_true")
    a = a.parse_args()
    bad = 0
    if not (a.summary or a.figures):
        names = [n for n in (a.only or CHECKS) if n != "corrections"]
        with ThreadPoolExecutor(max(1, (os.cpu_count() or 2))) as pool:
            bad = sum(pool.map(one, names))
        if not a.only or "corrections" in a.only:
            runtime_profile()
            bad += one("corrections")
    if not a.figures:
        for r in summary():
            print(f"{r['tool']:38} normal {float(r['normal_mean_gap_pct']):6.2f} / {float(r['normal_largest_gap_pct']):+7.2f} %   limit {float(r['limit_mean_gap_pct']):6.2f} / {float(r['limit_largest_gap_pct']):+8.2f} %")
    if (a.figures or not (a.summary or a.only)) and (ROOT / "figures.py").exists():
        subprocess.run([sys.executable, "figures.py"], cwd=ROOT, check=True)
    sys.exit(1 if bad else 0)
