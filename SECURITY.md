# Sicurezza

Per segnalare un problema di sicurezza (nel codice, nei dati o nella pubblicazione) scrivi ad andrea.peruca@gmail.com invece di aprire una segnalazione pubblica. Rispondo appena possibile.

## Come è protetto il progetto

- La pagina non usa servizi esterni: niente font, script o statistiche di terze parti. I lettori non vengono tracciati.
- Sul sito pubblico una Content Security Policy permette di eseguire solo lo script della pagina (verificato con la sua impronta SHA-256) e blocca ogni connessione verso l'esterno.
- I dati inseriti nella pagina sono trattati come testo, mai come codice: caratteri speciali e link vengono controllati.
- La build si ferma se un CSV contiene celle che un foglio di calcolo eseguirebbe come formule, link non http(s), identificativi duplicati o date non valide.
- Le GitHub Actions sono fissate a un commit preciso, hanno solo i permessi necessari e non pubblicano mai il codice di una pull request.
