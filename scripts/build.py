"""Costruisce index.html da template.html e dai dati.

Uso:  python3 -I scripts/calcoli.py && python3 -I scripts/build.py [--pubblica [--url https://indirizzo/del/sito/]]
--pubblica: versione per il sito pubblico, con Content Security Policy, link per scaricare i CSV
e, se si indica --url, anteprima per i social (serve l'indirizzo completo dell'immagine).
Senza --pubblica: versione per l'anteprima su claude.ai, che inserisce propri script.
Si ferma con un errore se i dati non passano i controlli di base.
"""
import argparse, base64, csv, hashlib, json, os, re, sys
from html import escape as html_escape

ap = argparse.ArgumentParser(description="Costruisce index.html da template.html e dai dati.")
ap.add_argument("--pubblica", action="store_true", help="versione per il sito pubblico, con Content Security Policy e CSV scaricabili")
ap.add_argument("--url", help="indirizzo completo del sito, da https:// fino alla / finale (solo con --pubblica)")
args = ap.parse_args()
if args.url and not args.pubblica:
    ap.error("--url si usa solo insieme a --pubblica")
if args.url and not re.match(r"^https://[^\s\"<>]+/$", args.url):
    ap.error("--url deve iniziare con https:// e finire con /")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data")

def rows(n):
    with open(os.path.join(DATA, n), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

obs, ver, defs, pop = rows("osservazioni.csv"), rows("versioni.csv"), rows("definizioni.csv"), rows("popolazione.csv")
errors = []

# 1. Nessuna cella che un foglio di calcolo eseguirebbe come formula
for name, rs in [("osservazioni", obs), ("versioni", ver), ("definizioni", defs), ("popolazione", pop)]:
    for i, r in enumerate(rs, 2):
        for k, v in r.items():
            if v and v[0] in "=+-@\t\r":
                errors.append(f"{name}.csv riga {i}, colonna {k}: inizia con '{v[0]}'")

# 2. Link solo http(s)
for name, rs in [("osservazioni", obs), ("versioni", ver), ("popolazione", pop)]:
    for i, r in enumerate(rs, 2):
        for k in ("url", "url_originale"):
            u = r.get(k, "")
            if u and not re.match(r"^https?://", u):
                errors.append(f"{name}.csv riga {i}: link non valido in {k}")

# 3. Identificativi unici, valori numerici, date ISO
ids = [r["id"] for r in obs]
dup = {i for i in ids if ids.count(i) > 1}
if dup:
    errors.append(f"id duplicati: {sorted(dup)}")
for r in obs:
    try:
        float(r["valore"])
    except ValueError:
        errors.append(f"{r['id']}: valore non numerico")
    if r["unita"] == "vittime" and not r["valore"].isdigit():
        errors.append(f"{r['id']}: il numero di vittime deve essere un intero non negativo")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", r["pubblicato"]):
        errors.append(f"{r['id']}: data non ISO")
for r in ver:
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", r["versione"]):
        errors.append(f"versioni: data non ISO per {r['fonte']} {r['anno']}")

# 4. Ogni id citato nella pagina esiste nei dati
with open(os.path.join(ROOT, "template.html"), encoding="utf-8") as f:
    tpl = f.read()
with open(os.path.join(DATA, "calcoli.json"), encoding="utf-8") as f:
    calc = json.load(f)
# Ogni identificativo, negli attributi o nel codice, esiste nei dati
ID_RE = r"\b(?:IST|VIM|NUDM|CDD|EUR)-\d{4}[A-Z0-9]*-[A-Z0-9]+\b"
for ref in sorted(set(re.findall(r'data-(?:v|y|href)="([^"]+)"', tpl)) | set(re.findall(ID_RE, tpl))):
    if ref not in ids:
        errors.append(f"la pagina cita {ref}, che non esiste nei dati")
for ref in sorted(set(re.findall(r'data-[da]="([^"]+)"', tpl)) | set(re.findall(r"DER\.(\w+)", tpl))):
    if ref not in calc["derivati"]:
        errors.append(f"la pagina cita il valore calcolato {ref}, che non esiste")
for ref in sorted(set(re.findall(r"\bT\.(\w+)", tpl)) | set(re.findall(r'\["(\w+)","[^"]+","(?:istat|viminale)"\]', tpl))):
    if ref not in calc["test_variazioni"]:
        errors.append(f"la pagina cita il confronto {ref}, che non esiste")
# Quando esce un nuovo anno Istat, la pagina deve passare a quell'anno: niente pagina vecchia in silenzio
ultimo = calc["derivati"]["ultimo_anno_istat"]
vecchi = sorted({i for i in re.findall(r"\bIST-\d{4}-[A-Z0-9]+\b", tpl) if int(i[4:8]) != ultimo})
if vecchi:
    errors.append(f"sono disponibili i dati Istat {ultimo}: nella pagina aggiorna {', '.join(vecchi)}")
# L'impronta per la CSP copre solo i blocchi <script> semplici: ogni altro tag script è un errore
for tag in re.findall(r"<script\b[^>]*>", tpl):
    if tag not in ("<script>", '<script id="data" type="application/json">'):
        errors.append(f"tag script non previsto: {tag}")

if errors:
    print("Build fermata:\n- " + "\n- ".join(errors))
    sys.exit(1)

blob = {"obs": obs, "ver": ver, "def": defs, "pop": pop, "calc": calc}
# Ogni "<" diventa \u003c: i dati non possono chiudere il tag <script> né aprire commenti HTML
s = json.dumps(blob, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
html = tpl.replace("__DATA__", s)

# I numeri vengono scritti già nella pagina, come li scriverebbe il JavaScript:
# così li vedono anche motori di ricerca, lettori di articoli e chi ha il JavaScript spento.
def fmt(x):
    """Come fmt() nella pagina: separatore delle migliaia "." e decimali "," con le cifre del dato."""
    raw = str(x)
    dec = len(raw.split(".")[1]) if re.fullmatch(r"-?\d+\.\d+", raw) else 0
    return f"{float(raw):,.{dec}f}".replace(",", "\0").replace(".", ",").replace("\0", ".")

BY = {r["id"]: r for r in obs}
DER = calc["derivati"]
FILL = {"v": lambda k: fmt(BY[k]["valore"]), "y": lambda k: BY[k]["anno"], "d": lambda k: fmt(DER[k]), "a": lambda k: str(DER[k])}
html = re.sub(r'(<(\w+)\b[^>]*?\bdata-([vyda])="([^"]+)"[^>]*>)(</\2>)',
              lambda m: m.group(1) + html_escape(FILL[m.group(3)](m.group(4))) + m.group(5), html)
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
y, mo, d = max(r["pubblicato"] for r in obs).split("-")
html = html.replace('<span id="upd"></span>', f'<span id="upd">{int(d)} {MESI[int(mo) - 1]} {y}</span>', 1)
html = re.sub(r'<a data-href="([^"]+)">', lambda m: f'<a data-href="{m.group(1)}" href="{html_escape(BY[m.group(1)]["url"])}">', html)
TITLE = "Femminicidi, contati per bene"
DESC = "Quante donne vengono uccise in Italia, e quanti di questi omicidi sono femminicidi? Tutte le fonti a confronto, con le loro regole."
social = f'<meta property="og:type" content="website">\n<meta property="og:locale" content="it_IT">\n<meta property="og:title" content="{TITLE}">\n<meta property="og:description" content="{DESC}">'
downloads = ""
if args.pubblica:
    if args.url:
        url = args.url
        social += (f'\n<meta property="og:url" content="{url}">\n<meta property="og:image" content="{url}og.png">'
                   '\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">'
                   '\n<meta name="twitter:card" content="summary_large_image">')
    names = [("osservazioni", "tutti i numeri"), ("versioni", "le versioni"), ("definizioni", "le definizioni"), ("popolazione", "la popolazione")]
    downloads = '<p class="dl">' + "".join(f'<a href="data/{n}.csv" download>Scarica {t} (CSV)</a>' for n, t in names) + "</p>"
html = html.replace("<!--SOCIAL-->", social).replace("<!--DOWNLOADS-->", downloads)
if args.pubblica:
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    hashes = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(x.encode('utf-8')).digest()).decode()}'" for x in scripts)
    csp = ("default-src 'none'; script-src " + hashes + "; style-src 'self' 'unsafe-inline'; font-src 'self'; "
           "img-src 'self' data:; connect-src 'none'; base-uri 'none'; form-action 'none'")
    meta = f'<meta http-equiv="Content-Security-Policy" content="{csp}">\n<meta name="referrer" content="strict-origin-when-cross-origin">\n'
    html = html.replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + meta, 1)
    if "Content-Security-Policy" not in html:
        sys.exit("Build fermata: non trovo dove inserire la Content Security Policy")
with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
    f.write(html)
print(f"index.html {len(html)} byte, {len(obs)} osservazioni, controlli superati")
