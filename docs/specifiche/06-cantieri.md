# Modulo Cantieri — Specifica

> Stato: APPROVATA (04/12/2026, scontrini aggiunti e approvati il 05/12/2026, schermate del gestionale e ore dal telefono approvate il 26/12/2026)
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
7. Scontrini da foto, letti in automatico e registrati come costi della commessa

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
| cantieri.scontrini | `sco` | `can_sco_` (approvato il 05/12/2026) |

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
| `can_can_posa_pronta_il` | timestamptz | (31/12/2026) lavoro pronto: bozza della richiesta del giorno di montaggio preparata |
| `can_can_posa_giorni_proposti` | jsonb | i due giorni proposti al cliente: `[{giorno, can_squ_id}]` |
| `can_can_posa_chiesta_il` | timestamptz | richiesta inviata al cliente (con l'ok dell'ufficio) |
| `can_can_posa_promemoria_il` | timestamptz | promemoria inviato (uno solo) |
| `can_can_posa_risposta` | testo | `AAAA-MM-GG` giorno scelto, `altro` altro giorno, `da_leggere` risposta da leggere in Anagrafiche |
| `can_can_posa_risposta_il` | timestamptz | |
| `can_can_posa_confermata_il` | timestamptz | giorno confermato, uscita creata e conferma inviata |
| `can_can_posa_can_pia_id` | uuid | l'uscita creata alla conferma |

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
| `can_pia_note` | testo | **DEPRECATA dal 26/12/2026**: nelle uscite resta solo la nota in evidenza |
| `can_pia_tecnici_cor_ute_id` | uuid[] | tecnici singoli dell'uscita (in più alla squadra, o senza squadra) — 26/12/2026 |
| `can_pia_nota_evidenza` | testo | cosa portare o cosa ritirare; sempre in evidenza (giallo) — 26/12/2026 |
| `can_pia_ora_inizio` | ora | di base 08:00 — 26/12/2026 |
| `can_pia_ora_fine` | ora | di base 17:00 — 26/12/2026 |
| `can_pia_cor_cal_id` | uuid | appuntamento del Calendario del Core (modulo "cantieri") — 26/12/2026 |
| `can_pia_annullata_il` | timestamptz | uscita tolta (non si cancella) — 26/12/2026 |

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
| `can_prs_nota_fatta_il` | timestamptz | la nota del tecnico è stata chiusa con "Fatta" — 26/12/2026 |
| `can_prs_nota_fatta_da` | uuid | chi l'ha chiusa — 26/12/2026 |
| `can_prs_cor_cal_id` | uuid | appuntamento creato dalla nota — 26/12/2026 |
| `can_prs_com_man_id` | uuid | voce di "cosa manca" della commessa creata dalla nota — 26/12/2026 |
| `can_prs_non_lavorato` | booleano | il tecnico ha dichiarato "Non ho lavorato" — 26/12/2026 |
| `can_prs_motivo_non_lavorato` | testo | ferie / malattia / programma_cambiato / altro — 26/12/2026 |

### cantieri.lavori_manuali — prefisso `can_lma_` (26/12/2026)
Lavoro non in elenco cantieri, scritto dal tecnico dal telefono. L'id lo genera il telefono.
| Colonna | Tipo | Note |
|---|---|---|
| `can_lma_id` | uuid | chiave primaria, generata dal telefono |
| `can_lma_cor_ute_id` | uuid | tecnico |
| `can_lma_data` | data | |
| `can_lma_ore` | numerico | a passi di mezz'ora |
| `can_lma_cliente`, `can_lma_luogo`, `can_lma_descrizione`, `can_lma_note` | testo | scritti dal tecnico |
| `can_lma_stato` | testo | da_collegare / collegato / a_se / scartato |
| `can_lma_motivo_scarto` | testo | |
| `can_lma_can_prs_id` | uuid | presenza creata quando l'ufficio lo collega a un cantiere |
| `can_lma_nota_fatta_il`, `can_lma_nota_fatta_da`, `can_lma_cor_cal_id`, `can_lma_com_man_id` | | come per le presenze |

