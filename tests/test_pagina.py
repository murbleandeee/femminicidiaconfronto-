"""La pagina generata in _site/, aperta in un browser vero.

Prima: python3 scripts/calcoli.py && python3 scripts/build.py [--pubblica]
Il browser si sceglie con BROWSER=chromium|firefox|webkit (predefinito chromium);
CHROME_PATH indica un Chrome già installato, se serve.
"""
import functools
import http.server
import json
import os
import re
import threading

import pytest
from playwright.sync_api import sync_playwright

from dati import ROOT, carica

SITO = ROOT / "_site"
BROWSER = os.environ.get("BROWSER", "chromium")
CHROMIUM = BROWSER == "chromium"

# Numeri ammessi senza venire dai dati: anni, articoli e numeri di legge, il 1522,
# le unità (100mila, 95%) e l'algoritmo dell'impronta digitale (SHA-256).
ECCEZIONI = set(range(1990, 2031)) | {577, 181, 1522, 100, 95, 256}
# Da 1 a 31 solo se sono un giorno, una pagina, una figura o una versione: così un numero
# piccolo scritto a mano nel testo non sfugge al controllo
MESI = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
PICCOLO_PRIMA = re.compile(r"\b(?:pagina|pagine|p\.|figura|versione|e)\s+$", re.I)
PICCOLO_DOPO = re.compile(rf"^\s*(?:°\s*)?(?:{MESI})\b", re.I)


def numeri_dei_dati():
    """Ogni numero che compare nei dati, nei calcoli o nei testi dei file di dati."""
    d = carica()
    with open(ROOT / "data" / "calcoli.json", encoding="utf-8") as f:
        calcoli = json.load(f)
    ammessi = set()

    def aggiungi(x):
        # Il numero com'è e arrotondato ai decimali con cui la pagina lo mostra; mai all'intero,
        # altrimenti qualunque intero vicino a un margine del caso sembrerebbe lecito
        f = float(x)
        ammessi.update(round(v, cifre) for v in (f, abs(f)) for cifre in (1, 2, 3))

    def visita(o):
        if isinstance(o, dict):
            for v in o.values():
                visita(v)
        elif isinstance(o, list):
            for v in o:
                visita(v)
        elif isinstance(o, int | float) and not isinstance(o, bool):
            aggiungi(o)
        elif isinstance(o, str):
            for n in re.findall(r"\d+(?:[.,]\d+)?", o):
                aggiungi(n.replace(",", "."))

    visita(calcoli)
    for confronto in calcoli["test_variazioni"].values():  # le probabilità scritte "N volte su 100"
        ammessi.add(round(confronto["p_value"] * 100))
    # Dai file di dati: i valori e i numeri citati nei titoli dei documenti e nelle note (non le date)
    visita([str(r[k]) for nome in ("osservazioni", "versioni") for r in d[nome] for k in ("valore", "documento", "note") if r.get(k) is not None])
    visita(d["pacchetto"]["version"])
    return ammessi


@pytest.fixture(scope="session")
def indirizzo():
    if not (SITO / "index.html").exists():
        pytest.fail("Manca _site/: esegui prima scripts/build.py")

    class Silenzioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *argomenti):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silenzioso, directory=SITO))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/index.html"
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        opzioni = {"executable_path": os.environ["CHROME_PATH"], "args": ["--no-sandbox"]} if CHROMIUM and os.environ.get("CHROME_PATH") else {}
        b = getattr(p, BROWSER).launch(**opzioni)
        yield b
        b.close()


@pytest.fixture
def apri(browser, indirizzo):
    """Apre la pagina e raccoglie gli errori: eccezioni JavaScript, errori in console, risorse mancanti."""
    contesti = []

    def _apri(**opzioni):
        contesto = browser.new_context(**opzioni)
        contesti.append(contesto)
        pagina = contesto.new_page()
        pagina.errori = []
        pagina.on("pageerror", lambda e: pagina.errori.append(str(e)))
        pagina.on("console", lambda m: pagina.errori.append(m.text) if m.type == "error" else None)
        pagina.goto(indirizzo)
        pagina.wait_for_load_state("networkidle")
        return pagina

    yield _apri
    for c in contesti:
        c.close()


@pytest.mark.parametrize(("larghezza", "tema"), [(1280, "light"), (390, "light"), (390, "dark"), (320, "light")])
def test_nessun_errore_e_niente_scorrimento_orizzontale(apri, larghezza, tema):
    pagina = apri(viewport={"width": larghezza, "height": 900}, color_scheme=tema)
    assert pagina.errori == []
    assert pagina.evaluate("document.documentElement.scrollWidth") <= larghezza


def test_ogni_numero_viene_dai_dati(apri):
    pagina = apri(viewport={"width": 1280, "height": 900})
    testo = pagina.evaluate("""() => { const parti = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        while (w.nextNode()) if (!w.currentNode.parentElement.closest('[data-notest],script,style,svg')) parti.push(w.currentNode.textContent);
        return parti.join(' | '); }""")
    ammessi, estranei = numeri_dei_dati(), []
    for m in re.finditer(r"\d+(?:\.\d{3})*(?:,\d+)?", testo):
        v = float(m.group(0).replace(".", "").replace(",", "."))
        if v in ECCEZIONI or v in ammessi:
            continue
        prima, dopo = testo[max(0, m.start() - 12):m.start()], testo[m.end():m.end() + 14]
        if v.is_integer() and 1 <= v <= 31 and (PICCOLO_PRIMA.search(prima) or PICCOLO_DOPO.search(dopo)):
            continue
        estranei.append(f"{m.group(0)} in «…{testo[max(0, m.start() - 40):m.end() + 20]}…»")
    assert estranei == [], "numeri che non vengono dai dati"


