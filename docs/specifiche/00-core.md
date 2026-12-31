# Modulo Core — Specifica

> Stato: APPROVATA (03/12/2026)
> Codice modulo: `cor` · Schema Postgres: `core`
> Regole del modulo: `backend/app/core/CLAUDE.md`

## 1. Scopo

Servizi comuni a tutti i moduli: utenti e login, documenti (file sul volume Railway), calendario, audit, eventi tra moduli e interfacce verso i servizi esterni.
Il Core non contiene logica di business. Questa prima versione contiene solo ciò che serve al modulo Anagrafiche.

## 2. Sottosezioni

1. Utenti, ruoli e login
2. Documenti (salvataggio, metadati, file convertiti)
3. Calendario (sincronizzato con Outlook tramite Integrazioni)
4. Audit
5. Eventi tra moduli
6. Interfacce per servizi esterni: `core.messaggi`, `core.conversioni`, `core.calendario_esterno` (implementate da Integrazioni)
7. Base tecnica del backend: app FastAPI, sessione database, migrazioni, controllo dei confini tra moduli

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.

### core.utenti — prefisso `cor_ute_`
| Colonna | Tipo | Note |
|---|---|---|
| `cor_ute_id` | uuid | chiave primaria |
| `cor_ute_email` | testo | unica, usata per il login |
| `cor_ute_password_hash` | testo | solo l'hash (mai la password in chiaro) |
| `cor_ute_nome` | testo | |
| `cor_ute_cognome` | testo | |
| `cor_ute_ruolo` | testo | amministratore / ufficio / agente / cantiere |
| `cor_ute_telefono` | testo | formato E.164 |
| `cor_ute_attivo` | booleano | un utente non si cancella: si disattiva |
| `cor_ute_ultimo_accesso` | timestamptz | |
| `cor_ute_tecnico` | booleano | utente tecnico (es. Agente IA): non può fare login, serve come autore delle modifiche automatiche e nell'audit |
| `cor_ute_calendario_token` | testo | codice segreto del link personale al calendario (.ics), unico; si rigenera se il link finisce in mani sbagliate |

### core.documenti — prefisso `cor_doc_`
| Colonna | Tipo | Note |
|---|---|---|
| `cor_doc_id` | uuid | chiave primaria |
| `cor_doc_nome_originale` | testo | |
| `cor_doc_estensione` | testo | |
| `cor_doc_mime` | testo | |
| `cor_doc_dimensione` | intero (bigint) | byte, massimo 50 MB |
| `cor_doc_sha256` | testo | |
| `cor_doc_percorso` | testo | `/data/documenti/<modulo>/<anno>/<mese>/<uuid>.<estensione>` |
| `cor_doc_modulo` | testo | modulo che ha caricato il file |
| `cor_doc_riferimento_id` | uuid | oggetto del modulo (es. soggetto), facoltativo, senza foreign key |
| `cor_doc_origine_cor_doc_id` | uuid | per i file convertiti: documento originale (foreign key dentro `core`) |
| `cor_doc_stato_conversione` | testo | nessuna / in_corso / riuscita / non_riuscita |
| `cor_doc_stato` | testo | attivo / archiviato |

### core.calendario — prefisso `cor_cal_`
| Colonna | Tipo | Note |
|---|---|---|
| `cor_cal_id` | uuid | chiave primaria |
| `cor_cal_titolo` | testo | |
| `cor_cal_inizio` | timestamptz | |
| `cor_cal_fine` | timestamptz | |
| `cor_cal_luogo` | testo | |
| `cor_cal_descrizione` | testo | |
| `cor_cal_cor_ute_id` | uuid | organizzatore |
| `cor_cal_partecipanti` | uuid[] | utenti partecipanti |
| `cor_cal_modulo` | testo | modulo che ha creato l'appuntamento |
| `cor_cal_riferimento_id` | uuid | oggetto collegato (es. soggetto o contatto), senza foreign key |
| `cor_cal_stato` | testo | confermato / annullato |
| `cor_cal_origine` | testo | crm / outlook |
| `cor_cal_id_esterno` | testo | id dell'evento in Outlook, unico: evita doppioni |
| `cor_cal_sincronizzato_il` | timestamptz | ultima sincronizzazione riuscita |

