# Ponte del centralino — installazione sul server dell'ufficio

Il ponte collega il centralino Yeastar S20 al CRM (specifica 07, §4.2). Gira sul server sempre acceso dell'ufficio,
parla con il centralino nella rete locale e con il CRM solo in uscita (HTTPS): **non si apre nessuna porta sul router**.

## 1. Sul centralino (pagina web, di solito con l'installatore)
1. **API:** attivare le API e creare un utente API dedicato, permettendo l'accesso solo dall'indirizzo IP del server
   (guida Yeastar: https://help.yeastar.com/en/s-series-developer-v2/api-v2/pbx-api-settings.html).
2. **Interni:** annotare il numero dell'interno di ogni telefono e di chi lo usa (serve per la pagina "Interni" del CRM).
3. **Solo quando si accende la registrazione** (dopo accordo/autorizzazione per i dipendenti e informativa sul sito):
   - messaggio all'inizio delle chiamate in entrata: "La chiamata può essere registrata, informativa su tomellini.com";
   - registrazione attiva **solo sulle chiamate in entrata** (linea esterna in entrata), non in uscita né tra interni;
   - spazio per le registrazioni (scheda di memoria o disco di rete) e pulizia automatica delle registrazioni
     al valore più breve possibile.

## 2. Sul CRM (Railway)
- Variabile `INT_YEASTAR_TOKEN_PONTE`: una parola segreta lunga (almeno 32 caratteri), uguale a `CRM_TOKEN` del ponte.
- Pagina **Interni** (menu, solo Amministratore): abbinare ogni interno al suo utente; per il telefono della
  produzione togliere "Riceve la finestra".

## 3. Sul server dell'ufficio
1. Installare Python 3.12 (Windows: python.org, spuntare "Add to PATH"; Linux: pacchetto `python3`).
2. Copiare questa cartella (`ponte_centralino`) sul server, per esempio in `C:\TomelliniPonte` o `/opt/ponte`.
3. Copiare `config.esempio.env` in `ponte.env` e completarlo.
4. Solo per la registrazione: `pip install -r requirements.txt` (la prima trascrizione scarica il modello, ~500 MB).
5. Prova a mano: `python ponte.py ponte.env` — nel registro deve comparire "Login sul centralino riuscito".
6. Avvio automatico:
   - **Windows:** Utilità di pianificazione → "Crea attività" → "All'avvio del computer", "Esegui indipendentemente
     dalla connessione dell'utente", azione `python C:\TomelliniPonte\ponte.py C:\TomelliniPonte\ponte.env`.
   - **Linux:** servizio systemd con `ExecStart=/usr/bin/python3 /opt/ponte/ponte.py /opt/ponte/ponte.env` e `Restart=always`.
7. Firewall del server: permettere in entrata la porta `PORTA_EVENTI` (8260) **solo dalla rete locale**.

## Cosa resta sul server
- `dati/coda/`: eventi in attesa se il CRM non risponde (si svuota da sola).
- `dati/registrazioni/`: audio delle chiamate in entrata, **cancellato dopo 3 giorni**. Nessuno lo deve ascoltare.