def test_cifre_chiave_coincidono_con_i_dati(apri):
    with open(ROOT / "data" / "calcoli.json", encoding="utf-8") as f:
        anno = json.load(f)["derivati"]["ultimo_anno_istat"]
    o = {r["id"]: str(r["valore"]) for r in carica()["osservazioni"]}
    cifre = apri(viewport={"width": 1280, "height": 900}).locator(".fig1 .num").all_inner_texts()
    assert cifre[0].strip() == o[f"IST-{anno}-DU"]
    assert cifre[1].strip() == o[f"IST-{anno}-FEM"]
    assert cifre[2].strip() == o[f"IST-{anno}-PAR"]


def test_senza_javascript_il_contenuto_c_e_tutto(apri):
    pagina = apri(viewport={"width": 1280, "height": 900}, java_script_enabled=False)
    assert re.search(r"Nel \d{4} in Italia sono state uccise \d+ donne", pagina.locator("h1").inner_text())
    vuoti = pagina.evaluate("[...document.querySelectorAll('.rows, tbody, .cards, .gaps, .readout, ul')].filter(e => !e.textContent.trim()).length")
    assert vuoti == 0
    assert pagina.locator("#cerchi .d").count() > 100


def test_interazioni(apri):
    pagina = apri(viewport={"width": 390, "height": 844})
    with open(ROOT / "data" / "calcoli.json", encoding="utf-8") as f:
        der = json.load(f)["derivati"]
    accesi = lambda: pagina.locator("#cerchi .d:not(.off)").count()
    pagina.click('button[data-livello="3"]')
    partner = int(pagina.locator('button[data-livello="3"] b').inner_text())
    assert accesi() == partner
    assert pagina.locator('.readout p[data-livello="3"]').is_visible()
    pagina.click('button[data-livello="0"]')
    assert accesi() == pagina.locator("#cerchi .d").count()

    for pulsante in pagina.locator("button[data-anno]").all():
        pulsante.click()
        anno = pulsante.get_attribute("data-anno")
        assert pagina.locator(f'.pannello[data-anno="{anno}"]').is_visible()
        assert pagina.locator(".pannello:visible").count() == 1
        assert pagina.locator("#titolo-confronto").inner_text().startswith(anno)

    pagina.focus("#grafico")
    for _ in range(12):
        pagina.keyboard.press("ArrowLeft")
    assert pagina.locator("#lettura").inner_text().startswith(str(der["primo_anno_istat"]))
    for _ in range(12):
        pagina.keyboard.press("ArrowRight")
    assert pagina.locator("#lettura").inner_text().startswith(str(der["ultimo_anno_viminale"]))
    pagina.click('button[data-modo="r"]')
    assert "0," in pagina.locator("#lettura").inner_text()
    assert pagina.locator("#grafico polyline").count() == 3
    assert pagina.errori == []


def test_ogni_link_interno_porta_a_una_sezione(apri):
    pagina = apri(viewport={"width": 1280, "height": 900})
    morti = pagina.evaluate("""[...document.querySelectorAll('a[href^="#"]')].map(a => a.getAttribute('href'))
        .filter(h => h.length > 1 && !document.getElementById(h.slice(1)))""")
    assert morti == []


def test_caratteri_grandi(apri):
    pagina = apri(viewport={"width": 390, "height": 844})
    pagina.add_style_tag(content="html{font-size:200%}")
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 390
    fissi = pagina.evaluate("""[...document.querySelectorAll('p, .small, .lab, .key, button, .nav a')]
        .filter(e => parseFloat(getComputedStyle(e).fontSize) < 24).length""")
    assert fissi == 0, "testi che non si ingrandiscono con le impostazioni del browser"


@pytest.mark.skipif(not CHROMIUM, reason="solo Chromium simula l'alto contrasto di Windows")
def test_alto_contrasto(apri):
    pagina = apri(viewport={"width": 1280, "height": 900}, forced_colors="active")
    colori = pagina.evaluate("new Set([...document.querySelectorAll('#cerchi .d')].map(e => getComputedStyle(e).backgroundColor)).size")
    assert colori >= 4, "i gruppi di cerchi non si distinguono"


def test_protezioni_della_versione_pubblica(apri):
    pagina = apri(viewport={"width": 1280, "height": 900})
    csp = pagina.evaluate("document.querySelector('meta[http-equiv=\"Content-Security-Policy\"]')?.content")
    if not csp:
        pytest.skip("build senza --pubblica")
    assert "require-trusted-types-for 'script'" in csp
    assert "script-src 'self'" in csp
    if CHROMIUM:  # i Trusted Types sono applicati da Chromium
        bloccato = pagina.evaluate("() => { try { document.body.insertAdjacentHTML('beforeend', '<b>x</b>'); return false; } catch { return true; } }")
        assert bloccato, "la pagina accetta HTML costruito da testo"


def test_descrizione_per_i_motori_di_ricerca(apri):
    pagina = apri(viewport={"width": 1280, "height": 900})
    dataset = json.loads(pagina.locator('script[type="application/ld+json"]').text_content())
    assert dataset["@type"] == "Dataset"
    assert all(d["contentUrl"].startswith("https://") for d in dataset["distribution"])
