# Modulo Configuratore — Specifica

> Stato: BOZZA (04/12/2026)
> Codice modulo: `cfg` · Schema Postgres: `configuratore`
> Regole del modulo: `backend/app/modules/configuratore/CLAUDE.md`
> Dipende da: `core`, `anagrafiche`

## 1. Scopo

Preparare l'offerta al cliente: l'operatore (o l'agente commerciale) sceglie un prodotto del catalogo Tomellini, ne compila le opzioni e le misure, e il Configuratore restituisce una **configurazione completa, controllata e prezzata**, pronta per diventare una riga del preventivo.

Un **solo motore** per tutti i prodotti. Ogni prodotto (finestra in alluminio, finestra in PVC, portoncino, tapparella, cancello…) è una **scheda di dati**: opzioni, scelte possibili, regole, distinta e prezzi. Un prodotto nuovo si aggiunge compilando una scheda, senza scrivere codice.

## 2. Sottosezioni

1. Catalogo: categorie e prodotti (dal sito: Serramenti, Facciate continue, Porte, Portoni, Speciali)
2. Opzioni e valori (aperture, vetri, colori, maniglie, accessori…)
3. Regole tecniche: compatibilità, limiti di misura, obblighi
4. Materiali e prezziario delle materie prime
5. Distinta base del prodotto (facoltativa)
6. Listini di vendita con data di validità
7. Configurazioni salvate, con versioni

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso. Codici tabella nuovi da aggiungere al registro di CLAUDE.md (previa approvazione): `cat`, `prd`, `opz`, `val`, `reg`, `mat`, `pma`, `dst`, `lis`, `prz`, `cnf`, `cri`, `cdi`.

Misure in millimetri, importi in euro con 2 decimali (tipo `numeric(12,2)`), quantità `numeric(12,3)`.

### configuratore.categorie — prefisso `cfg_cat_`
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_cat_id` | uuid | chiave primaria |
| `cfg_cat_padre_cfg_cat_id` | uuid | categoria superiore (es. Serramenti → Serramenti in alluminio), facoltativa |
| `cfg_cat_codice` | testo | unico |
| `cfg_cat_nome` | testo | |
| `cfg_cat_ordine` | intero | |
| `cfg_cat_stato` | testo | attiva / archiviata |

### configuratore.prodotti — prefisso `cfg_prd_`
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_prd_id` | uuid | chiave primaria |
| `cfg_prd_cfg_cat_id` | uuid | categoria |
| `cfg_prd_codice` | testo | unico |
| `cfg_prd_nome` | testo | es. "Finestra alluminio Standard" |
| `cfg_prd_descrizione` | testo | testo base per la riga del preventivo |
| `cfg_prd_materiale` | testo | alluminio, acciaio, legno, PVC… |
| `cfg_prd_sistema` | testo | sistema di profilo, es. "EBE 85" |
| `cfg_prd_unita_misura` | testo | pz / mq / ml |
| `cfg_prd_larghezza_min_mm` | intero | |
| `cfg_prd_larghezza_max_mm` | intero | oltre → "richiede revisione dell'ufficio tecnico" |
| `cfg_prd_altezza_min_mm` | intero | |
| `cfg_prd_altezza_max_mm` | intero | |
| `cfg_prd_peso_anta_max_kg` | numerico | |
| `cfg_prd_cor_doc_id` | uuid | immagine del prodotto (core.documenti) |
| `cfg_prd_stato` | testo | bozza / attivo / archiviato |

### configuratore.opzioni — prefisso `cfg_opz_`
Le caratteristiche da scegliere per un prodotto.
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_opz_id` | uuid | chiave primaria |
| `cfg_opz_cfg_prd_id` | uuid | prodotto |
| `cfg_opz_codice` | testo | unico nel prodotto, usato nelle regole (es. `APERTURA`) |
| `cfg_opz_nome` | testo | es. "Tipo di apertura" |
| `cfg_opz_tipo` | testo | scelta_singola / scelta_multipla / numero / testo |
| `cfg_opz_obbligatoria` | booleano | |
| `cfg_opz_predefinito_cfg_val_id` | uuid | valore proposto, facoltativo |
| `cfg_opz_ordine` | intero | ordine nella schermata |
| `cfg_opz_stato` | testo | attiva / archiviata |

### configuratore.valori — prefisso `cfg_val_`
Le scelte possibili di ogni opzione.
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_val_id` | uuid | chiave primaria |
| `cfg_val_cfg_opz_id` | uuid | opzione |
| `cfg_val_codice` | testo | es. `ANTA_RIBALTA` |
| `cfg_val_nome` | testo | es. "Anta-ribalta" |
| `cfg_val_cor_doc_id` | uuid | immagine o schema, facoltativo |
| `cfg_val_ordine` | intero | |
| `cfg_val_stato` | testo | attivo / archiviato |

### configuratore.regole — prefisso `cfg_reg_`
Regole tecniche del prodotto, scritte come dati (condizione + effetto in JSON), non nel codice.
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_reg_id` | uuid | chiave primaria |
| `cfg_reg_cfg_prd_id` | uuid | prodotto |
| `cfg_reg_tipo` | testo | incompatibilita / obbligo / limite_misura / limite_peso |
| `cfg_reg_condizione` | jsonb | es. `{"APERTURA": "SCORREVOLE", "larghezza_mm": {">": 1500}}` |
| `cfg_reg_effetto` | jsonb | es. `{"vieta": {"VETRO": ["TRIPLO"]}}` |
| `cfg_reg_gravita` | testo | blocca / richiede_revisione / fuori_standard (limiti di misura e di peso) / avviso |
| `cfg_reg_messaggio` | testo | spiegazione mostrata all'operatore |
| `cfg_reg_stato` | testo | attiva / archiviata |

### configuratore.materiali — prefisso `cfg_mat_`
Anagrafica dei codici materiale. **Solo questi codici si possono usare in una distinta** (l'agente tecnico non inventa codici).
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_mat_id` | uuid | chiave primaria |
| `cfg_mat_codice` | testo | unico, es. codice del fornitore |
| `cfg_mat_descrizione` | testo | |
| `cfg_mat_unita_misura` | testo | pz / ml / mq / kg |
| `cfg_mat_fornitore_ana_sog_id` | uuid | fornitore in Anagrafiche, facoltativo, senza foreign key |
| `cfg_mat_stato` | testo | attivo / archiviato |

### configuratore.prezzi_materiali — prefisso `cfg_pma_`
Prezziario delle materie prime, con validità. Un prezzo passato non si sovrascrive: se cambia si aggiunge una riga nuova.
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_pma_id` | uuid | chiave primaria |
| `cfg_pma_cfg_mat_id` | uuid | materiale |
| `cfg_pma_prezzo_unitario` | numerico | costo d'acquisto per unità |
| `cfg_pma_valido_dal` | data | |
| `cfg_pma_valido_al` | data | vuota = in vigore |

### configuratore.distinte — prefisso `cfg_dst_`
Distinta base del prodotto, **facoltativa** (decisione 04/12/2026). Ogni riga dice quale materiale serve e in che quantità, anche in base alle scelte.
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_dst_id` | uuid | chiave primaria |
| `cfg_dst_cfg_prd_id` | uuid | prodotto |
| `cfg_dst_cfg_mat_id` | uuid | materiale |
| `cfg_dst_formula_quantita` | testo | es. `2*(larghezza_m+altezza_m)` per il profilo del telaio |
| `cfg_dst_condizione` | jsonb | la riga vale solo per certe scelte, facoltativa |
| `cfg_dst_ordine` | intero | |
| `cfg_dst_stato` | testo | attiva / archiviata |

### configuratore.listini — prefisso `cfg_lis_`
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_lis_id` | uuid | chiave primaria |
| `cfg_lis_codice` | testo | es. `LIS-2027-01` |
| `cfg_lis_nome` | testo | |
| `cfg_lis_valido_dal` | data | |
| `cfg_lis_valido_al` | data | vuota = in vigore |
| `cfg_lis_stato` | testo | bozza / pubblicato / scaduto. Un listino pubblicato non si modifica: si crea il successivo. |

### configuratore.prezzi — prefisso `cfg_prz_`
Righe del listino di vendita.
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_prz_id` | uuid | chiave primaria |
| `cfg_prz_cfg_lis_id` | uuid | listino |
| `cfg_prz_cfg_prd_id` | uuid | prodotto |
| `cfg_prz_cfg_val_id` | uuid | valore di un'opzione, vuoto = prezzo base del prodotto |
| `cfg_prz_tipo` | testo | pezzo / mq / ml / tabella / maggiorazione_importo / maggiorazione_percentuale |
| `cfg_prz_importo` | numerico | prezzo o maggiorazione (in % se percentuale) |
| `cfg_prz_larghezza_fino_mm` | intero | solo per tipo tabella (larghezza × altezza) |
| `cfg_prz_altezza_fino_mm` | intero | solo per tipo tabella |
| `cfg_prz_minimo_mq` | numerico | superficie minima fatturabile, facoltativa |

### configuratore.configurazioni — prefisso `cfg_cnf_`
La configurazione salvata e prezzata: è quella che Preventivi collega alla riga (`pre_rig_cfg_cnf_id`).
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_cnf_id` | uuid | chiave primaria |
| `cfg_cnf_codice` | testo | es. `CFG-2026-000123`, uguale per tutte le versioni |
| `cfg_cnf_versione` | intero | 1, 2, 3… |
| `cfg_cnf_precedente_cfg_cnf_id` | uuid | versione da cui deriva, facoltativa |
| `cfg_cnf_cfg_prd_id` | uuid | prodotto |
| `cfg_cnf_cfg_lis_id` | uuid | listino usato per il prezzo, facoltativo |
| `cfg_cnf_quantita` | numerico | numero di pezzi |
| `cfg_cnf_larghezza_mm` | intero | |
| `cfg_cnf_altezza_mm` | intero | |
| `cfg_cnf_descrizione` | testo | testo generato per la riga del preventivo |
| `cfg_cnf_unita_misura` | testo | copiata dal prodotto |
| `cfg_cnf_prezzo_unitario_listino` | numerico | |
| `cfg_cnf_prezzo_totale_listino` | numerico | |
| `cfg_cnf_costo_materia_prima` | numerico | dalla distinta valorizzata o dalla stima |
| `cfg_cnf_ore_officina` | numerico | stimate dall'agente tecnico |
| `cfg_cnf_ore_cantiere` | numerico | stimate dall'agente tecnico |
| `cfg_cnf_costo_industriale` | numerico | (materia prima + ore × 35 €) + 10% spese generali |
| `cfg_cnf_prezzo_consigliato` | numerico | costo industriale + 20% utile; solo suggerimento |
| `cfg_cnf_esito_tecnico` | testo | da_controllare / ok / richiede_revisione / fuori_standard / validata_ufficio (dopo la validazione di un fuori standard) |
| `cfg_cnf_validata_da_cor_ute_id` | uuid | utente Ufficio che ha validato un fuori standard |
| `cfg_cnf_validata_il` | timestamptz | |
| `cfg_cnf_nota_validazione` | testo | |
| `cfg_cnf_alert` | jsonb | elenco degli avvisi attivi con la spiegazione |
| `cfg_cnf_aia_ese_id` | uuid | esecuzione dell'agente tecnico (modulo agenti_ia), senza foreign key |
| `cfg_cnf_cor_doc_id` | uuid | immagine o schema dell'apertura, facoltativo |
| `cfg_cnf_stato` | testo | bozza / in_uso / sostituita / archiviata |
| `cfg_cnf_in_uso_dal` | timestamptz | da quando è bloccata |

### configuratore.configurazioni_righe — prefisso `cfg_cri_`
Le scelte fatte, con una copia dei nomi (se il catalogo cambia, la configurazione resta leggibile).
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_cri_id` | uuid | chiave primaria |
| `cfg_cri_cfg_cnf_id` | uuid | configurazione |
| `cfg_cri_cfg_opz_id` | uuid | opzione |
| `cfg_cri_cfg_val_id` | uuid | valore scelto (vuoto per opzioni numero/testo) |
| `cfg_cri_valore_libero` | testo | per opzioni numero/testo |
| `cfg_cri_opzione_nome` | testo | copia |
| `cfg_cri_valore_nome` | testo | copia |
| `cfg_cri_prezzo` | numerico | maggiorazione applicata da questa scelta |

### configuratore.configurazioni_distinte — prefisso `cfg_cdi_`
Distinta valorizzata della singola configurazione (copia bloccata con la configurazione).
| Colonna | Tipo | Note |
|---|---|---|
| `cfg_cdi_id` | uuid | chiave primaria |
| `cfg_cdi_cfg_cnf_id` | uuid | configurazione |
| `cfg_cdi_cfg_mat_id` | uuid | materiale (solo codici esistenti) |
| `cfg_cdi_codice` | testo | copia del codice materiale |
| `cfg_cdi_descrizione` | testo | copia |
| `cfg_cdi_quantita` | numerico | |
| `cfg_cdi_unita_misura` | testo | |
| `cfg_cdi_prezzo_unitario` | numerico | dal prezziario valido alla data |
| `cfg_cdi_totale` | numerico | |
| `cfg_cdi_origine` | testo | distinta / stima_ia |

## 4. Schermate e funzionamento

### 4.1 Configurare un prodotto
1. Si sceglie la categoria e il prodotto.
2. Si inseriscono quantità, larghezza e altezza.
3. Si compilano le opzioni nell'ordine previsto. Le scelte incompatibili vengono nascoste o segnalate subito, con il messaggio della regola.
4. Il prezzo di listino si aggiorna a ogni scelta.
5. Al salvataggio la configurazione è in stato `bozza` ed `esito_tecnico = da_controllare`. Il controllo dell'agente tecnico parte **in automatico** a ogni salvataggio (vedi 4.3); se la configurazione è identica all'ultima analizzata, l'agente non richiama l'IA. Non c'è un pulsante di ricalcolo: per rifare il calcolo si salva di nuovo la configurazione. Una configurazione `in_uso` non viene ricalcolata.
6. Si vede l'esito, con gli avvisi:
   - **OK**;
   - **RICHIEDE REVISIONE**: incompatibilità, codice materiale inesistente o stima incerta;
   - **FUORI STANDARD**: misure o varianti oltre i limiti del prodotto (es. "Larghezza 1.700 mm oltre il massimo di 1.500 mm del sistema"). Un utente con ruolo **Ufficio** o **Amministratore** la valida con il pulsante **"Valida"** e una nota; l'esito diventa `validata_ufficio`. Finché non è validata, la configurazione non si può usare in un preventivo.
7. Accanto al prezzo di listino si vede il **prezzo consigliato** dall'agente: è solo un suggerimento e non passa al preventivo.

### 4.2 Calcolo del prezzo di listino
Prezzo base del prodotto dal listino in vigore (a pezzo, al mq con superficie minima, al ml o da tabella larghezza × altezza) + maggiorazioni delle scelte (a importo o in %). Gli sconti non si fanno qui: li gestisce Preventivi (massimo 20%). **Il prezzo che passa al preventivo è sempre quello di listino**; il prezzo consigliato dall'agente è solo un suggerimento.

### 4.3 Controllo tecnico, distinta e costi (agente tecnico)
L'agente tecnico del Configuratore è un agente IA. Come tutti gli agenti IA vive nel modulo `agenti_ia` (specifica 08, nuova sezione 4.x da scrivere nella chat [08] Agenti IA) e usa il Configuratore solo tramite le sue funzioni pubbliche. Regole indicate da Mattia il 04/12/2026:
1. **Validazione tecnica**: applica le regole del prodotto (`valida_configurazione`). Se c'è un'incompatibilità → `esito = RICHIEDE_REVISIONE`; se misure o varianti sono oltre i limiti del prodotto → `esito = FUORI_STANDARD`. Spiegazione negli alert. Valori uguali alla specifica 08, §4.3.
2. **Distinta e tempi**: calcola la materia prima dalla distinta del prodotto e dal prezziario aggiornato (`calcola_distinta`). Se il prodotto non ha distinta, stima la materia prima (righe con origine `stima_ia`). Stima le ore di officina e di cantiere.
3. **Valorizzazione**: costo industriale = (materia prima + ore officina × 35 € + ore cantiere × 35 €) + 10% spese generali; prezzo consigliato = costo industriale + 20% utile.
4. **Vincoli**: non usa codici materiale che non esistono in `configuratore.materiali`; se una variante è fuori standard (es. misure oltre i limiti) imposta `FUORI_STANDARD`, che richiede la validazione dell'Ufficio o dell'Amministratore. Un codice inesistente o una stima con certezza fino all'80% danno `RICHIEDE_REVISIONE`.
5. Salva il risultato con `registra_esito_tecnico(...)`.

### 4.4 Versioni
Una configurazione in stato `in_uso` (usata in un preventivo inviato) non si modifica più. Per cambiarla si crea una nuova versione (`nuova_versione`), con lo stesso codice e versione +1; la vecchia diventa `sostituita` solo quando Preventivi usa la nuova.

### 4.5 Gestione del catalogo (solo admin e ufficio)
Schermate per categorie, prodotti, opzioni, valori, regole, materiali, prezziario, distinte e listini. Un listino si prepara in bozza e si pubblica con una data di inizio.

### 4.6 Layout unico per il cliente
Il PDF dell'offerta lo compone Preventivi. Il Configuratore gli consegna ogni configurazione nello stesso formato (descrizione, opzioni scelte, misure, quantità, unità di misura, prezzo di listino, immagine o schema), così un'offerta può contenere prodotti diversi in un unico documento.

## 5. Cosa NON fa questo modulo

- Non crea né invia il preventivo, non genera il PDF finale, non applica sconti: lo fa Preventivi.
- Non salva dati del cliente.
- Non contiene l'IA: l'agente tecnico sta nel modulo `agenti_ia` e chiama le funzioni pubbliche del Configuratore.
- Non calcola il margine della commessa: lo fa l'agente di controllo economico (spec 08, §4.2).

## 6. Funzioni pubbliche (service.py)

- `elenca_categorie()`, `elenca_prodotti(cfg_cat_id=None)`, `get_prodotto(cfg_prd_id)` — con opzioni e valori
- `valida_configurazione(dati)` → elenco di errori e avvisi
- `calcola_prezzo(dati, data=oggi)` → prezzo di listino con dettaglio
- `salva_configurazione(dati)` → `cfg_cnf_id` (crea o aggiorna una bozza)
- `get_configurazione(cfg_cnf_id)` → schema `ConfigurazionePrezzata`: codice, versione, descrizione, unità di misura, quantità, misure, prezzo di listino, opzioni scelte, esito tecnico, alert, immagine
- `calcola_distinta(cfg_cnf_id)` → righe di materiale valorizzate con il prezziario (vuota se il prodotto non ha distinta)
- `distinta_configurazione(cfg_cnf_id)` → distinta salvata, ore officina e cantiere, costi (per l'agente di controllo economico)
- `elenca_materiali(filtro)` → codici materiale esistenti (per l'agente tecnico)
- `registra_esito_tecnico(cfg_cnf_id, esito, alert, distinta, ore_officina, ore_cantiere, costo_industriale, prezzo_consigliato, aia_ese_id)`
- `valida_fuori_standard(cfg_cnf_id, nota)` — solo ruoli Ufficio e Amministratore, solo per esito `fuori_standard`; porta l'esito a `validata_ufficio`
- `segna_in_uso(cfg_cnf_id)` — chiamata da Preventivi all'invio; da quel momento la configurazione è bloccata. Rifiuta una configurazione con esito `fuori_standard` non ancora validata.
- `nuova_versione(cfg_cnf_id)` → `cfg_cnf_id` della nuova versione

## 7. Eventi pubblicati e ascoltati

Pubblicati:
- `configuratore.configurazione_salvata` (cfg_cnf_id) — a ogni salvataggio; l'agente tecnico lo ascolta e fa il controllo
- `configuratore.esito_tecnico_registrato` (cfg_cnf_id, esito)
- `configuratore.listino_pubblicato` (cfg_lis_id, valido_dal)

Ascoltati: nessuno.

## 8. Decisioni prese

- 04/12/2026 — Un solo motore di configurazione; ogni prodotto è una scheda di dati. Si parte da un solo serramento, gli altri prodotti si aggiungono dopo.
- 04/12/2026 — Il documento unico per il cliente lo compone Preventivi con le configurazioni di tutti i prodotti.
- 04/12/2026 — Distinta per prodotto facoltativa: se c'è si usa, se manca l'agente stima.
- 04/12/2026 — Agente tecnico con le regole di Mattia (35 €/h officina e cantiere, +10% spese generali, +20% utile, niente codici materiale inventati, fuori standard → ufficio tecnico).
- 04/12/2026 — Gli sconti (massimo 20%) sono in Preventivi.
- 04/12/2026 — Al preventivo passa il prezzo di listino; il prezzo consigliato dall'agente è solo un suggerimento.
- 04/12/2026 — I fuori standard li valida il ruolo Ufficio.
- 04/12/2026 — Esito tecnico `fuori_standard` distinto da `richiede_revisione`, con gli stessi valori della specifica 08; validabile da Ufficio e Amministratore, poi `validata_ufficio`.
- 04/12/2026 — L'agente tecnico parte solo in automatico a ogni salvataggio; nessun pulsante di ricalcolo (scelta di Mattia).
- 04/12/2026 — I tempi di riferimento per stimare le ore stanno in `agenti_ia.tempi_riferimento` (scelta di Mattia nella chat [08]); la distinta del prodotto nel Configuratore ha la precedenza sulla stima.

## 9. Domande aperte

1. Primo serramento da caricare: proposta "Serramento in alluminio Standard" (unico con limiti di misura sul sito: 1.500 × 2.500 mm, telaio 77 mm). Servono aperture, vetri, colori, accessori, prezzi e (se c'è) la distinta.
2. Chi usa il configuratore: solo ufficio, o anche gli agenti commerciali?
3. Avete un listino o un prezziario materie prime (Excel) da importare?
