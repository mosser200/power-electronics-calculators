"""Writes corrections.md (French) and encadres.json from the data and the texts."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "report")]
from fill import fill, read  # noqa: E402
from tools import TOOLS  # noqa: E402

P = json.loads((ROOT / "live" / "patches.json").read_text(encoding="utf-8"))
C = read("corrections")
FR = {"dcdc-power-stage-designer": "calcul-convertisseur-dc-dc", "llc-resonant-converter-calculator": "calcul-convertisseur-llc", "three-phase-inverter-calculator": "calcul-onduleur-triphase",
      "lcl-filter-designer": "calcul-filtre-lcl", "lc-filter-calculator": "calcul-filtre-lc", "emi-filter-calculator": "calcul-filtre-cem", "snubber-calculator": "calcul-snubber-rc",
      "precharge-calculator": "calcul-resistance-precharge", "dc-link-capacitor-calculator": "calcul-condensateur-bus-continu", "gate-driver-calculator": "calcul-driver-de-grille",
      "power-factor-calculator": "calcul-facteur-de-puissance", "current-sense-shunt-calculator": "calcul-shunt-mesure-courant", "bms-isolation-imd-calculator": "calcul-isolement-batterie",
      "power-semiconductor-loss-calculator": "calcul-pertes-semi-conducteur", "inductor-design-calculator": "calcul-inductance-ferrite",
      "battery-heat-generation-calculator": "calcul-echauffement-batterie", "battery-cold-plate-calculator": "calcul-plaque-froide-batterie", "heatsink-thermal-calculator": "calcul-dissipateur-thermique",
      "cell-balancing-calculator": "calcul-equilibrage-cellules", "battery-life-calculator": "calcul-autonomie-batterie", "battery-c-rate-calculator": "calcul-regime-c-batterie",
      "battery-pack-designer": "conception-pack-batterie-calcul", "data-center-battery-calculator": "calculateur-batterie-data-center", "bess-sizing-calculator": "calcul-dimensionnement-bess",
      "pv-string-sizing-calculator": "calcul-string-photovoltaique", "mppt-charge-controller-calculator": "calcul-regulateur-mppt", "inverter-size-calculator": "calcul-puissance-onduleur",
      "dc-voltage-drop-calculator": "calcul-chute-de-tension-dc"}


def f(x, d=1):
    return f"{float(x):+.{d}f}".replace("-", "−").replace(".", ",")


def n(x):
    return f"{float(x):.4g}".replace(".", ",")


def rows(tool, q=""):
    out = ["| Cas | Grandeur | Référence | Page | Écart | Après correction | Écart |", "|---|---|---|---|---|---|---|"]
    for r in C:
        if r["tool"] == tool and q in r["quantity"]:
            out.append(f"| {r['case']} | {r['quantity']} ({r['unit']}) | {n(r['reference'])} | {n(r['before'])} | {f(r['gap_before_pct'])} % | {n(r['after'])} | {f(r['gap_after_pct'])} % |")
    return "\n".join(out)


def code(tool):
    out = []
    for lang, name in (("en", "Page EN"), ("fr", "Page FR")):
        if lang == "fr" and P[tool]["fr"] == P[tool]["en"]:
            out.append("Page FR : même remplacement.")
            continue
        out.append(f"**{name}**\n")
        for k, (a, b) in enumerate(P[tool][lang], 1):
            out.append(f"{k}. Chercher\n\n```js\n{a}\n```\n\nRemplacer par\n\n```js\n{b}\n```\n")
    return "\n".join(out)


HEAD = {
    "snubber-calculator": ("1. Snubber : la puissance de R_S est 2,4 fois trop faible",
        "La tuile applique l'équation 26 de l'AN11160, qui compte un seul front. Sur un cycle complet, R_S dissipe aussi la décharge de C_S et la charge de la capacité parasite. C'est la correction la plus urgente : un lecteur peut choisir une résistance trop petite.",
        "`src/power_electronics_calculators/snubber.py`, ligne 56 :\n\n```python\nP26=fs * (Cu * V * V + 0.5 * C * V * V + 0.5 * L * I * I),\n```"),
    "power-factor-calculator": ("2. PFC : l'ondulation « crête à crête » est une amplitude",
        "Le courant à deux fois la fréquence du réseau a pour amplitude I_OUT. L'équation 60 de TI donne donc l'amplitude de la tension, et la page l'affiche comme une valeur crête à crête. Le contrôle « moins de x % » est corrigé par le même changement : il devient deux fois plus sévère.",
        "`power_factor.py`, ligne 84 :\n\n```python\nVpp = Iout / (2 * math.pi * fl * Cu)\n```"),
    "inductor-design-calculator": ("3. Inductance : l'entrefer ignore l'épanouissement du flux",
        "L'entrefer corrigé g est la solution de g = g0·F(g), avec F = 1 + g/√Ae·ln(2G/g) (McLyman) et une hauteur de fenêtre G prise à 0,31·le. Au-delà de 2 mm, l'entrefer corrigé reste 1 à 17 % trop long par rapport aux données de TDK.",
        "`inductor.py`, à la place de la ligne 63 :\n\n```python\ng0 = max(0.0, lg_cm * 10)\ng = g0\nfor _ in range(60):\n    g = g0 * (1 + g / math.sqrt(Ae) * math.log(max(0.62 * le / g, 1))) if g0 else 0.0\nr[\"l_g (mm)\"] = g\n```"),
    "battery-cold-plate-calculator": ("4. Plaque froide : canaux rectangulaires traités comme des plaques infinies",
        "Le frottement laminaire d'un rectangle dépend de son rapport hauteur/largeur : polynôme de Shah et London. La tuile « paroi en sortie » prend l'échange moyen du canal, alors que le point chaud est en sortie : elle affiche maintenant la borne, et la moyenne passe en second. Le coefficient d'échange N1 est un ajustement sur nos propres volumes finis : à présenter comme tel. La borne reste 4 à 50 % au-dessus du calcul, du côté sûr.",
        "`cold_plate.py`, lignes 141 à 147, avec `w` et `h` la largeur et la hauteur du canal :\n\n```python\nz = min(w / h, h / w)\nn1 = 5.385 - 6.072 * z + 5.852 * z**2 - 2.481 * z**3\nnu = (n1**n_exp + (2.255 * gz_bp ** (1 / 3)) ** n_exp) ** (1 / n_exp)\nf_darcy = 96 * (1 - 1.3553 * z + 1.9467 * z**2 - 1.7012 * z**3 + 0.9564 * z**4 - 0.2537 * z**5) / re\n```"),
    "battery-life-calculator": ("5. Autonomie : un pas de temps du mauvais côté de la période",
        "Avec un profil répété, `t = e % S` vaut parfois S moins un milliardième. La fonction renvoie alors le dernier palier du profil pendant tout le pas suivant. Cela arrive quand le pas de temps tombe juste, donc avec des valeurs rondes : 10 profils sur 225 faux de plus de 1 %, 5,3 % au pire. Reproduit dans `live/runtime_profile.js`.",
        "Le module Python intègre autrement et n'a pas ce défaut."),
    "lcl-filter-designer": ("6. Filtre LCL : ondulation calculée avec trop peu d'harmoniques",
        "La série s'arrête à 4 fois la fréquence de découpage. À 16 fois, l'écart passe de 10 % à 4 ou 5 %. En mode automatique, la page choisit donc une inductance un peu différente. Temps de calcul mesuré dans le navigateur : 98 ms au lieu de 35 ms.",
        "Pas de module LCL dans le dépôt."),
}


def corrections():
    P1 = ["""# Corrections à faire dans nos calculateurs

