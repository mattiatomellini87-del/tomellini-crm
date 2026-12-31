# CRM Tomellini Corp — Regole ferree

> Stato: APPROVATA (03/12/2026)
> Leggi questo file all'inizio di ogni chat, poi leggi il CLAUDE.md del modulo attivo.
> Questo file si modifica solo con approvazione esplicita del titolare.

---

## ✅ Checklist prima di OGNI modifica

1. Sono nella chat del modulo giusto? (`MODULO ATTIVO: ...`)
2. La modifica tocca solo file e tabelle di questo modulo?
3. Ogni nuova colonna rispetta `<mod>_<tab>_<nome>` ed è unica in tutto il DB?
4. Sto rinominando, cancellando o cambiando tipo a una colonna? → **VIETATO**
5. Uso altri moduli solo tramite `service`, `schemas`, `events`?
6. Ho descritto la modifica e ricevuto un **ok esplicito**?

Se anche una sola risposta è "no", fermati e chiedi.

---

## 0. Regole zero (valgono sempre)

1. **Chiedi sempre conferma prima di modificare qualcosa.** Prima di cambiare codice, schema del database, configurazione o questi documenti, descrivi cosa cambierai (file per file) e aspetta un "ok" esplicito.
2. **Una chat lavora su un solo modulo.** Scrivi all'inizio di ogni chat: `MODULO ATTIVO: <nome>`.
3. **Se una richiesta riguarda un altro modulo, fermati.** Segnalalo e proponi di spostarla nella chat di quel modulo. Non fare modifiche "di passaggio".
4. **Prima la specifica, poi il codice.** Si scrive codice solo per specifiche con stato `APPROVATA` in `docs/specifiche/`.
5. **Mai cancellare dati o file originali.** Le conversioni creano file derivati; le cancellazioni sono logiche (archiviazione).

---

## 1. Stack

| Cosa | Scelta | Stato |
|---|---|---|
| Codice | GitHub, un solo repository (monorepo) | deciso |
| Hosting | Railway | deciso |
| Database | PostgreSQL su Railway | deciso |
| File e documenti | Railway Volume montato su `/data` | deciso |
| Backend | Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic | deciso (03/12/2026) |
| Frontend gestionale | React + TypeScript (Vite) | deciso (03/12/2026) |
| App ragazzi cantiere | PWA (si installa dal browser del telefono) | deciso (03/12/2026) |

---

## 2. I moduli

| Codice | Modulo | Schema Postgres | Si occupa di |
|---|---|---|---|
| `core` | Piattaforma | `core` | utenti, ruoli, login, documenti/file, calendario, audit, eventi |
| `anagrafiche` | Anagrafiche | `anagrafiche` | soggetti, referenti, indirizzi, storico contatti |
| `configuratore` | Configuratore | `configuratore` | prodotti, opzioni, regole di calcolo, listini |
| `preventivi` | Preventivi | `preventivi` | offerte, PDF, invio, firma del cliente |
| `commesse` | Commesse | `commesse` | lavori confermati, avanzamento, economia |
| `cantieri` | Cantieri | `cantieri` | cantieri, squadre, app ragazzi, geolocalizzazione |
| `agenti` | Agenti | `agenti` | agenti, zone, clienti assegnati, provvigioni |
| `integrazioni` | Integrazioni | `integrazioni` | WhatsApp, email, centralino, firma, conversioni file |
| `agenti_ia` | Agenti IA | `agenti_ia` | agenti di intelligenza artificiale (qualità dei dati delle anagrafiche, controllo economico delle commesse, distinta tecnica del configuratore) |

Il `core` non è un modulo di business: contiene solo servizi comuni a tutti.

---

## 3. Struttura del repository

