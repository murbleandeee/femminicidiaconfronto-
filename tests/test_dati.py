"""I controlli sui dati: i file veri passano, quelli sbagliati vengono fermati con un messaggio chiaro."""
import csv
import shutil

import pytest

from dati import ROOT, DatiNonValidi, carica


@pytest.fixture
def copia(tmp_path):
    """Una copia dei dati da rompere apposta. Restituisce una funzione che modifica una cella."""
    shutil.copy(ROOT / "datapackage.json", tmp_path)
    shutil.copytree(ROOT / "data", tmp_path / "data")

    def cambia(file, riga, colonna, valore):
        percorso = tmp_path / "data" / file
        with open(percorso, newline="", encoding="utf-8") as f:
            lettore = csv.DictReader(f)
            righe, colonne = list(lettore), lettore.fieldnames
        righe[riga][colonna] = valore
        with open(percorso, "w", newline="", encoding="utf-8") as f:
            scrittore = csv.DictWriter(f, colonne)
            scrittore.writeheader()
            scrittore.writerows(righe)
        return tmp_path

    return cambia


def test_i_dati_veri_passano():
    d = carica()
    assert len(d["osservazioni"]) > 50
    assert all(r["url"].startswith("https://") or r["url"].startswith("http://") for r in d["osservazioni"])


@pytest.mark.parametrize(("file", "colonna", "valore", "messaggio"), [
    ("osservazioni.csv", "note", "=HYPERLINK(\"x\")", "formula"),
    ("osservazioni.csv", "url", "javascript:alert(1)", "formato non valido"),
    ("osservazioni.csv", "valore", "dieci", "non è un numero"),
    ("osservazioni.csv", "valore", "10.5", "deve essere intero"),
    ("osservazioni.csv", "pubblicato", "25/11/2025", "AAAA-MM-GG"),
    ("osservazioni.csv", "fonte", "giornale", "valori ammessi"),
    ("osservazioni.csv", "id", "CDD-2006-FEM", "ripetuto"),
    ("osservazioni.csv", "documento", "", "vuota"),
    ("versioni.csv", "indicatore", "inventato", "non compare in osservazioni"),
    ("popolazione.csv", "donne_residenti_1gen", "0", "sotto il minimo"),
])
def test_errori_fermati(copia, file, colonna, valore, messaggio):
    base = copia(file, 0, colonna, valore)
    with pytest.raises(DatiNonValidi) as errore:
        carica(base)
    assert any(messaggio in e for e in errore.value.errori), errore.value.errori


def test_citazione_allineata_alla_descrizione_dei_dati():
    pacchetto = carica()["pacchetto"]
    citazione = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert f"version: {pacchetto['version']}\n" in citazione
    assert f'url: "{pacchetto["homepage"]}"' in citazione
