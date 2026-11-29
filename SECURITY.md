# Sicurezza

Per segnalare un problema di sicurezza (nel codice, nei dati o nella pubblicazione) scrivi ad andrea.peruca@gmail.com invece di aprire una segnalazione pubblica. Rispondo appena possibile.

## Come è protetto il progetto

- La pagina non usa servizi esterni: niente font, script o statistiche di terze parti. I lettori non vengono tracciati.
- Sul sito pubblico una Content Security Policy permette di eseguire solo lo script del sito stesso e blocca ogni connessione verso l'esterno. Con i Trusted Types il browser rifiuta qualunque HTML costruito da testo.
- La pagina viene generata in fase di build con l'escape automatico di Jinja2: i dati sono sempre trattati come testo, mai come codice.
- La build si ferma se un CSV non rispetta le regole di `datapackage.json`: celle che un foglio di calcolo eseguirebbe come formule, link non http(s), identificativi duplicati, date o numeri non validi.
- Le dipendenze Python sono installate con `--require-hashes`: pip rifiuta qualunque file diverso da quello verificato. Quelle JavaScript (solo per il linter) sono fissate nel `package-lock.json`.
- Le GitHub Actions sono fissate a un commit preciso, hanno solo i permessi necessari e non pubblicano mai il codice di una pull request.
- Ogni settimana un controllo automatico verifica che i documenti citati esistano ancora e non siano stati modificati.
