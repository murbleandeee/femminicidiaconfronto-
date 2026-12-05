"""I calcoli statistici, confrontati con valori noti e calcolabili a mano."""
from datetime import date

import pytest

from calcoli import DatiIncoerenti, calcola, confronta, dispersione, garwood, tendenza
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


@pytest.mark.parametrize("k1", [5, 30, 61, 96, 119, 200])
def test_fascia_e_verdetto_coincidono(k1):
    # Un valore è fuori dalla fascia blu se e solo se il test dice che il cambiamento è reale
    basso, alto = confronta(k1, k1)["intervallo_atteso_se_nulla_cambia"]
    for k2 in range(0, 3 * k1 + 30):
        assert (basso <= k2 <= alto) == (not confronta(k1, k2)["significativa_5pct"]), (k1, k2)


def test_tendenza_serie_costante():
    r = tendenza([(a, 100) for a in range(2010, 2020)])
    assert r["pct_anno"] == 0.0
    assert not r["significativa_5pct"]


def test_tendenza_serie_geometrica():
    # Un calo esatto del 5% all'anno viene ritrovato
    r = tendenza([(a, 1000 * 0.95 ** (a - 2000)) for a in range(2000, 2015)])
    assert r["pct_anno"] == pytest.approx(-5.0, abs=0.05)
    assert r["significativa_5pct"]


def test_confronto_viminale_alla_pari():
    # Il dato 2025 (ottobre 2026) va confrontato con il 2024 com'era a ottobre 2025, non con quello rivisto dopo
    c = calcola(carica())["test_variazioni"]["viminale_donne_uccise"]
    pari = c["alla_pari"]
    assert pari is not None
    assert c["da"] == pari["valore"]
    ritardo = lambda iso, anno: (date.fromisoformat(iso) - date(anno, 12, 31)).days
    assert abs(ritardo(pari["pubblicato"], c["anni"][0]) - ritardo(pari["pubblicato_a"], c["anni"][1])) <= 60
