# Modulo Commesse — Specifica

> Stato: APPROVATA (04/12/2026)
> Codice modulo: `com` · Schema Postgres: `commesse`
> Regole del modulo: `backend/app/modules/commesse/CLAUDE.md`
> Dipende da: `core`, `anagrafiche`, `preventivi`

## 1. Scopo

Gestire ogni lavoro confermato dal cliente, dalla firma del preventivo alla chiusura: stato del lavoro e cose che mancano per finirlo, costi e ricavi, margine reale confrontato con l'importo firmato, documenti della commessa.

## 2. Sottosezioni

1. Elenco commesse (filtri per stato, cliente, responsabile, periodo)
2. Scheda commessa: dati generali, cose da finire, economia, documenti
3. Cose da finire (segnalate dal cliente per telefono, email o WhatsApp)
4. Costi (manodopera dai cantieri, materiali e altri costi)
5. Ricavi (contratto e varianti)
6. Riepilogo economico
7. Documenti di commessa

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.
Importi in euro, al netto dell'IVA, tipo `numeric(12,2)`.

Nuovi codici tabella da aggiungere al registro di CLAUDE.md (previa approvazione):

| Schema.tabella | Codice | Prefisso colonne |
|---|---|---|
| commesse.commesse | `com` | `com_com_` |
| commesse.mancanze | `man` | `com_man_` |
| commesse.costi | `cos` | `com_cos_` |
| commesse.ricavi | `ric` | `com_ric_` |
| commesse.documenti | `doc` | `com_doc_` |
| commesse.impostazioni | `imp` | `com_imp_` |

### commesse.commesse — prefisso `com_com_`
| Colonna | Tipo | Note |
|---|---|---|
| `com_com_id` | uuid | chiave primaria |
| `com_com_numero` | testo | `anno/progressivo`, es. `2026/001`, riparte ogni anno, unico |
| `com_com_titolo` | testo | descrizione breve del lavoro |
| `com_com_ana_sog_id` | uuid | cliente (Anagrafiche), senza foreign key |
| `com_com_ana_ind_id` | uuid | indirizzo del lavoro (Anagrafiche), facoltativo |
| `com_com_pre_pre_id` | uuid | preventivo di origine (Preventivi), unico: una commessa per preventivo |
| `com_com_pre_ver_id` | uuid | versione firmata del preventivo (Preventivi) |
| `com_com_metodo_accettazione` | testo | codice WhatsApp / email del cliente / PDF firmato, copiato dall'evento |
| `com_com_responsabile_cor_ute_id` | uuid | responsabile interno (core.utenti) |
| `com_com_stato` | testo | aperta / da_finire / chiusa / archiviata |
| `com_com_data_accettazione` | date | data di accettazione del preventivo |
| `com_com_data_chiusura` | date | |
| `com_com_importo_contratto` | numerico | totale imponibile della versione firmata, copiato alla creazione |
| `com_com_tariffa_officina` | numerico | eccezione per questa commessa, vuota = valore delle impostazioni; solo Amministratore |
| `com_com_tariffa_cantiere` | numerico | come sopra |
| `com_com_perc_costi_generali` | numerico | come sopra |
| `com_com_perc_utile_target` | numerico | come sopra |
| `com_com_note` | testo | |
| `com_com_pronta_il` | timestamptz | quando l'ufficio ha segnato "Lavoro pronto" (aggiunta 31/12/2026) |
| `com_com_pronta_da` | uuid | utente che l'ha segnato (aggiunta 31/12/2026) |

### commesse.mancanze — prefisso `com_man_`
Le cose che mancano per finire il lavoro, di solito segnalate dal cliente.
| Colonna | Tipo | Note |
|---|---|---|
| `com_man_id` | uuid | chiave primaria |
| `com_man_com_com_id` | uuid | commessa |
| `com_man_descrizione` | testo | cosa manca |
| `com_man_ana_con_id` | uuid | telefonata, email o WhatsApp da cui arriva la segnalazione (timeline di Anagrafiche), facoltativo |
| `com_man_stato` | testo | da_fare / fatta / annullata |
| `com_man_fatta_il` | date | |

