"""Costruisce il sito nella cartella _site/ a partire dai dati.

Tutto il contenuto viene scritto qui, una volta sola: la pagina si legge anche senza
JavaScript. Il JavaScript (site/app.js) serve solo per le parti interattive e disegna
il grafico negli anni a partire da numeri già calcolati qui.

Uso:  python3 scripts/calcoli.py && python3 scripts/build.py [--pubblica] [--url https://indirizzo/del/sito/]
--pubblica: aggiunge la Content Security Policy. Senza, la pagina si può vedere anche
            in anteprime che inseriscono propri script (come gli artifact di claude.ai).
--url:      indirizzo completo del sito, per l'anteprima sui social.
"""
import argparse
import json
import math
import shutil
from decimal import ROUND_HALF_UP, Decimal

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from calcoli import calcola
from dati import ROOT, DatiNonValidi, carica

SITO = ROOT / "_site"
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
FONTI = {"istat": "Istat", "viminale": "Ministero dell'Interno", "nudm": "Non Una di Meno", "casadonne": "Casa delle donne", "eures": "Eures"}
INDICATORI_GLOSSARIO = {"donne_uccise", "uccise_ambito_familiare_affettivo", "uccise_da_partner_ex", "femminicidi_stima_onu",
                        "femminicidi_art577bis", "femminicidi_osservatorio", "femminicidi_stampa"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; require-trusted-types-for 'script'; trusted-types 'none'")


class PaginaNonCoerente(Exception):
    pass


# Formati italiani -------------------------------------------------------------

def numero(x, cifre=None):
    """1234 → "1.234", "0.80" → "0,80"; senza cifre indicate tiene i decimali del dato."""
    d = x if isinstance(x, Decimal) else Decimal(str(x))
    if cifre is None:
        cifre = max(0, -d.as_tuple().exponent)
    d = d.quantize(Decimal(1).scaleb(-cifre), rounding=ROUND_HALF_UP)
    return f"{d:,.{cifre}f}".replace(",", "\0").replace(".", ",").replace("\0", ".")


def mese(iso):
    return f"{MESI[int(iso[5:7]) - 1]} {iso[:4]}"


def giorno(iso, anno=True):
    return f"{int(iso[8:10])} {mese(iso) if anno else MESI[int(iso[5:7]) - 1]}"


def periodo(p, forma="tra"):
    """"2026-01-01/2026-09-30" → "tra gennaio e settembre 2026", "Gennaio-settembre 2026" (titolo) o "gennaio-settembre 2026" (breve)."""
    inizio, fine = p.split("/")
    m1, m2 = MESI[int(inizio[5:7]) - 1], MESI[int(fine[5:7]) - 1]
    if forma == "tra":
        return f"tra {m1} e {m2} {fine[:4]}"
    breve = f"{m1}-{m2} {fine[:4]}"
    return breve.capitalize() if forma == "titolo" else breve


def elenco(parole, ultima="e"):
    parole = list(parole)
    return parole[0] if len(parole) == 1 else ", ".join(parole[:-1]) + f" {ultima} " + parole[-1]


def del_(percentuale):
    """"del 16,8%" ma "dell'1,6%", "dell'8%", "dell'11%", "dell'80%": davanti a vocale l'articolo si apostrofa."""
    intera = percentuale.split(",")[0]
    return "dell'" if intera in ("1", "8", "11") or (intera.startswith("8") and len(intera) in (2, 3)) else "del "


def json_sicuro(oggetto):
    """JSON da mettere dentro <script>: < > & diventano sequenze di escape unicode, così i dati non possono chiudere il tag."""
    testo = json.dumps(oggetto, ensure_ascii=False, separators=(",", ":"))
    return testo.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def scala(cima):
    """Massimo e passo "tondi" per un asse che arriva almeno a cima, con circa quattro tacche."""
    grezzo = cima / 4
    ordine = 10 ** math.floor(math.log10(grezzo))
    passo = next(k * ordine for k in (1, 2, 2.5, 5, 10) if k * ordine >= grezzo)
    return math.ceil(round(cima / passo, 9)) * passo, passo


def quota(v, massimo):
    return f"{float(v) / massimo * 100:.2f}%"


# Il contenuto della pagina -------------------------------------------------------

def confronto_raccontato(chiave, titolo, fonte, r, confronti):
    """Le frasi di un confronto tra due anni, scelte in base al risultato del test."""
    basso, alto = r["intervallo_atteso_se_nulla_cambia"]
    sale = r["a"] > r["da"]
    v = numero(abs(r["variazione_pct"]), 1)
    cambio = ("L'aumento " if sale else "Il calo ") + del_(v) + v + "%"
    nome = "l'aumento" if sale else "il calo"
    if r["a"] == r["da"]:
        tv = confronti["viminale_donne_uccise"]
        caduto = chiave == "viminale_partner" and tv["anni"] == r["anni"] and tv["a"] < tv["da"]
        testo = "Il numero è rimasto identico." + (" Quindi il calo delle donne uccise di quell'anno è avvenuto tutto fuori dalla coppia." if caduto else "")
        testa, caso = "nessun cambiamento", ""
    elif r["significativa_5pct"]:
        testo = f"{cambio} è troppo grande per essere dovuto al caso."
        testa = f"{nome} è reale"
        caso = f"Per puro caso, una differenza almeno così grande capiterebbe meno di {max(1, round(r['p_value'] * 100))} volte su 100."
    else:
        dove = "è proprio al bordo della" if r["a"] <= basso or r["a"] >= alto else "sta dentro la"
        testo = f"{cambio} non basta a dire che qualcosa sia cambiato, perché {numero(r['a'])} {dove} fascia blu."
        testa = f"{nome} può essere casuale"
        p100 = int(Decimal(str(r["p_value"] * 100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        if r["p_value"] >= 0.9:
            caso = "Una differenza così piccola è del tutto normale."
        else:
            caso = f"Per puro caso, una differenza almeno così grande capiterebbe circa {p100} volte su 100."
    a, b = min(basso, r["a"]) - 10, max(alto, r["a"]) + 10
    pos = lambda x: f"{(x - a) / (b - a) * 100:.1f}%"
    return {"titolo": titolo, "testa": testa, "fonte": FONTI[fonte], "anni": r["anni"], "r": r, "testo": testo, "caso": caso,
            "basso": basso, "alto": alto, "zona": (pos(basso), f"{(alto - basso) / (b - a) * 100:.1f}%"), "pos_da": pos(r["da"]), "pos_a": pos(r["a"])}


def gradini_revisioni(versioni, istat):
    """Le versioni di un numero come gradini: in orizzontale l'ordine di pubblicazione, in verticale il valore.

    Le posizioni sono in percentuale, così le etichette restano testo HTML che si ingrandisce con il browser.
    L'asse verticale non parte da zero: ogni punto porta scritto il suo valore.
    """
    valori = [int(v["valore"]) for v in versioni] + ([int(istat["valore"])] if istat else [])
    basso, alto = min(valori) - 2, max(valori) + 2
    x = lambda i: 6 + i / max(1, len(versioni) - 1) * 88
    y = lambda v: (alto - v) / (alto - basso) * 100
    punti = [{"x": round(x(i), 1), "y": round(y(int(v["valore"])), 1), "valore": int(v["valore"]),
              "mese": MESI[int(v["versione"][5:7]) - 1][:3], "anno": v["versione"][:4],
              "url": v["url"], "documento": v["documento"]} for i, v in enumerate(versioni)]
    linea = []
    for i, pt in enumerate(punti):
        if i:
            linea.append(f"{pt['x']},{punti[i - 1]['y']}")
        linea.append(f"{pt['x']},{pt['y']}")
    return {"punti": punti, "linea": " ".join(linea), "istat_y": round(y(int(istat["valore"])), 1) if istat else None,
            "istat": int(istat["valore"]) if istat else None}


def modello(d, calc):
    oss = d["osservazioni"]
    o = {r["id"]: r for r in oss}
    der, serie, confronti = calc["derivati"], calc["serie"], calc["test_variazioni"]
    ai, av = der["ultimo_anno_istat"], der["ultimo_anno_viminale"]  # ultimo anno dell'Istat e del Ministero

    def dato(i):
        if i not in o:
            raise PaginaNonCoerente(f"la pagina cita {i}, che non esiste in osservazioni.csv")
        return o[i]

    def ultimo(fonte, indicatore):
        return max((r for r in oss if (r["fonte"], r["indicatore"]) == (fonte, indicatore)), key=lambda r: r["periodo"])

    def intero(fonte, indicatore, anno):
        return next((r for r in oss if (r["fonte"], r["indicatore"], r["anno"], r["anno_completo"]) == (fonte, indicatore, anno, 1)), None)

    aggiornato = max(r["pubblicato"] for r in oss)

    # ai numeri calcolati e non letti devono essere quelli che il testo descrive
    derivati = sorted(r["anno"] for r in oss if r["derivato"])
    if any(not (r["fonte"] == "istat" and r["indicatore"] == "uccise_da_partner_ex") for r in oss if r["derivato"]):
        raise PaginaNonCoerente("c'è un numero calcolato che non è delle donne uccise dal partner (Istat): aggiorna il testo del metodo")

    # 1. ai cerchi: un cerchio per ogni donna uccisa nell'ultimo anno Istat
    ist = lambda s: dato(f"IST-{ai}-{s}")
    n = {k: int(ist(k)["valore"]) for k in ("DU", "FEM", "PAR", "PAR2", "ALT", "PARM")}
    cerchi = ["p"] * n["PAR"] + ["f"] * n["PAR2"] + ["o"] * n["ALT"] + [""] * der["istat_non_classificati"]

    # Chi le ha uccise
    autori = [("dal partner o dall'ex", "PAR"), ("da un figlio", "FIG"), ("da un genitore", "GEN"), ("da un nipote", "NIP"),
              ("dal fidanzato della figlia o della sorella", "FID"), ("da un altro familiare non specificato", "NDP")]
    barre_autori = [(etichetta, int(ist(k)["valore"]), "var(--red)" if k == "PAR" else "var(--blue)") for etichetta, k in autori]
    barre_autori.append(("da un'altra persona, o da chi non è stato identificato", der["istat_altri_autori"], "var(--mute)"))
    max_autori = scala(max(b[1] for b in barre_autori) * 1.05)[0]

    # 3. Stesso anno, numeri diversi
    righe = [("istat", "donne_uccise", "donne uccise", "var(--ink)"), ("viminale", "donne_uccise", "donne uccise", "var(--ink)"),
             ("istat", "femminicidi_stima_onu", "femminicidi", "var(--red)"), ("nudm", "femminicidi_osservatorio", "femminicidi", "var(--red)"),
             ("casadonne", "femminicidi_stampa", "femminicidi riportati dai giornali", "var(--red)"),
             ("viminale", "uccise_ambito_familiare_affettivo", "uccise in famiglia o in coppia", "var(--blue)"),
             ("istat", "uccise_da_partner_ex", "uccise dal partner o dall'ex", "var(--blue)"),
             ("viminale", "uccise_da_partner_ex", "uccise dal partner o dall'ex", "var(--blue)")]
    asse_max, asse_passo = scala(max(float(r["valore"]) for r in oss if r["anno_completo"] and (r["fonte"], r["indicatore"]) in {x[:2] for x in righe}) * 1.05)
    versioni = {}
    ordine_fonti = list(FONTI)
    for r in sorted(d["versioni"], key=lambda r: (ordine_fonti.index(r["fonte"]), r["indicatore"], r["anno"], r["versione"])):
        versioni.setdefault((r["fonte"], r["indicatore"], r["anno"]), []).append(r)
    cambi = {k: [r for i, r in enumerate(g) if i == 0 or r["valore"] != g[i - 1]["valore"]] for k, g in versioni.items()}
    nomi_indicatori = {"donne_uccise": "donne uccise", "femminicidi_stima_onu": "femminicidi", "femminicidi_osservatorio": "femminicidi"}
    anni_confronto = [y for y in range(av - 2, av + 1) if intero("viminale", "donne_uccise", y)]
    pannelli = []
    for y in anni_confronto:
        voci = [{"fonte": FONTI[f], "etichetta": lab, "colore": c, "r": intero(f, ind, y)} for f, ind, lab, c in righe]
        note = [f"{FONTI[k[0]]}, {nomi_indicatori.get(k[1], k[1].replace('_', ' '))}: il numero è cambiato da un rapporto all'altro, "
                + ", poi ".join(f"{numero(r['valore'])} ({mese(r['versione'])})" for r in g) + "."
                for k, g in cambi.items() if k[2] == y and len(g) > 1]
        if any(v["r"] is None for v in voci):
            note.insert(0, "n.d. vuol dire che il dato per quest'anno non è ancora uscito.")
        pannelli.append({"anno": y, "voci": voci, "note": note})

    # 4. Negli anni: i numeri per il grafico, già pronti da disegnare
    linee = [("istat:donne_uccise", "viminale:donne_uccise", "Donne uccise", "donne uccise", "var(--ink)"),
             ("istat:femminicidi_stima_onu", None, "Femminicidi (Istat)", "femminicidi secondo l'Istat", "var(--red)"),
             ("istat:uccise_da_partner_ex", "viminale:uccise_da_partner_ex", "Dal partner o dall'ex", "dal partner o dall'ex", "var(--blue)")]
    primo = serie["istat:donne_uccise"][0]["anno"]
    anni_serie = list(range(primo, av + 1))
    grafico = {"anni": anni_serie, "ultimoIstat": ai, "linee": [], "scale": {}, "letture": {"n": {}, "r": {}}}
    tabella_serie = []
    def punto(p, provvisorio):
        return {"anno": p["anno"], "provvisorio": provvisorio,
                "n": [p["valore"], p["ic_n_basso"], p["ic_n_alto"]], "r": [p["tasso"], p["ic_basso"], p["ic_alto"]]}

    for k, kv, etichetta, _, colore in linee:
        punti = [punto(p, False) for p in serie[k]] + [punto(p, True) for p in (serie[kv] if kv else []) if p["anno"] > ai]
        grafico["linee"].append({"etichetta": etichetta, "colore": colore, "punti": punti})
    for modo, cifre in (("n", 0), ("r", 2)):
        massimo, passo = scala(max(p[modo][2] for linea in grafico["linee"] for p in linea["punti"]))
        tacche = [round(passo * i, 6) for i in range(round(massimo / passo) + 1)]
        grafico["scale"][modo] = {"massimo": massimo, "tacche": [[t, numero(t, cifre)] for t in tacche]}
    for y in anni_serie:
        riga, letture_n, letture_r = [], [], []
        for (_, _, _, minuscola, _), linea in zip(linee, grafico["linee"], strict=False):
            p = next((p for p in linea["punti"] if p["anno"] == y), None)
            riga.append(p)
            if p:
                nota = " (Ministero dell'Interno, provvisorio)" if p["provvisorio"] else ""
                letture_n.append(f"{minuscola} {numero(p['n'][0])}{nota}")
                letture_r.append(f"{minuscola} {numero(p['r'][0], 3)}{nota}")
        grafico["letture"]["n"][y] = f"{y}: {'; '.join(letture_n)}."
        grafico["letture"]["r"][y] = f"{y}: {'; '.join(letture_r)}."
        tabella_serie.append((y, riga))

    cdd = serie["casadonne:femminicidi_stampa"]
    max_cdd = scala(der["cdd_max"] * 1.05)[0]

    # 5. Calo vero o caso?
    racconti = [confronto_raccontato(k, t, f, confronti[k], confronti) for k, t, f in
                (("viminale_donne_uccise", "Donne uccise", "viminale"), ("istat_femminicidi", "Femminicidi", "istat"),
                 ("viminale_partner", "Donne uccise dal partner o dall'ex", "viminale"))]

    # 6. Numeri che cambiano: l'esempio è la serie del Ministero con più versioni
    chiave_esempio = max((k for k in versioni if k[:2] == ("viminale", "donne_uccise")), key=lambda k: len(versioni[k]), default=None)
    esempio = cambi[chiave_esempio] if chiave_esempio else None
    esempio_istat = intero("istat", "donne_uccise", chiave_esempio[2]) if chiave_esempio else None
    gradini = gradini_revisioni(versioni[chiave_esempio], esempio_istat) if chiave_esempio else None

    # 7. Il nuovo reato
    reato = sorted((r for r in oss if r["indicatore"] == "femminicidi_art577bis"), key=lambda r: r["periodo"])
    stesso = lambda r, ind: next(x for x in oss if x["fonte"] == "viminale" and x["indicatore"] == ind and x["periodo"] == r["periodo"])
    barre_reato = [(periodo(r["periodo"], "titolo"), int(stesso(r, "donne_uccise")["valore"]), int(r["valore"])) for r in reato]
    max_reato = scala(max(b[1] for b in barre_reato) * 1.05)[0]
    ultimo_reato = reato[-1]
    documenti_reato = list({x["url"]: x for x in oss if x["fonte"] == "viminale" and x["periodo"] in {r["periodo"] for r in reato}}.values())

    # Fonti: un documento per indirizzo
    documenti = {}
    for r in oss + d["versioni"]:
        documenti.setdefault(r["url"], (r["documento"], r.get("pubblicato") or r["versione"]))
        if r.get("url_originale"):
            documenti.setdefault(r["url_originale"], (r["documento"] + " (rapporto originale)", r["pubblicato"]))

    nudm = ultimo("nudm", "femminicidi_osservatorio")
    with open(ROOT / "data" / "osservazioni.csv", encoding="utf-8") as f:
        anteprima_csv = f.read()

    return {
        "dato": dato, "ist": ist, "I": ai, "V": av, "der": der, "aggiornato": aggiornato, "ultimo": ultimo,
        "anni_derivati": elenco(f"il {y}" for y in derivati), "n": n, "cerchi": cerchi,
        "barre_autori": barre_autori, "max_autori": max_autori,
        "asse": [(i * asse_passo, quota(i * asse_passo, asse_max)) for i in range(round(asse_max / asse_passo) + 1)],
        "asse_max": asse_max, "pannelli": pannelli, "anno_scelto": ai if ai in anni_confronto else anni_confronto[-1],
        "grafico": grafico, "tabella_serie": tabella_serie, "cdd": cdd, "max_cdd": max_cdd,
        "racconti": racconti, "tv": confronti["viminale_donne_uccise"],
        "tendenze": calc["tendenze"], "disp": calc["dispersione"],
        "versioni": versioni, "esempio": esempio, "gradini": gradini,
        "esempio_istat": esempio_istat, "nomi_indicatori": nomi_indicatori,
        "barre_reato": barre_reato, "max_reato": max_reato, "ultimo_reato": ultimo_reato,
        "reato_du": int(stesso(ultimo_reato, "donne_uccise")["valore"]), "reato_par": int(stesso(ultimo_reato, "uccise_da_partner_ex")["valore"]),
        "documenti_reato": documenti_reato, "nudm": nudm,
        "definizioni": [r for r in d["definizioni"] if r["indicatore"] in INDICATORI_GLOSSARIO],
        "documenti": documenti, "anteprima_csv": anteprima_csv, "FONTI": FONTI,
    }


def dataset_jsonld(pacchetto, aggiornato):
    """Descrizione schema.org del dataset, letta da Google Dataset Search."""
    casa = pacchetto["homepage"]
    return {
        "@context": "https://schema.org", "@type": "Dataset", "name": pacchetto["title"], "description": pacchetto["description"],
        "url": casa, "version": pacchetto["version"], "dateModified": aggiornato, "license": pacchetto["licenses"][0]["path"],
        "isAccessibleForFree": True, "keywords": pacchetto["keywords"], "inLanguage": "it",
        "creator": {"@type": "Person", "name": pacchetto["contributors"][0]["title"]},
        "temporalCoverage": pacchetto["temporalCoverage"], "spatialCoverage": {"@type": "Place", "name": "Italia"},
        "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "name": r["title"], "contentUrl": casa + r["path"]}
                         for r in pacchetto["resources"]],
    }


def main():
    ap = argparse.ArgumentParser(description="Costruisce il sito in _site/.")
    ap.add_argument("--pubblica", action="store_true", help="aggiunge la Content Security Policy")
    ap.add_argument("--url", help="indirizzo completo del sito, da https:// fino alla / finale")
    args = ap.parse_args()
    if args.url and not (args.url.startswith("https://") and args.url.endswith("/") and " " not in args.url and '"' not in args.url):
        ap.error("--url deve iniziare con https:// e finire con /")

    try:
        d = carica()
    except DatiNonValidi as e:
        raise SystemExit(f"Build fermata, i dati non passano i controlli:{e}") from None
    with open(ROOT / "data" / "calcoli.json", encoding="utf-8") as f:
        calc = json.load(f)
    if calc != json.loads(json.dumps(calcola(d))):
        raise SystemExit("Build fermata: data/calcoli.json non corrisponde ai dati. Esegui prima scripts/calcoli.py.")
    try:
        m = modello(d, calc)
    except PaginaNonCoerente as e:
        raise SystemExit(f"Build fermata: {e}") from None

    env = Environment(loader=FileSystemLoader(ROOT / "site"), autoescape=True, undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters |= {"del_": lambda v: del_(v) + v, "n": numero, "mese": mese, "giorno": giorno, "periodo": periodo, "quota": quota}
    pacchetto = d["pacchetto"]
    pagina = env.get_template("index.html.j2").render(
        **m, csp=CSP if args.pubblica else None, url=args.url, pacchetto=pacchetto,
        jsonld=json_sicuro(dataset_jsonld(pacchetto, m["aggiornato"])), grafico_json=json_sicuro(m["grafico"]))

    if SITO.exists():
        shutil.rmtree(SITO)
    (SITO / "data").mkdir(parents=True)
    (SITO / "index.html").write_text(pagina, encoding="utf-8")
    for nome in ("style.css", "app.js"):
        shutil.copy(ROOT / "site" / nome, SITO / nome)
    shutil.copytree(ROOT / "fonts", SITO / "fonts")  # con le licenze OFL, che devono accompagnare i font
    for r in pacchetto["resources"]:
        shutil.copy(ROOT / r["path"], SITO / r["path"])
    shutil.copy(ROOT / "data" / "calcoli.json", SITO / "data")
    shutil.copy(ROOT / "datapackage.json", SITO)
    print(f"_site/ pronto: index.html {len(pagina)} byte, {len(d['osservazioni'])} osservazioni, controlli superati")


if __name__ == "__main__":
    main()
