# Modulo Cantieri — Specifica

> Stato: APPROVATA (04/12/2026)
> Codice modulo: `can` · Schema Postgres: `cantieri`
> Regole del modulo: `backend/app/modules/cantieri/CLAUDE.md`
> Dipende da: `core`, `anagrafiche`, `commesse`

## 1. Scopo

Gestire il lavoro sul posto: i cantieri collegati alle commesse, le squadre che ci lavorano, le presenze e le ore, le foto e le note dal cantiere. Comprende l'app per i ragazzi di cantiere (PWA), che propone il cantiere giusto in base alla vicinanza tra i cantieri aperti.

## 2. Sottosezioni

1. Cantieri (anagrafica del cantiere, posizione, stato)
2. Squadre e membri
3. Pianificazione: quale squadra va su quale cantiere e quando
4. Presenze e ore (ore lavorate per persona, cantiere e giorno)
5. Diario di cantiere: note, foto, problemi, fine lavori
6. App ragazzi cantiere (PWA, cartella `/app-cantiere`)

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.

**Codici tabella aggiunti al registro di CLAUDE.md (approvati il 04/12/2026):**

| Schema.tabella | Codice | Prefisso colonne |
|---|---|---|
| cantieri.cantieri | `can` | `can_can_` |
| cantieri.squadre | `squ` | `can_squ_` |
| cantieri.squadre_membri | `sme` | `can_sme_` |
| cantieri.pianificazioni | `pia` | `can_pia_` |
| cantieri.presenze | `prs` | `can_prs_` |
| cantieri.diario | `dia` | `can_dia_` |
| cantieri.diario_documenti | `ddo` | `can_ddo_` |

### cantieri.cantieri — prefisso `can_can_`
| Colonna | Tipo | Note |
|---|---|---|
| `can_can_id` | uuid | chiave primaria |
| `can_can_codice` | testo | codice leggibile, unico (es. `C-2027-0012`) |
| `can_can_nome` | testo | nome breve mostrato nell'app (es. "Rossi – Villa Verona") |
| `can_can_com_com_id` | uuid | commessa (modulo Commesse), senza foreign key; unico: una commessa ha un solo cantiere |
| `can_can_ana_sog_id` | uuid | cliente (modulo Anagrafiche), senza foreign key |
| `can_can_ana_ind_id` | uuid | indirizzo del cliente da cui è partito, facoltativo |
| `can_can_via` | testo | indirizzo del cantiere (può essere diverso dalla sede del cliente) |
| `can_can_cap` | testo | |
| `can_can_comune` | testo | |
| `can_can_provincia` | testo | |
| `can_can_nazione` | testo | |
| `can_can_lat` | numerico | posizione del cantiere |
| `can_can_lng` | numerico | |
| `can_can_raggio_m` | intero | raggio entro cui il cantiere si considera "vicino" (default 300 m) |
| `can_can_stato` | testo | pianificato / aperto / sospeso / chiuso / archiviato |
| `can_can_data_inizio_prevista` | data | |
| `can_can_data_fine_prevista` | data | |
| `can_can_aperto_il` | timestamptz | |
| `can_can_chiuso_il` | timestamptz | |
| `can_can_istruzioni_accesso` | testo | cancello, chiavi, orari, referente sul posto |
| `can_can_note` | testo | |

### cantieri.squadre — prefisso `can_squ_`
| Colonna | Tipo | Note |
|---|---|---|
| `can_squ_id` | uuid | chiave primaria |
| `can_squ_nome` | testo | |
| `can_squ_cor_ute_id` | uuid | caposquadra (utente in core) |
| `can_squ_stato` | testo | attiva / archiviata |
| `can_squ_note` | testo | |

### cantieri.squadre_membri — prefisso `can_sme_`
| Colonna | Tipo | Note |
|---|---|---|
| `can_sme_id` | uuid | chiave primaria |
| `can_sme_can_squ_id` | uuid | squadra |
| `can_sme_cor_ute_id` | uuid | ragazzo (utente in core con ruolo "cantiere") |
| `can_sme_dal` | data | |
| `can_sme_al` | data | vuoto = ancora in squadra |

### cantieri.pianificazioni — prefisso `can_pia_`
| Colonna | Tipo | Note |
|---|---|---|
| `can_pia_id` | uuid | chiave primaria |
| `can_pia_can_can_id` | uuid | cantiere |
| `can_pia_can_squ_id` | uuid | squadra (oppure singola persona, colonna sotto) |
| `can_pia_cor_ute_id` | uuid | singola persona, facoltativo |
| `can_pia_dal` | data | |
| `can_pia_al` | data | |
| `can_pia_note` | testo | |

