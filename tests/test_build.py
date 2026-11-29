"""Le funzioni che scrivono numeri, date e assi nella pagina."""
import json

import pytest

from build import del_, giorno, json_sicuro, mese, numero, periodo, scala


@pytest.mark.parametrize(("valore", "cifre", "atteso"), [
    (1234, None, "1.234"),
    ("0.80", None, "0,80"),  # i decimali del dato restano, anche lo zero finale
    (0.385, None, "0,385"),
    (16.75, 1, "16,8"),  # arrotondamento a metà verso l'alto, come lo insegnano a scuola
    (-16.8, 1, "-16,8"),
    (1234567.5, 1, "1.234.567,5"),
])
def test_numero(valore, cifre, atteso):
    assert numero(valore, cifre) == atteso


@pytest.mark.parametrize(("percentuale", "atteso"), [
    ("1,6", "dell'"), ("8,0", "dell'"), ("11,0", "dell'"), ("80,5", "dell'"), ("800,0", "dell'"),
    ("16,8", "del "), ("10,4", "del "), ("18,0", "del "), ("0,5", "del "),
])
def test_articolo_davanti_alla_percentuale(percentuale, atteso):
    assert del_(percentuale) == atteso


@pytest.mark.parametrize(("cima", "massimo", "passo"), [
    (140.7, 150, 50),
    (150, 150, 50),  # se la cima cade su una tacca, l'asse si ferma lì
    (99, 100, 25),
    (0.41, 0.6, 0.2),
])
def test_scala(cima, massimo, passo):
    m, p = scala(cima)
    assert m == pytest.approx(massimo)
    assert p == pytest.approx(passo)
    assert m >= cima


def test_date_e_periodi():
    assert mese("2025-11-25") == "novembre 2025"
    assert giorno("2025-11-05") == "5 novembre 2025"
    assert giorno("2025-11-05", anno=False) == "5 novembre"
    assert periodo("2026-01-01/2026-09-30") == "tra gennaio e settembre 2026"
    assert periodo("2026-01-01/2026-03-31", "titolo") == "Gennaio-marzo 2026"
    assert periodo("2026-01-01/2026-06-30", "breve") == "gennaio-giugno 2026"


def test_json_non_puo_chiudere_lo_script():
    testo = json_sicuro({"x": "</script><script>alert(1)</script> & <!--"})
    assert "<" not in testo and ">" not in testo and "&" not in testo
    assert json.loads(testo) == {"x": "</script><script>alert(1)</script> & <!--"}
