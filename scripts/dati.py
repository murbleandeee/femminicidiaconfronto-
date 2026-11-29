"""Lettura e controllo dei dati.

Le regole dei file (colonne, tipi, valori ammessi) stanno in datapackage.json, nel formato
standard Frictionless Data Package: questo modulo le applica e aggiunge i controlli tra file.
Restituisce le righe con i tipi giusti: interi, Decimal per i numeri (così "0.80" resta con
due decimali), date come testo AAAA-MM-GG.
"""
import csv
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMULA = tuple("=+-@\t\r")  # un foglio di calcolo eseguirebbe la cella come formula


class DatiNonValidi(Exception):
    def __init__(self, errori):
        super().__init__("\n- " + "\n- ".join(errori))
        self.errori = errori


def _converti(testo, tipo):
    if tipo == "integer":
        if not re.fullmatch(r"-?\d+", testo):
            raise ValueError("non è un numero intero")
        return int(testo)
    if tipo == "number":
        try:
            numero = Decimal(testo)
        except InvalidOperation:
            raise ValueError("non è un numero") from None
        if not numero.is_finite():
            raise ValueError("non è un numero")
        return numero
    if tipo == "date":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", testo):
            raise ValueError("la data deve essere AAAA-MM-GG")
        return date.fromisoformat(testo).isoformat()
    return testo


def _leggi(risorsa, base, errori):
    nome, campi = risorsa["name"], risorsa["schema"]["fields"]
    with open(base / risorsa["path"], newline="", encoding="utf-8") as f:
        lettore = csv.DictReader(f)
        righe = list(lettore)
    attese = [c["name"] for c in campi]
    if lettore.fieldnames != attese:
        errori.append(f"{nome}.csv: le colonne devono essere {', '.join(attese)}")
        return []
    unici = {c["name"]: set() for c in campi if c.get("constraints", {}).get("unique")}
    risultato = []
    for n, riga in enumerate(righe, 2):
        tipizzata = {}
        for campo in campi:
            chiave, regole, testo = campo["name"], campo.get("constraints", {}), riga[campo["name"]] or ""
            dove = f"{nome}.csv riga {n}, colonna {chiave}"
            tipizzata[chiave] = None
            if testo.startswith(FORMULA):
                errori.append(f"{dove}: inizia con {testo[0]!r} e un foglio di calcolo la eseguirebbe come formula")
                continue
            if not testo:
                if regole.get("required"):
                    errori.append(f"{dove}: è vuota")
                continue
            try:
                valore = _converti(testo, campo.get("type", "string"))
            except ValueError as e:
                errori.append(f"{dove}: {e}")
                continue
            if "pattern" in regole and not re.fullmatch(regole["pattern"], testo):
                errori.append(f"{dove}: formato non valido ({testo})")
            if "enum" in regole and valore not in regole["enum"]:
                errori.append(f"{dove}: {testo} non è tra i valori ammessi")
            if "minimum" in regole and valore < regole["minimum"]:
                errori.append(f"{dove}: {testo} è sotto il minimo {regole['minimum']}")
            if "maximum" in regole and valore > regole["maximum"]:
                errori.append(f"{dove}: {testo} è sopra il massimo {regole['maximum']}")
            if chiave in unici:
                if valore in unici[chiave]:
                    errori.append(f"{dove}: {testo} è ripetuto")
                unici[chiave].add(valore)
            tipizzata[chiave] = valore
        risultato.append(tipizzata)
    return risultato


def carica(base=ROOT):
    """Legge tutti i file elencati in datapackage.json. Se un controllo fallisce, solleva DatiNonValidi con tutti gli errori."""
    base = Path(base)
    with open(base / "datapackage.json", encoding="utf-8") as f:
        pacchetto = json.load(f)
    errori = []
    dati = {r["name"]: _leggi(r, base, errori) for r in pacchetto["resources"]}

    # Controlli tra colonne e tra file, che lo schema da solo non può esprimere
    for r in dati.get("osservazioni", []):
        if r["unita"] == "vittime" and r["valore"] is not None and r["valore"] != r["valore"].to_integral_value():
            errori.append(f"osservazioni {r['id']}: il numero di vittime deve essere intero")
        if r["periodo"] and r["anno"] and not r["periodo"].startswith(str(r["anno"])):
            errori.append(f"osservazioni {r['id']}: il periodo non inizia nell'anno {r['anno']}")
    indicatori = {(r["fonte"], r["indicatore"]) for r in dati.get("osservazioni", [])}
    for r in dati.get("versioni", []):
        if (r["fonte"], r["indicatore"]) not in indicatori:
            errori.append(f"versioni: {r['fonte']} {r['indicatore']} non compare in osservazioni")
    citati = {r[k] for nome in ("osservazioni", "versioni") for r in dati.get(nome, []) for k in ("url", "url_originale") if r.get(k)}
    for r in dati.get("documenti", []):
        if r["url"] not in citati:
            errori.append(f"documenti: {r['url']} non è citato da nessun numero")

    if errori:
        raise DatiNonValidi(errori)
    dati["pacchetto"] = pacchetto
    return dati