### cantieri.presenze — prefisso `can_prs_`
Una riga per persona, cantiere e giorno: si registrano le ore lavorate, senza orari di entrata e uscita. Se una persona lavora su due cantieri nello stesso giorno, ci sono due righe. L'id viene generato dall'app sul telefono: così una presenza registrata senza rete e inviata più volte non crea doppioni.
| Colonna | Tipo | Note |
|---|---|---|
| `can_prs_id` | uuid | chiave primaria, generata dall'app |
| `can_prs_can_can_id` | uuid | cantiere |
| `can_prs_cor_ute_id` | uuid | persona |
| `can_prs_registrata_da_cor_ute_id` | uuid | chi l'ha registrata, se diverso dalla persona (caposquadra per chi non ha il telefono, o ufficio) |
| `can_prs_data` | data | giorno lavorato |
| `can_prs_arrivo_il` | timestamptz | momento del tocco su "Sono arrivato" (solo informativo, non serve a calcolare le ore) |
| `can_prs_ore` | numerico | ore lavorate quel giorno su quel cantiere (es. 7,5) |
| `can_prs_modo` | testo | proposto_vicinanza / scelto_a_mano / inserito_ufficio |
| `can_prs_distanza_m` | intero | distanza dal cantiere al tocco su "Sono arrivato" (solo il numero, non la posizione) |
| `can_prs_stato` | testo | da_confermare / confermata / corretta |
| `can_prs_note` | testo | |
| `can_prs_sincronizzata_il` | timestamptz | quando è arrivata al server |

### cantieri.diario — prefisso `can_dia_`
| Colonna | Tipo | Note |
|---|---|---|
| `can_dia_id` | uuid | chiave primaria, generata dall'app |
| `can_dia_can_can_id` | uuid | cantiere |
| `can_dia_cor_ute_id` | uuid | autore |
| `can_dia_data_ora` | timestamptz | momento reale; il diario si ordina su questo |
| `can_dia_tipo` | testo | nota / foto / problema / materiale_mancante / fine_lavori |
| `can_dia_fase` | testo | per le foto: prima / durante / dopo |
| `can_dia_testo` | testo | |
| `can_dia_sincronizzata_il` | timestamptz | |

### cantieri.diario_documenti — prefisso `can_ddo_`
| Colonna | Tipo | Note |
|---|---|---|
| `can_ddo_id` | uuid | chiave primaria |
| `can_ddo_can_dia_id` | uuid | voce del diario |
| `can_ddo_cor_doc_id` | uuid | foto o file in `core.documenti` |

## 4. Schermate e funzionamento

### 4.1 Gestionale (ufficio)
- **Elenco cantieri** con filtri per stato, comune, squadra; mappa con i cantieri aperti.
- **Nuovo cantiere:** si sceglie la commessa tra quelle aperte (`commesse.service.elenco_commesse_aperte()`); una commessa ha un solo cantiere.
- **Scheda cantiere:** dati, posizione sulla mappa (si può spostare il segnaposto a mano), commessa e cliente collegati (letti tramite i `service`), squadre pianificate, presenze, diario con foto.
- **Posizione:** proposta automaticamente dall'indirizzo (geocodifica tramite Integrazioni) e da confermare a mano sulla mappa. Senza posizione confermata un cantiere non può passare ad "aperto".
- **Squadre e pianificazione:** calendario settimanale squadre × cantieri.
- **Presenze:** riepilogo delle ore per persona/cantiere/periodo, conferma o correzione da parte dell'ufficio (ogni correzione finisce in `core.audit`), esportazione. Alla conferma parte l'evento `cantieri.ore_registrate` verso Commesse.
- **Foto:** visibili solo a ufficio e amministratore, divise in prima / durante / dopo.

### 4.2 App ragazzi cantiere (PWA)
- I ragazzi usano il **proprio telefono personale** (Android o iPhone): l'app si installa dal browser, non chiede accesso a contatti, file o altro, solo fotocamera e posizione al momento dell'uso.
- Login con l'utente di `core` (ruolo "cantiere"); la sessione resta attiva sul telefono.
- Il ruolo "cantiere" vede tutti i cantieri (decisione del 03/12/2026).
- **Schermata principale:** un solo grande pulsante "Sono arrivato".
- **Riconoscimento del cantiere per vicinanza:**
  1. All'apertura l'app scarica l'elenco dei cantieri **aperti** (solo codice, nome, indirizzo, lat/lng, raggio) e lo tiene in memoria per l'uso senza rete.
  2. Quando il ragazzo preme "Sono arrivato", l'app chiede **una sola volta** la posizione al telefono.
  3. Il calcolo della distanza si fa **sul telefono**: la posizione del ragazzo non viene inviata al server.
  4. L'app mostra i cantieri ordinati per distanza: quello entro il raggio è già selezionato, il ragazzo conferma con un tocco. In cima compaiono quelli pianificati per la sua squadra oggi.
  5. Se nessun cantiere è entro il raggio, o il GPS non risponde, o il permesso è negato: elenco completo con ricerca, scelta a mano (`modo = scelto_a_mano`).
