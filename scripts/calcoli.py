"""Calcoli riproducibili per la pagina "Femminicidi, contati per bene".

Tassi ogni 100mila donne con il margine del caso (intervalli esatti di Poisson, metodo di
Garwood), confronti tra anni e valori citati nei testi. Gli anni vengono dai dati: quando
esce un anno nuovo, i calcoli lo usano da soli.

Uso:  python3 -I scripts/calcoli.py   (scrive data/calcoli.json)
"""
import json

from scipy import stats

from dati import ROOT, carica


class DatiIncoerenti(Exception):
    pass


def garwood(k):
    """Intervallo di confidenza esatto al 95% per un conteggio di Poisson."""
    basso = 0.0 if k == 0 else stats.chi2.ppf(0.025, 2 * k) / 2
    return float(basso), float(stats.chi2.ppf(0.975, 2 * (k + 1)) / 2)


def confronta(k1, k2):
    """Due conteggi a confronto, con la popolazione quasi costante.

    Se il rischio non è cambiato, dato il totale k1+k2, k2 segue una Binomiale(k1+k2, 0,5).
    L'intervallo dice dove cadrebbe il 95% dei valori se il rischio restasse quello di k1.
    """
    p = float(stats.binomtest(k2, k1 + k2, 0.5).pvalue)
    return {"da": k1, "a": k2, "variazione_pct": round((k2 - k1) / k1 * 100, 1),
            "p_value": round(p, 3), "significativa_5pct": p < 0.05,
            "intervallo_atteso_se_nulla_cambia": [int(stats.poisson.ppf(0.025, k1)), int(stats.poisson.ppf(0.975, k1))]}


def dispersione(conteggi):
    """Test del chi quadro: gli anni variano più di quanto il caso spieghi?"""
    media = sum(conteggi) / len(conteggi)
    chi2 = sum((x - media) ** 2 / media for x in conteggi)
    return {"media": round(media, 1), "chi2": round(chi2, 2), "gdl": len(conteggi) - 1,
            "p_value": round(float(stats.chi2.sf(chi2, len(conteggi) - 1)), 3)}


