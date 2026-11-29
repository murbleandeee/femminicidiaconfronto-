"""Genera dai dati le immagini per la condivisione, nella cartella _site/:
og.png (1200x630, anteprima dei link) e storia.png (1080x1920, story di Instagram, con
margini liberi in alto e in basso per i controlli dell'app).

Uso:  python3 scripts/build.py && python3 scripts/immagini.py   (richiede Playwright e Chromium; CHROME_PATH facoltativo)
"""
import asyncio
import json
import os
import tempfile
from html import escape
from pathlib import Path

from playwright.async_api import async_playwright

from dati import ROOT, carica

SITO = ROOT / "_site"
FORMATI = [  # nome, larghezza, altezza, colonne di cerchi, margini, dimensioni di titolo, sottotitolo, legenda, piede
    ("og.png", 1200, 630, 29, 48, 48, 42, 22, 15, 15),
    ("storia.png", 1080, 1920, 14, 90, 230, 72, 34, 28, 24),
]


def pagina(w, h, colonne, lato, sopra, t, s, legenda_px, piede_px, testi):
    font = "".join(f'@font-face{{font-family:"{f}";font-weight:{peso};src:url("{(ROOT / "fonts" / f"{p}-latin-{peso}-normal.woff2").as_uri()}")}}'
                   for f, p, peso in (("Literata", "literata", 700), ("Source Sans 3", "source-sans-3", 400), ("Source Sans 3", "source-sans-3", 700)))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{font}
*{{box-sizing:border-box}}
body{{margin:0;width:{w}px;height:{h}px;background:#fff;color:#10131a;font-family:"Source Sans 3";padding:{sopra}px {lato}px;
display:flex;flex-direction:column;justify-content:space-between}}
h1{{font:700 {t}px/1.08 Literata;letter-spacing:-.02em;margin:0}}p{{margin:0}}.s{{font-size:{s}px;color:#454b58;margin-top:{s * 0.6}px}}
.d{{display:grid;grid-template-columns:repeat({colonne},1fr);gap:{legenda_px * 0.45}px}}.d i{{aspect-ratio:1;border-radius:50%;display:block}}
.l{{font-size:{legenda_px}px;line-height:1.5}}.f{{font-size:{piede_px}px;color:#545a68;border-top:2px solid #10131a;padding-top:{piede_px * 0.6}px}}
</style></head><body><div><h1>{testi["titolo"]}</h1><p class="s">{testi["sotto"]}</p></div>
<div class="d">{testi["cerchi"]}</div><p class="l">{testi["legenda"]}</p><p class="f">{testi["piede"]}</p></body></html>"""


def testi():
    d = carica()
    with open(ROOT / "data" / "calcoli.json", encoding="utf-8") as f:
        anno = json.load(f)["derivati"]["ultimo_anno_istat"]
    o = {r["id"]: int(r["valore"]) for r in d["osservazioni"] if r["unita"] == "vittime"}
    n = lambda s: o[f"IST-{anno}-{s}"]
    gruppi = [("#c1121f", n("PAR"), "dal partner o dall'ex"), ("#0b4f8a", n("PAR2"), "da un altro familiare"),
              ("#5b7fa6", n("ALT"), "da altri, con violenza sul corpo"), ("#10131a", n("DU") - n("FEM"), "da altri, senza elementi di femminicidio")]
    colori_cerchi = {"#5b7fa6": "#8fb3d6"}  # il celeste dei cerchi è più chiaro di quello del testo, che deve restare leggibile
    return {
        "titolo": escape(f"Nel {anno} in Italia sono state uccise {n('DU')} donne. Quanti di questi omicidi sono femminicidi?"),
        "sotto": escape(f"Da {n('PAR')} a {n('FEM')}: dipende da chi le conta. Tutte le fonti a confronto, con le loro regole."),
        "cerchi": "".join(f'<i style="background:{colori_cerchi.get(c, c)}"></i>' * k for c, k, _ in gruppi),
        "legenda": " · ".join(f'<b style="color:{c}">{k}</b> {escape(t)}' for c, k, t in gruppi),
        "piede": escape(f"Ogni cerchio è una donna uccisa nel {anno}. Fonte: Istat. Femminicidi, contati per bene"),
    }


async def main():
    t = testi()
    SITO.mkdir(exist_ok=True)
    async with async_playwright() as p:
        opzioni = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}
        browser = await p.chromium.launch(args=["--no-sandbox", "--allow-file-access-from-files"], **opzioni)
        try:
            with tempfile.TemporaryDirectory() as cartella:
                for nome, w, h, *misure in FORMATI:
                    html = Path(cartella) / f"{nome}.html"
                    html.write_text(pagina(w, h, *misure, t), encoding="utf-8")
                    scheda = await browser.new_page(viewport={"width": w, "height": h})
                    await scheda.goto(html.as_uri())
                    await scheda.evaluate("document.fonts.ready")
                    await scheda.screenshot(path=SITO / nome)
        finally:
            await browser.close()
    print("og.png e storia.png generati in _site/")


if __name__ == "__main__":
    asyncio.run(main())