### commesse.costi — prefisso `com_cos_`
| Colonna | Tipo | Note |
|---|---|---|
| `com_cos_id` | uuid | chiave primaria |
| `com_cos_com_com_id` | uuid | commessa |
| `com_cos_categoria` | testo | ore_officina / ore_cantiere / materiali / subappalto / trasporti / noleggi / altro |
| `com_cos_descrizione` | testo | |
| `com_cos_data` | date | data di competenza |
| `com_cos_quantita` | numerico | es. ore, pezzi, metri |
| `com_cos_unita` | testo | h, pz, m, mq… |
| `com_cos_prezzo_unitario` | numerico | salvato sulla riga: se la tariffa cambia, i costi passati restano uguali |
| `com_cos_importo` | numerico | totale della riga |
| `com_cos_fonte_prezzo` | testo | tariffa_oraria / prezzario_regionale / offerta_fornitore / manuale |
| `com_cos_riferimento_prezzo` | testo | es. "Prezzario Veneto 2026, voce …" |
| `com_cos_ana_con_id` | uuid | email del fornitore con il prezzo (timeline di Anagrafiche), facoltativo |
| `com_cos_fornitore_ana_sog_id` | uuid | fornitore (Anagrafiche), facoltativo |
| `com_cos_cor_doc_id` | uuid | documento giustificativo, facoltativo |
| `com_cos_fonte` | testo | manuale / cantieri |
| `com_cos_id_esterno` | testo | id dell'evento di origine, unico: evita doppioni dai cantieri |
| `com_cos_stato` | testo | valido / annullato (niente cancellazioni fisiche) |

### commesse.ricavi — prefisso `com_ric_`
| Colonna | Tipo | Note |
|---|---|---|
| `com_ric_id` | uuid | chiave primaria |
| `com_ric_com_com_id` | uuid | commessa |
| `com_ric_tipo` | testo | contratto / variante |
| `com_ric_descrizione` | testo | |
| `com_ric_data` | date | |
| `com_ric_importo` | numerico | imponibile |
| `com_ric_pre_pre_id` | uuid | preventivo firmato da cui nasce la riga |
| `com_ric_stato` | testo | valido / annullato |

### commesse.documenti — prefisso `com_doc_`
Collega una commessa ai suoi file, che stanno in `core.documenti`.
| Colonna | Tipo | Note |
|---|---|---|
| `com_doc_id` | uuid | chiave primaria |
| `com_doc_com_com_id` | uuid | commessa |
| `com_doc_cor_doc_id` | uuid | documento in core (foreign key ammessa verso core) |
| `com_doc_categoria` | testo | accettazione cliente / progetto / ordine fornitore / DDT / fattura / verbale / foto / altro |
| `com_doc_visibile_tecnici` | booleano | spuntato dall'ufficio: il documento si vede nell'app dei tecnici (aggiunta 26/12/2026) |

### commesse.impostazioni — prefisso `com_imp_`
Una sola riga con i parametri del modulo, modificabili dall'Amministratore.
| Colonna | Tipo | Note |
|---|---|---|
| `com_imp_id` | uuid | chiave primaria |
| `com_imp_tariffa_officina` | numerico | €/ora officina, iniziale 30,00 (35,00 fino al 25/12/2026) |
| `com_imp_tariffa_cantiere` | numerico | €/ora cantiere, iniziale 30,00 (35,00 fino al 25/12/2026) |
| `com_imp_perc_costi_generali` | numerico | % costi generali sul costo diretto, iniziale 10 |
| `com_imp_perc_utile_target` | numerico | % utile obiettivo sui costi totali, iniziale 20 |

## 4. Schermate e funzionamento

