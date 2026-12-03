# Modulo Agenti IA — Specifica

> Stato: BOZZA
> Codice modulo: `aia` · Schema Postgres: `agenti_ia`
> Regole del modulo: `backend/app/modules/agenti_ia/CLAUDE.md`
> Dipende da: `core` e i `service` pubblici degli altri moduli. Nessun modulo lo importa.

## 1. Scopo

Raccoglie gli agenti di intelligenza artificiale del CRM. Ogni agente lavora su un modulo ascoltando i suoi eventi e chiamando le sue funzioni pubbliche.
Questo modulo è distinto da 02 Agenti, che riguarda gli agenti commerciali (zone, clienti, provvigioni).

Primo agente: **Data Quality** sulle Anagrafiche. Gli altri agenti si aggiungono come nuove sezioni di questa specifica (§4.2, §4.3…).

## 2. Sottosezioni

1. Motore comune degli agenti: esecuzioni, log, proposte di modifica, duplicati
2. Agente Data Quality Anagrafiche
3. Schermata delle proposte da confermare

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.
Le tabelle sono comuni a tutti gli agenti: ogni riga dice quale agente l'ha prodotta.

### agenti_ia.esecuzioni — prefisso `aia_ese_`
Un lavoro di un agente su una scheda.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_ese_id` | uuid | chiave primaria |
| `aia_ese_agente` | testo | es. `data_quality_anagrafiche` |
| `aia_ese_modulo` | testo | modulo della scheda (es. `anagrafiche`) |
| `aia_ese_riferimento_id` | uuid | scheda controllata (es. soggetto), senza foreign key |
| `aia_ese_cor_eve_id` | uuid | evento che ha avviato il lavoro (foreign key verso `core`) |
| `aia_ese_stato` | testo | in_corso / completata / errore |
| `aia_ese_esito` | testo | verificato / duplicato_rilevato / richiede_revisione |
| `aia_ese_ingresso` | jsonb | dati ricevuti |
| `aia_ese_uscita` | jsonb | risposta JSON a schema fisso |
| `aia_ese_log` | testo | riepilogo leggibile di cosa ha fatto l'agente e perché |
| `aia_ese_modello` | testo | modello IA usato, vuoto se non usato |
| `aia_ese_costo` | numerico | costo stimato in euro |
| `aia_ese_durata_ms` | intero | |
| `aia_ese_errore` | testo | ultimo errore, se c'è |

### agenti_ia.modifiche — prefisso `aia_mod_`
Ogni campo che un agente ha cambiato o propone di cambiare.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_mod_id` | uuid | chiave primaria |
| `aia_mod_aia_ese_id` | uuid | esecuzione |
| `aia_mod_campo` | testo | nome della colonna di destinazione (es. `ana_sog_partita_iva`) |
| `aia_mod_valore_prima` | testo | |
| `aia_mod_valore_nuovo` | testo | |
| `aia_mod_fonte` | testo | calcolo / vies / ia |
| `aia_mod_certezza` | intero | 0-100, solo per fonte `ia` |
| `aia_mod_stato` | testo | applicata / da_confermare / confermata / rifiutata |
| `aia_mod_deciso_da` | uuid | utente che ha confermato o rifiutato (`cor_ute_id`) |
| `aia_mod_deciso_il` | timestamptz | |