### core.audit — prefisso `cor_aud_`
Tabella in sola aggiunta: nessuna riga si modifica o si cancella.
| Colonna | Tipo | Note |
|---|---|---|
| `cor_aud_id` | uuid | chiave primaria |
| `cor_aud_cor_ute_id` | uuid | utente che ha fatto la modifica |
| `cor_aud_modulo` | testo | |
| `cor_aud_tabella` | testo | |
| `cor_aud_record_id` | uuid | |
| `cor_aud_azione` | testo | crea / modifica / archivia |
| `cor_aud_prima` | jsonb | valori prima della modifica |
| `cor_aud_dopo` | jsonb | valori dopo la modifica |
| `cor_aud_data_ora` | timestamptz | |

### core.eventi — prefisso `cor_eve_`
Registro degli eventi tra moduli, così un evento non si perde se il server si riavvia.
| Colonna | Tipo | Note |
|---|---|---|
| `cor_eve_id` | uuid | chiave primaria |
| `cor_eve_nome` | testo | es. `anagrafiche.contatto_registrato` |
| `cor_eve_dati` | jsonb | contenuto dell'evento |
| `cor_eve_data_ora` | timestamptz | |
| `cor_eve_stato` | testo | da_elaborare / elaborato / errore |
| `cor_eve_tentativi` | intero | |
| `cor_eve_errore` | testo | ultimo errore, se c'è |

### core.lavori — prefisso `cor_lav_`
Lavori a orario (sezione 4.10). Una riga per lavoro.
| Colonna | Tipo | Note |
|---|---|---|
| `cor_lav_id` | uuid | chiave primaria |
| `cor_lav_nome` | testo | unico, es. `preventivi.scadenze` |
| `cor_lav_orario` | testo | `HH:MM`, ora italiana |
| `cor_lav_giorno` | data | giorno (ora italiana) a cui si riferiscono esito e tentativi |
| `cor_lav_ultima_esecuzione_il` | timestamptz | inizio dell'ultimo tentativo |
| `cor_lav_esito` | testo | riuscito / errore |
| `cor_lav_errore` | testo | ultimo errore, se c'è |
| `cor_lav_tentativi` | intero | tentativi fatti nel giorno |

## 4. Funzionamento

### 4.1 Login e ruoli
- Login con email e password gestite dal CRM. Password salvate solo come hash.
- Ruoli: Amministratore, Ufficio, Agente, Cantiere. Ogni utente ha un solo ruolo.
- Utenti previsti all'inizio: fino a 10.
- Gli utenti si creano e si disattivano solo dall'Amministratore.

### 4.2 Documenti
- Solo il Core scrive sul volume `/data`.
- Dimensione massima: 50 MB per file. I file più grandi vengono rifiutati con un messaggio chiaro.
- I file non si sovrascrivono e non si cancellano fisicamente: si archiviano.
- Conversione DWG/DXF → PDF (in coda, dal 04/12/2026):
  1. al caricamento di un DWG o DXF il Core salva il file, imposta `cor_doc_stato_conversione = in_corso` e pubblica `core.documento_salvato` con `da_convertire = vero`; non converte nulla durante il caricamento;
  2. Integrazioni ascolta l'evento, mette la conversione nella sua coda (`integrazioni.conversioni`), legge il file con `documenti.leggi(id)` e gestisce i tentativi;
  3. alla fine Integrazioni chiama `documenti.registra_conversione(id, pdf, errore)`: se c'è il PDF, il Core lo salva come nuovo documento collegato all'originale con `cor_doc_origine_cor_doc_id` e imposta `riuscita`; altrimenti imposta `non_riuscita`. L'originale resta sempre scaricabile;
  4. il Core pubblica `core.conversione_completata` con l'esito.
