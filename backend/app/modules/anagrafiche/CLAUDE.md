# Modulo ANAGRAFICHE — Regole

> Codice modulo: `ana` · Schema: `anagrafiche` · Specifica: `docs/specifiche/01-anagrafiche.md`
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Soggetti (aziende e privati), referenti, indirizzi, recapiti
- Storico contatti in ordine cronologico: telefonate, WhatsApp, email, note
- Coda dei contatti "da abbinare"
- Collegamento di appuntamenti (tramite `core.calendario`) e documenti (tramite `core.documenti`)

## Di cosa NON si occupa
- Non si collega a WhatsApp, posta o centralino: riceve i dati da Integrazioni tramite `registra_contatto` e invia le risposte tramite `core.messaggi`. Non registra da sé i messaggi inviati: lo fa Integrazioni quando partono.
- Non converte file (DWG/DXF): lo chiede a `core.documenti`.
- Non cerca da sé le coordinate degli indirizzi: le chiede a `core.mappe` (implementata da Integrazioni), in sottofondo e di notte (spec 01 §5.7).
- Non legge Cantieri né Commesse: ascolta i loro eventi in `ascoltatori.py` (spec 01 §5.6 e §5.8).
- Non gestisce agenti, preventivi, commesse: salva solo l'id dell'agente (`ana_sog_age_age_id`).

## Tabelle
| Tabella | Prefisso |
|---|---|
| anagrafiche.soggetti | `ana_sog_` |
| anagrafiche.referenti | `ana_ref_` |
| anagrafiche.indirizzi | `ana_ind_` |
| anagrafiche.recapiti | `ana_rec_` |
| anagrafiche.contatti | `ana_con_` |
| anagrafiche.contatti_documenti | `ana_cdo_` |

## Dipendenze ammesse
- `core`

## Funzioni pubbliche (service.py)
Tutte ricevono la `sessione` SQLAlchemy come primo argomento (il commit lo fa chi chiama).
- `trova_soggetto_da_telefono(numero)`
- `trova_soggetto_da_email(indirizzo)` — cerca nei recapiti e poi nella PEC
- `registra_contatto(dati)` — idempotente su `ana_con_canale` + `ana_con_id_esterno`; riconosce il soggetto dal mittente, altrimenti il contatto va nella coda "da abbinare"
- `get_soggetto(id)`, `cerca_soggetti(filtri)`
- `get_contatto(id)`, `timeline(soggetto_id, filtri)`, `coda_da_abbinare(mittente=...)`
- `finestre_whatsapp(soggetto_id o numero)` — a chi si può rispondere su WhatsApp e fino a quando (24 ore)
- `prepara_risposta(dati, utente_id, file)` e `invia_risposta(richiesta)` — risposta WhatsApp scritta da una persona, tramite `core.messaggi`; tra le due serve il commit
- `conversazioni(filtri)` (un elemento per soggetto, con l'ultimo contatto e "da rispondere"), `conteggi_viste()`
- `crea_soggetto`, `modifica_soggetto`, `archivia_soggetto`, `ripristina_soggetto`
- `aggiungi_referente` / `modifica_referente`, `aggiungi_indirizzo` / `modifica_indirizzo`, `aggiungi_recapito` / `modifica_recapito`
- `aggiungi_nota`, `abbina_contatto`, `fissa_appuntamento` (tramite `core.calendario`)
- `allega_documento`, `salva_documento_soggetto`, `documenti_soggetto` (tramite `core.documenti`)
- Contatti automatici (per l'agente del modulo Agenti IA): `cerca_schede_esistenti(dati)`; `inserisci_mittente(contatto_id, dati, autore)` crea la scheda di chi ha scritto, oppure lascia un suggerimento se potrebbe esserci già; `collega_ad_azienda(contatto_id, dati, autore)` aggiunge chi scrive come referente dell'azienda con lo stesso dominio email; `schede_senza_ruolo()`; `assegna_ruolo_se_manca(soggetto_id, ruolo, autore)`
- `segna_cliente(soggetto_id)` — alla nascita di una commessa
- `importa_excel(contenuto, nome_file)` — il file originale resta in `core.documenti`
- `normalizza_telefono(numero)`, `normalizza_email(indirizzo)`
- Validazione (per l'agente Data Quality del modulo Agenti IA): `cerca_possibili_duplicati(soggetto_id)`, `compila_campi_vuoti(soggetto_id, campi, autore)` (solo campi vuoti, mai le note), `imposta_stato_validazione(soggetto_id, stato, nota, autore, duplicato_di_id)`

## Eventi pubblicati
- `anagrafiche.soggetto_creato`, `anagrafiche.soggetto_modificato` (con l'elenco dei campi cambiati)
- `anagrafiche.email_modificata`, `anagrafiche.soggetto_verificato`
- `anagrafiche.contatto_registrato`, `anagrafiche.appuntamento_fissato`

## Permessi (API)
- Tutti i ruoli vedono tutti i soggetti.
- Modificano: Amministratore, Ufficio, Agente. Import da Excel: Amministratore, Ufficio.

## Regole specifiche
- La timeline si ordina sempre su `ana_con_data_ora` (momento reale), mai sulla data di inserimento.
- Telefoni sempre in formato E.164 prima di salvarli o cercarli.
- Un soggetto non si cancella: si archivia (`ana_sog_stato = archiviato`).
- Se cambiano partita IVA, codice fiscale o ragione sociale, `ana_sog_stato_validazione` torna `da_verificare`.
