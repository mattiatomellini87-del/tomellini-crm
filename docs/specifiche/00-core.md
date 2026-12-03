# Modulo Core — Specifica

> Stato: BOZZA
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
6. Interfacce per servizi esterni: `core.messaggi`, `core.firma`, `core.conversioni`, `core.calendario_esterno` (implementate da Integrazioni)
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

### core.eventi — prefisso `cor_eve_` (PROPOSTA, da confermare: vedi domanda 1)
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
- Conversione DWG/DXF → PDF: al salvataggio di un DWG o DXF il Core chiede la conversione tramite `core.conversioni` (implementata da Integrazioni). Il PDF diventa un nuovo documento collegato all'originale con `cor_doc_origine_cor_doc_id`. Se la conversione fallisce, l'originale ha stato `non_riuscita` e resta scaricabile.

### 4.3 Calendario
- Gli appuntamenti si creano nel CRM e sono sincronizzati con Outlook (Microsoft 365) in entrambe le direzioni.
- CRM → Outlook: alla creazione o modifica il Core pubblica un evento; Integrazioni lo riceve e aggiorna Outlook, poi salva `cor_cal_id_esterno`.
- Outlook → CRM: Integrazioni riceve le modifiche da Outlook e le registra con `calendario.registra_da_esterno(...)`.
- Proposta da confermare (domanda 2): ogni utente sincronizza il proprio calendario Outlook personale.

### 4.4 Audit
- Ogni creazione, modifica o archiviazione di dati viene registrata con chi, cosa e quando.

### 4.5 Eventi
- Un modulo pubblica un evento con `eventi.pubblica(nome, dati)`; gli altri moduli si registrano con `eventi.ascolta(nome, funzione)`.
- Proposta da confermare (domanda 1): gli eventi si salvano in `core.eventi` e vengono elaborati in ordine; in caso di errore si riprova.

### 4.6 Base tecnica del backend
- App FastAPI unica: ogni modulo espone un router in `api.py`, registrato all'avvio.
- Sessione database SQLAlchemy 2 condivisa.
- Alembic: una cartella `migrations/` per modulo e una tabella di versione dentro ogni schema.
- CI con import-linter: fallisce se un modulo importa `models` o `repository` di un altro.
- CI con controllo delle colonne (nomi unici, formato `<mod>_<tab>_<nome>`, niente `DROP`/`RENAME`/`ALTER ... TYPE`).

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
- `documenti.archivia(id)`

Calendario
- `calendario.crea_evento(inizio, fine, titolo, luogo, partecipanti, modulo, riferimento_id) -> cor_cal_id`
- `calendario.modifica_evento(id, dati)`, `calendario.annulla_evento(id)`
- `calendario.eventi_di(modulo, riferimento_id)`
- `calendario.registra_da_esterno(dati)` — usata solo da Integrazioni, idempotente su `cor_cal_id_esterno`

Audit
- `audit.registra(modulo, tabella, record_id, azione, prima, dopo, utente)`

Eventi
- `eventi.pubblica(nome, dati)`
- `eventi.ascolta(nome, funzione)`

Interfacce (implementate da Integrazioni)
- `core.conversioni` — conversione DWG/DXF → PDF
- `core.calendario_esterno` — sincronizzazione con Outlook
- `core.messaggi` — invio di email e WhatsApp
- `core.firma` — firma elettronica

## 7. Eventi pubblicati e ascoltati

Pubblicati
- `core.documento_salvato`
- `core.conversione_completata` (con esito riuscita / non_riuscita)
- `core.appuntamento_creato`, `core.appuntamento_modificato`, `core.appuntamento_annullato`

Ascoltati
- Nessuno.

## 8. Decisioni prese (03/12/2026)

1. Stack: Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic; gestionale React + TypeScript (Vite); app cantiere PWA.
2. Database PostgreSQL su Railway, regione EU West (Amsterdam). Anche il backend in regione europea.
3. Login: email e password gestite dal CRM.
4. Ruoli: Amministratore, Ufficio, Agente, Cantiere.
5. Utenti iniziali: fino a 10.
6. Calendario nel CRM, sincronizzato con Outlook (Microsoft 365) in entrambe le direzioni.
7. File: dimensione massima 50 MB per file.
8. Backup di database e documenti ogni giorno, conservati 30 giorni (configurati su Railway).

## 9. Domande aperte

1. **Eventi tra moduli:** si salvano nella tabella `core.eventi` (prefisso `cor_eve_`, da aggiungere al registro in CLAUDE.md)? Proposta: sì.
2. **Outlook:** ogni utente sincronizza il proprio calendario personale, o c'è un solo calendario aziendale condiviso? Proposta: calendario personale di ogni utente.
