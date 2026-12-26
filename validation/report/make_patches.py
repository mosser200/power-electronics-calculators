"""Writes live/patches.json: exact text to find and to put in the scripts of the pages (each text appears once)."""
import json
from pathlib import Path

NB = "\u00a0"
SNUB = ["X=O/2*(H*i.vdd*i.vdd+N*i.irm*i.irm)", "X=O*(H*i.vdd*i.vdd+.5*L*i.vdd*i.vdd+.5*N*i.irm*i.irm)"]
PFC = ["Ke=De/(2*Math.PI*2*s.fl*Ye)", "Ke=De/(2*Math.PI*s.fl*Ye)"]
IND = ["lg:1e3*Math.max(0,u)", "lg:function(x){for(var g=x,k=0;x>0&&k<60;k++)g=x*(1+g/Math.sqrt(e.Ae)*Math.log(Math.max(.62*e.le/g,1)));return g}(1e3*Math.max(0,u))"]
PLATE = [['var a,n,o,l="rect"===e.shape', 'var a,n,o,z=Math.min(e.w/e.h,e.h/e.w),N1=5.385-6.072*z+5.852*z*z-2.481*z*z*z,l="rect"===e.shape'],
         ["n=Math.pow(Math.pow(5.385,3.592)", "n=Math.pow(Math.pow(N1,3.592)"],
         ["o=5.385,a=96/p", "o=N1,a=96*(1-1.3553*z+1.9467*z*z-1.7012*Math.pow(z,3)+.9564*Math.pow(z,4)-.2537*Math.pow(z,5))/p"]]
LCL = ["var H = mf * 4 + 10", "var H = mf * 16 + 10"]
LIFE = ["for(var t=e%S,n=0,r=0;", "var t=e%S;S-t<1e-9*(1+1e-6*e)&&(t=0);for(var n=0,r=0;"]
P = {
    "snubber-calculator": dict(fr_slug="calcul-snubber-rc", en=[SNUB,
        ['"Power in R_S: (f_SW/2)·(C_S·V_DD² + L·I²) = "+m(X)+" (AN11160 eq. 26). ', '"Power in R_S, both edges of the cycle: f_SW·(C_S·V_DD² + ½·C·V_DD² + ½·L·I²) = "+m(X)+". '],
        ['"AN11160 eq. 26 at "+b(O)', '"both edges of the cycle, at "+b(O)'], ['"(f_SW/2)·(C_S·V² + L·I²), eq. 26"', '"f_SW·(C_S·V² + ½·C·V² + ½·L·I²), both edges"'],
        ["P_RS = (f_SW/2)·(C_S·V_DD² + L·I²) (eq. 26)", "P_RS = f_SW·(C_S·V_DD² + ½·C·V_DD² + ½·L·I²), both edges of the cycle; eq. 26 of AN11160 counts one edge,"]], fr=[SNUB,
        [f'"Puissance dans R_S{NB}: (f_SW/2)·(C_S·V_DD² + L·I²) = "+m(X)+" (AN11160 éq. 26). ', f'"Puissance dans R_S, sur les deux fronts du cycle{NB}: f_SW·(C_S·V_DD² + ½·C·V_DD² + ½·L·I²) = "+m(X)+". '],
        ['"AN11160 éq. 26 à "+b(O)', '"deux fronts du cycle, à "+b(O)'], ['"(f_SW/2)·(C_S·V² + L·I²), éq. 26"', '"f_SW·(C_S·V² + ½·C·V² + ½·L·I²), deux fronts"'],
        ["P_RS = (f_SW/2)·(C_S·V_DD² + L·I²) (éq. 26)", "P_RS = f_SW·(C_S·V_DD² + ½·C·V_DD² + ½·L·I²), sur les deux fronts du cycle (l’éq. 26 de l’AN11160 n’en compte qu’un),"]]),
    "power-factor-calculator": dict(fr_slug="calcul-facteur-de-puissance", en=[PFC, ['+" (TI eq. 60)"', '+" (peak to peak: 2 × TI eq. 60)"'],
        ['"I_OUT/(2π·2f_LINE·C_OUT), TI eq. 60"', '"I_OUT/(2π·f_LINE·C_OUT), twice the amplitude given by TI eq. 60"']], fr=[PFC, ['+" (TI éq. 60)"', f'+" (crête à crête{NB}: 2 × TI éq. 60)"'],
        ['"I_OUT/(2π·2f_LINE·C_OUT), TI éq. 60"', '"I_OUT/(2π·f_LINE·C_OUT), le double de l’amplitude donnée par TI éq. 60"']]),
    "inductor-design-calculator": dict(fr_slug="calcul-inductance-ferrite", en=[IND,
        ["fringing flux is no longer small, the real inductance will be noticeably higher and the turns next to the gap will heat.", "fringing flux is large. The gap already includes it (McLyman factor, within 8 % of TDK data from 0.5 to 2 mm), but the turns next to the gap will heat."],
        ["Fringing flux raises the inductance above this first-order value; measure and trim on the first sample.", "The gap includes the fringing flux (McLyman factor); measure and trim on the first sample."]], fr=[IND,
        ["le flux d’épanouissement n’est plus négligeable, l’inductance réelle sera nettement plus élevée et les spires proches de l’entrefer chaufferont.", "le flux d’épanouissement est fort. L’entrefer en tient déjà compte (facteur de McLyman, à 8 % près des données TDK de 0,5 à 2 mm), mais les spires proches de l’entrefer chaufferont."],
        [f"Le flux d’épanouissement place l’inductance au-dessus de cette valeur du premier ordre{NB}; mesurez et ajustez sur le premier échantillon.", f"L’entrefer tient compte du flux d’épanouissement (facteur de McLyman){NB}; mesurez et ajustez sur le premier échantillon."]]),
    "battery-cold-plate-calculator": dict(fr_slug="calcul-plaque-froide-batterie", en=PLATE + [
        ['["Wall at the outlet",m(c.Tw),"coolant out "+m(c.Tout)+" + "+f(c.dTm)+(k?" · bound "+m(c.Two):"")]', '["Wall at the outlet",m(c.Two),"coolant out "+m(c.Tout)+" + "+f(c.dTo)+(k?" · channel average "+m(c.Tw):"")]'],
        ['"96/Re, BatPaC eq. 8.12"', '"96/Re × shape factor, Shah and London"']], fr=PLATE + [
        ['["Paroi en sortie",m(c.Tw),"fluide en sortie "+m(c.Tout)+" + "+f(c.dTm)+(k?" · borne "+m(c.Two):"")]', '["Paroi en sortie",m(c.Two),"fluide en sortie "+m(c.Tout)+" + "+f(c.dTo)+(k?" · moyenne du canal "+m(c.Tw):"")]'],
        ['"96/Re, BatPaC éq. 8.12"', '"96/Re × facteur de forme, Shah et London"']]),
    "lcl-filter-designer": dict(fr_slug="calcul-filtre-lcl", en=[LCL], fr=[LCL]),
    "battery-life-calculator": dict(fr_slug="calcul-autonomie-batterie", en=[LIFE], fr=[LIFE]),
}
(Path(__file__).resolve().parents[1] / "live" / "patches.json").write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