- `Convertitore.converti_in_pdf` e `documenti.converti_in_sospeso` (conversione eseguita dal Core): **DEPRECATE il 04/12/2026**. Restano nel codice ma il Core non le usa più.
- Il ruolo Cantiere apre da `/api/core/documenti/{id}` e `/api/core/documenti/{id}/file` solo i file che un modulo gli concede, altrimenti riceve 403 (dal 26/12/2026). Ogni modulo lo dice con `documenti.registra_visibile_ai_tecnici(modulo, funzione(sessione, DocumentoInfo) -> bool)`, registrata all'avvio; il file si apre se almeno una funzione risponde sì. Un modulo può concedere anche file caricati da altri (per esempio Anagrafiche le foto arrivate da WhatsApp nella timeline del cliente). Le altre regole di ruolo restano quelle dei moduli. `documenti.visibile_a(sessione, documento, utente)` applica la regola.

### 4.3 Calendario
- Gli appuntamenti si creano e si modificano solo nel CRM.
- Ogni utente ha un **link personale** (formato .ics) da aggiungere al calendario del telefono o di Outlook: vede gli appuntamenti di cui è organizzatore o partecipante, in sola lettura, dai 90 giorni precedenti ai 12 mesi successivi. Gli appuntamenti annullati compaiono come annullati.
- Chi modifica o annulla un appuntamento dal Calendario (`PATCH /api/core/calendario/{id}`, `POST .../annulla`): chi l'ha creato, gli invitati del ruolo Ufficio e l'amministratore; gli altri ricevono 403. Gli appuntamenti con `cor_cal_modulo = 'cantieri'` (uscite di cantiere) si cambiano solo da Cantieri. Le funzioni di `service.calendario` chiamate dai moduli non cambiano; le regole sono in `calendario.puo_creare` e `calendario.puo_modificare` (dal 26/12/2026).
- Ruolo Cantiere: nel Calendario e nel link .ics vede solo le uscite di cantiere, anche se è invitato ad altri appuntamenti, e non crea né modifica appuntamenti dal Calendario (dal 26/12/2026).
- Il gestionale permette ai moduli di aggiungere parti al Calendario (`InsertiCalendario` in `Calendario.tsx`, passati da `App.tsx`): `Azioni` nella barra in alto e `perModulo`, che apre la finestra del modulo per i suoi appuntamenti. Il Core non importa nessun modulo.
- Il link contiene un codice segreto (`cor_ute_calendario_token`). L'utente può rigenerarlo: il link vecchio smette di funzionare.
- Le colonne `cor_cal_origine`, `cor_cal_id_esterno`, `cor_cal_sincronizzato_il` e l'interfaccia `core.calendario_esterno` restano disponibili per un eventuale passaggio futuro a Microsoft 365 (sincronizzazione nei due versi). Finché nessuno registra `core.calendario_esterno`, non si sincronizza nulla.

### 4.4 Audit
- Ogni creazione, modifica o archiviazione di dati viene registrata con chi, cosa e quando.

### 4.5 Eventi
- Un modulo pubblica un evento con `eventi.pubblica(nome, dati)`; gli altri moduli si registrano con `eventi.ascolta(nome, funzione)`.
- Gli eventi si salvano in `core.eventi` e vengono elaborati in ordine; in caso di errore si riprova.

### 4.6 Base tecnica del backend
- App FastAPI unica: ogni modulo espone un router in `api.py`, registrato all'avvio.
- Sessione database SQLAlchemy 2 condivisa.
- Alembic: una cartella `migrations/` per modulo e una tabella di versione dentro ogni schema.
- CI con import-linter: fallisce se un modulo importa `models` o `repository` di un altro.
- CI con controllo delle colonne (nomi unici, formato `<mod>_<tab>_<nome>`, niente `DROP`/`RENAME`/`ALTER ... TYPE`).

### 4.7 Conservazione e copia sul server dell'ufficio
- Nel CRM i dati e i file originali si conservano per sempre: nessuna cancellazione fisica, solo archiviazione.
- Oltre al backup giornaliero su Railway (30 giorni), ogni notte un programma sul server dell'ufficio scarica una copia:
  - del database completo, letto con un utente Postgres in sola lettura;
  - dei file nuovi, tramite l'API `GET /api/core/backup/documenti?dal=<data e ora>` (riservata all'Amministratore) e lo scaricamento dei singoli file.
- Sul server dell'ufficio i file si aggiungono e non si cancellano mai; le copie del database si conservano tutte.
- Lo scarico parte dall'ufficio: il server non deve essere raggiungibile da internet.
- Per la copia si usa un utente tecnico dedicato con ruolo Amministratore (es. `backup@…`), con password solo nella configurazione del server.
- Il server e il programma di copia si installano più avanti; l'API è già disponibile.