```
/CLAUDE.md                         ← questo file
/docs/specifiche/00-panoramica.md
/docs/specifiche/NN-<modulo>.md
/backend/app/core/
/backend/app/modules/<modulo>/
    CLAUDE.md        ← regole specifiche del modulo
    models.py        ← tabelle (PRIVATO)
    repository.py    ← accesso al DB (PRIVATO)
    service.py       ← funzioni usabili da altri moduli (PUBBLICO)
    schemas.py       ← oggetti scambiati con altri moduli (PUBBLICO)
    events.py        ← eventi pubblicati dal modulo (PUBBLICO)
    api.py           ← endpoint HTTP
    migrations/
    tests/
/frontend/src/modules/<modulo>/
/app-cantiere/
```

---

## 4. Confini tra moduli

1. **Ogni modulo possiede solo le proprie tabelle**, nel proprio schema Postgres. Nessun modulo legge o scrive le tabelle di un altro, neanche in sola lettura.
2. **I moduli comunicano in due soli modi:**
   - chiamando le funzioni di `service.py` di un altro modulo;
   - pubblicando o ascoltando eventi tramite `core.eventi`.
3. **Import ammessi da un altro modulo:** solo `service`, `schemas`, `events`. Vietato importare `models` o `repository` di un altro modulo.
4. **Riferimenti tra moduli solo tramite UUID** (es. `ana_sog_age_age_id`). Niente foreign key tra schemi diversi, tranne verso `core`.
5. **Dipendenze ammesse (in una sola direzione):**

   | Modulo | Può usare |
   |---|---|
   | anagrafiche | core |
   | agenti | core, anagrafiche |
   | configuratore | core, anagrafiche |
   | preventivi | core, anagrafiche, configuratore, agenti |
   | commesse | core, anagrafiche, preventivi |
   | cantieri | core, anagrafiche, commesse |
   | integrazioni | core e i `service` di tutti gli altri |
   | agenti_ia | core e i `service` di tutti gli altri |

   Nessun modulo di business importa `integrazioni`: per inviare un messaggio o una firma usa le interfacce definite in `core` (es. `core.messaggi.invia(...)`), che `integrazioni` implementa.
   Nessun modulo importa `agenti_ia`: lavora solo ascoltando eventi e chiamando i `service` degli altri moduli. Le chiamate esterne (modello IA, VIES) passano dalle interfacce di `core`, implementate da `integrazioni`.
   Se serve una dipendenza nel verso opposto, si usa un evento.
6. **Migrazioni separate:** ogni modulo ha la sua cartella `migrations/` e la sua tabella di versione Alembic dentro il proprio schema.
7. **Modifiche a più moduli:** proponi prima l'elenco dei file per modulo, aspetta l'approvazione, poi fai un commit separato per ogni modulo.
8. **Controllo automatico:** la CI (GitHub Actions) fa fallire la build se un modulo importa parti private di un altro (import-linter).

---

## 5. Convenzioni

- Nomi di tabelle e colonne in italiano, `snake_case`; tabelle al plurale (`soggetti`, `contatti`).
- Nomi delle colonne: vedi sezione 5-bis (obbligatoria).
- Chiave primaria: `<mod>_<tab>_id` di tipo UUID.
- Ogni tabella ha le colonne standard `<mod>_<tab>_creato_il`, `<mod>_<tab>_modificato_il` (timestamptz, UTC), `<mod>_<tab>_creato_da`, `<mod>_<tab>_modificato_da`.
- Date mostrate all'utente in ora italiana (Europe/Rome).
- Numeri di telefono salvati in formato internazionale (E.164, es. `+390451234567`).
- Branch: `<modulo>/<descrizione-breve>`. Commit: `[<modulo>] descrizione`.

---

## 5-bis. Regole sulle colonne (ferree)

### Nomi unici in tutto il database
Ogni nome di colonna compare una sola volta in tutto il database, in qualsiasi schema.
Formato: `<mod>_<tab>_<nome>`, dove `<mod>` e `<tab>` sono codici di 3 lettere.

**Codici dei moduli**

| Modulo | Codice |
|---|---|
| core | `cor` |
| anagrafiche | `ana` |
| agenti | `age` |
| configuratore | `cfg` |
| preventivi | `pre` |
| commesse | `com` |
| cantieri | `can` |
| integrazioni | `int` |
| agenti_ia | `aia` |

