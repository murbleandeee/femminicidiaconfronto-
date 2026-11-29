# Femminicidi, contati per bene

Una pagina che mette a confronto tutte le fonti italiane sui femminicidi (Istat, Ministero dell'Interno, Osservatorio di Non Una di Meno, Casa delle donne di Bologna, Eures). Per ogni fonte mostra che cosa conta, come lo conta, quando pubblica e come i numeri cambiano tra una versione e l'altra.

**Il sito:** https://murbleandeee.github.io/femminicidiaconfronto-/

Se tu o qualcuno che conosci subisce violenza: **1522**, numero gratuito antiviolenza e stalking, attivo giorno e notte.

## Struttura

```
datapackage.json        descrizione dei file di dati e delle loro regole (standard Frictionless Data Package)
data/osservazioni.csv   un numero per riga, con fonte, link, data di pubblicazione e note
data/versioni.csv       le versioni successive dello stesso dato
data/definizioni.csv    che cosa include ed esclude ogni definizione
data/popolazione.csv    donne residenti al 1° gennaio, per i tassi
data/documenti.csv      impronta SHA-256 e copia su Internet Archive dei documenti PDF citati
data/calcoli.json       generato: tassi, margini del caso, confronti, valori citati nei testi

scripts/dati.py         legge i dati e applica le regole di datapackage.json
scripts/calcoli.py      calcoli statistici riproducibili, scrive data/calcoli.json
scripts/build.py        genera il sito completo in _site/
scripts/immagini.py     genera le immagini per i social in _site/
scripts/fonti.py        controlla che i link funzionino e che i documenti non siano cambiati

site/index.html.j2      la pagina (template Jinja2): tutto il testo, nessun numero scritto a mano
site/style.css          l'aspetto
site/app.js             solo le parti interattive e il grafico negli anni
fonts/                  caratteri ospitati con la pagina (licenza SIL OFL)
tests/                  test di dati, calcoli, build, fonti e della pagina nel browser
```

## Come lavorarci

Serve Python 3.12 o più recente.

```
python -m pip install --require-hashes -r requirements.txt
python -m playwright install chromium
python scripts/calcoli.py      # dopo ogni modifica ai dati
python scripts/build.py        # il sito in _site/
python scripts/immagini.py     # og.png e storia.png in _site/
python -m pytest               # tutti i test
```

Per vedere il sito: `python -m http.server -d _site` e poi http://localhost:8000.

## Come aggiornare un dato

1. Aggiungi o modifica una riga in `data/osservazioni.csv`. Se il dato sostituisce una versione precedente, registra entrambe in `data/versioni.csv`. Se il documento è un PDF, aggiungilo a `data/documenti.csv`: l'impronta la calcola `scripts/fonti.py --aggiorna`.
2. Esegui `scripts/calcoli.py`, poi `scripts/build.py` e i test. La build si ferma se `data/calcoli.json` non corrisponde ai dati.
3. Se cambia qualcosa di sostanziale, aumenta la versione in `datapackage.json` e in `CITATION.cff` (un test controlla che coincidano).

Quando esce un nuovo anno dell'Istat, la pagina passa da sola all'anno più recente: servono però tutte le righe che la pagina usa per quell'anno (totale, femminicidi, dettaglio degli autori, tassi). Se ne manca una, la build dice quale.

Nella pagina nessun numero è scritto a mano: il template li prende dai dati e dai calcoli. Un test apre la pagina e fallisce se compare un numero che non viene dai dati.

## Regole per i dati

Sono scritte in `datapackage.json` e applicate a ogni build. In breve:

- ogni riga ha un link `http` o `https` a un documento pubblico; se il valore viene da un articolo di stampa, `url_originale` punta al documento ufficiale;
- nessuna cella può iniziare con `=`, `+`, `-`, `@`, tabulazione o a capo, che un foglio di calcolo eseguirebbe come formula;
- date in formato `AAAA-MM-GG`, numeri di vittime interi;
- nessun nome di vittime né dettaglio dei singoli casi.

## Metodo

Tassi su donne residenti al 1° gennaio. Intervalli di confidenza esatti di Poisson (Garwood). Variazioni tra due anni: test binomiale condizionato. Dispersione della serie: chi quadro. Dettagli e limiti nella sezione "Come ho lavorato" della pagina.

## Pubblicazione e controlli automatici

- `.github/workflows/build.yml`, a ogni modifica: linter (ruff ed ESLint), test, build con Content Security Policy, test della pagina su Chromium, Firefox e WebKit. Pubblica su GitHub Pages dal ramo `main` solo se tutto passa.
- `.github/workflows/fonti.yml`, ogni lunedì: controlla link e documenti e chiede le copie mancanti a Internet Archive. Se qualcosa non va, GitHub manda un'email.
- `python scripts/build.py` senza `--pubblica` produce la versione per l'anteprima su claude.ai, che inserisce propri script e non funzionerebbe con la Content Security Policy.

## Come citare

Vedi `CITATION.cff`. GitHub mostra il testo pronto con il pulsante «Cite this repository».

## Sicurezza e contributi

Vedi `SECURITY.md` e `CONTRIBUTING.md`.

## Licenze

- Codice: MIT (`LICENSE`).
- Dati raccolti e organizzati in questo repository: CC BY 4.0 (`LICENSE-DATI.md`). I dati Istat sono pubblicati con licenza CC BY 4.0; per i conteggi di Non Una di Meno e della Casa delle donne vale la licenza delle rispettive fonti.
- Caratteri Literata e Source Sans 3: SIL Open Font License (`fonts/`).