- **Ore:** dopo "Sono arrivato" il ragazzo inserisce le ore lavorate oggi su quel cantiere (anche a fine giornata). Se nella stessa giornata passa a un altro cantiere, preme di nuovo "Sono arrivato" e inserisce le ore anche lì. Nessun rilevamento automatico.
- **Caposquadra:** può registrare la presenza e le ore anche per i ragazzi della sua squadra che non hanno il telefono (`can_prs_registrata_da_cor_ute_id`).
- **Diario:** nota, foto dalla fotocamera (con fase prima / durante / dopo), segnalazione problema o materiale mancante, "fine lavori". I materiali usati non si registrano.
- **Senza rete:** presenze, note e foto vengono salvate sul telefono e inviate appena torna la connessione; un'icona mostra quante cose sono in attesa.
- L'app usa solo gli endpoint di questo modulo (`/api/cantieri/app/...`).

### 4.3 Privacy (Statuto dei lavoratori e GDPR)
- Nessun tracciamento continuo né in background: la posizione si legge solo al tocco su "Sono arrivato".
- Le coordinate del telefono non escono dal telefono; sul server si salva solo il cantiere scelto e la distanza in metri.
- Informativa ai dipendenti mostrata al primo accesso.

## 5. Cosa NON fa questo modulo

- Non calcola costi e ricavi: comunica le ore confermate a Commesse tramite evento.
- Non registra i materiali usati: solo la segnalazione di materiale mancante.
- Non gestisce mezzi e attrezzature.
- Non gestisce i dati del cliente: li legge da `anagrafiche.service`.
- Non salva file sul disco: foto e documenti passano da `core.documenti`.
- Non crea utenti: i ragazzi sono utenti di `core` con ruolo "cantiere".
- Non calcola le paghe.

## 6. Funzioni pubbliche (service.py)

- `get_cantiere(id)`, `cerca_cantieri(filtri)`
- `cantiere_di_commessa(com_com_id)` — una commessa ha un solo cantiere
- `crea_cantiere_da_commessa(com_com_id, dati)`
- `ore_confermate(com_com_id, dal, al)` — riepilogo ore per commessa

## 7. Eventi pubblicati e ascoltati

**Pubblicati**
- `cantieri.cantiere_creato`, `cantieri.cantiere_aperto`, `cantieri.cantiere_chiuso`
- `cantieri.ore_registrate` — pubblicato quando l'ufficio conferma una presenza; dati: id univoco dell'evento, `com_com_id`, `can_can_id`, data, ore, persona (`cor_ute_id`). Commesse lo usa per il costo della manodopera (salva l'id in `com_cos_id_esterno` per evitare doppioni). Se una presenza confermata viene poi corretta, parte un nuovo evento con un nuovo id e la differenza di ore.
- `cantieri.problema_segnalato`
- `cantieri.fine_lavori_segnalata`

**Ascoltati**
- `commesse.commessa_creata` — propone all'ufficio di creare il cantiere (non lo crea da solo)

**Usati da altri moduli**
- `commesse.service.elenco_commesse_aperte()` — per scegliere la commessa del nuovo cantiere
- `commesse.commessa_chiusa` — avvisa se ci sono cantieri ancora aperti

## 8. Decisioni prese

- 03/12/2026 — Il ruolo "cantiere" vede tutti i cantieri (non solo quelli della propria squadra). Nell'app l'elenco per vicinanza comprende tutti i cantieri aperti; quelli pianificati per la squadra compaiono solo in cima.
- 04/12/2026 — Una commessa ha un solo cantiere (decisione presa nella specifica 05-commesse).
- 04/12/2026 — Presenze: solo le ore lavorate nel giorno, senza orari di entrata e uscita.
- 04/12/2026 — Una persona può lavorare su due cantieri nello stesso giorno: una presenza per ciascun cantiere.
- 04/12/2026 — Ogni ragazzo registra la propria presenza; il caposquadra può registrarla anche per chi non ha il telefono.
- 04/12/2026 — Raggio di vicinanza: 300 m di default, modificabile per ogni cantiere.
- 04/12/2026 — Telefoni personali dei ragazzi.
- 04/12/2026 — Verifica con il consulente del lavoro: non serve (decisione del titolare). Restano le misure del punto 4.3.
- 04/12/2026 — Foto visibili solo a ufficio e amministratore, divise in prima / durante / dopo.
- 04/12/2026 — I materiali usati non si registrano; resta la segnalazione di materiale mancante. Nessun evento `cantieri.materiale_registrato`.
- 04/12/2026 — Mezzi e attrezzature non servono.
- 04/12/2026 — Evento verso Commesse: `cantieri.ore_registrate` (nome concordato con la specifica 05).

## 9. Domande aperte

Nessuna. Specifica approvata il 04/12/2026.