**Codici delle tabelle** (registro unico: ogni nuova tabella va aggiunta qui, previa approvazione)

| Schema.tabella | Codice | Prefisso colonne |
|---|---|---|
| core.utenti | `ute` | `cor_ute_` |
| core.documenti | `doc` | `cor_doc_` |
| core.calendario | `cal` | `cor_cal_` |
| core.audit | `aud` | `cor_aud_` |
| core.eventi | `eve` | `cor_eve_` |
| core.lavori | `lav` | `cor_lav_` |
| anagrafiche.soggetti | `sog` | `ana_sog_` |
| anagrafiche.referenti | `ref` | `ana_ref_` |
| anagrafiche.indirizzi | `ind` | `ana_ind_` |
| anagrafiche.recapiti | `rec` | `ana_rec_` |
| anagrafiche.contatti | `con` | `ana_con_` |
| anagrafiche.contatti_documenti | `cdo` | `ana_cdo_` |
| preventivi.preventivi | `pre` | `pre_pre_` |
| preventivi.versioni | `ver` | `pre_ver_` |
| preventivi.righe | `rig` | `pre_rig_` |
| preventivi.invii | `inv` | `pre_inv_` |
| preventivi.firme | `fir` | `pre_fir_` |
| preventivi.testi_modello | `tmo` | `pre_tmo_` |
| integrazioni.ricezioni | `ric` | `int_ric_` |
| integrazioni.invii | `inv` | `int_inv_` |
| integrazioni.conversioni | `cnv` | `int_cnv_` |
| integrazioni.firme | `fir` | `int_fir_` |
| integrazioni.richieste_ia | `ria` | `int_ria_` |
| integrazioni.interni | `itr` | `int_itr_` |
| agenti_ia.esecuzioni | `ese` | `aia_ese_` |
| agenti_ia.modifiche | `mod` | `aia_mod_` |
| agenti_ia.duplicati | `dup` | `aia_dup_` |
| agenti_ia.analisi_economiche | `ane` | `aia_ane_` |
| agenti_ia.tempi_riferimento | `tem` | `aia_tem_` |
| agenti_ia.impostazioni | `imp` | `aia_imp_` |
| agenti_ia.percorsi | `per` | `aia_per_` |
| configuratore.categorie | `cat` | `cfg_cat_` |
| configuratore.prodotti | `prd` | `cfg_prd_` |
| configuratore.opzioni | `opz` | `cfg_opz_` |
| configuratore.valori | `val` | `cfg_val_` |
| configuratore.regole | `reg` | `cfg_reg_` |
| configuratore.materiali | `mat` | `cfg_mat_` |
| configuratore.prezzi_materiali | `pma` | `cfg_pma_` |
| configuratore.distinte | `dst` | `cfg_dst_` |
| configuratore.listini | `lis` | `cfg_lis_` |
| configuratore.prezzi | `prz` | `cfg_prz_` |
| configuratore.configurazioni | `cnf` | `cfg_cnf_` |
| configuratore.configurazioni_righe | `cri` | `cfg_cri_` |
| configuratore.configurazioni_distinte | `cdi` | `cfg_cdi_` |
| configuratore.schede_tecniche | `sch` | `cfg_sch_` |
| configuratore.schede_tecniche_voci | `svo` | `cfg_svo_` |
| commesse.commesse | `com` | `com_com_` |
| commesse.mancanze | `man` | `com_man_` |
| commesse.costi | `cos` | `com_cos_` |
| commesse.ricavi | `ric` | `com_ric_` |
| commesse.documenti | `doc` | `com_doc_` |
| commesse.impostazioni | `imp` | `com_imp_` |
| cantieri.cantieri | `can` | `can_can_` |
| cantieri.squadre | `squ` | `can_squ_` |
| cantieri.squadre_membri | `sme` | `can_sme_` |
| cantieri.pianificazioni | `pia` | `can_pia_` |
| cantieri.presenze | `prs` | `can_prs_` |
| cantieri.diario | `dia` | `can_dia_` |
| cantieri.diario_documenti | `ddo` | `can_ddo_` |
| cantieri.scontrini | `sco` | `can_sco_` |
| cantieri.lavori_manuali | `lma` | `can_lma_` |
| cantieri.foto_da_collegare | `fdc` | `can_fdc_` |

