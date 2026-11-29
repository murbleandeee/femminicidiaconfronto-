# Come contribuire

Segnalazioni, correzioni e nuovi dati sono benvenuti. Puoi aprire una segnalazione su GitHub o scrivere ad andrea.peruca@gmail.com.

## Proporre un dato

Ogni dato deve avere:

- un link a un documento pubblico (preferibilmente il documento originale, non un articolo che lo riporta);
- la data di pubblicazione del documento;
- la pagina o la tabella in cui si trova il numero.

Non accetto nomi di vittime, dettagli dei singoli casi o informazioni che permettano di identificare persone.

## Proporre una modifica al codice

1. Apri una pull request: i test girano in automatico, ma nulla viene pubblicato finché la modifica non è approvata e unita al ramo principale.
2. Prima di inviarla esegui `python scripts/calcoli.py`, `python scripts/build.py` e `python -m pytest` (vedi README).
3. Non scrivere numeri a mano nella pagina: nel template `site/index.html.j2` prendili dai dati o dai calcoli.
4. Nel JavaScript non costruire HTML da testo (`innerHTML` e simili): ESLint lo segnala e sul sito pubblico il browser lo blocca.