def calcola(dati):
    oss = dati["osservazioni"]
    per_id = {r["id"]: r for r in oss}
    pop = {r["anno"]: r["donne_residenti_1gen"] for r in dati["popolazione"]}
    interi = [r for r in oss if r["anno_completo"] == 1 and r["unita"] == "vittime"]

    def num(i):
        if i not in per_id:
            raise DatiIncoerenti(f"manca in osservazioni.csv: {i}")
        return int(per_id[i]["valore"])

    def val(fonte, ind, anno):
        return next(int(r["valore"]) for r in interi if (r["fonte"], r["indicatore"], r["anno"]) == (fonte, ind, anno))

    def anni(fonte, ind):
        return sorted(r["anno"] for r in interi if (r["fonte"], r["indicatore"]) == (fonte, ind))

    def controlla(condizione, messaggio):
        if not condizione:
            raise DatiIncoerenti(messaggio)

    ist_anni = anni("istat", "donne_uccise")
    i0, i1 = ist_anni[0], ist_anni[-1]
    v1 = anni("viminale", "donne_uccise")[-1]
    ist = lambda s: num(f"IST-{i1}-{s}")

    controlla(ist("PAR") + ist("PAR2") + ist("ALT") == ist("FEM"), f"la scomposizione Istat {i1} non torna con il totale dei femminicidi")
    controlla(sum(ist(x) for x in ("FIG", "GEN", "NIP", "FID", "NDP")) == ist("PAR2"), f"il dettaglio dei familiari Istat {i1} non torna con il totale")
    controlla(ist("FEM") <= ist("DU"), f"Istat {i1}: i femminicidi superano le donne uccise")

    serie = {}
    for r in sorted(interi, key=lambda r: r["anno"]):
        v = int(r["valore"])
        basso, alto = garwood(v)
        punto = {"anno": r["anno"], "valore": v, "ic_n_basso": round(basso, 1), "ic_n_alto": round(alto, 1)}
        if r["anno"] in pop:
            f = 100_000 / pop[r["anno"]]
            punto |= {"tasso": round(v * f, 3), "ic_basso": round(basso * f, 3), "ic_alto": round(alto * f, 3)}
        serie.setdefault(f"{r['fonte']}:{r['indicatore']}", []).append(punto)

    def con_anni(fonte, ind, y1, y2):
        return {"anni": [y1, y2]} | confronta(val(fonte, ind, y1), val(fonte, ind, y2))

    confronti = {
        "viminale_donne_uccise": con_anni("viminale", "donne_uccise", v1 - 1, v1),
        "istat_femminicidi": con_anni("istat", "femminicidi_stima_onu", i1 - 1, i1),
        "viminale_partner": con_anni("viminale", "uccise_da_partner_ex", v1 - 1, v1),
    }
    disp = {"anni": [i0, i1]} | {ind: dispersione([val("istat", ind, y) for y in ist_anni])
                                  for ind in ("donne_uccise", "femminicidi_stima_onu", "uccise_da_partner_ex")}

    # Il nuovo reato: l'ultimo periodo del Ministero dell'Interno per cui c'è il dato
    reato = max((r for r in oss if r["indicatore"] == "femminicidi_art577bis"), key=lambda r: r["periodo"])
    nello_stesso_periodo = {r["indicatore"]: int(r["valore"]) for r in oss if r["fonte"] == "viminale" and r["periodo"] == reato["periodo"]}
    du, leg, par = (nello_stesso_periodo.get(k) for k in ("donne_uccise", "femminicidi_art577bis", "uccise_da_partner_ex"))
    controlla(du is not None and par is not None, f"per il periodo {reato['periodo']} mancano le donne uccise o quelle uccise dal partner")
    controlla(leg <= par <= du, "femminicidi, uccise dal partner e donne uccise non sono in ordine")

    partner = [val("istat", "uccise_da_partner_ex", y) for y in ist_anni] + [val("viminale", "uccise_da_partner_ex", y) for y in range(i1 + 1, v1 + 1)]
    donne = [val("istat", "donne_uccise", y) for y in ist_anni]
    cdd = [int(r["valore"]) for r in interi if r["fonte"] == "casadonne"]
    media_fem = disp["femminicidi_stima_onu"]["media"]
    tasso = lambda k: next(d["tasso"] for d in serie[k] if d["anno"] == i1)
    derivati = {
        "primo_anno_istat": i0, "ultimo_anno_istat": i1, "ultimo_anno_viminale": v1,
        "partner_min": min(partner), "partner_max": max(partner),
        "donne_min": min(donne), "donne_max": max(donne),
        "reato_periodo": reato["periodo"],
        "reato_partner_non_femminicidio": par - leg,
        "reato_quota_pct": round(leg / du * 100),
        "istat_non_classificati": ist("DU") - ist("FEM"),
        "istat_famiglia_coppia": ist("PAR") + ist("PAR2"),
        "istat_altri_autori": ist("DU") - ist("PAR") - ist("PAR2"),
        "tasso_donne_nostro": tasso("istat:donne_uccise"),
        "tasso_partner_nostro": tasso("istat:uccise_da_partner_ex"),
        "semiampiezza_caso_femminicidi": round((stats.poisson.ppf(0.975, media_fem) - stats.poisson.ppf(0.025, media_fem)) / 2),
        # dal 2021: popolazione dopo la revisione del censimento
        "pop_var_max_pct": round(max(abs(pop[y + 1] - pop[y]) / pop[y] * 100 for y in pop if y >= 2021 and y + 1 in pop), 1),
        "cdd_min": min(cdd), "cdd_max": max(cdd),
        "rischio_anziane_volte": round(float(per_id[f"IST-{i1}-T7584"]["valore"] / per_id[f"IST-{i1}-TDU"]["valore"]), 1),
    }
    return {"derivati": derivati, "dispersione": disp, "serie": serie, "test_variazioni": confronti}


if __name__ == "__main__":
    risultato = calcola(carica())
    with open(ROOT / "data" / "calcoli.json", "w", encoding="utf-8") as f:
        json.dump(risultato, f, ensure_ascii=False, indent=1)
        f.write("\n")
    quanti = {k: len(v) for k, v in risultato.items()}
    print(f"calcoli.json aggiornato: {quanti['serie']} serie, {quanti['test_variazioni']} confronti, {quanti['derivati']} valori derivati")
