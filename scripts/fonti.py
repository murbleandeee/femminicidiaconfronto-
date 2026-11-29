"""Controlla che le fonti esistano ancora e non siano cambiate.

Per ogni link citato nei dati verifica che risponda. Per ogni documento in data/documenti.csv
scarica il file e confronta l'impronta SHA-256 con quella registrata. Con --archivia chiede a
Internet Archive una copia dei documenti che non ne hanno ancora una.

Uso:  python3 scripts/fonti.py [--archivia] [--aggiorna]
--aggiorna: scrive in data/documenti.csv le impronte mancanti, la data del controllo e le copie.
Esce con errore se un link è morto o se un documento è cambiato.
"""
import argparse
import csv
import hashlib
import sys
import time
import urllib.error
import urllib.request
from datetime import date

from dati import ROOT, carica

AGENTE = "Mozilla/5.0 (compatible; femminicidi-contati-per-bene; +https://github.com/murbleandeee/femminicidiaconfronto-)"
MORTO = {404, 410}  # gli altri errori (403, 429, 5xx) possono essere blocchi temporanei: si segnalano soltanto


def scarica(url, tentativi=3):
    """Restituisce (codice HTTP, contenuto). Riprova sugli errori di rete."""
    for tentativo in range(tentativi):
        try:
            richiesta = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(richiesta, timeout=60) as risposta:
                return risposta.status, risposta.read()
        except urllib.error.HTTPError as e:
            return e.code, b""
        except (urllib.error.URLError, TimeoutError):
            if tentativo == tentativi - 1:
                return None, b""
            time.sleep(5 * (tentativo + 1))
    return None, b""


def archivia(url):
    """Chiede a Internet Archive di salvare l'indirizzo e restituisce l'indirizzo della copia, se c'è."""
    richiesta = urllib.request.Request("https://web.archive.org/save/" + url, headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(richiesta, timeout=180) as risposta:
            copia = risposta.headers.get("Content-Location") or risposta.url
    except (urllib.error.URLError, TimeoutError):
        return None
    if copia.startswith("/web/"):
        copia = "https://web.archive.org" + copia
    return copia if copia.startswith("https://web.archive.org/web/") else None


def controlla(d, archivia_mancanti=False, oggi=None):
    """Controlla tutti i link e i documenti. Restituisce errori, avvisi e i documenti aggiornati."""
    documenti = {r["url"]: dict(r) for r in d["documenti"]}
    link = sorted({r[k] for nome in ("osservazioni", "versioni", "popolazione") for r in d[nome] for k in ("url", "url_originale") if r.get(k)})
    errori, avvisi, oggi = [], [], oggi or date.today().isoformat()
    for url in link:
        codice, contenuto = scarica(url)
        if codice in MORTO or codice is None:
            errori.append(f"link morto ({codice or 'nessuna risposta'}): {url}")
            continue
        if codice != 200:
            avvisi.append(f"risposta {codice}, da controllare a mano: {url}")
            continue
        doc = documenti.get(url)
        if doc is None:
            continue
        impronta = hashlib.sha256(contenuto).hexdigest()
        if doc["sha256"] and doc["sha256"] != impronta:
            errori.append(f"il documento è cambiato rispetto a quello consultato: {url}\n  registrata {doc['sha256']}\n  attuale    {impronta}")
            continue
        if not doc["sha256"]:
            avvisi.append(f"impronta da registrare: {url}\n  sha256 {impronta}")
            doc["sha256"] = impronta
        doc["controllato"] = oggi
        if archivia_mancanti and not doc["archivio"]:
            copia = archivia(url)
            avvisi.append(f"copia su Internet Archive: {copia or 'non riuscita'} per {url}")
            doc["archivio"] = copia
    return errori, avvisi, documenti, len(link)


def main():
    ap = argparse.ArgumentParser(description="Controlla le fonti citate nei dati.")
    ap.add_argument("--archivia", action="store_true", help="chiede una copia a Internet Archive per i documenti che non ne hanno")
    ap.add_argument("--aggiorna", action="store_true", help="scrive impronte, date e copie in data/documenti.csv")
    args = ap.parse_args()

    d = carica()
    errori, avvisi, documenti, quanti = controlla(d, args.archivia)
    if args.aggiorna:
        campi = [c["name"] for r in d["pacchetto"]["resources"] if r["name"] == "documenti" for c in r["schema"]["fields"]]
        with open(ROOT / "data" / "documenti.csv", "w", newline="", encoding="utf-8") as f:
            scrittore = csv.DictWriter(f, campi, lineterminator="\n")
            scrittore.writeheader()
            scrittore.writerows({k: v or "" for k, v in r.items()} for r in documenti.values())
    for a in avvisi:
        print("Avviso:", a)
    for e in errori:
        print("ERRORE:", e)
    print(f"{quanti} link controllati, {len(documenti)} documenti, {len(errori)} errori, {len(avvisi)} avvisi")
    sys.exit(1 if errori else 0)


if __name__ == "__main__":
    main()