Contrôle du 25 décembre 2026. Six erreurs trouvées, plus deux améliorations et les limites à écrire. Chaque écart se recalcule avec `python run_all.py --only corrections`.

**Comment appliquer.** Chaque remplacement se fait dans le script de la page (`_ye_tool_js`). Le texte à chercher y apparaît une seule fois : vérifié le 25 décembre 2026 sur les 12 pages en ligne (6 EN, 6 FR). J'ai exécuté les scripts corrigés dans le navigateur, sans rien enregistrer sur le site : les valeurs affichées sont celles de la colonne « Après correction ». Les mêmes remplacements sont dans `live/patches.json`, plus sûr qu'un copier-coller (les espaces insécables du français y sont).

Après la mise en ligne : prendre dans `encadres.json` les phrases `en_apres_correction` et `fr_apres_correction` pour les six pages corrigées.
"""]
    for t in ("snubber-calculator", "power-factor-calculator", "inductor-design-calculator", "battery-cold-plate-calculator", "battery-life-calculator", "lcl-filter-designer"):
        h, why, py = HEAD[t]
        P1.append(f"## {h}\n\nPages : `/tools/{t}/` et `/fr/outils/{FR[t]}/`\n\n{why}\n\n{rows(t)}\n\n{code(t)}\n\n**Dépôt Python.** {py}\n")
    P1.append(f"""## Deux améliorations, à décider