### 4.1 Nascita della commessa
- Una commessa nasce **solo** da un preventivo accettato: non si creano commesse a mano.
- Commesse ascolta `preventivi.preventivo_firmato`. L'evento porta `pre_pre_id`, `pre_ver_id`, `ana_sog_id`, `age_age_id`, metodo di accettazione, totale imponibile, totale e `cor_doc_id` del documento di accettazione.
- Alla ricezione crea la commessa in stato `aperta` e legge righe e importi con `preventivi.service.get_versione_firmata(pre_pre_id)`.
- Il cliente può accettare in tre modi (codice WhatsApp, email scritta dal cliente, PDF firmato): per Commesse è indifferente, l'evento è lo stesso.
- La creazione è idempotente: se esiste già una commessa per quel preventivo, non ne crea un'altra.
- Il documento di accettazione viene collegato alla commessa come `accettazione cliente` (stesso `cor_doc_id`, nessuna copia).
- La riga di ricavo `contratto` viene creata in automatico con il totale imponibile firmato.

### 4.2 Stati
- `aperta`: lavoro in corso.
- `da_finire`: il lavoro è quasi concluso ma mancano delle cose, elencate nelle mancanze.
- `chiusa`: lavoro finito; si può chiudere solo se non ci sono mancanze `da_fare`.
- `archiviata`: al posto della cancellazione.
- Ogni cambio di stato è registrato in `core.audit` e pubblica un evento.
- **Lavoro pronto** (31/12/2026): il pulsante "Lavoro pronto" su una commessa `aperta` o `da_finire` salva `com_com_pronta_il`/`com_com_pronta_da` e pubblica `commesse.commessa_pronta`. Gli stati non cambiano. Premerlo di nuovo non fa nulla. Cantieri ascolta l'evento e prepara la bozza per fissare il giorno di montaggio (tunnel di vendita ai privati, tappa 5).

### 4.3 Cose da finire
- Dalla scheda commessa l'ufficio aggiunge una mancanza scrivendo cosa manca e, se c'è, collega la telefonata, l'email o il WhatsApp del cliente da cui arriva la segnalazione, scegliendolo dalla timeline del cliente.
- Aggiungere una mancanza a una commessa `aperta` la porta a `da_finire`.
- Quando tutte le mancanze sono fatte, il sistema propone la chiusura; la chiusura la conferma l'ufficio.

### 4.4 Economia
- **Manodopera:** le ore che arrivano dai cantieri diventano costi `ore_cantiere` alla tariffa cantiere (30 €/ora); le ore di officina si inseriscono come `ore_officina` alla tariffa officina (30 €/ora).
- **Parametri economici:** tariffe officina e cantiere, % costi generali (10% del costo diretto) e % utile obiettivo (20% sui costi totali) stanno nelle impostazioni. Per una singola commessa l'Amministratore può impostare valori diversi; se vuoti valgono quelli generali.
- **Controllo economico IA:** l'agente di controllo economico (modulo Agenti IA, spec 08 §4.2) stima costi e utile e li confronta con l'obiettivo. Commesse non fa questi calcoli: gli fornisce solo parametri e dati tramite `service.py`.
- **Scontrini dai cantieri:** ogni scontrino confermato in Cantieri diventa un costo con la sua categoria (materiali, trasporti, noleggi, altro), importo = imponibile senza IVA, foto dello scontrino come giustificativo (`com_cos_cor_doc_id`), fonte `cantieri`. Una correzione o uno scarto arriva come nuovo evento con la differenza di imponibile (negativa se scartato).
- **Materiali e altri costi:** inseriti dall'ufficio, indicando da dove viene il prezzo: prezzario regionale (con anno e voce) oppure offerta di un fornitore (collegando l'email del fornitore dalla timeline).
- **Varianti:** una variante è un nuovo preventivo firmato dal cliente, collegato al preventivo originale. Quando arriva firmato, Commesse non apre una nuova commessa ma aggiunge una riga di ricavo `variante` a quella esistente (richiede il collegamento in Preventivi, vedi sezione 8).
- **Riepilogo:** ricavi (contratto + varianti), costi per categoria, margine reale in euro e in percentuale.
- Una riga sbagliata non si cancella: si segna `annullato`.
- Acconti, SAL e saldo non sono gestiti per ora.

