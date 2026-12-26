# Validation of 28 engineering calculators

Data, circuits and code behind `validation-report.pdf`: the 28 calculators of https://yasser-engineering.com/tools/ compared with ngspice, step-by-step integrations, a finite-volume model, pvlib and published measurements.

Author: Mohamed Yasser El Mekadem. The calculations and the writing were assisted by AI.

## Run it again

You need ngspice 42, Python 3.10 or later, and Node for one script.

```
sudo apt-get install ngspice nodejs
pip install -r requirements.txt
python run_all.py
```

About two minutes on two cores. On Windows, set the variable `NGSPICE` to the path of `ngspice_con.exe`.

| Command | What it does |
|---|---|
| `python run_all.py` | every check, the corrections, the summary and the figures |
| `python run_all.py --only llc emi` | some checks, by the name of their file in `checks/` |
| `python run_all.py --summary` | rebuilds `data/summary.csv` only |
| `python report/build_report.py` | writes the report again from the data (PDF: `pip install markdown playwright`) |

## Folders

| Folder | Content |
|---|---|
| `calculators/` | the 28 calculators as Python functions |
| `checks/` | one file per check: the cases, the reference, the comparison |
| `circuits/` | the ngspice netlists written by the checks; each one runs alone with `ngspice -b file.cir` |
| `data/` | one CSV per calculator, its inputs in JSON, `summary.csv`, `corrections.csv`, `live_check.csv`; `published/` holds the figures copied from manufacturers' documents, with their source |
| `live/` | the fault of the battery life page reproduced in JavaScript, and the exact code changes for six pages |
| `report/` | texts of the report and the script that builds it |

## Columns of the CSV files

`zone` is `normal`, `limit` (a case chosen where the calculator should fail), `bound` (the page gives a safe bound, left out of the statistics), `measured` (published measurement) or `simulation` (our circuit against the measurement). `gap_pct` is calculator minus reference, divided by the reference; for decibels it is taken on the amplitude.

## Change a case

Open the file in `checks/`, edit the list at the top, run it with `--only`. If you find a case where a calculator fails and the report does not say so, that is useful: write to the address on the contact page of the site.

## Licence

Code: MIT, see `LICENSE`. Figures of manufacturers stay theirs; they are quoted for comparison.