### agenti_ia.duplicati — prefisso `aia_dup_`
Possibili doppioni trovati.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_dup_id` | uuid | chiave primaria |
| `aia_dup_aia_ese_id` | uuid | esecuzione |
| `aia_dup_riferimento_id` | uuid | scheda controllata |
| `aia_dup_simile_riferimento_id` | uuid | scheda simile |
| `aia_dup_motivo` | testo | stessa P.IVA, stesso CF, stesso dominio email, ragione sociale simile |
| `aia_dup_punteggio` | intero | 0-100 |
| `aia_dup_certo` | booleano | vero per stessa P.IVA o stesso CF |
| `aia_dup_stato` | testo | da_valutare / confermato / escluso |
| `aia_dup_deciso_da` | uuid | `cor_ute_id` |

## 4. Agenti

### 4.1 Data Quality Anagrafiche (`data_quality_anagrafiche`)

**Trigger**
- `anagrafiche.soggetto_creato`
- `anagrafiche.soggetto_modificato`, solo se sono cambiati P.IVA, codice fiscale, ragione sociale o un'email (anche nei recapiti).

**Passi**
1. **Controlli fatti dal codice** (senza IA): cifra di controllo di P.IVA e codice fiscale; formato del codice SDI (7 caratteri) e della PEC; telefoni in E.164 (+39 per i numeri italiani); P.IVA e CF in maiuscolo; iniziale maiuscola per comuni e nomi.
2. **Ricerca duplicati** con `anagrafiche.service.cerca_possibili_duplicati(...)`: P.IVA, codice fiscale, dominio email, ragione sociale simile. Se c'è un duplicato certo (stessa P.IVA o stesso CF): esito `duplicato_rilevato` e l'agente si ferma.
3. **Verifica della P.IVA su VIES** tramite `core.dati_aziendali` (implementata da Integrazioni).
4. **Modello IA solo per i casi dubbi**, tramite `core.modello_ia`: confronta i dati inseriti con quelli trovati, valuta i duplicati non certi, scrive il motivo per l'operatore. Risponde sempre in JSON a schema fisso, con una certezza (0-100) per ogni proposta.
5. **Esito**: `verificato`, `duplicato_rilevato` o `richiede_revisione`, impostato con `anagrafiche.service.imposta_stato_validazione(...)`.

**Cosa può scrivere e cosa no**
- Codice e VIES possono compilare **solo i campi vuoti** e normalizzare il formato di un valore senza cambiarne il significato (es. `045 123456` → `+3945123456`). Tutto passa da `anagrafiche.service.compila_campi_vuoti(...)` e finisce in `core.audit`.
- **L'IA non scrive mai da sola: propone.** Una proposta compare solo se la certezza è **superiore all'80%** e resta `da_confermare` finché l'operatore non la conferma. Sotto l'80% nessuna proposta: esito `richiede_revisione` con il motivo.
- Mai inventare dati fiscali (P.IVA, codice fiscale, SDI, PEC).
- Mai sovrascrivere un valore scritto dall'operatore, mai toccare le note.

**Schema della risposta JSON del modello**
```json
{
  "esito": "verificato | duplicato_rilevato | richiede_revisione",
  "motivo": "testo breve per l'operatore",
  "proposte": [
    { "campo": "ana_sog_ragione_sociale", "valore": "...", "certezza": 92, "spiegazione": "..." }
  ],
  "duplicati": [
    { "soggetto_id": "uuid", "certezza": 85, "motivo": "..." }
  ]
}
```

## 5. Schermate e funzionamento

- **Proposte da confermare**: elenco delle modifiche `da_confermare` e dei duplicati `da_valutare`, con pulsanti Conferma / Rifiuta. Una conferma applica il valore tramite il `service` del modulo proprietario.
- **Log nella scheda**: nella scheda del soggetto un riquadro mostra le esecuzioni dell'agente con il log leggibile.
- Se un servizio esterno non risponde, l'esecuzione va in `errore` e si riprova (come gli eventi di `core`).

## 6. Richieste agli altri moduli (da approvare nelle loro chat)

### [01] Anagrafiche
- Colonne su `anagrafiche.soggetti`: `ana_sog_stato_validazione` (da_verificare / verificato / duplicato_rilevato / richiede_revisione), `ana_sog_validazione_nota`, `ana_sog_validato_il`, `ana_sog_duplicato_ana_sog_id`.
- Funzioni in `service.py`: `cerca_possibili_duplicati(soggetto_id)`, `compila_campi_vuoti(soggetto_id, campi, autore)`, `imposta_stato_validazione(soggetto_id, stato, nota, autore)`.
- Eventi: `soggetto_modificato` con l'elenco dei campi cambiati; un evento anche quando cambia un'email nei recapiti; nuovo `anagrafiche.soggetto_verificato` quando lo stato diventa "verificato" (servirà a Preventivi).
- L'operatore può sempre impostare lo stato a mano; se modifica P.IVA, CF o ragione sociale lo stato torna "da verificare".

### [00] Core
- Interfacce `core.modello_ia` (risposta JSON a schema fisso) e `core.dati_aziendali` (verifica P.IVA su VIES), implementate da Integrazioni.
- Utente tecnico "Agente IA" in `core.utenti`, senza login, per firmare modifiche e audit.

### [07] Integrazioni
- Adattatori verso l'API del modello IA (Claude) e verso VIES.

## 7. Cosa NON fa questo modulo

- Non legge né scrive le tabelle degli altri moduli: usa solo i loro `service` ed eventi.
- Non chiama direttamente servizi esterni: passa dalle interfacce di `core`.
- Non gestisce gli agenti commerciali (modulo 02 Agenti).

## 8. Funzioni pubbliche (service.py)

- `esecuzioni_di(modulo, riferimento_id)` — storico delle esecuzioni di una scheda, con il log
- `proposte_da_confermare(filtri)`
- `conferma_proposta(id, utente)`, `rifiuta_proposta(id, utente)`
- `rilancia(agente, modulo, riferimento_id)` — riesegue un agente a mano

## 9. Eventi pubblicati e ascoltati

Pubblicati
- `agenti_ia.esecuzione_completata` (agente, modulo, riferimento, esito)

Ascoltati
- `anagrafiche.soggetto_creato`, `anagrafiche.soggetto_modificato`

## 10. Decisioni prese

1. (03/12/2026) Modulo separato da 02 Agenti, numero 08, codice `aia`, schema `agenti_ia`. Tutti gli agenti IA stanno in questo modulo, una sezione per agente.
2. (04/12/2026) L'IA propone e non scrive: solo proposte con certezza superiore all'80%, da confermare dall'operatore.
3. (04/12/2026) Codice ATECO e settore non servono: niente servizio camerale a pagamento.
4. (04/12/2026) Lo stato di validazione sta nella scheda del soggetto (modulo Anagrafiche); il log dettagliato sta in questo modulo.

## 11. Domande aperte

1. Modello IA e privacy: va bene inviare i dati dei clienti al fornitore del modello (Anthropic, Claude), nominandolo responsabile del trattamento GDPR? In alternativa l'agente lavora solo con codice + VIES.
2. Schede già esistenti (import da Excel): l'agente le ricontrolla tutte una volta?