### 4.8 Messaggi e firma (interfacce per Integrazioni)
- Invio: un modulo chiama `messaggi().invia_messaggio(RichiestaMessaggio)` e riceve subito l'id dell'invio registrato nel CRM (`int_inv_id`, come testo). L'id esterno (WhatsApp, posta) arriva dopo nell'evento `core.messaggio_aggiornato`.
  `RichiestaMessaggio`: canale (email / whatsapp), destinatario, oggetto, testo, allegati (lista di `cor_doc_id`), modello_meta e parametri_modello (per i modelli WhatsApp approvati da Meta), modulo_origine, riferimento_id, chiave_idempotenza (facoltativa: la stessa chiave non genera un secondo invio), operatore_id (facoltativo: l'utente che ha premuto Invia), scelte e scelte_pulsante (facoltativi, decisione 25).
  `scelte`: fino a 10 `SceltaMessaggio` (titolo max 24 caratteri, descrizione facoltativa max 72, id facoltativo: se manca si usa il titolo). `scelte_pulsante`: testo del tasto che apre l'elenco, max 20, di base "Scegli". Su WhatsApp, solo per il testo libero entro 24 ore: fino a 3 scelte con titolo di 20 caratteri o meno diventano pulsanti, altrimenti un elenco; con `modello_meta` le scelte si ignorano. Per email diventano un elenco numerato in fondo al testo. Il Core controlla lunghezze e numero massimo; il resto lo applica Integrazioni.
- Firma (`core.firma`, `RichiestaFirma`, `avvia_firma`, `annulla`): ELIMINATA il 25/12/2026 (decisione 22). Il preventivo si accetta per email o con il PDF firmato, registrati da Preventivi; l'invio su WhatsApp resta.
- Gli esiti arrivano come eventi pubblicati da Integrazioni tramite `core.eventi` (vedi sezione 7).
- La funzione `invia` già presente resta (le firme approvate non cambiano); `invia_messaggio` è la preferita.

### 4.9 Agenti IA (interfacce e utente tecnico)
- `core.modello_ia`: `genera_json(istruzioni, testo, schema) -> dict`. Chiede una risposta a un modello di IA; la risposta deve rispettare lo schema JSON indicato, altrimenti si solleva `ErroreModelloIA`. Implementata da Integrazioni (Claude).
- `core.modello_ia`: `genera_json_da_immagine(istruzioni, immagine, tipo_mime, schema) -> dict`. Come `genera_json`, ma legge una sola immagine per chiamata (es. foto di uno scontrino). Formati ammessi: `image/jpeg`, `image/png`, `image/webp` (`FORMATI_IMMAGINE_IA`); altri formati, HEIC compreso: `ErroreModelloIA("formato non supportato")`. Immagine fino al limite file del Core (50 MB): Integrazioni la riduce prima di mandarla al modello e non la salva; la foto originale resta in `core.documenti`, a carico del modulo che la carica.
- `core.modello_ia`: `genera_json_da_documenti(istruzioni, documenti, schema) -> dict`. Come `genera_json`, ma legge più documenti nella stessa richiesta (es. gli allegati di un preventivo). Ogni documento è un `DocumentoIA` (contenuto, tipo_mime, nome). Formati ammessi (`FORMATI_DOCUMENTI_IA`): `application/pdf` (anche di più pagine o scansionato) e i formati di `FORMATI_IMMAGINE_IA`; altri formati: `ErroreModelloIA("formato non supportato")`. Integrazioni non salva i documenti: gli originali restano in `core.documenti`, a carico del modulo che li carica.
- `core.modello_ia`, parametri facoltativi di tutte e tre le funzioni (decisione 20): `livello` (`LivelloIA.STANDARD` di base, `LivelloIA.LEGGERO`) e `uso: list[UsoIA]`; per `genera_json_da_documenti` anche `testo` (parte variabile, dopo i documenti).
- `core.anteprima_documenti`: `pagina_come_immagine(contenuto_pdf, pagina, dpi=150) -> bytes`. Restituisce una pagina di un PDF (contata da 1) come immagine PNG; PDF illeggibile o pagina inesistente: `ValueError`. Implementata da Integrazioni. Serve a Preventivi per prendere il disegno di una posizione dall'allegato quando il Configuratore non sa disegnarla.
- `core.dati_aziendali`: `verifica_partita_iva(partita_iva, paese="IT") -> EsitoPartitaIva` (valida, nome e indirizzo se disponibili, data e ora della verifica). Implementata da Integrazioni (VIES).
- `core.mappe`: `trova_posizione(via, cap, comune, provincia=None, nazione=None) -> PosizioneTrovata | None`. Coordinate di un indirizzo: `lat`, `lng` (6 decimali) e `precisione` (`PrecisionePosizione`: `civico`, `via`, `comune`). `None` = indirizzo non trovato o incompleto; `ErroreMappe` (con `da_riprovare`) = servizio non disponibile. Chi chiama salva il punto solo con precisione `civico`. Implementata da Integrazioni (Geoapify).
- Utenti tecnici: righe di `core.utenti` con `cor_ute_tecnico = vero`, senza password utilizzabile; il login li rifiuta sempre. `utente_tecnico("agente_ia")` restituisce l'id dell'utente "Agente IA", creandolo la prima volta. Si usa come autore (`_creato_da`, `_modificato_da`, `audit.registra(..., utente)`).

### 4.10 Lavori a orario
- Un modulo registra un lavoro all'avvio con `lavori.pianifica(nome, orario, funzione)`: `nome` unico (es. `preventivi.scadenze`), `orario` in ora italiana (`"HH:MM"`), `funzione(sessione)`.
- Il ciclo in sottofondo controlla i lavori a ogni giro: un lavoro parte una volta al giorno, appena è passato il suo orario (ora italiana).
- Se il server era spento all'orario previsto, il lavoro parte appena si riaccende, nello stesso giorno.
- Con più copie del server, un lavoro viene eseguito da una sola (riga bloccata durante l'esecuzione).
- Esito ed errore si salvano in `core.lavori`. Se fallisce, si riprova dopo almeno 5 minuti, al massimo 3 tentativi al giorno; il giorno dopo si riparte da capo.
- La funzione deve poter essere ripetuta senza danni (es. non rimandare un promemoria già inviato).

## 5. Cosa NON fa questo modulo

- Nessuna logica di business: niente clienti, preventivi, commesse, cantieri.
- Non chiama direttamente Outlook, WhatsApp, posta, centralino o servizi di conversione: definisce solo le interfacce, implementate da Integrazioni.
- Non importa nessun altro modulo.

## 6. Funzioni pubbliche (service.py)

Utenti e login
- `utente_corrente()` — dipendenza FastAPI che restituisce l'utente autenticato con il ruolo
- `richiede_ruolo(*ruoli)` — dipendenza FastAPI che blocca chi non ha il ruolo
- `get_utente(id)`

Documenti
- `documenti.salva(file, modulo, nome_originale, riferimento_id=None) -> cor_doc_id` — avvia la conversione per DWG/DXF
- `documenti.get(id)`, `documenti.scarica(id)`
- `documenti.di(modulo, riferimento_id)` — elenco dei documenti di un oggetto, con i PDF convertiti
- `documenti.leggi(id) -> bytes` — contenuto del file (per Integrazioni, che converte)
- `documenti.registra_conversione(id, pdf, errore) -> cor_doc_id del PDF | None` — esito della conversione, chiamata da Integrazioni
- `documenti.archivia(id)`

Calendario
- `calendario.crea_evento(inizio, fine, titolo, luogo, partecipanti, modulo, riferimento_id) -> cor_cal_id`
- `calendario.modifica_evento(id, dati)`, `calendario.annulla_evento(id)`
- `calendario.eventi_di(modulo, riferimento_id)`
- `calendario.registra_da_esterno(dati)` — per un futuro collegamento esterno, idempotente su `cor_cal_id_esterno`
- `calendario.link_personale(utente_id) -> token`, `calendario.rigenera_link(utente_id) -> token`, `calendario.ics_per_token(token)`

Tutte le funzioni ricevono come primo argomento la sessione del database della richiesta.

Audit
- `audit.registra(modulo, tabella, record_id, azione, prima, dopo, utente)`

Eventi
- `eventi.pubblica(nome, dati)`
- `eventi.ascolta(nome, funzione)`

Interfacce (implementate da Integrazioni)
- `core.conversioni` — conversione DWG/DXF → PDF (`converti_in_pdf`, DEPRECATA il 04/12/2026: ora la conversione passa dalla coda di Integrazioni, vedi 4.2)
- `core.calendario_esterno` — sincronizzazione con un calendario esterno (non usata per ora)
- `core.messaggi` — invio di email e WhatsApp (`invia_messaggio`)
- `core.firma` — ELIMINATA il 25/12/2026 (decisione 22)
- `core.modello_ia` — risposta di un modello IA a schema JSON fisso (`genera_json`, `genera_json_da_immagine`, `genera_json_da_documenti`)
- `core.anteprima_documenti` — pagina di un PDF come immagine PNG (`pagina_come_immagine`)
- `core.dati_aziendali` — verifica della partita IVA su VIES (`verifica_partita_iva`)
- `core.mappe` — coordinate di un indirizzo (`trova_posizione`)

Lavori a orario
- `lavori.pianifica(nome, orario, funzione)` — vedi sezione 4.10
- `lavori.stato()` — elenco dei lavori con ultima esecuzione ed esito

Utenti tecnici
- `utente_tecnico(codice) -> cor_ute_id` — es. `utente_tecnico("agente_ia")`

## 7. Eventi pubblicati e ascoltati

Pubblicati
- `core.documento_salvato` — {documento_id, modulo, riferimento_id, estensione, da_convertire}
- `core.conversione_completata` — {documento_id, pdf_id, esito: riuscita / non_riuscita}
- `core.appuntamento_creato`, `core.appuntamento_modificato`, `core.appuntamento_annullato`

Pubblicati da Integrazioni per conto del Core (nomi definiti in `app/core/events.py`)
- `core.messaggio_aggiornato` — {invio_id, id_esterno, canale, stato: inviato / consegnato / letto / errore, data_ora, errore, modulo_origine, riferimento_id}
- `core.firma_completata`, `core.firma_rifiutata` — ELIMINATI il 25/12/2026 (decisione 22)

Ascoltati
- Nessuno.

## 8. Decisioni prese

Decisioni del 03/12/2026:

1. Stack: Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic; gestionale React + TypeScript (Vite); app cantiere PWA.
2. Database PostgreSQL su Railway, regione EU West (Amsterdam). Anche il backend in regione europea.
3. Login: email e password gestite dal CRM.
4. Ruoli: Amministratore, Ufficio, Agente, Cantiere.
5. Utenti iniziali: fino a 10.
6. ~~Calendario nel CRM, sincronizzato con Outlook (Microsoft 365) in entrambe le direzioni.~~ Superata il 03/12/2026: la posta aziendale è Aruba, non Microsoft 365. Vedi decisione 11.
7. File: dimensione massima 50 MB per file.
8. Backup di database e documenti ogni giorno, conservati 30 giorni (configurati su Railway).
9. Eventi tra moduli salvati nella tabella `core.eventi` (prefisso `cor_eve_`).
10. ~~Outlook: ogni utente sincronizza il proprio calendario personale.~~ Superata il 03/12/2026, vedi decisione 11.
11. (03/12/2026) Calendario gestito nel CRM; ogni utente lo vede sul telefono o in Outlook tramite un link personale .ics, in sola lettura. Passaggio a Microsoft 365 possibile in futuro.
12. (03/12/2026) I dati e i file originali si conservano per sempre; copia notturna anche sul server dell'ufficio (da installare più avanti).
13. (03/12/2026) Interfacce per messaggi e firma richieste dal modulo Preventivi: `invia_messaggio`, `avvia_firma`, `annulla` ed eventi di esito.
14. (04/12/2026) Per il modulo Agenti IA: interfacce `core.modello_ia` e `core.dati_aziendali`, utente tecnico "Agente IA" senza login (colonna `cor_ute_tecnico`).
15. (04/12/2026) Dal controllo generale: la conversione DWG/DXF va in coda presso Integrazioni (sezione 4.2); `RichiestaMessaggio` ha il campo facoltativo `chiave_idempotenza`; `invia_messaggio` restituisce l'id dell'invio nel CRM e `core.messaggio_aggiornato` porta anche `invio_id`.
16. (05/12/2026) Lavori a orario (sezione 4.10) con la nuova tabella `core.lavori` (codice `lav`), richiesti da Preventivi per scadenze e promemoria notturni.
17. (05/12/2026) `core.modello_ia` riceve la funzione `genera_json_da_immagine` (sezione 4.9), richiesta da Cantieri per leggere le foto degli scontrini. `genera_json` non cambia.
18. (06/12/2026) Il gestionale (specifica 09) gira nello stesso servizio Railway del backend. Il `Dockerfile` nella radice compila `frontend/` e copia i file in `/app/gestionale` (variabile `CRM_CARTELLA_GESTIONALE`). Il backend li serve: `/api`, `/salute` e la documentazione restano alle API, ogni altra pagina riceve `index.html`. All'avvio si applicano le migrazioni di tutti i moduli. `railway.json` usa il Dockerfile e controlla `/salute`.
19. (17/12/2026) Per il preventivo da allegati (Preventivi): `core.modello_ia` riceve `genera_json_da_documenti` con `DocumentoIA` e `FORMATI_DOCUMENTI_IA`, e nasce l'interfaccia `core.anteprima_documenti` (`pagina_come_immagine`), entrambe implementate da Integrazioni. Le funzioni esistenti non cambiano.
20. (19/12/2026) Per ridurre il costo del preventivo da allegati (Mattia): le tre funzioni di `core.modello_ia` ricevono i parametri facoltativi `livello` (`LivelloIA`: `standard` di base, `leggero` per lavori semplici affidati a un modello più economico) e `uso` (lista in cui Integrazioni aggiunge un `UsoIA` per ogni chiamata: modello, token, costo stimato in dollari). `genera_json_da_documenti` riceve anche `testo`, la parte che cambia, letta dopo i documenti. Le `istruzioni` sono la parte fissa: Integrazioni può tenerle in memoria presso il fornitore (prompt caching) insieme ai documenti. Chi non usa i parametri nuovi non cambia nulla.
21. (23/12/2026) Per rispondere ai clienti dal CRM (Anagrafiche, Mattia): `RichiestaMessaggio` ha il campo facoltativo `operatore_id`, così nella conversazione compare chi ha inviato il messaggio.
22. (25/12/2026) Mattia elimina la firma del preventivo su WhatsApp. Dal Core escono l'interfaccia `core.firma` (`Firma`, `RichiestaFirma`, `registra_firma`, `firma()`) e gli eventi `core.firma_completata` e `core.firma_rifiutata`, che nessun modulo usa più. Restano l'invio su WhatsApp (`core.messaggi`) e l'accettazione per email o con il PDF firmato. Nessuna tabella o colonna viene cancellata (anche `integrazioni.firme` resta).
23. (26/12/2026) Correzioni di sicurezza e Calendario per Cantieri (proposta di Cantieri approvata da Mattia): modifica e annullamento degli appuntamenti solo per chi ne ha diritto (sezione 4.3); il ruolo Cantiere vede nel Calendario e nel .ics solo le uscite di cantiere e dal Core apre solo i file che un modulo gli concede (4.2, `documenti.registra_visibile_ai_tecnici`: per esempio le foto dei clienti decise per Anagrafiche il 18/12); inserti del Calendario nel gestionale. Nessuna modifica al database.
24. (26/12/2026) Per mostrare gli indirizzi sulla mappa (proposta di Integrazioni approvata da Mattia, servizio Geoapify): interfaccia `core.mappe` con `trova_posizione`, `registra_mappe` e `mappe()`. Nessuna modifica al database.
25. (31/12/2026) Per il percorso di vendita ai privati (proposta di Integrazioni approvata da Mattia): `RichiestaMessaggio` ha i campi facoltativi `scelte` (`SceltaMessaggio`) e `scelte_pulsante`, per offrire al cliente risposte rapide. Chi non li usa non cambia nulla. Nessuna modifica al database.

## 9. Domande aperte

Nessuna.
