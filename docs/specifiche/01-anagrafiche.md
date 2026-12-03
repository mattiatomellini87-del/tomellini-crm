# Modulo Anagrafiche — Specifica

> Stato: BOZZA
> Schema Postgres: `anagrafiche`
> Dipende da: `core`

## 1. Scopo

Archivio di tutti i soggetti con cui l'azienda ha rapporti e storico in ordine cronologico di ogni contatto avuto con loro (telefonate, WhatsApp, email, note).

## 2. Sottosezioni

1. Soggetti (aziende e privati)
2. Referenti (persone di contatto di un'azienda)
3. Indirizzi e sedi
4. Recapiti (telefoni ed email, usati anche per riconoscere chi chiama o scrive)
5. Storico contatti (timeline)
6. Appuntamenti (salvati nel calendario di `core`)
7. Documenti del soggetto

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.

### anagrafiche.soggetti — prefisso `ana_sog_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_sog_id` | uuid | chiave primaria |
| `ana_sog_tipo` | testo | azienda / privato |
| `ana_sog_ruoli` | testo[] | cliente, potenziale, fornitore, progettista, altro |
| `ana_sog_ragione_sociale` | testo | per le aziende |
| `ana_sog_nome` | testo | per i privati |
| `ana_sog_cognome` | testo | per i privati |
| `ana_sog_partita_iva` | testo | |
| `ana_sog_codice_fiscale` | testo | |
| `ana_sog_codice_sdi` | testo | |
| `ana_sog_pec` | testo | |
| `ana_sog_age_age_id` | uuid | agente (modulo Agenti), facoltativo, senza foreign key |
| `ana_sog_stato` | testo | attivo / archiviato |
| `ana_sog_note` | testo | |

### anagrafiche.referenti — prefisso `ana_ref_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_ref_id` | uuid | chiave primaria |
| `ana_ref_ana_sog_id` | uuid | soggetto di appartenenza |
| `ana_ref_nome` | testo | |
| `ana_ref_cognome` | testo | |
| `ana_ref_ruolo` | testo | titolare, tecnico, amministrazione… |
| `ana_ref_note` | testo | |

### anagrafiche.indirizzi — prefisso `ana_ind_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_ind_id` | uuid | chiave primaria |
| `ana_ind_ana_sog_id` | uuid | soggetto |
| `ana_ind_tipo` | testo | sede legale, sede operativa, altro |
| `ana_ind_via` | testo | |
| `ana_ind_cap` | testo | |
| `ana_ind_comune` | testo | |
| `ana_ind_provincia` | testo | |
| `ana_ind_nazione` | testo | |
| `ana_ind_lat` | numerico | |
| `ana_ind_lng` | numerico | |

### anagrafiche.recapiti — prefisso `ana_rec_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_rec_id` | uuid | chiave primaria |
| `ana_rec_ana_sog_id` | uuid | soggetto |
| `ana_rec_ana_ref_id` | uuid | referente, facoltativo |
| `ana_rec_tipo` | testo | telefono, cellulare, email, pec |
| `ana_rec_valore` | testo | telefoni in formato E.164 |
| `ana_rec_whatsapp` | booleano | |
| `ana_rec_principale` | booleano | |

### anagrafiche.contatti (la timeline) — prefisso `ana_con_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_con_id` | uuid | chiave primaria |
| `ana_con_ana_sog_id` | uuid | soggetto (vuoto se "da abbinare") |
| `ana_con_ana_ref_id` | uuid | referente, facoltativo |
| `ana_con_cor_ute_id` | uuid | operatore |
| `ana_con_canale` | testo | telefono / whatsapp / email / nota |
| `ana_con_direzione` | testo | entrata / uscita |
| `ana_con_data_ora` | timestamptz | momento reale dell'evento: la timeline si ordina su questo |
| `ana_con_oggetto` | testo | |
| `ana_con_testo` | testo | |
| `ana_con_durata_sec` | intero | solo telefonate |
| `ana_con_esito` | testo | es. "appuntamento fissato" |
| `ana_con_id_esterno` | testo | id nel sistema di origine, unico per canale: evita doppioni |
| `ana_con_cor_cal_id` | uuid | appuntamento creato nel calendario, se c'è |

### anagrafiche.contatti_documenti — prefisso `ana_cdo_`
Collega un contatto ai suoi allegati (un contatto può averne molti).
| Colonna | Tipo | Note |
|---|---|---|
| `ana_cdo_id` | uuid | chiave primaria |
| `ana_cdo_ana_con_id` | uuid | contatto |
| `ana_cdo_cor_doc_id` | uuid | documento in core |

## 4. Scheda del soggetto

- Intestazione con dati principali, recapiti, agente.
- **Timeline unica in ordine cronologico** con tutte le comunicazioni; filtri per canale, direzione, periodo, operatore.
- Accanto a ogni elemento: icona del canale, freccia entrata/uscita, allegati scaricabili.
- Sezione documenti con tutti i file del soggetto.

## 5. Canali

### 5.1 Telefonate
- Si registrano solo le chiamate **in entrata** e **in uscita**.
- Dati: numero, direzione, data e ora, durata, operatore.
- Fonte: centralino VoIP con API o webhook (modulo Integrazioni). In mancanza, inserimento manuale.
- Il soggetto si riconosce dal numero di telefono. Se il numero non è in anagrafica, la chiamata va nella coda "da abbinare".
- **Appuntamento:** se nella telefonata si fissa un appuntamento, l'operatore sceglie l'esito "appuntamento fissato" e compila data, ora, luogo e partecipanti. Il sistema crea l'evento nel calendario, collegato al soggetto e alla telefonata.

### 5.2 WhatsApp
- Si salvano i messaggi in entrata e in uscita e le foto (le foto vanno in `core.documenti`).
- Fonte: WhatsApp Business Platform, l'API ufficiale di Meta, tramite il modulo Integrazioni.
- Il soggetto si riconosce dal numero; i numeri sconosciuti vanno nella coda "da abbinare".

### 5.3 Email
- Si salvano le email in entrata e in uscita con i loro allegati.
- Il soggetto si riconosce dall'indirizzo email del mittente o del destinatario.
- **File DWG e DXF:** vengono convertiti automaticamente in PDF. Nella scheda si vede il PDF e si può scaricare il file originale.
- Se la conversione non riesce, l'allegato viene segnato come "conversione non riuscita" e l'originale resta scaricabile.

### 5.4 Note manuali
- L'operatore può aggiungere note libere alla timeline.

## 6. Documenti

- Tutti gli allegati vengono salvati sul volume Railway tramite `core.documenti` (vedi CLAUDE.md, sezione 6).
- I file non vengono mai sovrascritti né cancellati fisicamente.

## 7. Cosa NON fa questo modulo

- Non si collega direttamente a WhatsApp, alla posta o al centralino: riceve i dati già pronti dal modulo Integrazioni tramite `anagrafiche.service.registra_contatto(...)`.
- Non converte file: chiede la conversione a `core.documenti`, che la affida a Integrazioni.
- Non gestisce il calendario: crea gli eventi tramite `core.calendario`.

## 8. Funzioni pubbliche (service.py)

- `trova_soggetto_da_telefono(numero)`
- `trova_soggetto_da_email(indirizzo)`
- `registra_contatto(dati)` — idempotente su `ana_con_id_esterno`
- `get_soggetto(id)`, `cerca_soggetti(filtri)`

## 9. Eventi pubblicati

- `anagrafiche.soggetto_creato`
- `anagrafiche.soggetto_modificato`
- `anagrafiche.contatto_registrato`
- `anagrafiche.appuntamento_fissato`

## 10. Domande aperte

1. **Ordine della timeline:** dal più recente in alto o dal più vecchio?
2. **Telefonate:** quale centralino usate (marca o fornitore)? Le chiamate perse vanno registrate o no?
3. **Calendario:** solo interno al CRM, oppure sincronizzato con Google Calendar o Outlook?
4. **WhatsApp:** un solo numero aziendale o più numeri? Va bene registrarlo su WhatsApp Business Platform? Quel numero non si può più usare dalla normale app sul telefono, salvo la modalità che permette di usarli insieme, da verificare.
5. **Email:** quale posta usate (Microsoft 365, Gmail, altro)? Una casella condivisa o le caselle personali degli operatori?
6. **DWG:** per convertirli serve un programma apposito (ODA File Converter o LibreDWG). Le licenze per l'uso su server sono da verificare.
7. **Permessi:** un agente vede solo i propri clienti o tutti?
8. **Dati esistenti:** ci sono anagrafiche da importare da un altro gestionale o da Excel?
