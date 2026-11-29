"""Test della pagina: python3 tests/test_pagina.py  (richiede playwright e Chromium)

1. Nessun errore JavaScript.
2. Ogni numero visibile nel testo esiste nei dati, nei calcoli o in una breve lista di
   eccezioni dichiarate (date, articoli di legge, il 1522). Un numero scritto a mano
   che non corrisponde ai dati fa fallire il test.
3. Le cifre chiave in alto coincidono con il CSV, nessun numero legato ai dati è vuoto,
   ogni link interno porta a una sezione che esiste.
5. Con i caratteri del browser al 200% e con l'alto contrasto di Windows la pagina resta leggibile.
4. Senza JavaScript i numeri ci sono già, identici a quelli scritti dal JavaScript.
5. Nessuno scorrimento orizzontale a 390 e 1280 pixel, in tema chiaro e scuro.
"""
import asyncio, csv, json, os, re, sys, http.server, threading, functools
from playwright.async_api import async_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data")
CHROME = os.environ.get("CHROME_PATH")  # facoltativo
BROWSER = os.environ.get("BROWSER", "chromium")  # chromium, firefox o webkit

def rows(name):
    with open(os.path.join(DATA, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
obs, ver = rows("osservazioni.csv"), rows("versioni.csv")
with open(os.path.join(DATA, "calcoli.json"), encoding="utf-8") as f:
    calc = json.load(f)

allowed = set()
def add(x):
    try:
        f = float(x)
    except (TypeError, ValueError):
        return
    for d in (0, 1, 2, 3):
        allowed.add(round(f, d))
    allowed.add(round(abs(f), 1))
def walk(o):
    if isinstance(o, dict):
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        add(o)
for r in obs:
    add(r["valore"])
    for n in re.findall(r"\d+(?:[.,]\d+)?", r["note"]):  # numeri citati nelle note dei dati
        add(n.replace(",", "."))
for r in ver: add(r["valore"])
walk(calc)
# Eccezioni dichiarate: anni, articoli e numeri di legge, il numero 1522, unità (100mila, 95%).
EXCEPT = set(range(1990, 2031)) | {577, 181, 1522, 100, 95}
# I numeri da 1 a 31 passano solo se sono un giorno ("25 novembre"), una pagina o una versione:
# così un piccolo numero scritto a mano nel testo non sfugge al controllo.
MESI = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
PICCOLI_OK = re.compile(rf"(?:\b(?:pagina|pagine|versione|e)\s+$)|(?:^\s*(?:°\s*)?(?:{MESI})\b)", re.I)

async def main():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    fails = []
    async with async_playwright() as p:
        kw = {"executable_path": CHROME, "args": ["--no-sandbox"]} if CHROME and BROWSER == "chromium" else {}
        b = await getattr(p, BROWSER).launch(**kw)
        # Senza JavaScript i numeri devono esserci già, e uguali a quelli dei dati
        ctx = await b.new_context(java_script_enabled=False)
        pg = await ctx.new_page()
        await pg.goto(url)
        empty = await pg.evaluate("[...document.querySelectorAll('[data-v],[data-d],[data-y],[data-a],#upd')].filter(e => !e.textContent.trim()).map(e => e.outerHTML.slice(0, 60))")
        if empty:
            fails.append(f"senza JavaScript {len(empty)} numeri sono vuoti, per esempio {empty[0]}")
        nojs = await pg.evaluate("[...document.querySelectorAll('[data-v],[data-d],[data-y],[data-a]')].map(e => e.textContent)")
        await ctx.close()
        # Caratteri grandi impostati nel browser: niente scorrimento orizzontale
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        pg = await ctx.new_page()
        await pg.goto(url)
        await pg.add_style_tag(content="html{font-size:200%}")
        await pg.wait_for_timeout(300)
        sw = await pg.evaluate("document.documentElement.scrollWidth")
        if sw > 390:
            fails.append(f"caratteri al 200%: scorrimento orizzontale ({sw}px)")
        fissi = await pg.evaluate("[...document.querySelectorAll('p, .small, .lab, .key, button, .nav a')].filter(e => parseFloat(getComputedStyle(e).fontSize) < 24).map(e => e.className || e.tagName).slice(0, 5)")
        if fissi:
            fails.append(f"caratteri al 200%: testi che non si ingrandiscono, per esempio {fissi}")
        await ctx.close()
        # Alto contrasto di Windows (solo Chromium lo simula): i cerchi restano distinguibili
        if BROWSER == "chromium":
            ctx = await b.new_context(viewport={"width": 1280, "height": 900}, forced_colors="active")
            pg = await ctx.new_page()
            await pg.goto(url)
            await pg.wait_for_timeout(300)
            colori = await pg.evaluate("new Set([...document.querySelectorAll('#dots .d')].map(e => getComputedStyle(e).backgroundColor)).size")
            if colori < 4:
                fails.append(f"alto contrasto: i cerchi hanno solo {colori} colori, i gruppi non si distinguono")
            await ctx.close()
        for w, h, scheme in [(1280, 900, "light"), (390, 844, "light"), (390, 844, "dark")]:
            pg = await b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme)
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            await pg.goto(url)
            await pg.wait_for_timeout(800)
            if errs:
                fails.append(f"{w}px {scheme}: errori JS {errs}")
            sw = await pg.evaluate("document.documentElement.scrollWidth")
            if sw > w:
                fails.append(f"{w}px {scheme}: scorrimento orizzontale ({sw}px)")
            if w == 1280 and scheme == "light":
                text = await pg.evaluate("""() => { const out = [];
                    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                    while (w.nextNode()) { const n = w.currentNode;
                      if (n.parentElement.closest('[data-notest],script,style,svg')) continue;
                      out.push(n.textContent); }
                    return out.join(' | '); }""")
                for m in re.finditer(r"\d+(?:\.\d{3})*(?:,\d+)?", text):
                    s = m.group(0)
                    v = float(s.replace(".", "").replace(",", "."))
                    if v in EXCEPT or v in allowed:
                        continue
                    if v.is_integer() and 1 <= v <= 31 and (PICCOLI_OK.search(text[max(0, m.start() - 12):m.start()]) or PICCOLI_OK.search(text[m.end():m.end() + 14])):
                        continue
                    ctx = text[max(0, m.start() - 40): m.end() + 20].replace("\n", " ")
                    fails.append(f"numero non presente nei dati: {s}  ...{ctx}...")
                js = await pg.evaluate("[...document.querySelectorAll('[data-v],[data-d],[data-y],[data-a]')].map(e => e.textContent)")
                diff = [(a, b) for a, b in zip(nojs, js) if a != b]
                if diff or len(js) != len(nojs):
                    fails.append(f"numeri diversi con e senza JavaScript, per esempio {diff[:3]}")
                hero = await pg.evaluate("[...document.querySelectorAll('.fig1 .num')].map(e => e.innerText)")
                by = {r["id"]: r["valore"] for r in obs}
                if hero[0].strip() != by["IST-2024-DU"] or hero[2].strip() != by["IST-2024-PAR"]:
                    fails.append(f"cifre chiave diverse dal CSV: {hero}")
                empty = await pg.evaluate("[...document.querySelectorAll('[data-v],[data-d],[data-y]')].filter(e => !e.textContent.trim() || /NaN|undefined/.test(e.textContent)).length")
                if empty:
                    fails.append(f"{empty} numeri legati ai dati sono vuoti")
                dead = await pg.evaluate("[...document.querySelectorAll('a[href^=\"#\"]')].map(a => a.getAttribute('href')).filter(h => h.length > 1 && !document.getElementById(h.slice(1)))")
                if dead:
                    fails.append(f"link interni senza destinazione: {sorted(set(dead))}")
            await pg.close()
        await b.close()
    srv.shutdown()
    if fails:
        print("TEST FALLITI:\n- " + "\n- ".join(fails)); sys.exit(1)
    print(f"Tutti i test superati ({BROWSER})")

asyncio.run(main())