### cantieri.foto_da_collegare — prefisso `can_fdc_` (26/12/2026)
Foto e video salvati con "Più tardi". Colonne: `can_fdc_id`, `can_fdc_cor_doc_id` (file in core.documenti), `can_fdc_cor_ute_id`, `can_fdc_scattata_il`, `can_fdc_lat`, `can_fdc_lng`, `can_fdc_tipo` (foto/video), `can_fdc_stato` (da_collegare/collegata/scartata), `can_fdc_can_can_id`, `can_fdc_ana_sog_id`, `can_fdc_collegata_il` e le 4 colonne standard.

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

### cantieri.scontrini — prefisso `can_sco_`
Uno scontrino o una ricevuta di spesa fatta per un cantiere. L'id viene generato dall'app (invio ripetuto senza doppioni). Gli importi sono in euro.
| Colonna | Tipo | Note |
|---|---|---|
| `can_sco_id` | uuid | chiave primaria, generata dall'app |
| `can_sco_can_can_id` | uuid | cantiere |
| `can_sco_com_com_id` | uuid | commessa, ricavata dal cantiere al caricamento |
| `can_sco_cor_ute_id` | uuid | chi l'ha caricato |
| `can_sco_cor_doc_id` | uuid | foto dello scontrino in `core.documenti` (l'originale non si tocca mai) |
| `can_sco_caricato_il` | timestamptz | momento reale del caricamento sul telefono |
| `can_sco_stato` | testo | da_leggere / da_controllare / confermato / scartato |
| `can_sco_data` | data | data dello scontrino |
| `can_sco_fornitore` | testo | nome del negozio o fornitore |
| `can_sco_fornitore_partita_iva` | testo | |
| `can_sco_fornitore_ana_sog_id` | uuid | fornitore in Anagrafiche, se trovato dalla partita IVA; facoltativo |
| `can_sco_numero` | testo | numero del documento |
| `can_sco_totale` | numerico | totale pagato, IVA compresa |
| `can_sco_imponibile` | numerico | importo senza IVA: è il costo che va in commessa |
| `can_sco_iva` | numerico | |
| `can_sco_pagamento` | testo | contanti / carta / altro |
| `can_sco_descrizione` | testo | cosa è stato comprato, in breve |
| `can_sco_categoria` | testo | materiali / trasporti / noleggi / altro (stesse categorie dei costi di Commesse; il carburante è "trasporti") |
| `can_sco_lettura` | jsonb | campi restituiti dalla lettura automatica, così come sono arrivati |
| `can_sco_lettura_affidabilita` | testo | alta / media / bassa, dichiarata dal modello |
| `can_sco_letto_il` | timestamptz | |
| `can_sco_esito_lettura` | testo | sicura / da_controllare / non_riuscita / non_disponibile |
| `can_sco_motivi_controllo` | testo[] | perché va controllato (es. "totale non torna", "data mancante") |
| `can_sco_confermato_il` | timestamptz | |
| `can_sco_confermato_da_cor_ute_id` | uuid | vuoto se confermato in automatico |
| `can_sco_note` | testo | |

## 4. Schermate e funzionamento

### 4.1 Gestionale (ufficio)
- **Elenco cantieri** con filtri per stato, comune, squadra; mappa con i cantieri aperti.
- **Nuovo cantiere:** si sceglie la commessa tra quelle aperte (`commesse.service.elenco_commesse_aperte()`); una commessa ha un solo cantiere.
- **Scheda cantiere:** dati, posizione sulla mappa (si può spostare il segnaposto a mano), commessa e cliente collegati (letti tramite i `service`), squadre pianificate, presenze, diario con foto.
- **Posizione:** proposta automaticamente dall'indirizzo (geocodifica tramite Integrazioni) e da confermare a mano sulla mappa. Senza posizione confermata un cantiere non può passare ad "aperto".
- **Squadre e pianificazione:** calendario settimanale squadre × cantieri.
- **Presenze:** riepilogo delle ore per persona/cantiere/periodo, conferma o correzione da parte dell'ufficio (ogni correzione finisce in `core.audit`), esportazione. Alla conferma parte l'evento `cantieri.ore_registrate` verso Commesse.
- **Foto:** visibili solo a ufficio e amministratore, divise in prima / durante / dopo.
- **Scontrini da controllare:** elenco degli scontrini con stato `da_controllare`, con la foto accanto ai campi letti e i motivi del controllo. L'ufficio corregge i campi e conferma, oppure scarta (cancellazione logica). Ogni correzione finisce in `core.audit`.

### 4.1-bis Schermate approvate il 26/12/2026
Proposta e anteprime: `/mnt/project-files/cantieri/proposta-schermate-cantieri.md`.
- **Elenco cantieri** con ricerca generale (cantieri, clienti, indirizzi, tecnici, note, lavori non in elenco), tasti in alto, "Apri in Maps" (Google Maps, strada fino al cantiere).
- **Scheda cantiere** con ricerca interna, mappa OpenStreetMap con segnaposto da spostare, schede Dati e mappa / Presenze / Pianificazione / Foto e diario / Scontrini / Documenti / Note da fare. "Foto e diario" la vedono ufficio e amministratore; **il cliente non vede mai foto e video** (Mattia, 26/12/2026): niente PDF, email, WhatsApp né link.
- **Squadre e pianificazione**: griglia squadre × giorni e, con un tasto, vista Calendario (Mese / Settimana / Giorno). Finestra Pianifica: squadra o tecnici singoli, giorni scelti su due mesi a vista (come Booking), ora inizio/fine, nota in evidenza. Le ore qui non si scrivono.
- **Calendario**: ogni uscita è un appuntamento del Calendario del Core a nome dei tecnici, con indirizzo, nota in evidenza e link Google Maps; spostarla o toglierla cambia anche il Calendario. Dal Calendario il tasto "Uscita in cantiere" apre la stessa finestra (inserti del Core). Gli appuntamenti di cantiere si cambiano solo da Cantieri.
- **Presenze**: ricerca e filtri, l'ufficio aggiunge ore anche nel passato e corregge anche ore già confermate (alla commessa va solo la differenza, motivo nello storico), conferma di più righe, esportazione CSV, giorni mancanti, lavori da collegare.
- **Riepilogo ore**: periodo dal 10 al 9 del mese dopo, si apre sull'ultimo periodo chiuso; ore per tecnico e per cantiere, lavori a sé, giorni non lavorati, totali.
- **Scontrini da controllare**, anche caricati dall'ufficio.
- **Documenti** del cantiere = documenti della commessa (nessuna copia): carica, collega dalla scheda del cliente, spunta "Visibile ai tecnici". I tecnici vedono sempre i disegni, mai fatture, ordini e accettazione del cliente (regola in Commesse).
- **Note da fare**: ogni nota di un tecnico (Le mie ore, lavoro non in elenco) resta in evidenza finché l'ufficio preme **Fatta**. "Crea appuntamento" e "Aggiungi a cosa manca" aiutano ma non la chiudono.
- **Telefono del tecnico** (dal browser, ruolo Cantiere, prima della PWA): "Le mie ore" con l'uscita di oggi già scelta, nota in evidenza, Apri in Maps, ore con − e + a passi di mezz'ora, note; "Lavoro non in elenco"; "Vedi lavoro" (preventivo firmato senza prezzi, tramite Commesse → Preventivi); disegni visibili; promemoria a ogni accesso per i giorni pianificati senza ore (lun-ven, escluso oggi, ultimi 60 giorni) con "Inserisci ore" o "Non ho lavorato" e motivo.

### 4.1-ter Foto e video (26/12/2026, "Poi procedi con tutto")
- Pagina **Foto e video** per ufficio e amministratore, fatta per il telefono: Scatta, Video, Galleria (più file insieme).
- Al tocco di Scatta o Video il telefono legge la posizione e propone i cantieri aperti entro il loro raggio, dal più vicino; con un solo cantiere è già scelto. Per le foto dalla galleria si prova la posizione scritta nella foto. La vicinanza si calcola sul telefono: al server arriva solo il cantiere o il cliente scelto.
- Foto di cantiere: nel diario, con la fase prima/durante/dopo. Senza cantiere: si cerca il cliente e la foto va nella sua scheda.
- I tecnici hanno "Aggiungi foto" nel cantiere del giorno, senza lettura della posizione.
- Video: limite di 50 MB come per tutti i file (scelta del coordinatore, cambiabile con `CRM_MAX_FILE_MB`).
- **Il cliente non vede mai foto e video**: né nel PDF, né in email o WhatsApp, né con un link.
- **Più tardi**: senza cantiere né cliente, la foto va in "Foto da collegare" con data e luogo (solo ufficio e amministratore; dei tecnici il luogo non si salva mai). L'ufficio la collega a un cantiere o a un cliente senza copie, oppure la scarta (scarto logico).
- Rimandato: "cliente vicino" (servono le coordinate degli indirizzi, da scegliere il servizio).

### 4.1-quater Vista da telefono (29/12/2026)
Sotto i 768 px (specifica 09, §4.5); da computer non cambia niente.
- **Commesse:** in alto i pulsanti di Pianificazione, Ore, Foto e video, Squadre, Scontrini e Da fare; sotto una scheda per commessa con "Apri in Maps".
- **Commessa:** in alto numero e "Maps", gli altri pulsanti con ⋯. Nel Riepilogo indirizzo, accesso e mappa si aprono con un pulsante.
- **Pianificazione:** una settimana, un giorno sotto l'altro, con le uscite e le squadre libere. Un'uscita si sposta aprendola: trascinare e copiare restano da computer.
- **Ore e Scontrini:** una scheda per riga. Le ore si confermano una alla volta; la conferma di più righe insieme resta da computer.

### 4.1-quinquies Giorno di montaggio (31/12/2026, tunnel privati tappa 5)
Mattia: "Procedi con tutto e pubblica" sulla proposta del tunnel di vendita; il montaggio "sempre come bozza, la inviamo solo con nostro ok".
- **Lavoro pronto:** nella commessa l'ufficio preme "Lavoro pronto" (Commesse segna `com_com_pronta_il` e pubblica `commesse.commessa_pronta`).
- **Bozza:** Cantieri cerca i primi due giorni lavorativi (lun-ven, da domani) in cui almeno una squadra attiva non ha uscite e nessun suo membro è pianificato. Prepara il messaggio e lo lascia in bozza nella commessa: l'ufficio può cambiare giorni, squadra e testo. **Nessun messaggio parte senza un clic dell'ufficio**: richiesta, promemoria e conferma.
- **Solo privati:** tipo Privato, senza partita IVA né ragione sociale. Se i dati non tornano compare "Controlla il tipo di cliente"; per le aziende non si prepara nulla e il giorno si fissa come prima. Il layout Azienda del preventivo non si controlla: Cantieri non può leggere Preventivi (CLAUDE.md, 4.5).
- **Invio:** WhatsApp al cellulare del cliente. Entro 24 ore dal suo ultimo messaggio parte il testo; dopo, il modello Meta (`richiesta_giorno_montaggio`, `promemoria_giorno_montaggio`, `conferma_giorno_montaggio`), finché Meta non lo approva l'invio fuori finestra non arriva. Senza cellulare si usa l'email, attiva con la tappa 4.
- **Risposta:** se il cliente scrive esattamente uno dei due giorni o "Altro giorno" (i pulsanti, quando Integrazioni li gestirà), la scelta si registra da sola; ogni altra risposta compare come "Il cliente ha risposto: leggi la conversazione", e l'ufficio segna la scelta con un clic.
- **Promemoria:** dopo due giorni lavorativi senza risposta compare la bozza del promemoria (uno solo); dopo altri due giorni la commessa è "In attesa del cliente".
- **Altro giorno:** l'ufficio sceglie altri due giorni tra quelli liberi e invia di nuovo.
- **Conferma:** l'ufficio sceglie squadra e orari e preme "Conferma e avvisa": nasce l'uscita in Pianificazione (e nel Calendario) e parte la conferma con giorno, ora e indirizzo.
- **Pianificazione:** in alto "Giorni di montaggio da gestire" elenca le commesse che aspettano un clic dell'ufficio.
- Testi: quelli della proposta, firmati "Lo staff di Tomellini Corporation", con il Lei, senza telefonate promesse.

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
- **Scontrino:** pulsante "Scontrino": il ragazzo scatta la foto; il cantiere è proposto per vicinanza come per "Sono arrivato" (o scelto a mano) e la commessa si ricava dal cantiere. Non deve compilare nulla.
- **Senza rete:** presenze, note, foto e scontrini vengono salvate sul telefono e inviate appena torna la connessione; un'icona mostra quante cose sono in attesa.
- L'app usa solo gli endpoint di questo modulo (`/api/cantieri/app/...`).

### 4.3 Privacy (Statuto dei lavoratori e GDPR)
- Nessun tracciamento continuo né in background: la posizione si legge solo al tocco su "Sono arrivato".
- Le coordinate del telefono non escono dal telefono; sul server si salva solo il cantiere scelto e la distanza in metri.
- Informativa ai dipendenti mostrata al primo accesso.

### 4.4 Scontrini: lettura automatica
1. Il telefono invia la foto; il server la salva in `core.documenti` (modulo `cantieri`) e crea lo scontrino con stato `da_leggere`. L'app riceve subito la risposta: la lettura avviene dopo, in sottofondo.
2. La foto viene letta dal modello IA tramite `core.modello_ia` (Integrazioni la implementa con Claude, che legge direttamente le immagini). Il modulo chiede: data, fornitore, partita IVA, numero, totale, imponibile, IVA, pagamento, descrizione, categoria e affidabilità della lettura, con uno schema JSON fisso.
3. **Lettura sicura** (lo scontrino si conferma da solo, `can_sco_esito_lettura = sicura`) solo se valgono tutte queste condizioni:
   - data, totale, imponibile e IVA sono stati letti;
   - imponibile + IVA = totale, con una differenza massima di 2 centesimi;
   - la data non è nel futuro e non è più vecchia di 60 giorni;
   - l'affidabilità dichiarata dal modello è "alta";
   - non esiste già uno scontrino non scartato con stessa partita IVA del fornitore, stesso numero e stessa data.
4. Se anche una condizione manca, lo stato diventa `da_controllare` con l'elenco dei motivi.
5. Se la lettura non riesce, o il servizio non è disponibile, lo stato diventa `da_controllare` (`non_riuscita` / `non_disponibile`): l'ufficio compila i campi a mano. La foto resta sempre.
6. Alla conferma (automatica o dell'ufficio) parte l'evento `cantieri.scontrino_registrato` verso Commesse con l'**imponibile** come costo.
7. Se uno scontrino confermato viene poi corretto o scartato, parte un nuovo evento con un nuovo id e la differenza di imponibile (negativa se scartato).

## 5. Cosa NON fa questo modulo

- Non calcola costi e ricavi: comunica ore e scontrini confermati a Commesse tramite eventi.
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
- `scontrini_di_commessa(com_com_id)` — scontrini confermati, con imponibile e foto

## 7. Eventi pubblicati e ascoltati

**Pubblicati**
- `cantieri.cantiere_creato`, `cantieri.cantiere_aperto`, `cantieri.cantiere_chiuso`
- `cantieri.ore_registrate` — pubblicato quando l'ufficio conferma una presenza; dati: id univoco dell'evento, `com_com_id`, `can_can_id`, data, ore, persona (`cor_ute_id`). Commesse lo usa per il costo della manodopera (salva l'id in `com_cos_id_esterno` per evitare doppioni). Se una presenza confermata viene poi corretta, parte un nuovo evento con un nuovo id e la differenza di ore.
- `cantieri.scontrino_registrato` — pubblicato quando uno scontrino è confermato (in automatico o dall'ufficio); dati: id univoco dell'evento, `can_sco_id`, `com_com_id`, `can_can_id`, data, categoria, descrizione, fornitore, partita IVA del fornitore, `fornitore_ana_sog_id`, imponibile, `cor_doc_id` della foto. Commesse lo registra come costo (id in `com_cos_id_esterno`, foto in `com_cos_cor_doc_id`). Correzioni e scarti successivi: nuovo evento con nuovo id e la differenza di imponibile.
- `cantieri.scontrino_caricato` — uso interno del modulo: avvia la lettura in sottofondo.
- `cantieri.problema_segnalato`
- `cantieri.fine_lavori_segnalata`
- `cantieri.foto_salvata` (26/12/2026) — per ogni foto o video del diario e di "Foto e video": `documento_id`, `tipo` (foto/video), `soggetto_id`, `cantiere_id` (vuoto senza cantiere), `codice`, `com_com_id`, `preventivo_id` (dalla commessa), `fase`, `scattata_il`, `cor_ute_id`. Anagrafiche e Preventivi collegano lo stesso file, senza copie.

**Ascoltati**
- `commesse.commessa_creata` — propone all'ufficio di creare il cantiere (non lo crea da solo)
- `commesse.commessa_chiusa` — avvisa se ci sono cantieri ancora aperti
- `commesse.commessa_pronta` (31/12/2026) — `{com_com_id, ana_sog_id, pronta_il}`: prepara la bozza della richiesta del giorno di montaggio (§4.1-quinquies)
- `anagrafiche.contatto_registrato` (31/12/2026) — messaggio del cliente in arrivo: registra la risposta alla richiesta del giorno
- `cantieri.scontrino_caricato` — lettura automatica dello scontrino

**Usati da altri moduli**
- `commesse.service.elenco_commesse_aperte()` — per scegliere la commessa del nuovo cantiere
- `core.modello_ia.genera_json_da_immagine(...)` — lettura dello scontrino (funzione nuova, richiesta al Core il 05/12/2026)
- `anagrafiche.service.cerca_soggetti(...)` con la partita IVA letta — per collegare il fornitore (solo se la partita IVA coincide esattamente)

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
- 05/12/2026 — Scontrini da foto con lettura automatica (OCR tramite il modello IA). Il ragazzo indica solo il cantiere; la commessa si ricava dal cantiere.
- 05/12/2026 — Lo scontrino diventa costo della commessa in automatico se la lettura è sicura (criteri al punto 4.4); altrimenti lo controlla l'ufficio.
- 05/12/2026 — In commessa va l'imponibile, senza IVA. Totale e IVA si salvano comunque.
- 26/12/2026 — Le ore le inseriscono i tecnici dal telefono; l'ufficio può inserirle anche nel passato e correggerle.
- 26/12/2026 — Ore solo a passi di mezz'ora (controllo anche nel backend).
- 26/12/2026 — Nelle uscite solo la nota in evidenza (`can_pia_note` DEPRECATA).
- 26/12/2026 — Lavori non in elenco: l'ufficio li collega a un cantiere (costo in commessa) o li lascia a sé (nessuna commessa) o li scarta.
- 26/12/2026 — Note dei tecnici sempre "da fare" finché l'ufficio non preme Fatta.
- 26/12/2026 — Riepilogo ore dal 10 al 9 del mese dopo.
- 26/12/2026 — "Foto e diario" visibile a ufficio e amministratore; foto e video non arrivano mai al cliente (né PDF, né email o WhatsApp, né link).
- 26/12/2026 — I tecnici vedono solo l'indirizzo del cantiere, non gli altri indirizzi del cliente: anche in "Vedi lavoro" e nel suo PDF (Cantieri passa l'indirizzo del cantiere a Commesse).
- 26/12/2026 — `cantiere_aperto` e `cantiere_chiuso` portano anche cliente, codice, indirizzo e data: Anagrafiche li mostra nella cronologia del cliente.
- 26/12/2026 — Posizione dei cantieri: niente geocodifica (Integrazioni non la offre ancora); coordinate dall'indirizzo del cliente se presenti, altrimenti clic sulla mappa.
- 28/12/2026 — "Commesse" unica (Mattia, "Ok procedi" sulle anteprime in /mnt/project-files/cantieri/commesse-unite/):
  - Il cantiere si apre da solo, "pianificato", quando nasce la commessa: Cantieri ascolta `commesse.commessa_creata`, una volta sola per commessa. L'indirizzo è quello dei lavori della commessa; se manca, si usa quello del cliente (prima la residenza, poi la sede operativa, poi gli altri). Il tasto "Nuovo cantiere" non c'è più. Per le commesse nate prima di questa modifica c'è "Apri cantiere" (`POST /commesse/{id}/apri-cantiere`).
  - Nel gestionale si mostra solo il numero della commessa. `can_can_codice` resta nel database e negli eventi.
  - Una sola voce di menu, "Commesse" (`/commesse`). Il tecnico la vede come "Le mie ore". I vecchi link `/cantieri/...` portano a `/commesse/...`.
  - La pagina della commessa ha le schede Riepilogo (dati della commessa, cosa manca, cantiere e mappa), Pianificazione, Ore, Scontrini, Documenti e disegni, Foto e diario, Note da fare ed Economia. L'Economia legge le API di Commesse; i tecnici non la vedono.
- 29/12/2026 — Pianificazione con squadre e tecnici a sinistra (Mattia, "Sì, tutto" sulla bozza in /mnt/project-files/cantieri/squadre-calendario/). Tutte le squadre attive e i tecnici fuori squadra hanno una riga anche senza lavori, con "libero" nei giorni feriali vuoti. Ogni riga ha un colore calmo, mai rosso. Ufficio e Amministratore spostano un'uscita trascinandola su un altro giorno (la durata resta la stessa) o su un'altra riga (cambia la squadra o il tecnico). Il Calendario si aggiorna come per ogni modifica. Nel Calendario la stessa griglia è la vista "Squadre" (inserto `Viste`). Gli appuntamenti normali sono in grigio: quelli di un tecnico vanno sulla riga della sua squadra, con il suo nome; quelli di ufficio e agenti vanno nella sezione "Ufficio e agenti", con una riga per persona solo se ha appuntamenti; quelli senza persona vanno nella riga "Altri". Il ruolo Cantiere non ha la vista Squadre e continua a vedere solo le uscite.
- 29/12/2026 — Trascina e copia-incolla (Mattia, "Sì, così"). Ufficio e Amministratore spostano un'uscita trascinandola, nella Pianificazione (Squadre e Calendario) e nel Calendario. Con Ctrl premuto, o con Ctrl+C e Ctrl+V, oppure con ⧉ e «Incolla», la copiano. La copia è un'uscita nuova: porta cantiere, squadra o tecnici, orari e nota; ore, foto e presenze no. I tecnici non spostano e non copiano nulla.
- 31/12/2026 — Giorno di montaggio dopo "Lavoro pronto", solo per i privati e sempre con l'ok dell'ufficio (§4.1-quinquies). Migrazione 0005, solo colonne nuove su `cantieri.cantieri`.
- 29/12/2026 — Vista da telefono di Commesse, commessa, Pianificazione, Ore e Scontrini (Mattia, approvata sulle anteprime). Vedi §4.1-quater.

## 9. Domande aperte

Nessuna. Specifica approvata il 04/12/2026; scontrini approvati il 05/12/2026.
