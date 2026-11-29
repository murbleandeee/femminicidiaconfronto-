# Femminicidi, contati per bene

Una pagina che mette a confronto tutte le fonti italiane sui femminicidi (Istat, Viminale, Osservatorio di Non Una di Meno, Casa delle donne di Bologna, Eures). Per ogni fonte mostra che cosa conta, come lo conta, quando pubblica e come i numeri cambiano tra una versione e l'altra.

**Il sito:** https://murbleandeee.github.io/femminicidiaconfronto-/

Se tu o qualcuno che conosci subisce violenza: **1522**, numero gratuito antiviolenza e stalking, attivo giorno e notte.

## Struttura

```
data/osservazioni.csv   un numero per riga, con fonte, link, data di pubblicazione e note
data/versioni.csv       le versioni successive dello stesso dato (revisioni)
data/definizioni.csv    che cosa include ed esclude ogni definizione
data/popolazione.csv    donne residenti al 1° gennaio, per i tassi
data/calcoli.json       generato: tassi, intervalli di confidenza, test, valori derivati
scripts/calcoli.py      calcoli statistici riproducibili
scripts/build.py        controlla i dati e genera index.html da template.html
tests/test_pagina.py    controlla la pagina nel browser
template.html           la pagina, senza dati
fonts/                  caratteri ospitati in locale (licenza SIL OFL)
```

## Come aggiornare un dato

1. Aggiungi o modifica una riga in `data/osservazioni.csv`. Se il dato sostituisce una versione precedente, registra entrambe in `data/versioni.csv`.
2. Esegui:
   ```
   python -I scripts/calcoli.py
   python -I scripts/build.py
   python -I tests/test_pagina.py
   ```
3. Rigenera le immagini per i social con `python -I scripts/immagini.py` (crea `og.png` per l'anteprima dei link e `storia.png` per le story di Instagram).
4. Aggiungi una riga al registro delle correzioni in `template.html`.

### Quando esce un nuovo anno Istat

I calcoli passano da soli all'ultimo anno disponibile. La pagina invece cita alcune righe per nome (per esempio `IST-2024-DU`): la build si ferma e ti elenca quelle da rinominare con il nuovo anno. Servono tutte le righe dell'anno nuovo che la pagina usa, compresi il dettaglio degli autori e i tassi; se ne manca una, `calcoli.py` ti dice quale.

Nessun numero va scritto a mano nel testo della pagina: si usa `<span data-v="ID">` per un valore del CSV , `<span data-d="nome">` per un valore calcolato in `calcoli.py`, `<span data-a="nome">` per un anno calcolato. Il test fallisce se nella pagina compare un numero che non esiste nei dati.

## Regole per i dati

- Ogni riga ha un link a un documento pubblico. Se il valore viene da un articolo di stampa, il link è l'articolo e `url_originale` punta al documento ufficiale.
- Nessuna cella può iniziare con `=`, `+`, `-` o `@`: la build si ferma.
- Solo link `http` o `https`.
- Date in formato `AAAA-MM-GG`.
- Nessun nome di vittime né dettaglio dei singoli casi.

## Metodo

Tassi su donne residenti al 1° gennaio. Intervalli di confidenza esatti di Poisson (Garwood). Variazioni tra due anni: test binomiale condizionato. Dispersione della serie: chi quadro. Dettagli e limiti nella sezione "Metodo" della pagina.

## Sicurezza e contributi

Vedi `SECURITY.md` e `CONTRIBUTING.md`.

## Licenze

- Codice: MIT (`LICENSE`)
- Dati raccolti e organizzati in questo repository: CC BY 4.0 (`LICENSE-DATI.md`). I dati Istat sono riutilizzabili citando la fonte; per i conteggi di Non Una di Meno e della Casa delle donne vale la licenza delle rispettive fonti.
- Caratteri Literata e Source Sans 3: SIL Open Font License (`fonts/`).

## Pubblicazione

`python -I scripts/build.py --pubblica` aggiunge alla pagina una Content Security Policy (solo lo script della pagina può girare, nessuna connessione esterna). La versione senza `--pubblica` serve per l'anteprima su claude.ai.


Il workflow `.github/workflows/build.yml` esegue calcoli, controlli, immagini e test a ogni modifica e pubblica la pagina su GitHub Pages dal ramo `main`.
