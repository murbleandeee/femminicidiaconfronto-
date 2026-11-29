"""Il controllo delle fonti, con la rete simulata."""
import hashlib

import fonti
from dati import carica

CONSULTATO = b"%PDF documento consultato"


def test_controllo_delle_fonti(monkeypatch):
    d = carica()
    pdf = d["documenti"][0]["url"]
    morto = d["osservazioni"][0]["url"] if d["osservazioni"][0]["url"] != pdf else d["osservazioni"][-1]["url"]
    d["documenti"][0]["sha256"] = hashlib.sha256(CONSULTATO).hexdigest()
    senza_impronta = d["documenti"][1]["url"]
    d["documenti"][1]["sha256"] = None
    risposte = {pdf: (200, b"%PDF documento cambiato"), morto: (404, b"")}
    monkeypatch.setattr(fonti, "scarica", lambda url: risposte.get(url, (200, CONSULTATO)))

    errori, avvisi, documenti, _ = fonti.controlla(d, oggi="2026-12-01")

    assert any("link morto (404)" in e and morto in e for e in errori)
    assert any("è cambiato" in e and pdf in e for e in errori)
    assert documenti[senza_impronta]["sha256"] == hashlib.sha256(CONSULTATO).hexdigest()
    assert documenti[senza_impronta]["controllato"] == "2026-12-01"
    assert any("impronta da registrare" in a for a in avvisi)