**Colonne di riferimento**: prefisso della tabella + nome completo della colonna di arrivo.
- `ana_con_ana_sog_id` → contatto che punta a `ana_sog_id`
- `ana_sog_age_age_id` → soggetto che punta all'agente `age_age_id`
- Se in una tabella servono due riferimenti alla stessa colonna, si inserisce il ruolo: `cor_doc_origine_cor_doc_id`.

### Colonne mai modificabili
1. Una colonna, una volta creata, **non si rinomina, non si cancella e non cambia tipo**.
2. Le migrazioni possono solo **aggiungere** colonne, tabelle e indici.
3. Una colonna che non serve più resta nel database e viene segnata come `DEPRECATA` nella specifica del modulo, con la data.
4. Se un dato va trasformato, si crea una colonna nuova e si copiano i dati; la vecchia diventa `DEPRECATA`.

### Controllo automatico
La CI fa fallire la build se:
- un nome di colonna è ripetuto nel database;
- una colonna non rispetta il formato `<mod>_<tab>_<nome>` o usa un codice non presente nel registro;
- una migrazione contiene `DROP COLUMN`, `RENAME COLUMN` o `ALTER COLUMN ... TYPE`.

---

## 6. File e documenti

1. Tutti i file passano da `core.documenti`. Nessun modulo scrive direttamente sul disco.
2. Percorso sul volume: `/data/documenti/<modulo>/<anno>/<mese>/<uuid>.<estensione>`.
3. I metadati stanno in `core.documenti`: nome originale, tipo, dimensione, hash SHA-256, modulo, `cor_doc_origine_cor_doc_id` (per i file convertiti).
4. File convertiti (es. DWG/DXF → PDF): l'originale resta sempre scaricabile, il PDF è collegato all'originale tramite `cor_doc_origine_cor_doc_id`.
5. Attenzione: su Railway un volume è collegato a un solo servizio. Solo il backend scrive i file e va previsto un backup periodico del volume.

---

## 7. Sicurezza e dati personali

- Password, token e chiavi solo nelle variabili d'ambiente di Railway, mai nel repository.
- Ogni modifica ai dati viene registrata in `core.audit` (chi, cosa, quando).
- Accesso ai dati in base al ruolo (admin, ufficio, agente, cantiere).
- Dati personali trattati secondo il GDPR: niente dati reali di clienti nei test.

---

## 8. Specifiche

- Un file per modulo in `docs/specifiche/`, con stato `BOZZA` o `APPROVATA`.
- Le domande aperte si scrivono in fondo alla specifica e si chiudono prima dell'approvazione.
- Le decisioni prese si annotano nella specifica con la data.

---

## 9. Modo di lavorare

> Aggiunta il 24/12/2026 con ok di Mattia. Se una di queste regole contrasta con le sezioni precedenti, valgono le sezioni precedenti.

1. **Risposte concise:** niente spiegazioni lunghe o convenevoli. La descrizione file per file prima di ogni modifica (regola 0.1) resta obbligatoria.
2. **Lettura dei file:** vai solo sui file strettamente necessari; prima di leggerne molti, chiedi conferma. I `CLAUDE.md` (generale e del modulo attivo) si leggono sempre, senza chiedere.
3. **Codice:** pulito, essenziale, senza commenti inutili.
4. **Solo la richiesta attuale:** non modificare file che non la riguardano.
5. **Cartelle pesanti:** ignora sempre `node_modules`, `.next`, `dist`. I file di lock non si leggono, ma si aggiornano quando cambia una libreria.
6. **"Salvare e pubblicare":** in un solo passaggio `git add`, `git commit` con messaggio breve, `git push` su un ramo separato e apertura della PR. Mai push diretto su `main`: si va online solo quando Mattia approva la PR.