### Étage DC-DC : compter les chutes dans le rapport cyclique

Utile sous 2 V de sortie. Formule pour un buck, par phase : D = (V_OUT + I·(R_DS + DCR)) / V_IN.

{rows("dcdc-power-stage-designer")}

### Driver de grille : plafonner le dv/dt à l'ouverture

La pente ne peut pas dépasser I_charge / C_OSS. Il faut un champ de plus, la capacité de sortie équivalente en temps C_o(tr) de la fiche, puis `Z = Math.min(n.vdc/K, n.ild/(1e-12*n.coss))`. Sans ce champ, écrire la limite sous le résultat.

{rows("gate-driver-calculator")}

## Limites à écrire sous le résultat

Écarts de plus de 10 % qui ne demandent pas de changer le calcul. La phrase courte est dans `encadres.json`.

| Calculateur | Ne pas l'utiliser quand |
|---|---|""")
    for t, d in TOOLS.items():
        P1.append(f"| {d['fr']} | {d['dont_fr']} |")
    P1.append("""
## Ce qui n'est pas une erreur

- Les rendements calculés sont optimistes face aux cartes mesurées. Les pages ne comptent que ce qu'elles annoncent. À dire, pas à corriger.
- La chute de tension est 4 à 5 % au-dessus de la table du NEC : la page prend les résistances maximales de la CEI 60228, du côté sûr.
- La batterie de data center est juste de 1 à 4 h. Sous 30 minutes, c'est le rendement saisi qui est faux.
""")
    (ROOT / "corrections.md").write_text("\n".join(P1), encoding="utf-8")


def typo(s):
    return re.sub(r" ([:;?!%])", "\u00a0\\1", s).replace("'", "’")


def boxes():
    out = {}
    for t, d in TOOLS.items():
        e = dict(page_en=f"/tools/{t}/", page_fr=f"/fr/outils/{FR[t]}/", en=fill(t, d["box_en"]).replace(" %", "\u00a0%"), fr=typo(fill(t, d["box_fr"], True)),
                 en_limite=f"Do not use it when {d['dont_en']}.".replace(" %", "\u00a0%"), fr_limite=typo(f"À ne pas utiliser quand {d['dont_fr']}."))
        if "after_en" in d:
            e["en_apres_correction"] = fill(t, d["after_en"]).replace(" %", "\u00a0%")
            e["fr_apres_correction"] = typo(fill(t, d["after_fr"], True))
        if "dont2_en" in d:
            e["en_limite_apres_correction"] = f"Do not use it when {d['dont2_en']}.".replace(" %", "\u00a0%")
            e["fr_limite_apres_correction"] = typo(f"À ne pas utiliser quand {d['dont2_fr']}.")
        out[t] = e
    (ROOT / "encadres.json").write_text(json.dumps({"date": "2026-12-25", "report": "validation-report.pdf", "encadres": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    corrections()
    for t, e in boxes().items():
        print(t, len(e["en"]), len(e["fr"]), "|", e["fr_limite"])
