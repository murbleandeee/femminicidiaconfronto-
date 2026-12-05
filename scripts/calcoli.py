"""Calcoli riproducibili per la pagina "Femminicidi, contati per bene".

Tassi ogni 100mila donne con il margine del caso (intervalli esatti di Poisson, metodo di
Garwood), confronti tra anni e valori citati nei testi. Gli anni vengono dai dati: quando
esce un anno nuovo, i calcoli lo usano da soli.

Uso:  python3 -I scripts/calcoli.py   (scrive data/calcoli.json)
"""
import json
from datetime import date

import numpy as np
from scipy import stats

from dati import ROOT, carica


class DatiIncoerenti(Exception):
    pass


def garwood(k):
    """Intervallo di confidenza esatto al 95% per un conteggio di Poisson."""
    basso = 0.0 if k == 0 else stats.chi2.ppf(0.025, 2 * k) / 2
    return float(basso), float(stats.chi2.ppf(0.975, 2 * (k + 1)) / 2)


def p_confronto(k1, k2):
    """Test esatto: se il rischio non è cambiato, dato il totale k1+k2, k2 segue una Binomiale(k1+k2, 0,5)."""
    return float(stats.binomtest(k2, k1 + k2, 0.5).pvalue)


def fascia_compatibile(k1):
    """I valori del secondo anno che lo stesso test non distingue dal caso, partendo da k1.

    È l'inversione del test di p_confronto, quindi la fascia e il verdetto non possono
    contraddirsi: un valore è fuori dalla fascia se e solo se la differenza è significativa.
    (Una fascia di Poisson centrata su k1 sarebbe più stretta, perché tratterebbe k1 come esatto.)
    """
    dentro = [k2 for k2 in range(0, 3 * k1 + 30) if p_confronto(k1, k2) >= 0.05]
    return [min(dentro), max(dentro)]


def confronta(k1, k2):
    """Due conteggi a confronto, con la popolazione quasi costante."""
    p = p_confronto(k1, k2)
    return {"da": k1, "a": k2, "variazione_pct": round((k2 - k1) / k1 * 100, 1),
            "p_value": round(p, 3), "significativa_5pct": p < 0.05,
            "intervallo_atteso_se_nulla_cambia": fascia_compatibile(k1)}


def dispersione(conteggi):
    """Test del chi quadro: gli anni variano più (p_value) o meno (p_meno) di quanto il caso spieghi?

    potenza_varianza_doppia_su100: quante volte su 100 il test se ne accorgerebbe se la variabilità
    vera fosse il doppio di quella di Poisson (approssimazione: il chi quadro si allarga dello
    stesso fattore).
    """
    media = sum(conteggi) / len(conteggi)
    chi2 = sum((x - media) ** 2 / media for x in conteggi)
    gdl = len(conteggi) - 1
    soglia = stats.chi2.ppf(0.95, gdl)
    return {"media": round(media, 1), "chi2": round(chi2, 2), "gdl": gdl,
            "p_value": round(float(stats.chi2.sf(chi2, gdl)), 3),
            "p_meno": round(float(stats.chi2.cdf(chi2, gdl)), 3),
            "potenza_varianza_doppia_su100": round(float(stats.chi2.sf(soglia / 2, gdl)) * 100)}


def tendenza(serie):
    """Variazione media annua di una serie di conteggi (regressione di Poisson, log-lineare).

    L'errore standard è allargato se gli anni variano più di quanto Poisson preveda
    (quasi-Poisson), mai ristretto. Restituisce la variazione in % all'anno e il p-value.
    """
    anni = np.array([a for a, _ in serie], dtype=float)
    y = np.array([v for _, v in serie], dtype=float)
    X = np.column_stack([np.ones_like(anni), anni - anni.mean()])
    b = np.array([np.log(y.mean()), 0.0])
    for _ in range(100):
        mu = np.exp(X @ b)
        nuovo = np.linalg.solve(X.T @ (mu[:, None] * X), X.T @ (mu * (X @ b) + y - mu))
        if np.allclose(nuovo, b, rtol=0, atol=1e-12):
            break
        b = nuovo
    mu = np.exp(X @ b)
    scala = max(1.0, float(((y - mu) ** 2 / mu).sum()) / (len(y) - 2))
    se = float(np.sqrt(np.linalg.inv(X.T @ (mu[:, None] * X))[1, 1] * scala))
    p = 2 * float(stats.norm.sf(abs(b[1]) / se))
    return {"da": int(anni[0]), "a": int(anni[-1]), "pct_anno": round(float(np.expm1(b[1])) * 100, 1),
            "p_value": round(p, 3), "significativa_5pct": p < 0.05}


