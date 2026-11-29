"""Genera le immagini per la condivisione dai dati:
og.png (1200x630, anteprima dei link) e storia.png (1080x1920, story di Instagram, con margini liberi in alto e in basso per i controlli dell'app).

Uso:  python3 -I scripts/immagini.py   (richiede playwright e Chromium; CHROME_PATH facoltativo)
"""
import asyncio, csv, html, os, shutil, tempfile
from playwright.async_api import async_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(os.path.join(ROOT, "data", "osservazioni.csv"), newline="", encoding="utf-8") as f:
    by = {r["id"]: r for r in csv.DictReader(f)}
n = lambda i: int(by[i]["valore"])
anno = by["IST-2024-DU"]["anno"]
groups = [("#c1121f", n("IST-2024-PAR")), ("#0b4f8a", n("IST-2024-PAR2")), ("#8fb3d6", n("IST-2024-ALT")),
          ("#10131a", n("IST-2024-DU") - n("IST-2024-PAR") - n("IST-2024-PAR2") - n("IST-2024-ALT"))]
dots = "".join(f'<i style="background:{c}"></i>' * k for c, k in groups)
fonts = "".join(
    f'@font-face{{font-family:"{f}";font-weight:{w};src:url("file://{ROOT}/fonts/{p}-latin-{w}-normal.woff2")}}'
    for f, p in [("Literata", "literata"), ("Source Sans 3", "source-sans-3")] for w in (400, 700))
title = f"Nel {anno} in Italia sono state uccise {n('IST-2024-DU')} donne. Quanti di questi omicidi sono femminicidi?"
sub = (f"Da {n('IST-2024-PAR')} a {n('IST-2024-FEM')}: dipende da chi le conta. "
       "Tutte le fonti a confronto, con le loro regole.")
legend = (f'<b style="color:#c1121f">{n("IST-2024-PAR")}</b> dal partner o dall\'ex · '
          f'<b style="color:#0b4f8a">{n("IST-2024-PAR2")}</b> da un altro familiare · '
          f'<b style="color:#5b7fa6">{n("IST-2024-ALT")}</b> da altri, con violenza sul corpo · '
          f'<b>{groups[3][1]}</b> da altri, senza elementi di femminicidio')
foot = f"Ogni cerchio è una donna uccisa nel {anno}. Fonte: Istat. Femminicidi, contati per bene"

def page(w, h, cols, pad, padv, t, s, l, f):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{fonts}
*{{box-sizing:border-box}}body{{margin:0;width:{w}px;height:{h}px;background:#fff;color:#10131a;font-family:"Source Sans 3";padding:{padv}px {pad}px;display:flex;flex-direction:column;justify-content:space-between}}
h1{{font:700 {t}px/1.08 Literata;letter-spacing:-.02em;margin:0}}p{{margin:0}}.s{{font-size:{s}px;color:#454b58;margin-top:{s*0.6}px}}
.d{{display:grid;grid-template-columns:repeat({cols},1fr);gap:{l*0.45}px}}.d i{{aspect-ratio:1;border-radius:50%;display:block}}
.l{{font-size:{l}px;line-height:1.5}}.f{{font-size:{f}px;color:#545a68;border-top:2px solid #10131a;padding-top:{f*0.6}px}}
</style></head><body><div><h1>{html.escape(title)}</h1><p class="s">{html.escape(sub)}</p></div>
<div class="d">{dots}</div><p class="l">{legend}</p><p class="f">{html.escape(foot)}</p></body></html>"""

async def main():
    async with async_playwright() as p:
        kw = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}
        b = await p.chromium.launch(args=["--no-sandbox", "--allow-file-access-from-files"], **kw)
        tmp = tempfile.mkdtemp(prefix="immagini-")
        try:
            for name, w, h, cols, pad, padv, t, s, l, f in [("og.png", 1200, 630, 29, 48, 48, 42, 22, 15, 15),
                                                             ("storia.png", 1080, 1920, 14, 90, 230, 72, 34, 28, 24)]:
                pg = await b.new_page(viewport={"width": w, "height": h})
                path = os.path.join(tmp, name + ".html")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(page(w, h, cols, pad, padv, t, s, l, f))
                await pg.goto("file://" + path)
                await pg.wait_for_timeout(500)
                await pg.screenshot(path=os.path.join(ROOT, name))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            await b.close()
    print("og.png e storia.png generati")

asyncio.run(main())
