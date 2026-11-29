"""I calcoli statistici, confrontati con valori noti e calcolabili a mano."""
import pytest

from calcoli import DatiIncoerenti, calcola, confronta, dispersione, garwood
from dati import carica


@pytest.mark.parametrize(("k", "basso", "alto"), [
    # Valori di riferimento degli intervalli esatti di Poisson al 95% (tavole di Garwood, 1936)
    (0, 0.0, 3.689),
    (1, 0.0253, 5.572),
    (5, 1.6235, 11.6683),
    (10, 4.7954, 18.3904),
])
def test_garwood_valori_noti(k, basso, alto):
    b, a = garwood(k)
    assert b == pytest.approx(basso, abs=1e-3)
    assert a == pytest.approx(alto, abs=1e-3)


def test_confronto_identico_non_e_significativo():
    r = confronta(100, 100)
    assert r["p_value"] == 1.0
    assert not r["significativa_5pct"]
    assert r["variazione_pct"] == 0.0


def test_confronto_calcolabile_a_mano():
    # Da 5 a 0: se nulla è cambiato, ognuno dei 5 casi cade nel secondo anno con probabilità 1/2,
    # quindi un risultato almeno così estremo, in una delle due direzioni, ha probabilità 2 × 0,5^5
    assert confronta(5, 0)["p_value"] == pytest.approx(2 * 0.5**5, abs=1e-3)
    assert confronta(1, 0)["p_value"] == 1.0


def test_confronto_simmetrico():
    assert confronta(119, 99)["p_value"] == confronta(99, 119)["p_value"]


def test_dispersione_senza_variazione():
    r = dispersione([100, 100, 100, 100])
    assert r["chi2"] == 0
    assert r["p_value"] == 1.0
    assert r["gdl"] == 3


def test_calcoli_salvati_coincidono_con_quelli_rifatti():
    import json

    from dati import ROOT
    with open(ROOT / "data" / "calcoli.json", encoding="utf-8") as f:
        salvati = json.load(f)
    assert salvati == json.loads(json.dumps(calcola(carica())))


def test_dati_incoerenti_fermano_i_calcoli():
    d = carica()
    for r in d["osservazioni"]:
        if r["id"].endswith("-PAR2") and r["fonte"] == "istat":
            r["valore"] += 1  # la scomposizione dei femminicidi non torna più
    with pytest.raises(DatiIncoerenti):
        calcola(d)