# La serie della Casa delle donne: dal 2010, come diceva il testo, e negli ultimi dieci anni
CDD_INIZIO_LUNGA = 2010
CDD_ANNI_RECENTI = 10
# Due versioni dello stesso dato sono "alla pari" se pubblicate a ±60 giorni di distanza
# dalla fine del rispettivo anno
TOLLERANZA_PARI_GIORNI = 60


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

    def alla_pari(fonte, ind, y1, y2):
        """La versione del dato y1 pubblicata a una distanza dalla fine dell'anno simile a quella di y2.

        I dati provvisori salgono o scendono con le revisioni: confrontare un anno rivisto per
        due anni con uno rivisto per dieci mesi falsa la variazione.
        """
        r2 = next(r for r in interi if (r["fonte"], r["indicatore"], r["anno"]) == (fonte, ind, y2))
        ritardo = (date.fromisoformat(r2["pubblicato"]) - date(y2, 12, 31)).days
        bersaglio = date(y1, 12, 31).toordinal() + ritardo
        versioni = [v for v in dati["versioni"] if (v["fonte"], v["indicatore"], v["anno"]) == (fonte, ind, y1)]
        if not versioni:
            return None
        v = min(versioni, key=lambda v: abs(date.fromisoformat(v["versione"]).toordinal() - bersaglio))
        if abs(date.fromisoformat(v["versione"]).toordinal() - bersaglio) > TOLLERANZA_PARI_GIORNI:
            return None
        return {"valore": int(v["valore"]), "pubblicato": v["versione"], "documento": v["documento"],
                "pubblicato_a": r2["pubblicato"], "valore_attuale": val(fonte, ind, y1)}

    def con_anni(fonte, ind, y1, y2):
        pari = alla_pari(fonte, ind, y1, y2) if fonte == "viminale" else None
        k1 = pari["valore"] if pari else val(fonte, ind, y1)
        return {"anni": [y1, y2], "alla_pari": pari} | confronta(k1, val(fonte, ind, y2))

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

    # Il minimo e il massimo usano solo i dati definitivi dell'Istat; i provvisori del Ministero si citano a parte
    partner = [val("istat", "uccise_da_partner_ex", y) for y in ist_anni]
    donne = [val("istat", "donne_uccise", y) for y in ist_anni]
    cdd_serie = sorted((r["anno"], int(r["valore"])) for r in interi if r["fonte"] == "casadonne")
    cdd = [v for _, v in cdd_serie]
    media_du = disp["donne_uccise"]["media"]
    tasso = lambda k: next(d["tasso"] for d in serie[k] if d["anno"] == i1)
    derivati = {
        "primo_anno_istat": i0, "ultimo_anno_istat": i1, "ultimo_anno_viminale": v1,
        "partner_min": min(partner), "partner_max": max(partner),
        "partner_provvisorio": val("viminale", "uccise_da_partner_ex", v1) if v1 > i1 else None,
        "donne_min": min(donne), "donne_max": max(donne),
        "reato_periodo": reato["periodo"],
        "reato_partner_non_femminicidio": par - leg,
        "reato_quota_pct": round(leg / du * 100),
        "reato_quota_partner_pct": round(leg / par * 100),
        "istat_non_classificati": ist("DU") - ist("FEM"),
        "istat_famiglia_coppia": ist("PAR") + ist("PAR2"),
        "istat_altri_autori": ist("DU") - ist("PAR") - ist("PAR2"),
        "tasso_donne_nostro": tasso("istat:donne_uccise"),
        "tasso_partner_nostro": tasso("istat:uccise_da_partner_ex"),
        "semiampiezza_caso_donne": round((stats.poisson.ppf(0.975, media_du) - stats.poisson.ppf(0.025, media_du)) / 2),
        # dal 2021: tra il 2020 e il 2021 la popolazione cambia anche per la correzione del censimento
        "pop_var_max_pct": round(max(abs(pop[y + 1] - pop[y]) / pop[y] * 100 for y in pop if y >= 2021 and y + 1 in pop), 1),
        "cdd_min": min(cdd), "cdd_max": max(cdd),
        "rischio_anziane_volte": round(float(per_id[f"IST-{i1}-T7584"]["valore"] / per_id[f"IST-{i1}-TDU"]["valore"]), 1),
    }
    tendenze = {"casadonne_lunga": tendenza([x for x in cdd_serie if x[0] >= CDD_INIZIO_LUNGA]),
                "casadonne_recente": tendenza(cdd_serie[-CDD_ANNI_RECENTI:])}
    return {"derivati": derivati, "dispersione": disp, "serie": serie, "test_variazioni": confronti, "tendenze": tendenze}


if __name__ == "__main__":
    risultato = calcola(carica())
    with open(ROOT / "data" / "calcoli.json", "w", encoding="utf-8") as f:
        json.dump(risultato, f, ensure_ascii=False, indent=1)
        f.write("\n")
    quanti = {k: len(v) for k, v in risultato.items()}
    print(f"calcoli.json aggiornato: {quanti['serie']} serie, {quanti['test_variazioni']} confronti, {quanti['derivati']} valori derivati")
