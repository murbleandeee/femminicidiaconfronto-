"""Calcoli riproducibili per la pagina "Femminicidi, contati per bene".

Legge i CSV in data/, calcola tassi ogni 100mila donne con il margine del caso
(intervalli esatti di Poisson, metodo di Garwood), confronta coppie di anni e
scrive data/calcoli.json, da cui la pagina prende ogni numero calcolato.

Uso:  python3 -I scripts/calcoli.py
"""
import csv, json, os
from scipy import stats

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

def read(name):
    with open(os.path.join(DATA, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

obs = read("osservazioni.csv")
pop = {int(r["anno"]): int(r["donne_residenti_1gen"]) for r in read("popolazione.csv")}
by_id = {r["id"]: r for r in obs}
full = [r for r in obs if r["anno_completo"] == "1" and r["unita"] == "vittime"]

def num(i):
    if i not in by_id:
        raise SystemExit(f"Dato mancante in osservazioni.csv: {i}")
    r = by_id[i]
    return int(r["valore"]) if r["unita"] == "vittime" else float(r["valore"])

def val(fonte, ind, anno):
    return next(int(r["valore"]) for r in full if (r["fonte"], r["indicatore"], int(r["anno"])) == (fonte, ind, anno))

def anni(fonte, ind):
    return sorted(int(r["anno"]) for r in full if (r["fonte"], r["indicatore"]) == (fonte, ind))

def check(cond, msg):
    """Controllo di coerenza: ferma i calcoli con un messaggio chiaro (assert verrebbe saltato con python -O)."""
    if not cond:
        raise SystemExit("Dati incoerenti: " + msg)

for r in obs:
    if r["unita"] == "vittime":
        check(r["valore"].isdigit(), f"{r['id']}: il numero di vittime deve essere un intero non negativo")

# Gli anni vengono dai dati: quando esce un anno nuovo, i calcoli lo usano da soli
IST = anni("istat", "donne_uccise")
I0, I1 = IST[0], IST[-1]                      # primo e ultimo anno Istat definitivo
V1 = anni("viminale", "donne_uccise")[-1]      # ultimo anno intero del Ministero dell'Interno
ist = lambda suffisso: num(f"IST-{I1}-{suffisso}")

def garwood(k):
    """Intervallo di confidenza esatto al 95% per un conteggio di Poisson."""
    lo = 0.0 if k == 0 else stats.chi2.ppf(0.025, 2 * k) / 2
    return float(lo), float(stats.chi2.ppf(0.975, 2 * (k + 1)) / 2)

def compare(fonte, ind, y1, y2):
    """Due anni a confronto. Con la stessa popolazione (cambia meno dello 0,5% l'anno),
    dato il totale k1+k2, k2 segue una Binomiale(k1+k2, 0,5) se il rischio non è cambiato.
    L'intervallo indica dove cadrebbe il 95% dei valori se il rischio fosse quello di k1."""
    k1, k2 = val(fonte, ind, y1), val(fonte, ind, y2)
    p = float(stats.binomtest(k2, k1 + k2, 0.5).pvalue)
    return {"anni": [y1, y2], "da": k1, "a": k2, "variazione_pct": round((k2 - k1) / k1 * 100, 1),
            "p_value": round(p, 3), "significativa_5pct": p < 0.05,
            "intervallo_atteso_se_nulla_cambia": [int(stats.poisson.ppf(0.025, k1)), int(stats.poisson.ppf(0.975, k1))]}

series = {}
for r in sorted(full, key=lambda r: int(r["anno"])):
    y, v = int(r["anno"]), int(r["valore"])
    lo, hi = garwood(v)
    item = {"anno": y, "valore": v, "ic_n_basso": round(lo, 1), "ic_n_alto": round(hi, 1)}
    if y in pop:
        f = 100_000 / pop[y]
        item.update({"tasso": round(v * f, 3), "ic_basso": round(lo * f, 3), "ic_alto": round(hi * f, 3)})
    series.setdefault(f'{r["fonte"]}:{r["indicatore"]}', []).append(item)

tests = {
    "viminale_donne_uccise": compare("viminale", "donne_uccise", V1 - 1, V1),
    "istat_femminicidi": compare("istat", "femminicidi_stima_onu", I1 - 1, I1),
    "viminale_partner": compare("viminale", "uccise_da_partner_ex", V1 - 1, V1),
}

# Dispersione della serie Istat: gli anni variano più di quanto il caso spieghi?
disp = {"anni": [I0, I1]}
for ind in ["donne_uccise", "femminicidi_stima_onu", "uccise_da_partner_ex"]:
    xs = [val("istat", ind, y) for y in IST]
    mu = sum(xs) / len(xs)
    chi = sum((x - mu) ** 2 / mu for x in xs)
    disp[ind] = {"media": round(mu, 1), "chi2": round(chi, 2), "gdl": len(xs) - 1,
                 "p_value": round(float(stats.chi2.sf(chi, len(xs) - 1)), 3)}

# Controlli di coerenza sui dati, prima di qualsiasi calcolo che li usa
check(ist("PAR") + ist("PAR2") + ist("ALT") == ist("FEM"), f"la scomposizione Istat {I1} non torna con il totale dei femminicidi")
check(sum(ist(x) for x in ["FIG", "GEN", "NIP", "FID", "NDP"]) == ist("PAR2"), f"il dettaglio dei familiari Istat {I1} non torna con il totale")
check(ist("FEM") <= ist("DU"), f"Istat {I1}: i femminicidi superano le donne uccise")
check(num("VIM-2026Q3-LEG") <= num("VIM-2026Q3-PAR") <= num("VIM-2026Q3-DU"), "femminicidi, uccise dal partner e donne uccise non sono in ordine")

# Valori citati nei testi: calcolati qui, mai scritti a mano nella pagina
partner = [val("istat", "uccise_da_partner_ex", y) for y in IST] + [val("viminale", "uccise_da_partner_ex", y) for y in range(I1 + 1, V1 + 1)]
donne = [val("istat", "donne_uccise", y) for y in IST]
mu_fem = disp["femminicidi_stima_onu"]["media"]
cdd = [int(r["valore"]) for r in full if r["fonte"] == "casadonne"]
tasso = lambda k: next(d["tasso"] for d in series[k] if d["anno"] == I1)
derivati = {
    "primo_anno_istat": I0, "ultimo_anno_istat": I1, "ultimo_anno_viminale": V1,
    "partner_min": min(partner), "partner_max": max(partner),
    "donne_min": min(donne), "donne_max": max(donne),
    "q3_2026_partner_non_femminicidio": num("VIM-2026Q3-PAR") - num("VIM-2026Q3-LEG"),
    "quota_legale_q3_2026_pct": round(num("VIM-2026Q3-LEG") / num("VIM-2026Q3-DU") * 100),
    "istat_non_classificati": ist("DU") - ist("FEM"),
    "istat_famiglia_coppia": ist("PAR") + ist("PAR2"),
    "istat_altri_autori": ist("DU") - ist("PAR") - ist("PAR2"),
    "tasso_donne_nostro": tasso("istat:donne_uccise"),
    "tasso_partner_nostro": tasso("istat:uccise_da_partner_ex"),
    "semiampiezza_caso_femminicidi": round((stats.poisson.ppf(0.975, mu_fem) - stats.poisson.ppf(0.025, mu_fem)) / 2),
    "pop_var_max_pct": round(max(abs(pop[y + 1] - pop[y]) / pop[y] * 100 for y in pop if y >= 2021 and y + 1 in pop), 1),  # dal 2021: popolazione dopo la revisione del censimento
    "cdd_min": min(cdd), "cdd_max": max(cdd),
    "rischio_anziane_volte": round(ist("T7584") / ist("TDU"), 1),
}

with open(os.path.join(DATA, "calcoli.json"), "w", encoding="utf-8") as f:
    json.dump({"derivati": derivati, "dispersione": disp, "serie": series, "test_variazioni": tests}, f, ensure_ascii=False, indent=1)
print("calcoli.json aggiornato:", len(series), "serie,", len(tests), "confronti,", len(derivati), "valori derivati")