### 4.5 Documenti
- Caricamento tramite `core.documenti` (percorso `/data/documenti/commesse/...`).
- Elenco filtrabile per categoria.
- **Documenti per i tecnici** (26/12/2026): i tecnici vedono sempre i `progetto` (disegni) e gli altri documenti solo se spuntati `com_doc_visibile_tecnici`. Mai `fattura`, `ordine_fornitore` e `accettazione_cliente` (contiene il preventivo con i prezzi): per queste categorie la spunta non si può mettere. Il controllo sta nel server.
- **Foto del preventivo** (26/12/2026): quando nasce la commessa o arriva una variante firmata, le foto e i video del preventivo firmato (`preventivi.service.foto_preventivo`) si collegano alla commessa come `foto`, senza copia e senza doppioni.
- **Scheda lavoro** (26/12/2026): Commesse inoltra a Preventivi la richiesta della scheda senza prezzi della versione firmata della commessa (`com_com_pre_ver_id`), per il tasto "Vedi lavoro" di Cantieri.

### 4.6 Permessi
- Amministratore, Ufficio e Agente vedono tutto, economia compresa, e possono modificare.
- Solo l'Amministratore cambia tariffe e percentuali, generali o della singola commessa.
- Cantiere: nessun accesso al modulo (le ore le registra dall'app di Cantieri).

## 5. Cosa NON fa questo modulo

- Non modifica il preventivo: lo legge da `preventivi.service` (`get_versione_firmata`, `get_preventivo`, `get_versione`).
- Non gestisce squadre, presenze e app ragazzi: lo fa Cantieri, che manda a Commesse ore e materiali tramite eventi. Una commessa ha un solo cantiere.
- Non modifica i dati del cliente e la timeline: li legge da `anagrafiche.service`.
- Non calcola le provvigioni degli agenti.
- Non gestisce fatture, acconti e incassi.
- Non tiene un archivio dei prezzari: il prezzo si inserisce con il suo riferimento.

## 6. Funzioni pubbliche (service.py)

- `get_commessa(id)`, `cerca_commesse(filtri)`
- `elenco_commesse_aperte()` — usata da Cantieri per collegare il cantiere alla commessa (stati `aperta` e `da_finire`)
- `crea_da_preventivo(pre_pre_id)` — idempotente
- `registra_costo(dati)` — idempotente su `com_cos_id_esterno`
- `riepilogo_economico(com_com_id)` — ricavi, costi reali per categoria, margine
- `parametri_economici(com_com_id=None)` — tariffe e percentuali in vigore per la commessa (generali se `None`)
- `segna_pronta(com_com_id)` — "Lavoro pronto" (31/12/2026)
- `documenti_per_tecnici(com_com_id)` — disegni più documenti spuntati, mai fatture, ordini e accettazione (26/12/2026)
- `imposta_visibile_tecnici(com_doc_id, visibile)` — spunta "Visibile ai tecnici" (26/12/2026)
- `scheda_lavoro(com_com_id)`, `scheda_lavoro_pdf(com_com_id)` — scheda senza prezzi della versione firmata, letta da Preventivi (26/12/2026)
- `storico_commesse_chiuse(filtri)` — commesse chiuse con importi e costi per categoria, per le medie usate nelle stime

## 7. Eventi pubblicati e ascoltati

Pubblicati:
- `commesse.commessa_creata` — con `com_com_id`, `pre_pre_id`, `pre_ver_id`, `ana_sog_id`
- `commesse.commessa_stato_cambiato`
- `commesse.commessa_chiusa`
- `commesse.commessa_pronta` — `{com_com_id, ana_sog_id, pronta_il}` (31/12/2026)

Ascoltati:
- `preventivi.preventivo_firmato`
- `cantieri.ore_registrate` (dati: `id_evento`, `com_com_id`, `can_can_id`, `can_prs_id`, data, ore, `cor_ute_id`; specifica 06)
- `cantieri.scontrino_registrato` (dati: `id_evento`, `can_sco_id`, `com_com_id`, `can_can_id`, data, categoria, descrizione, fornitore, `fornitore_partita_iva`, `fornitore_ana_sog_id`, imponibile, `cor_doc_id` della foto; specifica 06)

## 8. Richieste ad altri moduli

- **Anagrafiche (01):** una funzione per leggere la timeline di un cliente e un singolo contatto, per collegare mancanze e prezzi dei fornitori (es. `elenco_contatti(ana_sog_id, filtri)`, `get_contatto(ana_con_id)`).
- **Preventivi (04):** un campo facoltativo "variante di" sul preventivo, con il preventivo originale, incluso nell'evento `preventivo_firmato`.
- **Cantieri (06):** eventi per ore e materiali con un id univoco, e un solo cantiere per commessa.

## 9. Decisioni prese

- 04/12/2026: la commessa nasce solo da un preventivo accettato.
- 04/12/2026: numerazione `anno/progressivo` (es. `2026/001`), riparte ogni anno.
- 04/12/2026: niente fasi; stati aperta, da finire (con l'elenco di cosa manca, segnalato dal cliente per telefono, email o WhatsApp) e chiusa.
- 04/12/2026: tariffa ore officina e ore cantiere 35 €/ora ciascuna; costi generali 10% del costo diretto; utile obiettivo 20% sui costi totali. Eccezioni per commessa solo dall'Amministratore.
- 25/12/2026: tariffe officina e cantiere portate a 30 €/ora (Mattia). Migrazione 0002: impostazioni generali e tariffe personalizzate delle commesse a 30; eccezione una tantum alla regola "i costi passati non cambiano", le ore già registrate a tariffa oraria sono ricalcolate a 30 €/ora.
- 04/12/2026: prezzi dei materiali dai prezzari regionali o dalle email dei fornitori con i prezzi.
- 04/12/2026: acconti, SAL e saldo per ora non gestiti.
- 04/12/2026: varianti come nuovo preventivo firmato collegato all'originale, proposta di Claude confermata da Mattia.
- 04/12/2026: un solo cantiere per commessa.
- 04/12/2026: costi e margini visibili a tutti tranne il ruolo Cantiere.
- 04/12/2026: specifica approvata da Mattia.
- 05/12/2026: niente evento `cantieri.materiale_registrato`: i materiali usati in cantiere non si registrano (decisione della specifica 06).
- 05/12/2026: gli scontrini registrati in Cantieri entrano nei costi della commessa all'imponibile, con la foto come giustificativo (evento `cantieri.scontrino_registrato`).
- 26/12/2026: documenti visibili ai tecnici (colonna `com_doc_visibile_tecnici`, migrazione 0003) e scheda lavoro senza prezzi per Cantieri (Mattia, "Ok procedi" sulla proposta schermate Cantieri).
- 28/12/2026: "Commesse" unica nel gestionale (Mattia). Commesse e Cantieri restano due moduli con le loro tabelle, ma nelle schermate sono una sola pagina per commessa: le schermate stanno nella cartella di Cantieri, che legge le API di Commesse. La commessa nasce anche senza firma, con il metodo `conferma_ufficio` ("Trasforma in commessa" di Preventivi). Dall'evento `preventivo_firmato` si prendono anche il titolo (l'oggetto del preventivo) e l'indirizzo dei lavori (`com_com_ana_ind_id`, colonna già presente).
- 31/12/2026: pulsante "Lavoro pronto" (colonne `com_com_pronta_il`, `com_com_pronta_da`, migrazione 0004, evento `commesse.commessa_pronta`), stati invariati (Mattia, tunnel di vendita ai privati).

## 10. Domande aperte

Nessuna.
