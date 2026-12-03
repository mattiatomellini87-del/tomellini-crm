# Modulo ANAGRAFICHE — Regole

> Codice modulo: `ana` · Schema: `anagrafiche` · Specifica: `docs/specifiche/01-anagrafiche.md`
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Soggetti (aziende e privati), referenti, indirizzi, recapiti
- Storico contatti in ordine cronologico: telefonate, WhatsApp, email, note
- Coda dei contatti "da abbinare"
- Collegamento di appuntamenti (tramite `core.calendario`) e documenti (tramite `core.documenti`)

## Di cosa NON si occupa
- Non si collega a WhatsApp, posta o centralino: riceve i dati da Integrazioni tramite `registra_contatto`.
- Non converte file (DWG/DXF): lo chiede a `core.documenti`.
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
- `trova_soggetto_da_telefono(numero)`
- `trova_soggetto_da_email(indirizzo)`
- `registra_contatto(dati)` — idempotente su `ana_con_id_esterno`
- `get_soggetto(id)`, `cerca_soggetti(filtri)`

## Eventi pubblicati
- `anagrafiche.soggetto_creato`, `anagrafiche.soggetto_modificato`
- `anagrafiche.contatto_registrato`, `anagrafiche.appuntamento_fissato`

## Regole specifiche
- La timeline si ordina sempre su `ana_con_data_ora` (momento reale), mai sulla data di inserimento.
- Telefoni sempre in formato E.164 prima di salvarli o cercarli.
- Un soggetto non si cancella: si archivia (`ana_sog_stato = archiviato`).
