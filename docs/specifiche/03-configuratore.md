# Modulo Configuratore — Specifica

> Stato: APPROVATA (06/12/2026) · Revisione 1 (percorso guidato, Allegato C): APPROVATA il 07/12/2026 · Revisioni 2-5 (Allegati D-G): APPROVATE il 07/12/2026 · Revisione 6 (Allegato H): APPROVATA il 09/12/2026 · Revisione 13 (Allegato O, schermata Dettaglio): APPROVATA il 16/12/2026 · Revisione 14 (Allegato P, listino Tomellini): APPROVATA il 16/12/2026, P.6 varianti dai gruppi APPROVATO il 16/12/2026 (ordine delle righe aggiornato il 18/12/2026), P.7 colore tapparella APPROVATO il 17/12/2026, P.9 colonna Prezzo APPROVATO il 17/12/2026, P.10 unità di misura APPROVATO il 17/12/2026, P.11 persiane sui serramenti APPROVATO il 17/12/2026, P.8 aggiornamento mensile delle stime APPROVATO il 17/12/2026 · Revisione 15 (Allegato Q, disegno e aperture): APPROVATA il 16/12/2026 · Revisione 16 (Allegato R, sezione Articoli): APPROVATA il 16/12/2026 · Revisione 17 (Allegato S, disegno per gruppo): APPROVATA il 17/12/2026 · Revisione 18 (Allegato T, configuratore porte): APPROVATA il 17/12/2026 · Revisione 19 (Allegato U, configuratore inferriate): APPROVATA il 17/12/2026 · Revisione 20 (Allegato V, serratura nelle porte dei serramenti): APPROVATA il 17/12/2026 · Revisione 21 (Allegato W, persiana nel disegno del serramento): APPROVATA il 18/12/2026 · Revisione 22 (Allegato X, configuratore parapetti e cancelli): APPROVATA il 18/12/2026 · Revisione 23 (Allegato Z, configuratore tapparelle): APPROVATA il 18/12/2026 · Revisione 24 (Allegato Y, configuratore zanzariere): APPROVATA il 18/12/2026 · Revisione 25 (Allegato AA, trasmittanza Uw): APPROVATA il 18/12/2026 · Revisione 26 (Allegato AB, configuratore persiane): APPROVATA il 18/12/2026 · Revisione 27 (Allegato AC, profili nell'elenco Articoli e profilo obbligatorio sui serramenti): APPROVATA il 18/12/2026, AC.4 modifica completa e AC.5 profili tra gli articoli APPROVATI il 19/12/2026 · Revisione 28 (Allegato AD, configuratore portoni e serrande): APPROVATA il 20/12/2026 · Revisione 29 (Allegato AE, chi vede il Configuratore): APPROVATA il 29/12/2026 · Revisione 30 (Allegato AF, schede tecniche dei materiali): APPROVATA il 31/12/2026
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
> Dal 07/12/2026 (revisione 1, APPROVATA): la schermata diventa un percorso guidato a 6 passaggi, vedi **Allegato C**. I punti qui sotto restano validi.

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
Il configuratore, sia la configurazione dei prodotti sia la gestione del catalogo, lo usano **solo i ruoli Ufficio e Amministratore**. Gli agenti commerciali non vi accedono. Dal 09/12/2026 (Allegato H) **Catalogo e listini** e la **validazione dei fuori standard** sono solo dell'Amministratore. Dal 29/12/2026 (Allegato AE) l'Ufficio configura **solo da un preventivo**; menu, elenco, Articoli e Catalogo sono solo dell'Amministratore.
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
- `fonti_consigliate(cfg_cnf_id)` → elenco `FonteConsigliata`: prezzo consigliato, fonte e composizione di ogni voce (Allegato P.13)
- `quantita_fatturate(cfg_cnf_id)` → `QuantitaFatturate`: per gli articoli a mq o a ml, unità e quantità fatturata per un pezzo, dell'articolo e di ogni voce (Allegato P.16)
- `ore_cantiere(righe)` → `MontaggioCantiere`: ore di montaggio in cantiere di più configurazioni insieme, con le quantità del preventivo (Allegato P.17)
- `calcola_distinta(cfg_cnf_id)` → righe di materiale valorizzate con il prezziario (vuota se il prodotto non ha distinta)
- `distinta_configurazione(cfg_cnf_id)` → distinta salvata, ore officina e cantiere, costi (per l'agente di controllo economico)
- `elenca_materiali(filtro)` → codici materiale esistenti (per l'agente tecnico)
- `registra_esito_tecnico(cfg_cnf_id, esito, alert, distinta, ore_officina, ore_cantiere, costo_industriale, prezzo_consigliato, aia_ese_id)`
- `valida_fuori_standard(cfg_cnf_id, nota)` — solo Amministratore dal 09/12/2026 (prima Ufficio e Amministratore), solo per esito `fuori_standard`; porta l'esito a `validata_ufficio`
- `segna_in_uso(cfg_cnf_id)` — chiamata da Preventivi all'invio; da quel momento la configurazione è bloccata. Rifiuta una configurazione con esito `fuori_standard` non ancora validata.
- `nuova_versione(cfg_cnf_id)` → `cfg_cnf_id` della nuova versione
- `duplica_configurazione(cfg_cnf_id, utente_id)` → `ConfigurazionePrezzata` di una copia **indipendente** (per "Duplica prodotto" di Preventivi): nuova bozza con nuovo codice e versione 1, stesse scelte, misure, ante, sopraluce e quantità, prezzi ricalcolati sul listino in vigore. Parte anche da una configurazione in uso o sostituita; l'originale non cambia. Le regole ripartono da zero (un fuori standard va validato di nuovo). Aggiunta il 07/12/2026, ok di Mattia.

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
- 04/12/2026 — Primo prodotto: finestra in alluminio AluK C77K (Allegato A).
- 06/12/2026 — Il configuratore lo usano solo Ufficio e Amministratore.
- 06/12/2026 — C77K: altezza massima 2.500 mm; peso massimo per anta 130 kg, 180 kg con il kit peso aggiuntivo.
- 06/12/2026 — Specifica APPROVATA da Mattia.
- 06/12/2026 — Primo listino `LIS-2027-01` e tempi di riferimento ricavati da prezzari regionali e fonti web (Allegato B); i valori segnati STIMA si correggono pubblicando un listino nuovo. Non c'è un listino aziendale da importare.
- 04/12/2026 — L'agente tecnico parte solo in automatico a ogni salvataggio; nessun pulsante di ricalcolo (scelta di Mattia).
- 04/12/2026 — I tempi di riferimento per stimare le ore stanno in `agenti_ia.tempi_riferimento` (scelta di Mattia nella chat [08]); la distinta del prodotto nel Configuratore ha la precedenza sulla stima.

- 07/12/2026 — Mattia chiede di rifare la schermata del configuratore sul modello del percorso di finestre.com (passaggi, prezzo sempre visibile, disegno). Si riprogetta **aggiungendo**: tabelle, colonne e dati esistenti restano. Proposta nell'Allegato C.
- 07/12/2026 — Allegato C: si procede senza le schermate di finestre.com (percorso ricostruito dalle loro pagine prodotto); nel riquadro laterale solo il prezzo IVA esclusa (scelte di Mattia).
- 07/12/2026 — Revisione 1 (Allegato C) APPROVATA da Mattia.
- 22/12/2026 — Gruppo e Voce modificabili sulle configurazioni in bozza; "Aggiungi al preventivo" registra le modifiche prima di tornare al preventivo (Mattia). Vedi Allegato O.
- 22/12/2026 — Schermata a tre colonne con i pulsanti in alto (Mattia, approvato sulle anteprime). Vedi Allegato O.1.
- 29/12/2026 — Dal preventivo un solo tasto: Salva modifiche (posizione già presente) o Aggiungi al preventivo (prodotto nuovo); Registra ed Elenco solo dal menu (Mattia). Vedi Allegato O.1.

## 9. Domande aperte

1. Codici profilo AluK e prezzi d'acquisto dei materiali, per compilare la distinta (oggi vuota: l'agente stima). Non blocca: si aggiungono come dati quando ci sono.

---

## Allegato A — Scheda prodotto: finestra in alluminio AluK C77K

> Approvata da Mattia il 06/12/2026. Dati iniziali del catalogo.
> Fonti: [AluK, pagina C77K](https://it.aluk.com/it.php/it/prodotti/finestre-e-porte/c77k) (2026), [scheda prodotto AluK MKTSKP059P41 (FAPES, 2025)](https://www.fapesgroup.it/wp-content/uploads/2025/03/C77K-Scheda-prodotto-MKTSKP059P41-digit_compressed.pdf), [stessa scheda (BNP, 2021)](https://www.bnpinfissi.com/wp-content/uploads/2021/08/MKTSKP059P41-C77K.pdf), [Ongaro Serramenti](https://www.ongaroserramenti.it/prodotti/finestre/serie-c77k-aluk/) (2021).
> I dati tecnici completi, i codici profilo e il listino AluK sono nell'area riservata partner (service.it.aluk.com), che non posso leggere.

### 1. Prodotto (`configuratore.prodotti`)

| Campo | Valore |
|---|---|
| Categoria | Serramenti › Serramenti in alluminio |
| Codice | `ALU-C77K` |
| Nome | Finestra alluminio AluK C77K |
| Materiale | alluminio a taglio termico (barrette in plastica riciclata) |
| Sistema | AluK C77K — telaio 77 mm, anta 87 mm, tenuta a giunto aperto |
| Unità di misura | pz (prezzo da tabella larghezza × altezza, vedi §5) |
| Larghezza max anta | 1.500 mm |
| Altezza max anta | 2.500 mm (confermato da Mattia il 06/12/2026) |
| Peso max anta | 180 kg, kit peso compreso (Mattia, 14/12/2026; prima 130 kg, 180 con il kit). Con cerniere a scomparsa massimo 150 kg anche con il kit (dato AluK) |
| Descrizione base per il preventivo | "Serramento in alluminio a taglio termico sistema AluK C77K, telaio 77 mm, anta 87 mm, tenuta a giunto aperto, permeabilità all'aria classe 4, tenuta all'acqua E1500, resistenza al vento C5." |

Prestazioni dichiarate (scheda 2025): aria classe 4, acqua E1500, vento C5, acustica fino a 49 dB, antieffrazione fino a RC2, Uw 1,19 W/m²K con doppio vetro Ug 1,0, Uw 0,88 W/m²K con triplo vetro Ug 0,5 (pagina AluK; la scheda dice 0,81).

### 2. Opzioni e valori (`configuratore.opzioni` / `valori`)

| Ordine | Opzione (codice) | Tipo | Valori |
|---|---|---|---|
| 1 | Tipologia (`TIPOLOGIA`) | scelta singola, obbligatoria | Fisso · 1 anta · 2 ante · 3 ante · 4 ante · Vasistas |
| 2 | Apertura (`APERTURA`) | scelta singola, obbligatoria | Battente · Anta-ribalta (sull'anta principale) · Vasistas · Nessuna (fisso) |
| 3 | Uso (`USO`) | scelta singola | Finestra · Porta-finestra (soglia bassa) |
| 4 | ~~Profilo estetico (`ESTETICA`)~~ | scelta singola | **DEPRECATA 14/12/2026** (Mattia): opzione archiviata, non si chiede più |
| 5 | Cerniere (`CERNIERE`) | scelta singola | A vista (AK PLUS) · A scomparsa (AK PLUS) |
| 6 | Vetro (`VETRO`) | scelta singola, obbligatoria | Doppio vetro Ug 1,0 · Triplo vetro Ug 0,5 · Vetro di sicurezza stratificato · Altro su richiesta |
| 7 | ~~Spessore vetro mm (`SPESSORE_VETRO`)~~ | numero | **DEPRECATA 14/12/2026** (Mattia): opzione archiviata, non si chiede più |
| 8 | Finitura (`FINITURA`) | scelta singola, obbligatoria | Verniciato monocolore · Verniciato bicolore (int./est.) · Anodizzato monocolore · Anodizzato bicolore · Effetto legno (sublimazione) |
| 9 | Colore interno (`COLORE_INT`) | testo | codice RAL o finitura (es. RAL 9010) |
| 10 | Colore esterno (`COLORE_EST`) | testo | solo se bicolore |
| 11 | Maniglia (`MANIGLIA`) | scelta singola | Standard · AluK NOVAE (**predefinita** dal 12/12/2026, Allegato I) |
| 12 | Sopraluce / sottoluce (`SOPRALUCE`) | scelta singola | Nessuno · Sopraluce fisso · Sopraluce a vasistas · Sottoluce fisso |
| 13 | Accessori (`ACCESSORI`) | scelta multipla | ~~Predisposizione avvolgibile~~ (archiviata 14/12/2026) · Zanzariera · Ferramenta antieffrazione RC2 · ~~Kit peso aggiuntivo~~ (archiviato 14/12/2026, compreso) |
| 14 | Posa (`POSA`) | scelta singola | Solo fornitura · Fornitura e posa · Fornitura, posa e rimozione del vecchio serramento (**predefinita dal 14/12/2026**, Mattia) |

Le misure (larghezza, altezza, quantità) sono campi fissi di ogni configurazione, non opzioni.

### 3. Regole tecniche (`configuratore.regole`)

| # | Tipo | Condizione | Effetto | Gravità |
|---|---|---|---|---|
| R1 | limite_misura | larghezza anta > 1.500 mm (larghezza totale ÷ numero ante) | — | fuori_standard: "Larghezza anta oltre 1.500 mm del sistema C77K: serve la validazione dell'Ufficio" |
| R2 | limite_misura | altezza > 2.500 mm | — | fuori_standard |
| R3 | limite_peso | peso anta stimato > 130 kg senza kit peso aggiuntivo | — | blocca: "Peso anta oltre 130 kg: aggiungi il kit peso aggiuntivo" — **archiviata 14/12/2026** (kit compreso) |
| R3b | limite_peso | peso anta stimato > 150 kg con cerniere a scomparsa | — | blocca: "Con cerniere a scomparsa il peso massimo è 150 kg: scegli cerniere a vista" |
| R4 | limite_peso | peso anta stimato > 180 kg | — | fuori_standard |
| R5 | limite_misura | spessore vetro < 24 o > 62 mm | — | blocca — **archiviata 14/12/2026** |
| R6 | incompatibilita | `TIPOLOGIA = Fisso` | `APERTURA` solo "Nessuna"; niente maniglia | blocca |
| R7 | incompatibilita | `TIPOLOGIA = Vasistas` | `APERTURA` solo "Vasistas" | blocca |
| R8 | obbligo | `FINITURA` bicolore | `COLORE_EST` obbligatorio | blocca |
| R9 | obbligo | `VETRO = Triplo` | `SPESSORE_VETRO` ≥ 40 mm (valore indicativo, da confermare con l'ufficio tecnico) | avviso — **archiviata 14/12/2026** |
| R10 | obbligo | `USO = Porta-finestra` | soglia bassa | — (solo descrizione) |

Il peso dell'anta si stima da superficie × peso del vetro scelto (kg/m² da aggiungere al valore del vetro) + profili. La tabella dei pesi è da compilare con l'ufficio tecnico.

### 4. Distinta (`configuratore.distinte`)

Per ora **vuota**: i codici profilo e accessori AluK (es. telaio, anta, fermavetro, cerniere AK PLUS) sono nell'area riservata e l'agente tecnico non può inventarli. Finché non carichiamo i codici materiale e il prezziario, l'agente stima la materia prima (righe con origine `stima_ia`).

### 5. Prezzi (`configuratore.listini` / `prezzi`)

Vedi Allegato B (listino `LIS-2027-01`).

### 6. Punti da confermare

Codici profilo AluK: vedi sezione 9, Domande aperte.

---

## Allegato B — Primo listino e tempi di riferimento C77K

> Approvato da Mattia il 06/12/2026. Prezzi IVA esclusa.
> Mattia (05/12/2026): prezzi da internet o prezzari regionali; ore officina e ore montaggio da internet o prezzari regionali.
> Ogni valore ha la sua fonte. Dove una fonte non c'è, il valore è scritto **STIMA**: si corregge pubblicando un listino nuovo.

### 1. Fonti usate

| # | Fonte | Cosa dà |
|---|---|---|
| F1 | Prezzario Regione Lombardia 2026, voce LOM261.OC.EEA.Pa02.C3330 (riportata da [cantierihub.com](https://cantierihub.com/notizie/prezzo-infissi-al-mq)) | finestra alluminio taglio termico 1 anta, Uw 1, con posa: **591,57 €/m²**; RAL, colore speciale ed effetto legno stesso prezzo |
| F2 | Prezzario Emilia-Romagna 2026, voce A17.028 (riportata da [edilizia.com](https://www.edilizia.com/guide/infissi-alluminio-taglio-termico-prestazioni-profili-posa-costi/)) | con posa, vetro e ferramenta: fisso 280–452 €/m²; 1 anta 530–824; 2 ante 500–785; portafinestra 2 ante 429–680 |
| F3 | Prezzario Regione Piemonte 2026 (riportato da [ristrutturalo.it](https://ristrutturalo.it/posa-infissi-costo-montaggio-controtelaio/)) | posa serramenti alluminio **53,04 €/m²**; rimozione vecchi infissi **16,60 €/m²** |
| F4 | Provincia di Ravenna, [analisi prezzi infissi 2020](https://presadmin.provincia.ra.it/content/download/100222/1240341/file/L%20-%20Analisi%20Prezzi%20Infissi%202020.pdf&gsessionid=zyjb-zbuGnV6yMTrI9CqMY-I1owau9sXrxH2NDwLFUYqZrlX5QbiVg) | specchiature ad anta-ribalta/vasistas **+30 €/m²**; vetro **+35 €/m²**; avvolgibile alluminio **56,23 €/m²**; maggiorazione per misure minime |
| F5 | [Guido Alberti, officina serramenti](https://guidoalberti.substack.com/p/la-tua-officina-e-un-centro-di-costo) (2025) | officina: circa **7 h** per una finestra in alluminio a 2 ante (4–5 h in un'officina organizzata) |
| F6 | [Vanzo Serramenti, tempi di cantiere](https://vanzoserramenti.it/blog/installazione-serramenti-cantiere-tempi/) (2026) | posa: **4–6 h** per finestra su controtelaio esistente; rimozione vecchia finestra **1–2 h** |
| F7 | ACER Reggio Emilia, [analisi prezzi PNRR 2022](https://www.acer.re.it/wp-content/uploads/2023/01/PNRR-Castellarano-ELENCO-COMPLETO-ANALISI-PREZZI.pdf) | operaio specializzato 30,16 €/h (per confronto con i nostri 35 €/h) |

Non ho trovato: listino AluK, prezzi per singoli accessori (cerniere a scomparsa, maniglie NOVAE, triplo vetro, RC2), ore di officina misurate da un prezzario. Il prezzario FVG 2025 blocca la lettura automatica.

### 2. Listino di vendita `LIS-2027-01` — solo fornitura

Prezzo base a **m²** (larghezza × altezza del foro), doppio vetro Ug 1,0, colore RAL standard monocolore, ferramenta a vista, maniglia standard. **Superficie minima fatturabile: 1,5 m²** (STIMA, F4 prevede una maggiorazione per le misure piccole).

Ricavato dai prezzari con posa (F1, F2) togliendo la posa (F3, 53,04 €/m²). Il C77K è un sistema di fascia alta (Uw 1,19), quindi mi metto nella parte medio-alta degli intervalli.

| Tipologia | €/m² fornitura | Come l'ho ricavato |
|---|---|---|
| Fisso | 330 | F2 fisso 280–452, valore medio − posa |
| 1 anta battente | 540 | F1 591,57 − 53,04 = 538,53, arrotondato |
| 2 ante battente | 520 | F2 2 ante 500–785, in proporzione a F1 |
| 3 ante battente | 500 | STIMA: stesso andamento (più ante → €/m² un po' più basso) |
| 4 ante battente | 490 | STIMA |
| Vasistas | 540 | come 1 anta (F2 non lo distingue) |
| Portafinestra (soglia bassa) | −30 €/m² rispetto alla finestra | F2: portafinestra 2 ante 429–680 contro finestra 2 ante 500–785 |

**Maggiorazioni**

| Opzione | Maggiorazione | Fonte |
|---|---|---|
| Anta-ribalta (per anta) | +30 €/m² | F4 |
| Triplo vetro Ug 0,5 | +45 €/m² | STIMA (F4 dà +35 €/m² per una vetrata migliorativa) |
| Vetro di sicurezza stratificato | +35 €/m² | F4 |
| Verniciato bicolore | +8% | STIMA (F1 non lo prezza; Vanzo lo indica come sovrapprezzo) |
| Anodizzato | +5% | STIMA |
| Effetto legno | 0 | F1: stesso prezzo del RAL |
| Cerniere a scomparsa | +60 € per anta | STIMA |
| Kit peso aggiuntivo | +90 € per anta | STIMA — voce archiviata 14/12/2026 |
| Maniglia AluK NOVAE | +35 € per maniglia | STIMA |
| Ferramenta antieffrazione RC2 | +12% | STIMA |
| Sopraluce o sottoluce | si prezza come un fisso o un vasistas a parte | F2 |
| Predisposizione avvolgibile | +56 €/m² | F4 (avvolgibile in alluminio) — voce archiviata 14/12/2026 |
| Zanzariera | +45 €/m² | STIMA |

**Posa e servizi**

| Voce | Prezzo | Fonte |
|---|---|---|
| Posa su controtelaio esistente | 53,04 €/m² | F3 |
| Rimozione del vecchio serramento | 16,60 €/m² | F3 |

**Esempio**: finestra 2 ante anta-ribalta, 1.200 × 1.400 mm (1,68 m²), RAL bianco, doppio vetro, con posa e rimozione:
1,68 × (520 + 30) = 924,00 + posa 1,68 × 53,04 = 89,11 + rimozione 1,68 × 16,60 = 27,89 → **1.041,00 €** IVA esclusa.
Confronto: F1 (1 anta, con posa) 1,68 × 591,57 = 993,84 €; F2 (2 ante, con posa) 840–1.319 €.

### 3. Tempi di riferimento (per l'agente IA)

Questi valori vanno nella tabella `agenti_ia.tempi_riferimento` (specifica 08, scelta di Mattia del 04/12/2026), non nel Configuratore. Ore-uomo per pezzo; tariffa 35 €/h.

| Tipologia | Ore officina | Ore cantiere (posa su controtelaio) | Fonte |
|---|---|---|---|
| Fisso | 2,0 | 2,0 | STIMA in proporzione |
| 1 anta / vasistas | 3,5 | 3,0 | F5 e F6, in proporzione |
| 2 ante | 5,0 | 4,0 | F5 (7 h → 4–5 h in officina organizzata); F6 (4–6 h) |
| 3 ante | 6,5 | 5,0 | STIMA |
| 4 ante | 8,0 | 6,0 | STIMA |

Correzioni: portafinestra +0,5 h officina e +1 h cantiere; ogni m² oltre 2,5 m² +0,5 h officina; rimozione del vecchio serramento +1,5 h cantiere (F6: 1–2 h); anta-ribalta +0,5 h officina per anta (STIMA).

**Controllo con l'esempio** (2 ante, 1,68 m², posa e rimozione): officina 5 h + cantiere 4 + 1,5 = 5,5 h → 10,5 h × 35 € = 367,50 € di manodopera. Con un costo dei materiali di circa 400 € (STIMA, F4 dà 259,70 €/m² di serramento nel 2020) il costo industriale è (400 + 367,50) × 1,10 = 844,25 € e il prezzo consigliato 1.013,10 €, vicino al listino (1.041,00 €). I numeri sono coerenti tra loro.

---

## Allegato C — Percorso guidato di configurazione (Revisione 1)

> Stato: **APPROVATA** (07/12/2026). Richiesta di Mattia: configuratore "uguale al sito finestre.com".
> Riferimento: il percorso descritto nelle pagine prodotto di finestre.com (materiale, colori, dimensioni e aperture, vetri e opzioni, ordine). Si prende il **percorso**, non il marchio, i testi o la grafica: schermate con grafica e testi Tomellini.
> Tutte le modifiche sono **aggiunte**: nessuna tabella, colonna o dato esistente si cancella o cambia. Le configurazioni già salvate restano valide e si aprono nella nuova schermata.

### C.1 La schermata

La schermata "Configura" diventa un percorso a passaggi, con in alto l'indicatore dei passaggi (si può tornare a un passaggio già visto) e in basso i pulsanti **Indietro** e **Avanti**.

Su tutti i passaggi, a destra, resta visibile un **riquadro di riepilogo**:
- il **disegno della finestra** (vista dall'interno), che cambia a ogni scelta: telaio, divisione delle ante in proporzione, simbolo di apertura di ogni anta (battente con il lato delle cerniere, ribalta, anta-ribalta, fissa), sopraluce o sottoluce, colore del lato mostrato. Un interruttore passa dalla vista interna a quella esterna;
- il **prezzo di listino** (IVA esclusa) unitario e totale, aggiornato a ogni scelta, con il dettaglio delle voci apribile;
- gli **avvisi delle regole**: i problemi che bloccano in rosso, i fuori standard in arancione, gli avvisi in giallo. Ogni avviso porta al passaggio dove si corregge.

Sul telefono il riquadro va sotto, ridotto a disegno piccolo e prezzo.

### C.2 I passaggi

| # | Passaggio | Cosa si sceglie | Opzioni C77K (Allegato A) |
|---|---|---|---|
| 1 | **Prodotto** | categoria e prodotto, con immagine, sistema e prestazioni (Uw, aria, acqua, vento); uso: finestra o porta-finestra | `USO` |
| 2 | **Forma e misure** | numero di ante (disegni cliccabili: fisso, 1, 2, 3, 4 ante); larghezza e altezza al millimetro con i limiti scritti sotto il campo e il controllo immediato; quantità; divisione delle ante (uguali, oppure larghezza di ogni anta al millimetro); sopraluce o sottoluce con la sua altezza | `TIPOLOGIA` (numero di ante), `SOPRALUCE` |
| 3 | **Apertura** | per **ogni anta**: fissa, battente, ribalta (vasistas), anta-ribalta; per le ante a battente e anta-ribalta il lato delle cerniere (sinistra o destra, vista dall'interno). Si sceglie cliccando l'anta sul disegno. Poi le cerniere (a vista o a scomparsa) | `CERNIERE` |
| 4 | **Colori** | finitura (verniciato, anodizzato, effetto legno); "stesso colore dentro e fuori" sì/no; colore interno ed esterno da campioni (RAL e finiture più usati, C.5) oppure "altro RAL" con il codice scritto; profilo estetico (piano, stondato, smussato) | `FINITURA`, `COLORE_INTERNO`, `COLORE_ESTERNO`, `COLORE_ALTRO`, `ESTETICA` |
| 5 | **Vetri e accessori** | vetro (con Ug e una riga di spiegazione), spessore; maniglia; accessori (avvolgibile, zanzariera, RC2, kit peso); posa (solo fornitura, posa, posa con rimozione) | `VETRO`, `SPESSORE_VETRO`, `MANIGLIA`, `ACCESSORI`, `POSA` |
| 6 | **Riepilogo** | disegno grande, tutte le scelte raggruppate per passaggio (ognuna con "Modifica" che riporta al passaggio), prezzo con il dettaglio, esito delle regole; pulsante **Salva configurazione** | — |

Regole della schermata:
- **Avanti** è sempre attivo; i problemi restano segnati nel riquadro. **Salva** è disattivato finché c'è un problema che blocca (come oggi).
- Le scelte che una regola vieta si mostrano **disattivate** con il motivo al passaggio del mouse (es. a scomparsa oltre 150 kg).
- Si parte dai valori predefiniti del prodotto: una finestra standard ha già un prezzo al passaggio 2.
- "Aggiungi prodotto" in Preventivi apre lo stesso percorso e, al salvataggio, riporta al preventivo con la configurazione scelta (la parte di Preventivi la fa la chat Preventivi). Aggancio concordato il 07/12/2026: il percorso riceve `?ritorno=<percorso>` (accettato solo se inizia con `/preventivi/`); dopo il salvataggio compare (dal 29/12/2026 c'è subito, vedi Allegato O.1) **Aggiungi al preventivo**, che apre `<ritorno>` con `configurazione=<cfg_cnf_id>`. Il pulsante è attivo anche con un fuori standard: il blocco resta all'invio del preventivo.
- Una configurazione in uso si apre al passaggio 6 in sola lettura, con "Nuova versione".

### C.3 Come le scelte del percorso diventano dati

Le ante si salvano nella configurazione; le opzioni che le regole e il listino già usano si **ricavano** dalle ante, così regole R1–R9 e listino `LIS-2027-01` restano validi:
- `TIPOLOGIA`: tutte le ante fisse → `FISSO`; una sola anta a ribalta → `VASISTAS`; altrimenti `ANTE_n` (n = numero di ante). Una finestra con ante miste (es. un'anta fissa e una a battente) usa il prezzo `ANTE_n` (STIMA prudente).
- `APERTURA`: almeno un'anta anta-ribalta → `ANTA_RIBALTA`; tutte fisse → `NESSUNA`; solo ribalta → `VASISTAS`; altrimenti `BATTENTE`. Non si mostra più come domanda.
- `FINITURA` bicolore: se "stesso colore dentro e fuori" è no, la schermata sceglie la versione bicolore della finitura (verniciato → `VERNICIATO_BICOLORE`, anodizzato → `ANODIZZATO_BICOLORE`); la maggiorazione resta quella del listino.
- Larghezza anta per R1 e per il peso (R3, R3b, R4): si usa la larghezza **di ogni anta** (la più larga decide), non più la larghezza totale divisa per il numero di ante.
- Le vecchie opzioni `COLORE_INT` e `COLORE_EST` (testo) passano in stato `archiviata`: non si cancellano, le configurazioni vecchie le mostrano ancora. R8 si aggiorna su `COLORE_ESTERNO`.

### C.4 Modifiche ai dati (solo aggiunte)

Colonne nuove (registro e formato invariati: tabelle già esistenti, nessun codice tabella nuovo):

| Tabella | Colonna | Tipo | Note |
|---|---|---|---|
| configuratore.opzioni | `cfg_opz_passo` | testo | prodotto / misure / apertura / colori / vetri_accessori; vuoto = passaggio "vetri e accessori" |
| configuratore.opzioni | `cfg_opz_aiuto` | testo | spiegazione breve mostrata sotto la domanda, facoltativa |
| configuratore.opzioni | `cfg_opz_visibile` | booleano | falso per le opzioni ricavate (es. `APERTURA`); predefinito vero |
| configuratore.valori | `cfg_val_colore_hex` | testo | campione di colore (es. `#383E42`), facoltativo |
| configuratore.valori | `cfg_val_descrizione` | testo | una riga di spiegazione (es. prestazioni del vetro), facoltativa |
| configuratore.configurazioni | `cfg_cnf_ante` | jsonb | elenco delle ante: numero, larghezza in mm, apertura (fissa / battente / ribalta / anta_ribalta), lato cerniere (sinistra / destra) |
| configuratore.configurazioni | `cfg_cnf_altezza_sopraluce_mm` | intero | altezza del sopraluce o sottoluce, facoltativa |

Dati nuovi (migrazione di soli inserimenti e cambi di stato):
- passaggio, aiuto e visibilità delle 14 opzioni C77K come in C.2; `APERTURA` non visibile;
- opzioni `COLORE_INTERNO` e `COLORE_ESTERNO` (scelta singola, con campioni C.5) e `COLORE_ALTRO` (testo, per "altro RAL");
- `COLORE_INT` e `COLORE_EST` in stato `archiviata`; regola R8 nuova su `COLORE_ESTERNO`, la vecchia in stato `archiviata`.

### C.5 Campioni di colore iniziali

Bianco puro RAL 9010 · Bianco traffico RAL 9016 · Bianco crema RAL 9001 · Avorio chiaro RAL 1013 · Grigio luce RAL 7035 · Grigio argento RAL 7001 · Grigio antracite RAL 7016 · Marrone cioccolato RAL 8017 · Verde muschio RAL 6005 · Nero intenso RAL 9005 · Anodizzato argento · Anodizzato bronzo · Effetto legno noce · Effetto legno rovere · Altro RAL. I campioni sono indicativi a schermo; il colore vale come codice RAL.

### C.6 Funzioni pubbliche aggiunte

- `DatiConfigurazione` accetta `ante` (elenco come `cfg_cnf_ante`) e `altezza_sopraluce_mm`, entrambi facoltativi: chi chiama senza ante (es. Preventivi oggi) funziona come prima.
- `disegno_configurazione(cfg_cnf_id, lato="interno")` → disegno SVG della finestra; lo stesso disegno arriva nell'anteprima. Preventivi lo può mettere nel PDF dell'offerta (§4.6), così il disegno è uguale nel gestionale e nel documento al cliente.
- `ConfigurazionePrezzata` aggiunge `ante`, `altezza_sopraluce_mm` e le opzioni raggruppate per passaggio.

### C.7 Cosa NON cambia

Listino, regole tecniche, agente tecnico, versioni, blocco delle configurazioni in uso, validazione dei fuori standard e permessi (solo Ufficio e Amministratore) restano come nelle sezioni 4.2–4.6.

### C.8 Lavoro dopo l'approvazione

1. Backend: migrazione con le colonne e i dati di C.4, ante e disegno SVG, test (incluso il controllo che una configurazione salvata prima della revisione si apre e si ricalcola uguale).
2. Schermate: percorso a 6 passaggi con riquadro laterale; sostituisce la schermata "Configura" attuale (stessi indirizzi).

## Allegato D — Finestra ad arco e disegno (Revisione 2)

> Stato: **APPROVATA** (07/12/2026, Mattia: "va bene così", maggiorazione +50% compresa). Richieste di Mattia del 07/12/2026: finestra ad arco; simbolo di apertura con la punta sul lato maniglia; stesso profilo per ante e sopraluce.
> Tutte le modifiche sono **aggiunte**: nessuna tabella, colonna o dato esistente si cancella o cambia. Le configurazioni già salvate restano rettangolari e si ricalcolano uguali.

### D.1 Disegno (decisioni di Mattia, 07/12/2026, già nel codice)

- Simbolo di apertura: le linee partono dagli angoli sul lato delle cerniere e **si chiudono sul lato della maniglia**. Ribalta (vasistas): cerniere in basso, punta in alto. Anta-ribalta: entrambi.
- Ante apribili, ante fisse e sopraluce hanno **lo stesso profilo** (stesso spessore nel disegno).

### D.2 Forma della finestra

Nel passaggio 2 **Forma e misure** si aggiunge la domanda **Forma** (opzione `FORMA`, scelta singola, predefinito rettangolare), con un disegno per ogni valore:

| Valore | Significato |
|---|---|
| `RETTANGOLARE` | come oggi |
| `ARCO_TUTTO_SESTO` | semicerchio in alto: la freccia dell'arco è metà della larghezza |
| `ARCO_RIBASSATO` | arco più basso: si scrive la **freccia** in mm (opzione `FRECCIA_ARCO`, numero, obbligatoria solo per questo valore) |

L'altezza resta quella totale, misurata nel punto più alto dell'arco. L'arco sta sul **lato alto del telaio**: se c'è un sopraluce, l'arco è sul sopraluce; altrimenti è sulle ante.

### D.3 Regole nuove

| # | Tipo | Condizione | Gravità e messaggio |
|---|---|---|---|
| R11 | limite_misura | `ARCO_RIBASSATO` con freccia < 100 mm o > metà della larghezza (nel codice R11, R11B e, per la freccia mancante, R11C) | blocca: "La freccia dell'arco va da 100 mm a metà della larghezza" |
| R12 | limite_misura | freccia dell'arco ≥ altezza del sopraluce (se c'è) o ≥ altezza − 300 mm (se non c'è) | blocca: "L'arco è più alto della parte che lo contiene: aumenta l'altezza" |
| R13 | incompatibilita | arco senza sopraluce e un'anta a ribalta o anta-ribalta | blocca: "Un'anta ad arco si apre solo a battente: scegli battente o aggiungi un sopraluce fisso ad arco" |
| R14 | incompatibilita | arco con `SOPRALUCE` = sopraluce a vasistas | blocca: "Il sopraluce ad arco può essere solo fisso" |
| R15 | limite_misura | arco con larghezza > 2.000 mm | fuori_standard: "Arco oltre 2.000 mm: serve la validazione dell'Ufficio" (STIMA, da confermare con l'ufficio tecnico) |

Gli avvisi portano al passaggio 2 (forma e misure) o 3 (apertura), come gli altri.

### D.4 Prezzo

Nuove righe nel listino `LIS-2027-01` (si aggiungono, nessun prezzo esistente cambia):

| Valore | Tipo | Importo | Fonte |
|---|---|---|---|
| `ARCO_TUTTO_SESTO` | maggiorazione_percentuale | +50% della fornitura | **STIMA**: nei prezzari regionali consultati non c'è una voce per i serramenti centinati |
| `ARCO_RIBASSATO` | maggiorazione_percentuale | +50% della fornitura | **STIMA**, come sopra |

La superficie per il prezzo al m² resta larghezza × altezza totale (rettangolo che contiene l'arco), come si fa di solito per i centinati.

### D.5 Dati nuovi (solo inserimenti)

- Nessuna colonna nuova: forma e freccia sono opzioni del prodotto (`configuratore.opzioni` / `valori`), salvate nelle righe della configurazione come le altre scelte.
- Migrazione di soli inserimenti: opzioni `FORMA` (passo misure, valori con descrizione) e `FRECCIA_ARCO` (passo misure, numero in mm); regole R11–R15; prezzi D.4.

### D.6 Disegno ad arco

Il disegno SVG traccia il telaio, il sopraluce o le ante con il lato alto curvo (semicerchio o arco della freccia scritta), con lo stesso profilo di D.1. Sulle ante ad arco si clicca come sulle altre.

### D.7 Domande aperte

1. ~~Maggiorazione dell'arco~~: chiusa il 07/12/2026, +50% approvato da Mattia (resta una STIMA da rivedere con i prezzi AluK).
2. Limite di 2.000 mm per l'arco (R15): da confermare con l'ufficio tecnico, non blocca l'approvazione.

## Allegato E — Finestra a trapezio (Revisione 3)

> Stato: **APPROVATA** (07/12/2026, Mattia: "perfetto"; maggiorazione portata a +50% lo stesso giorno). Richiesta di Mattia del 07/12/2026: finestre a forma di trapezio.
> Tutte le modifiche sono **aggiunte**, come nell'Allegato D: nessuna colonna nuova, le configurazioni salvate non cambiano.

### E.1 Forma

Alla domanda **Forma** del passaggio 2 (Allegato D) si aggiunge il valore `TRAPEZIO`: il lato alto è **inclinato**, i lati sinistro e destro sono verticali e il lato basso è orizzontale (la forma più comune sotto le falde del tetto). Con `TRAPEZIO` si chiedono:

| Opzione | Tipo | Significato |
|---|---|---|
| `LATO_ALTO` | scelta singola: sinistra / destra | da che parte la finestra è più alta, vista dall'interno |
| `ALTEZZA_MINORE` | numero, mm | altezza del lato più basso; l'altezza della finestra resta quella del lato più alto |

Come per l'arco, se c'è un sopraluce l'inclinazione sta sul sopraluce; altrimenti sta sulle ante.

### E.2 Regole nuove

| # | Tipo | Condizione | Gravità e messaggio |
|---|---|---|---|
| R16 | obbligo | `TRAPEZIO` senza `LATO_ALTO` o senza `ALTEZZA_MINORE` | blocca: "Per il trapezio indica il lato più alto e l'altezza del lato più basso" |
| R17 | limite_misura | altezza minore < 300 mm, oppure ≥ altezza totale (nel codice R17 e R17B) | blocca: "L'altezza del lato più basso va da 300 mm all'altezza totale" |
| R18 | limite_misura | con sopraluce: la differenza tra le due altezze ≥ altezza del sopraluce | blocca: "L'inclinazione è più alta del sopraluce: aumenta il sopraluce" |
| R19 | incompatibilita | trapezio senza sopraluce e un'anta a ribalta o anta-ribalta | blocca: "Un'anta a trapezio si apre solo a battente: scegli battente o aggiungi un sopraluce fisso a trapezio" |
| R20 | incompatibilita | trapezio con sopraluce a vasistas | blocca: "Il sopraluce a trapezio può essere solo fisso" |
| R21 | limite_misura | trapezio con inclinazione oltre 45° | fuori_standard: "Inclinazione oltre 45°: serve la validazione dell'Ufficio" (STIMA, da confermare con l'ufficio tecnico) |

### E.3 Prezzo

| Valore | Tipo | Importo | Fonte |
|---|---|---|---|
| `TRAPEZIO` | maggiorazione_percentuale | +50% della fornitura (era +30%; portato a +50% come l'arco da Mattia il 07/12/2026) | **STIMA**: nei prezzari regionali consultati non c'è una voce |

Superficie per il prezzo al m²: larghezza × altezza maggiore (il rettangolo che contiene il trapezio), come per l'arco.

### E.4 Dati e disegno

- Migrazione di soli inserimenti: valore `TRAPEZIO` in `FORMA`; opzioni `LATO_ALTO` e `ALTEZZA_MINORE` (passo misure, visibili solo con il trapezio); regole R16–R21; prezzo E.3 nel listino `LIS-2027-01`.
- Disegno SVG: il telaio, il sopraluce o le ante e i vetri hanno il lato alto inclinato, con lo stesso profilo di D.1. Il simbolo di apertura parte dagli angoli inclinati.

### E.5 Domande aperte

1. ~~Maggiorazione per il trapezio~~: chiusa il 07/12/2026: +50% come l'arco, deciso da Mattia (resta una STIMA da rivedere con i prezzi AluK).
2. Limite di 45° (R21): da confermare con l'ufficio tecnico, non blocca.

## Allegato F — Scelta del materiale e nuovi prodotti (Revisione 4)

> Stato: **APPROVATA** (07/12/2026, con le risposte di Mattia alle domande F.8). Richiesta di Mattia del 07/12/2026: scegliere il materiale (alluminio, legno, PVC, acciaio, REI) con i prezzi cercati in rete; per ora i profili Secco EBE 85 e VEKA 76.
> Tutte le modifiche sono **aggiunte**: nessuna colonna nuova, nessuna tabella nuova. I materiali sono **sottocategorie** di "Serramenti" (`configuratore.categorie`, come "Serramenti in alluminio" di oggi) e ogni prodotto è una scheda di dati, come il C77K. Il motore resta uno solo.
> Prezzi IVA esclusa, solo fornitura. Dove manca una fonte il valore è **STIMA** e si corregge con un listino nuovo.

### F.1 La schermata

Il passaggio 1 **Prodotto** diventa: prima il **materiale** (5 schede con nome e una riga di spiegazione), poi il **prodotto** di quel materiale (schede con sistema e prestazioni). Gli altri passaggi non cambiano; le domande e i valori che si vedono sono quelli del prodotto scelto.

| Materiale (sottocategoria) | Codice | Prodotti in questa revisione |
|---|---|---|
| Alluminio | `SERRAMENTI_ALLUMINIO` (esiste) | AluK C77K (esiste) |
| PVC | `SERRAMENTI_PVC` | VEKA Softline 76 |
| Legno | `SERRAMENTI_LEGNO` | Finestra in legno lamellare 78 mm, in abete o hemlock (Mattia, 07/12/2026) |
| Acciaio | `SERRAMENTI_ACCIAIO` | Secco Sistemi EBE 85 |
| REI (tagliafuoco) | `SERRAMENTI_REI` | Serramento vetrato tagliafuoco in acciaio EI 30 / EI 60. Mattia ha indicato il sistema di profili da usare; nei documenti e nei preventivi **non si scrive il nome del produttore** (Mattia, 07/12/2026) |

### F.2 Fonti

| # | Fonte | Cosa dà |
|---|---|---|
| G1 | [Studio Madera, prezzi finestre al m² 2026](https://studiomadera.it/news/179-finestre) | solo fornitura: PVC 350–450 €/m², legno 450–550, alluminio 550–650; posa a parte |
| G2 | [Prezzario unico regionale Sicilia 2022, cap. 8 Infissi](https://ance.it/wp-content/uploads/allegati/infissi.pdf) | con posa e vetro: PVC 70 mm battente 401–411 €/m² (8.2.3); legno douglas 80 mm 557–567 (8.3.1); pino 80 mm 476–486 (8.3.2) |
| G3 | [edilizia.com, infissi in PVC](https://www.edilizia.com/guide/infissi-pvc-caratteristiche-prezzi) (2026) | PVC fascia media 300–500 €/m², alta qualità 600–700 |
| G4 | [edilizia.com, porta tagliafuoco vetrata](https://www.edilizia.com/guide/porta-tagliafuoco-vetrata-classi-vetri-telai-posa/) (2026), che riporta il prezzario Emilia-Romagna 2026 voce A17.025.031.a | porta vetrata REI 60 in acciaio, un'anta, con posa: circa 1.956,53 €/m² (dato da verificare sul prezzario) |
| G5 | [Scheda VEKA Softline 76 Italia](https://s3.eu-south-1.amazonaws.com/wp.cluster02.guidafinestra.it/media/softline-76-italia.pdf) | profilo 76 mm multicamera, rinforzi in acciaio, vetri da 24 a 54 mm, Uw fino a 0,8 W/m²K con triplo vetro, guarnizioni TPE o EPDM |
| G6 | [Catalogo Secco Sistemi](https://archipro.co.nz/assets/MemberUploads/Secco-Sistemi-Full-Range-Catalogue.pdf) e [scheda NBS EBE 85](https://source.thenbs.com/en/gb/product/secco-sistemi/itD9bfjCitdc6oE5X87ppA/jKLtHBmmvgRm5wHQw74tTS) | profondità 85 mm a taglio termico, vetro fino a 68 mm; acciaio zincato, inox, corten, ottone; aria classe 4, acqua 4A, vento C3, antieffrazione fino a RC3 (dati della porta EBE 85) |
| F3 | Prezzario Piemonte 2026 (Allegato B) | posa 53,04 €/m², rimozione 16,60 €/m² |

Non ho trovato: prezzi di listino VEKA e Secco, prezzi a m² di finestre in acciaio a taglio termico, prezzi di finestre (non porte) tagliafuoco, dimensioni e pesi massimi delle ante EBE 85 e VEKA 76. Il prezzario Friuli Venezia Giulia non si lascia leggere in automatico.

### F.3 Schede dei prodotti

| | VEKA Softline 76 | Legno lamellare 78 mm | Secco EBE 85 | Tagliafuoco EI 30 / EI 60 |
|---|---|---|---|---|
| Codice | `PVC-VEKA76` | `LEG-78` | `ACC-EBE85` | `REI-ACC` |
| Larghezza max anta | 1.300 mm (STIMA) | 1.300 mm (STIMA) | 1.200 mm (STIMA) | 1.200 mm (STIMA, vale il certificato) |
| Altezza max anta | 2.400 mm (G5: "oltre 2.400") | 2.400 mm (STIMA) | 2.500 mm (STIMA) | 2.400 mm (STIMA, vale il certificato) |
| Peso max anta | 130 kg (STIMA) | 130 kg (STIMA) | 150 kg (STIMA) | 200 kg (STIMA) |
| Vetro | 24–54 mm (G5) | 24–48 mm (STIMA) | fino a 68 mm (G6) | vetro tagliafuoco certificato, spessore dal certificato |
| Tipologie | come C77K | come C77K | come C77K | fisso, 1 anta, 2 ante, solo battente |
| Forme | rettangolare, arco, trapezio | rettangolare, arco, trapezio | rettangolare, arco, trapezio | solo rettangolare |

Domande per prodotto (stessi codici del C77K, valori diversi dove serve):
- **Finitura**: PVC bianco in massa · pellicolato una faccia · pellicolato due facce (bicolore); legno impregnato trasparente · laccato RAL; acciaio zincato verniciato (anche bicolore) · inox satinato · corten · ottone; tagliafuoco verniciato RAL (anche bicolore).
- **Essenza** (solo legno, nuova opzione `ESSENZA`): abete · hemlock, obbligatoria (Mattia, 07/12/2026).
- **Colori**: stessi campioni RAL (Allegato C.5) per tutti; il legno aggiunge le essenze noce e rovere.
- **Classe tagliafuoco** (solo REI, nuova opzione `CLASSE_FUOCO`): EI 30 · EI 60, obbligatoria.
- **Cerniere** a vista o a scomparsa (non REI), **maniglia**, **accessori**, **vetro**, **posa** come il C77K.

### F.4 Regole

Ogni prodotto riceve le regole del C77K con i suoi limiti (larghezza, altezza e peso dell'anta, spessore del vetro, forme dell'Allegato D ed E dove ammesse). Regole in più per il tagliafuoco:
- solo fisso o battente: anta-ribalta e ribalta bloccano ("Il serramento tagliafuoco si apre solo a battente");
- arco, trapezio, sopraluce a vasistas e cerniere a scomparsa bloccano;
- ogni configurazione REI è **fuori standard**: serve la validazione dell'Ufficio, che controlla misure e vetro sul certificato del produttore.

### F.5 Listino `LIS-2027-01`: righe nuove (solo fornitura, €/m²)

| Tipologia | PVC VEKA 76 | Legno 78 | Acciaio EBE 85 | REI EI 30 |
|---|---|---|---|---|
| Fisso | 250 | 320 | 610 | 1.100 |
| 1 anta / vasistas | 400 | 520 | 1.000 | 1.500 |
| 2 ante | 380 | 500 | 960 | 1.450 |
| 3 ante | 365 | 485 | 925 | — |
| 4 ante | 355 | 470 | 905 | — |
| Fonte | G1 e G3 fascia medio-alta; G2 8.2.3 meno posa | G1; G2 8.3.1 meno posa (abete) | **Mattia, 07/12/2026: si parte da 1.000 €/m²** (1 anta); le altre tipologie nella stessa proporzione del C77K | **STIMA** da G4 meno posa |

Maggiorazioni: quelle del C77K valgono per tutti (anta-ribalta, vetri, accessori, posa e rimozione F3, arco e trapezio +50%). In più, tutte **STIMA**:

| Valore | Maggiorazione |
|---|---|
| PVC pellicolato una faccia / due facce | +12% / +20% |
| Legno laccato RAL | +10% |
| Legno hemlock (rispetto all'abete) | +10% |
| Acciaio o tagliafuoco verniciato bicolore | +8% come il C77K |
| Acciaio inox satinato / corten / ottone | +35% / +20% / +80% |
| REI classe EI 60 | +25% |
| Portafinestra | −30 €/m² come il C77K |

Superficie minima fatturabile 1,5 m², come il C77K.

**Esempio**: finestra 2 ante anta-ribalta 1.200 × 1.400 (1,68 m²), solo fornitura: PVC 1,68 × (380 + 30) = 688,80 €; legno abete 1,68 × 530 = 890,40 €; alluminio C77K 924,00 €; acciaio EBE 85 1,68 × 990 = 1.663,20 €.

### F.6 Tempi di riferimento (per la chat [08] Agenti IA)

Rispetto all'alluminio (Allegato B.3), **STIMA**: officina PVC ×0,9, legno ×1,2, acciaio ×1,5, tagliafuoco ×1,5; cantiere uguale, tagliafuoco ×1,3. Si passano alla chat [08] dopo l'approvazione.

### F.7 Lavoro dopo l'approvazione

1. Migrazione di soli inserimenti: 4 sottocategorie, 4 prodotti con opzioni, valori, regole e prezzi F.5.
2. Passaggio 1 con la scelta del materiale e poi del prodotto.
3. Il disegno resta lo stesso per tutti i materiali; i profili cambiano solo nel colore.
4. Test: un prezzo per materiale, regole REI, e il C77K che resta identico.

### F.8 Domande aperte

1. ~~Legno e tagliafuoco~~: chiusa il 07/12/2026. Legno in abete o hemlock; tagliafuoco con il sistema di profili indicato da Mattia, senza scriverne il nome.
2. ~~Prezzo dell'acciaio~~: chiusa il 07/12/2026, si parte da 1.000 €/m². Il tagliafuoco resta una STIMA.

## Allegato G — Zanzariere, tapparelle e scuri (Revisione 5)

> Stato: **APPROVATA** (07/12/2026, Mattia: "1 neoscenica 2 ok"). Solo aggiunte: nessuna colonna nuova, nessuna tabella nuova.

Richiesta di Mattia del 07/12/2026: aggiungere al configuratore
- zanzariere **Bettio Neoscenica**, verticale e orizzontale (laterale);
- tapparelle **Sera Plastica** in alluminio e in PVC;
- scuri in alluminio o in legno.

I prezzi sono **stime da internet** (indicazione di Mattia del 07/12): nel listino e nel dettaglio del prezzo ogni riga è scritta "stima da internet".

### G.1 Dove si sceglie

Nel passaggio 5 "Vetri e accessori" compare un riquadro **Complementi** con tre domande, ognuna facoltativa, con "Nessuna/Nessuno" come valore predefinito:

| Opzione (codice) | Valori |
|---|---|
| Zanzariera (`ZANZARIERA`) | Nessuna · Bettio Neoscenica verticale · Bettio Neoscenica orizzontale (laterale) |
| Tapparella (`TAPPARELLA`) | Nessuna · Sera Plastica alluminio coibentato · Sera Plastica PVC |
| Scuro (`SCURO`) | Nessuno · Alluminio · Legno |

- Il colore di tapparella e scuro segue il **colore esterno** della finestra (niente domanda in più, deciso il 07/12/2026).
- Nel riepilogo e nella descrizione per il preventivo un complemento "Nessuna/Nessuno" non compare.
- Le misure sono quelle della finestra: il complemento si prezza sulla superficie del foro (larghezza × altezza).
- Valgono per tutti i serramenti (C77K, VEKA 76, legno, Secco EBE 85), **non** per il tagliafuoco.
- Nel disegno: per ora nessun cambiamento; il complemento compare nel riepilogo, nella descrizione e nella riga del preventivo.

### G.2 Fonti (consultate il 07/12/2026)

| # | Fonte | Dato |
|---|---|---|
| H1 | [lezanzariere.com, Bettio Neoscenica V1](https://www.lezanzariere.com/zanzariere/zanzariere-bettio-su-misura/zanzariere-per-porte-finestre-bettio/bettio-neoscenica-v1-standard.html) | Neoscenica laterale da circa 120 €/m², minimo fatturato 2 m² |
| H2 | [zanzartech.com, Neoscenica laterale](https://www.zanzartech.com/prodotto/zanzariere-laterali-maxi-1-anta-senza-barriera/) | circa 109 €/m², minimo 2 m², misure massime L 2.500 × H 3.400 mm |
| H3 | [letapparelle.com, zanzariere Bettio](https://www.letapparelle.com/zanzariere/index.php?s=22) | verticali Bettio a molla da 52 a 100 €/m² |
| H4 | [letapparelle.com, alluminio coibentato](https://www.letapparelle.com/tapparelle_avvolgibili_in_alluminio_coibentato_52.html) | tapparella alluminio coibentato circa 53 €/m² IVA inclusa |
| H5 | [tapparelle.shop, confronto prezzi](https://www.tapparelle.shop/tapparelle/tapparelle-avvolgibili-prezzi-confronto) | PVC 28–36 €/m², alluminio 38–60 €/m² IVA inclusa |
| H6 | [blogbisacchi.it, scuri in legno](https://www.blogbisacchi.it/prezzo-scuri-in-legno/) | scuri a battente 250–500 €/m² |
| F4 | Provincia di Ravenna (già in Allegato B) | avvolgibile alluminio 56,23 €/m² |

Non ho trovato listini ufficiali Bettio o Sera Plastica; i siti sono negozi online con prezzi al pubblico.

### G.3 Listino `LIS-2027-01`: righe nuove (solo fornitura, IVA esclusa)

| Valore | Prezzo | Minimo fatturato | Come l'ho ricavato |
|---|---|---|---|
| Zanzariera Neoscenica verticale | **95 €/m²** | 1,5 m² | stima da internet: fascia alta delle verticali Bettio (H3) |
| Zanzariera Neoscenica orizzontale | **125 €/m²** | 2,0 m² | stima da internet: H1, H2 |
| Tapparella Sera Plastica alluminio coibentato | **65 €/m²** | 1,7 m² | stima da internet: H4, H5, F4, più guide e rullo |
| Tapparella Sera Plastica PVC | **45 €/m²** | 1,7 m² | stima da internet: H5, più guide e rullo |
| Scuro alluminio | **420 €/m²** | 1,5 m² | stima da internet: H6, alluminio un po' sopra il legno |
| Scuro legno | **380 €/m²** | 1,5 m² | stima da internet: H6, metà alta della fascia |

Due regole di calcolo nuove:
1. Ogni complemento usa il **suo** minimo fatturato, non quello della finestra.
2. Le maggiorazioni in percentuale della finestra (finiture, arco e trapezio +50%, essenza, classe fuoco…) **non** si applicano ai complementi, come già succede per la posa.

Esempio: finestra 1.200 × 1.400 mm (1,68 m²) con tapparella alluminio = 65 × 1,70 = 110,50 €; con scuro in legno = 380 × 1,68 = 638,40 €.

### G.4 Regole

| Codice | Quando | Esito | Messaggio |
|---|---|---|---|
| R22 | tapparella su finestra ad arco o a trapezio | blocca | "La tapparella si monta solo su finestre rettangolari" |
| R23A, R23B | zanzariera (A) o scuro (B) su finestra ad arco o a trapezio | fuori standard | "Zanzariera (Scuro) su finestra ad arco o a trapezio: misura da verificare con l'ufficio tecnico" |
| R24A, R24B | zanzariera verticale con larghezza oltre 1.800 mm o altezza oltre 2.500 mm | fuori standard | "Zanzariera verticale oltre 1.800 × 2.500 mm: scegli l'orizzontale o verifica con l'ufficio" |
| R25A, R25B | zanzariera orizzontale con larghezza oltre 2.500 mm o altezza oltre 3.400 mm | fuori standard | "Zanzariera orizzontale oltre 2.500 × 3.400 mm (limite del modello)" |
| R26 | tapparella e scuro insieme | avviso | "Tapparella e scuro insieme: controlla che servano entrambi" |
| R27 | tapparella senza "Predisposizione avvolgibile" | avviso | "Con la tapparella di solito serve la predisposizione avvolgibile" — **archiviata 14/12/2026** |

R24 è una **stima** (limite tipico delle verticali a molla); R25 viene da H2. Il tagliafuoco non mostra le tre domande.

### G.5 Dati nuovi (solo aggiunte)

- Migrazione `0008_complementi`: le opzioni `ZANZARIERA`, `TAPPARELLA`, `SCURO` con i loro valori, per ogni serramento tranne il tagliafuoco; righe di listino della G.3; regole R22–R27.
- Il valore "Zanzariera" generico dentro `ACCESSORI` (oggi +45 €/m² STIMA) passa allo stato **archiviato**: non si vede più nelle configurazioni nuove, le configurazioni già salvate restano come sono. "Predisposizione avvolgibile" resta.
- Nessuna colonna nuova, nessuna tabella nuova. Una piccola modifica al calcolo del prezzo (G.3, punti 1 e 2).

### G.6 Tempi di riferimento (da passare alla chat [08] Agenti IA)

Stime: montaggio in cantiere zanzariera 0,5 h, tapparella 1,0 h, scuro 1,5 h per finestra.

### G.7 Domande aperte

1. ~~Modello verticale~~: chiusa il 07/12/2026, Neoscenica anche per la verticale.
2. ~~Colore di tapparelle e scuri~~: chiusa il 07/12/2026, segue il colore esterno della finestra.

## Allegato H — Seraplastic, complementi nel disegno, simboli neri, permessi (Revisione 6)

> Stato: **APPROVATA** (09/12/2026, Mattia: "procedi", e scelta "Catalogo e Valida solo Admin"). Solo aggiunte e aggiornamenti di dati: nessuna colonna nuova, nessuna tabella nuova.

### H.1 Nome delle tapparelle
I valori della tapparella si chiamano **"Seraplastic alluminio coibentato"** e **"Seraplastic PVC"** (prima "Sera Plastica"). I codici `SERA_ALLUMINIO` e `SERA_PVC` non cambiano. Migrazione `0009_seraplastic`: aggiorna solo `cfg_val_nome` e il testo di aiuto dell'opzione. Le configurazioni già salvate tengono il testo con cui sono state salvate.

### H.2 Simboli di apertura
Le linee del simbolo di apertura (battente, ribalta, anta-ribalta, sopraluce a vasistas) sono **sempre nere**, anche su telai scuri. Il contorno di telaio e ante segue ancora il colore (chiaro su telaio scuro).

### H.3 Complementi nel disegno
Nella vista interna e in quella esterna, nel colore esterno della finestra:
- **tapparella**: cassonetto sopra la finestra (250 mm) con le righe delle stecche e guide sui due lati;
- **zanzariera verticale**: cassonetto sottile in alto (70 mm) e rete grigia leggera sul vetro;
- **zanzariera orizzontale**: cassonetto sottile sul lato e la stessa rete;
- **scuro**: due ante aperte ai lati, con doghe verticali e due traversi; con una finestra a un'anta, una sola anta di scuro, aperta dal lato delle cerniere.
Il disegno si allarga per farli stare; le quote restano quelle della finestra. Sulle finestre ad arco o a trapezio la rete non copre la parte sagomata.

### H.4 Permessi
L'Ufficio continua a configurare, salvare, fare nuove versioni e duplicare. **Solo l'Amministratore**: pagina Catalogo e listini (con gli indirizzi `/listini` e `/materiali`) e pulsante **Valida** dei fuori standard (`/configurazioni/{id}/valida`). L'Ufficio vede l'avviso "Serve la validazione dell'Amministratore".

## Decisioni del 14/12/2026 (Mattia)

- Vetri: lo spessore del vetro (`SPESSORE_VETRO`) non si chiede più. Opzione archiviata su tutti i prodotti, con le regole R5 e R9 (e le equivalenti dell'Allegato F). Le configurazioni già salvate restano come sono.
- Accessori: la voce "Predisposizione avvolgibile" è archiviata, insieme alla regola R27.
- Kit peso aggiuntivo: voce archiviata con la regola R3, il kit si considera compreso. Il peso massimo per anta resta 180 kg (R4, fuori standard; 150 kg con cerniere a scomparsa, R3B); da R4 si toglie "anche con il kit".
- Posa: di base "Fornitura, posa e rimozione del vecchio serramento" (valore predefinito su tutti i prodotti); solo fornitura e fornitura e posa restano selezionabili.
- Profilo estetico (`ESTETICA`): opzione archiviata su tutti i prodotti (non aveva prezzi né regole).
- Configurazioni salvate prima: quando si modificano o si salvano con altre misure, le scelte di opzioni e valori archiviati si ignorano senza errore.
- Migrazione `0010`: solo cambi di stato e di valore predefinito, nessuna colonna toccata.
- Cassonetto (Allegato G, migrazione `0011`): con la tapparella si apre l'opzione `CASSONETTO` (Nessuno · Cassonetto in legno) e, con il cassonetto, `COLORE_CASSONETTO` (predefinito "Come il serramento", poi gli stessi colori del colore esterno, senza "Altro"). Prezzo in `LIS-2027-01`: **100 € al metro sulla larghezza** della finestra, **minimo 1 m**, nuovo tipo di riga `ml_larghezza` con la nuova colonna `cfg_prz_minimo_ml`; il colore diverso non costa di più; niente percentuali della finestra (è un complemento). Regola R28 (blocca): "Il cassonetto si sceglie solo con la tapparella". Su tutti i serramenti tranne il tagliafuoco. Nel gestionale, scegliendo una tapparella il cassonetto si imposta su "Cassonetto in legno" e "Come il serramento"; togliendola torna "Nessuno".
- Scuri (Allegato G, migrazione `0013`): con lo scuro si aprono `ANTE_SCURO` (1 anta · 2 ante · a libro 2+2) e `TIPO_SCURO` (antone · lamelle fisse · lamelle orientabili); nel gestionale partono da 2 ante e antone, togliendo lo scuro spariscono. Ferramenta a scuro, righe "pezzo" in `LIS-2027-01`, tutte **STIMA**: 1 anta 40 €, 2 ante 70 €, a libro 150 €, lamelle orientabili +80 €; antone e lamelle fisse 0 €. Il prezzo dello scuro al m² non cambia; niente percentuali della finestra. Regole (blocca): R29/R29B ante o tipologia senza scuro; R30/R30B scuro senza ante o senza tipologia. Disegno: 1 anta dal lato delle cerniere, 2 ante una per lato, a libro due pannelli per lato; antone a doghe verticali, lamelle a righe orizzontali, con asta se orientabili.
- Disegno della tapparella: niente guide verticali ai lati; il cassonetto esce di 15 cm a destra e a sinistra, nel colore del cassonetto (altrimenti come l'esterno del serramento).

---

## Allegato I — Maniglia NOVAE predefinita e maggiorazioni visibili (Revisione 7)

> Stato: **APPROVATA** (12/12/2026, Mattia: "procedi").

### I.1 Maniglia predefinita del C77K
Sulla finestra AluK C77K la maniglia proposta all'apertura del Configura è la **AluK NOVAE** (prima "Standard"). Il prezzo non cambia: resta **+35 € a maniglia** nel listino `LIS-2027-01` (scelta di Mattia del 12/12/2026). Migrazione `0012_maniglia_novae`: cambia solo il valore predefinito dell'opzione `MANIGLIA` del prodotto `ALU-C77K`. Le configurazioni già salvate restano come sono. Gli altri materiali (PVC, legno, acciaio, tagliafuoco) restano con "Standard".

### I.2 Maggiorazione accanto a ogni scelta
Nel Configura ogni scelta che costa qualcosa mostra accanto al nome la sua maggiorazione del listino in vigore oggi, per esempio "+35 € a pezzo", "+56 €/m²", "+60 € ad anta", "+8%". Le scelte senza costo aggiuntivo non mostrano nulla. Per la finitura bicolore la maggiorazione compare sotto l'interruttore "Stesso colore dentro e fuori". Il dato arriva nel nuovo campo facoltativo `maggiorazione` dei valori di `get_prodotto` (`ValoreInfo`); nessuna colonna nuova.

---

## Allegato J — Tipo e profilo, porta AluK D77, scuri AluK T34 (Revisione 8)

> Stato: **APPROVATA** (14/12/2026, Mattia: "Ok, lamelle con 45P" e "Ok, applica"). Fonti: listini AluK di Mattia (Listino profili B e Listino accessori del 15/06/2026), manuali tecnici AluK D67-D77 e T34. Sconti di Tomellini: **38% su tutti i profili**, **20% su tutti gli accessori**. Prezzo di vendita = (materiale + officina a 35 €/h) × 1,10 × 1,20. Calcoli completi in `configuratore/proposta-porta-d77-scuri-t34.md` (cartella dei file del progetto).

### J.1 Tipo e profilo
Nel passaggio Prodotto si sceglie, in ordine: materiale → **tipo** (Finestra · Porta-finestra · Porta · Fisso) → **profilo** (i prodotti di quel materiale che fanno quel tipo). Nuova colonna `cfg_prd_tipi` (array di testo) su `configuratore.prodotti`, esposta come `tipi` in `ProdottoInfo`.
- Alluminio: **C77K** per finestra, porta-finestra e fisso; **D77** per la porta.
- PVC, legno, acciaio, tagliafuoco: finestra, porta-finestra e fisso.
- Porta-finestra imposta `USO = PORTAFINESTRA`; finestra imposta `USO = FINESTRA`; fisso imposta tipologia fisso, apertura nessuna e una sola anta fissa (nel passaggio Apertura si vede solo "Fissa").
- Il tipo non si salva a parte: nelle configurazioni salvate si ricava dal prodotto e dalle scelte.

### J.2 Porta AluK D77 (prodotto `ALU-D77`)
- Opzioni come il C77K (misure, finiture, colori, posa) senza forma speciale, cerniere, accessori e complementi.
- Tipologia: 1 anta · 2 ante; apertura solo battente; nuova opzione **Verso di apertura** (verso l'interno · verso l'esterno, stesso prezzo).
- Riempimento: vetro stratificato (predefinito) o pannello cieco, stesso prezzo.
- Maniglia: standard o **maniglione esterno +180 €** (STIMA).
- Nuova opzione **Serratura**: multipunto (compresa) o **elettrica +190 €** (scontro EFF EFF 732270).
- Prezzo: **1 anta 650 €/m²**, **2 ante 630 €/m²**, minimo **2 m²**. Finiture e posa con le stesse maggiorazioni del C77K. Cerniere a stelo, serratura e maniglia standard sono STIME (non nel listino AluK); vetro 80 €/m² STIMA.
- Limiti (fuori standard, da validare): altezza 2.000-2.550 mm (limiti del prodotto); larghezza anta 800-1.350 mm; peso anta fino a 150 kg (vetro stratificato 25 kg/m², pannello 15 kg/m², profilo 2,6 kg/m).
- Tempi per l'agente IA (thread [08]), STIMA: officina 6 h (1 anta) / 9 h (2 ante); cantiere 5 h / 7 h.

### J.3 Scuri in alluminio AluK T34 e lamelle 45P
- Scuro in alluminio, antone **T34**: **253 €/m²** (prima 420 €/m², stima da internet), minimo 1,5 m².
- Lamelle con il sistema **45P**: lamelle fisse **+11 €/m²**, lamelle orientabili **+86 €/m²** (minimo 1,5 m²); sostituiscono il +80 € a pezzo delle orientabili.
- Ferramenta T34 (listino accessori −20%, × 1,32): **1 anta 63 €**, **2 ante 119 €**, **a libro 158 €**.
- Scuro in legno invariato.

### J.4 Listino `LIS-2027-02`
Nuovo listino pubblicato, valido dal **14/12/2026**: copia di `LIS-2027-01` con i prezzi nuovi degli scuri (J.3) e le righe della porta D77 (J.2). `LIS-2027-01` resta com'era per le configurazioni già fatte (un prezzo passato non si sovrascrive).

### J.5 Migrazione
`0014_tipi_porta_d77_scuri_t34`: aggiunge `cfg_prd_tipi`, il prodotto `ALU-D77` con opzioni, valori e regole, il listino `LIS-2027-02` e aggiorna le descrizioni dei valori degli scuri. Solo aggiunte.

---

## Allegato K — Veneziana interna e tapparelle da fattura (Revisione 9)

> Stato: **APPROVATA** (14/12/2026, Mattia: "Ok, rinforzo automatico" e "ok procedi"). Fonti: fatture del fornitore V04847 del 30/10/2026 e V05398 del 30/11/2026. Prezzo di vendita = costo netto × 1,10 × 1,20 (× 1,32), sola fornitura: il montaggio si conta a parte (posa e ore cantiere). Calcoli in `configuratore/proposta-veneziane-tapparelle.md` (cartella dei file del progetto).

### K.1 Veneziana interna 25 mm
- Nuovo valore `VENEZIANA_25` "Tenda alla veneziana interna 25 mm" nell'opzione **Accessori** di C77K, PVC, legno e acciaio (il tagliafuoco e la porta D77 non hanno accessori).
- Costo VE003A 56,70 €/m² −50% = 28,35 €/m² → **37 €/m²**, minimo **1 m²** (STIMA). Colore standard.
- Si calcola come un complemento: minimo proprio, niente percentuali della finestra.
- Regola **R31** (blocca): "La tenda alla veneziana si monta solo sulle finestre rettangolari".
- Disegno: lamelle orizzontali sottili sul vetro, solo nella vista interna.
- Tempo per l'agente IA (thread [08]): **0,3 h di cantiere a pezzo**, nessuna ora di officina (STIMA, ok di Mattia 14/12/2026).

### K.2 Tapparelle Seraplastic
- Alluminio coibentato: costo TA040A 80 €/m² −58% = 33,60 → **44 €/m²** (prima 65, stima da internet), minimo 1,7 m².
- PVC: costo TA005A 55,70 €/m² −50% = 27,85 → **37 €/m²** (prima 45), minimo 1,7 m².
- Rinforzo 30% del PVC (TA011A 7,15 €/m² −50% = 3,58 → **+5 €/m²**): si aggiunge **da solo** quando la finestra è più larga di **1.500 mm**. Nuova colonna `cfg_prz_larghezza_da_mm` su `configuratore.prezzi`: la riga vale solo oltre quella larghezza.
- Guide e rullo si considerano compresi nel prezzo. Nel calcolo delle tapparelle e della veneziana non si scrive più "stima da internet".

### K.3 Listino `LIS-2027-03`
Nuovo listino pubblicato, valido dal **14/12/2026**: copia di `LIS-2027-02` con i prezzi di K.1 e K.2. `LIS-2027-02` resta com'era. A parità di data vale il listino con il codice più alto.

### K.4 Migrazione
`0015_veneziane_tapparelle_fattura`: colonna `cfg_prz_larghezza_da_mm`, valore `VENEZIANA_25`, regola R31, listino `LIS-2027-03`, testi delle tapparelle. Solo aggiunte.

---

## Allegato L — Monoblocco con cassonetto Alpac (Revisione 10)

> Stato: **APPROVATA** (14/12/2026, Mattia: "Ok, posa Alpac a scelta"). Fonte: fattura Alpac 901/1 del 28/02/2026 (41 monoblocchi "Serie Fix New SPCT I guida isolata", alti 1.500 mm). Prezzo di vendita = costo × 1,10 × 1,20. La tapparella, il motore e l'inserimento della tapparella **non** sono compresi: restano nella voce tapparella (Mattia). Calcoli in `configuratore/proposta-monoblocco-alpac.md` (cartella dei file del progetto).

### L.1 Scelta
- Nell'opzione **Cassonetto** (con la tapparella) si aggiunge **Monoblocco con cassonetto Alpac** (`MONOBLOCCO`), alternativo al cassonetto in legno. Su C77K, PVC, legno e acciaio. Il tagliafuoco e la porta D77 non hanno la tapparella.
- Il monoblocco va sotto intonaco: niente colore del cassonetto.
- Con il monoblocco si apre l'opzione **Posa del monoblocco** (`POSA_MONOBLOCCO`): Montaggio Tomellini (predefinito) · Posa Alpac.

### L.2 Prezzi (listino `LIS-2027-04`)
- Monoblocco: costo 253,51 € a pezzo (monoblocco, corsoi, rifilatura, copri balza, tasselli, assemblaggio, trasporto) più 98,84 €/m di larghezza (monoblocco, sottobancale, celino) → **335 € a pezzo + 130 € al metro di larghezza**, minimo 1 m.
- Posa Alpac: posa pack 4 e materiali di posa, 171,09 € → **+226 € a pezzo**.
- Sono complementi: niente percentuali della finestra.
- `LIS-2027-04` è in vigore dal 14/12/2026 ed è una copia di `LIS-2027-03` con queste righe in più. `LIS-2027-03` resta com'era.

### L.3 Regole
- R32 (blocca): "Il monoblocco con cassonetto si sceglie solo con la tapparella".
- R33 (blocca): "La posa Alpac si sceglie solo con il monoblocco".
- R34 (avviso): "Monoblocco oltre 1.600 mm di altezza: prezzo da verificare con Alpac", perché la fattura ha solo monoblocchi alti 1.500 mm.

### L.4 Disegno
Il cassonetto del monoblocco si disegna sopra la finestra in grigio intonaco e non sporge di lato.

### L.5 Tempi per l'agente IA (thread [08]), STIMA
Officina 0 h, perché arriva assemblato. Cantiere 1,5 h con Montaggio Tomellini, 0,5 h di assistenza con Posa Alpac.

### L.6 Migrazione
`0016_monoblocco_alpac`: valore `MONOBLOCCO`, opzione `POSA_MONOBLOCCO`, regole R32-R34, listino `LIS-2027-04`. Solo aggiunte.

---

## Allegato M — Ricarico del 20% sui prezzi (Revisione 11)

> Stato: **APPROVATA** (14/12/2026, Mattia: "di tutti i prezzi dei fornitori, fai 20% in più", poi scelta "Anche prezzari e stime"). Tabella in `configuratore/proposta-ricarico-fornitori-20.md` (cartella dei file del progetto).

- Nuovo listino **`LIS-2027-05`**, in vigore dal 14/12/2026: copia di `LIS-2027-04`. `LIS-2027-04` resta com'era.
- **Prezzi dai fornitori** (listini AluK, fatture di tapparelle e veneziane, fattura Alpac): il costo del materiale aumenta del 20% prima delle spese generali e dell'utile (costo × 1,20 × 1,10 × 1,20); le ore di officina a 35 €/h non aumentano. Porta D77 750 / 730 €/m², serratura elettrica +230 €, maniglione +216 €; scuro alluminio T34 293 €/m², lamelle fisse +13 €/m², orientabili +103 €/m², ferramenta 76 / 143 / 190 €; tapparella alluminio 53 €/m², PVC 44 €/m², rinforzo +6 €/m²; veneziana 45 €/m²; monoblocco 402 € + 156 €/m; posa Alpac +271 €.
- **Tutti gli altri importi in euro** (prezzari regionali e stime da internet: serramenti, finiture, vetri, maniglia, cerniere, zanzariere, scuro in legno, cassonetto in legno): × 1,20, arrotondati al centesimo.
- **Restano uguali**: le maggiorazioni in percentuale e la **posa** (opzione `POSA`), perché è lavoro nostro e non un prezzo di fornitore. I minimi fatturati non cambiano.
- Migrazione `0017_ricarico_20`: solo dati.

---

## Allegato N — Vetri Leali Vetri, cassonetto pieno, fisso senza cerniere (Revisione 12)

> Stato: **APPROVATA** (14/12/2026, Mattia: "metti come vetro base il 33 camera 33", "Sì, +57 €/m²", "vedo ancora le righe orizzontali sul cassonetto, toglile", "nel fisso non ci sono cerniere"). Fonti: fatture FATT-01073, 01481, 01675 e offerte OF-00924, OF-01046 e ordine TPL-03575 di Leali Vetri (luglio-dicembre 2026). Calcoli in `configuratore/proposta-vetri-leali.md` (cartella dei file del progetto).

### N.1 Vetri (C77K, PVC, legno, acciaio)
- Vetro **base compreso**: doppio stratificato 3+3 / argon / 3+3 basso emissivo (65,70 €/m²). Il valore `DOPPIO` cambia solo nome; `STRATIFICATO` si archivia.
- Maggiorazioni = (costo − 65,70) × 1,584: doppio acustico Silence 3+3 / 3+3 **+18 €/m²** (`ACUSTICO`); doppio di sicurezza 5+5 / 6+4 **+49 €/m²** (`SICUREZZA`); triplo 3+3 / 4 / 3+3 **+42 €/m²** (`TRIPLO`, nome nuovo); triplo con satinato Sandwhite **+58 €/m²** (`TRIPLO_SATINATO`); triplo acustico Silence 4+4 / 4 / 6+6 **+102 €/m²** (`TRIPLO_ACUSTICO`). "Altro su richiesta" invariato.
- Il vetro base costa circa 35,70 €/m² più del precedente: **+57 €/m²** su tutte le tipologie di C77K, PVC, legno e acciaio.
- Pesi del vetro per il controllo del peso delle ante: doppio e acustico 30 kg/m², triplo e satinato 40, sicurezza 50, triplo acustico 60.
- Porta D77 e tagliafuoco invariati.
- Nuovo listino **`LIS-2027-06`**, in vigore dal 14/12/2026: copia di `LIS-2027-05` con questi prezzi. Migrazione `0018_vetri_leali`.

### N.2 Disegno
Il cassonetto della tapparella è pieno, senza righe orizzontali né verticali.

### N.3 Fisso
Quando tutte le ante sono fisse (o la tipologia è Fisso), non si chiedono e non si pagano: **cerniere, maniglia, ferramenta antieffrazione RC2, zanzariera, tapparella** con cassonetto, colore del cassonetto, monoblocco e posa del monoblocco (Mattia, 14/12/2026). Le scelte inviate si ignorano. Anche lo **scuro** (con ante e tipologia) non c'è: sul fisso resta solo la veneziana interna (Mattia, 14/12/2026).

## Allegato O — Schermata Dettaglio articolo (Revisione 13)

> Stato: **APPROVATA** (16/12/2026, Mattia: "ok procediamo, usiamo il configuratore come un configuratore prezzi articoli" e "Sì, procedi" sulla proposta). Riferimento: le schermate Riepilogo e Dettaglio del programma di preventivi che Tomellini usa oggi, rifatte con la grafica del gestionale (anteprima in `configuratore/prova-layout/` nella cartella dei file del progetto).
> Cambia solo la schermata. Database, migrazioni, backend, API, regole e prezzi restano come sono.

### O.1 Cosa cambia
Il configuratore diventa il **calcolo del prezzo di un articolo**: la schermata "Configura" non è più un percorso a 6 passaggi (Allegato C.1 e C.2) ma **una sola pagina "Dettaglio"**, divisa in due colonne.

**A sinistra, l'articolo:**
- **voce**: materiale, tipo e profilo, scelti da tendine;
- numero di ante, larghezza, altezza e quantità; ante di larghezza diversa e altezza del sopraluce come oggi;
- il **disegno** cliccabile (vista interna ed esterna): un clic sull'anta ne cambia l'apertura.

**A destra, le varianti:**
- una **tabella** con una riga per ogni scelta del prodotto, nell'ordine dei vecchi passaggi (prodotto, misure, apertura, colori, vetri e accessori, complementi). Colonne: **Variante** (con * se obbligatoria), **Scelta** (tendina, oppure campo di testo) e **Maggiorazione** della scelta fatta;
- l'apertura di ogni anta è una riga della tabella ("Anta 1", "Anta 2"…);
- finitura, "stesso colore dentro e fuori", colore interno ed esterno e codice RAL sono righe della tabella; nella tendina del colore compare il campione;
- le scelte che dipendono da un'altra (cassonetto e posa del monoblocco sotto la tapparella, ante e tipologia sotto lo scuro, freccia dell'arco, dati del trapezio) compaiono come righe rientrate solo quando servono, come oggi;
- sotto la tabella: le **voci di prezzo** con l'importo (dettaglio del listino), il **totale dell'articolo** IVA esclusa, la **descrizione** che andrà nel preventivo e gli **avvisi** delle regole.

**Pulsanti (29/12/2026, Mattia: un solo tasto quando si modifica dal preventivo):** aperto da un preventivo c'è **un solo tasto**: **Salva modifiche** su una posizione già presente, **Aggiungi al preventivo** su un prodotto nuovo. Registra, torna al preventivo e aggiorna o aggiunge quella posizione; è disattivato se c'è un problema che blocca. **Annulla e torna al preventivo** esce senza cambiare nulla. Niente "Registra" e niente "Elenco". Su una configurazione già in uso c'è solo **Nuova versione**: creata la versione compare Salva modifiche. Aperto dal menu ci sono **Registra** (salva la configurazione) e **Annulla** (torna all'elenco).

**Disposizione a tre colonne (22/12/2026, Mattia):** a sinistra articolo, misure e disegno; al centro la tabella delle varianti; a destra voci di prezzo, descrizione e controlli. Totale e pulsanti stanno nella barra in alto. Su un monitor 1920 × 1080 la pagina non scorre: scorre da sola la colonna più lunga dello spazio. Sotto i 1200 px le colonne vanno una sotto l'altra. Anche elenco, Articoli e Catalogo tengono pulsanti e filtri fermi in alto. Tolti l'avviso verde del preventivo, "Clicca un'anta" e la nota lunga sul prezzo consigliato (resta passando il mouse sul titolo della colonna). Vedi specifica 09, §4.5.

### O.2 Cosa resta uguale
- Indirizzi, elenco delle configurazioni, Catalogo, aggancio con Preventivi (`?ritorno=` e `configurazione=`), versioni, sola lettura delle configurazioni in uso con "Nuova versione", validazione dei fuori standard solo Amministratore.
- Quantità e sconto della riga restano nel preventivo.
- Il **Riepilogo** delle posizioni (elenco degli articoli con disegno, descrizione e totali) appartiene al modulo Preventivi ed è lavoro della chat Preventivi.

**Gruppo e Voce in bozza (22/12/2026, Mattia):** si possono cambiare anche su una configurazione già salvata, finché è in bozza (non `in_uso`). Cambiando il Gruppo si sceglie di nuovo la Voce. Restano misure, quantità e le varianti che la nuova voce ha; per le altre vale la scelta di base. Le ante restano se numero e tipo (fisse o apribili) sono gli stessi, altrimenti si parte da quelle della nuova voce. La configurazione tiene il suo codice.

## Allegato P — Listino Tomellini dal programma preventivi (Revisione 14)

> Stato: **APPROVATA** (16/12/2026). Mattia ha scritto: "carica gruppi e articoli, ma tieni due prezzi, uno consigliato da te da vari prezzari regionali e ricerche sul web e uno il nostro". Poi ha risposto alle domande: "1 si confermo 2 carica anche quelli 3 carica solo i prezzi del listino e fai una tua stima", e infine "ok procedi".
> Fonte: il file `listino tom.LST`, cioè l'esportazione del listino "TOMELLINI NEW" dal programma preventivi in uso oggi. È un archivio ZIP con dentro file XML; una copia sta nella cartella configuratore dei file del progetto. Il file originale non si modifica.
> Si aggiungono soltanto colonne e dati. Nessuna tabella nuova: il registro non cambia.

### P.1 Cosa si carica
- **Gruppi → categorie.** I 29 gruppi che contengono articoli vendibili da soli diventano categorie con codice `TOM_…`. Nello schermo compaiono come "Gruppo".
- **Articoli → prodotti.** Sono 350 prodotti con codice `TOM-…`, tutti quelli che nel programma si possono usare come voce. Restano fuori profili e finiture, che sono solo varianti. Il codice originale va in `cfg_prd_codice_esterno`, la descrizione completa in `cfg_prd_descrizione`, l'unità di misura (m², pz, m) e i limiti di misura dove il file li dà.
- **Gruppi di varianti → opzioni.** Ogni prodotto riceve un'opzione per ogni gruppo collegato nel programma (`LnkListiniGruppi`, solo listino Tomellini). Gli articoli del gruppo diventano i valori, con il loro codice in `cfg_val_codice_esterno` e la descrizione completa. Un gruppo segnato obbligatorio nel programma è obbligatorio anche qui, e i gruppi a scelta multipla restano a scelta multipla.
- **Variante proposta all'apertura** (solo nei gruppi obbligatori): l'articolo standard del programma, cioè profilo C77K, Veka SoftLine 76, legno lamellare abete, Secco EBE 85, AluK T34, vetro 3+3/3+3 BE e RAL 9010. Se il prodotto non lo ammette si usa il primo articolo ammesso.
- **Incompatibilità.** Le 239 coppie del programma diventano regole che **bloccano** il salvataggio: tra il prodotto e una variante, oppure tra due varianti scelte insieme.
- **Si caricano anche gli articoli con "TEST" nel codice** (scelta di Mattia).
- **Non si caricano per ora**: gli schemi di apertura, la distinta base e le immagini.
- **Non si caricano (decisione di Mattia, 20/12/2026)**: le 42 righe legate alla specifica "Tipo tenda" (Polyscreen 350 = 100, Black out = 110) su 17 tende, 3 inglesine e la veneziana 25 mm. Sono percentuali e non euro, nel programma non erano collegate a nessun articolo, e il tessuto è già compreso nel nome e nel prezzo delle voci. Per questi articoli vale il prezzo base già caricato.
- **Voci "NON USARE" archiviate (Mattia, 20/12/2026)**: BANDALUX 0 % e BANDALUX 10 %, senza prezzo, si archiviano come articoli e come varianti delle tende (migrazione 0035, solo dati). Restano nel database.

### P.2 Prezzo Tomellini
Nuovo listino **`LIS-TOM-2026`** in vigore dal 16/12/2026, con i prezzi del file:
- prezzo €/m² con il minimo fatturato dell'articolo. Una variante con "minimo dall'articolo" usa il minimo della voce: per esempio una finestra 1 anta ha 1,5 m² minimi e il profilo C77K costa 550 €/m² × 1,5 m², come nel programma;
- prezzo a pezzo;
- **quantità da formula**: per formule diverse da L × H il prezzo si moltiplica per la quantità calcolata come nel programma. Esempi: tapparella L × (H + 150) / 1.000.000 m², cassonetto (L + 300) / 1.000 m, bancale L / 1.000 m. Nuovo tipo di riga `formula`, con le colonne `cfg_prz_formula_quantita` (L e H in mm) e `cfg_prz_minimo_quantita`. La formula si calcola in modo sicuro: sono ammessi solo numeri, L, H, + − × ÷ e parentesi;
- **tabelle larghezza × altezza** (monoblocchi, portoni, tende e inglesine) con le colonne `cfg_prz_larghezza_fino_mm` e `cfg_prz_altezza_fino_mm`, che esistono già;
- un articolo senza prezzo nel file vale 0, cioè è compreso.

**Al preventivo passa sempre il prezzo Tomellini** (Mattia, 16/12/2026).

### P.3 Prezzo consigliato
- Colonne `cfg_prz_importo_consigliato` e `cfg_prz_fonte_consigliato`: la stima e da dove viene (prezzario regionale, fattura, sito, data).
- Il calcolo usa le stesse quantità del prezzo Tomellini. Se una riga non ha stima, nel totale consigliato entra il prezzo Tomellini. Nella schermata ogni riga è segnata come "stima" oppure "= listino".
- La schermata mostra il prezzo Tomellini e il prezzo consigliato uno accanto all'altro, con la differenza in percentuale. Il consigliato serve **solo come confronto**.
- **Prima tornata**: 24 articoli principali (profili C77K, D77, Veka 76, legno, Secco EBE 85, T34 e Okumè; i vetri Leali; tapparelle Seraplastic; zanzariere Neoscenica; cassonetto in legno; maniglia NOVAE; bicolore e anodizzato). Le stime vengono dai prezzi già nel CRM, cioè prezzari regionali 2026, fatture e listini AluK (listino `LIS-2027-06`), togliendo il vetro base dove il CRM lo comprendeva. Gli altri articoli si stimano in tornate successive per gruppi, e ogni tornata è un aggiornamento del file `migrations/dati/stime_consigliate.csv`.

### P.4 Cosa vede l'utente
- Il configuratore mostra **solo gli articoli del listino Tomellini**. I prodotti creati prima (C77K, D77, PVC, legno, acciaio e tagliafuoco) restano nel database e le configurazioni già salvate si aprono e si ricalcolano come prima. Così non si archivia nulla e Preventivi e gli Agenti IA continuano a funzionare.
- A sinistra: **Gruppo** e **Voce** come nel programma, poi ante, misure e disegno. Il numero di ante iniziale si ricava dal nome della voce ("2 ante", "fissa").
- La descrizione è fatta come nel programma: il testo della voce, le misure e poi il testo completo di ogni variante scelta, una per riga.

### P.6 Varianti aggiunte dai gruppi (16/12/2026, scelta di Mattia)
- Nella tabella delle varianti di un articolo del listino Tomellini si vedono solo i **gruppi obbligatori** (già compilati con la scelta predefinita) e i gruppi in cui c'è già una scelta. I gruppi facoltativi vuoti non si elencano.
- In fondo alla tabella una riga **"Selezionare..."** elenca i gruppi non ancora usati: scelto il gruppo, compare la sua riga e si sceglie l'articolo.
- Con la **×** si toglie la riga di un gruppo facoltativo e la sua scelta. I gruppi obbligatori restano sempre.
- I gruppi sono in **ordine alfabetico** nel menu "Gruppo" a sinistra.
- Nelle righe della tabella e nell'elenco "Selezionare..." l'ordine è (18/12/2026, Mattia: "metti sempre come accessori prima i profili poi i vetri, poi tutto il resto, di base, il colore va sempre dopo la selezione dei profili, vetri e pannelli"):
  1. profili (Profili alluminio, Profilo legno, Profili pvc, Profili acciaio, Profilo REI, Profilo per persiane);
  2. Vetri;
  3. Pannelli per porte e serramenti;
  4. colore (Tinta colore, Tinta colore scuri);
  5. tutti gli altri gruppi in ordine alfabetico.
  Trasporto e smaltimento restano in fondo (P.12). Le righe che dipendono da un'altra restano sotto la loro voce (colore della tapparella, profilo e tinta della persiana sul serramento).
- Cambia solo la schermata: backend, prezzi e regole restano come in P.1-P.4.
- Quando si sceglie un gruppo (17/12/2026, Mattia: "quando seleziono scuri deve aprirsi il menu della selezione del tipo di scuro") il menu successivo **si apre da solo**: aggiunto un gruppo da "Selezionare...", si apre il menu dei suoi articoli (es. "Persiane" → tipi di scuro); scelto il Gruppo a sinistra, si apre il menu Voce.

### P.7 Colore della tapparella (17/12/2026, approvato da Mattia)
- Il listino Tomellini non ha colori per le tapparelle. Ogni articolo con il gruppo "Tapparelle in alluminio e pvc" riceve l'opzione **COLORE_TAPPARELLA** ("Colore tapparella", facoltativa, senza sovrapprezzo) con i valori: Bianco RAL 9010, Avorio RAL 1013, Grigio RAL 7035, Argento RAL 9006, Marrone RAL 8017, Verde RAL 6005, Effetto legno, Altro RAL. Con "Altro RAL" si scrive il codice in **COLORE_TAPPARELLA_RAL** (testo).
- Nella tabella il colore compare come riga rientrata sotto la tapparella solo quando una tapparella è scelta, con il menu già aperto; togliendo la tapparella si toglie anche il colore. Il colore va nella descrizione del preventivo.
- Migrazione `0023_colore_tapparella`: solo inserimenti (opzioni e valori), nessun prezzo.

### P.5 Come si ricarica un listino nuovo
`python tools/importa_listino_lst.py <file .LST>` riscrive `migrations/dati/listino_tomellini_2026.json`. Per un listino nuovo si aggiunge una migrazione con un nuovo codice di listino e una nuova data; i prezzi passati non si sovrascrivono.

### P.8 Aggiornamento mensile delle stime (17/12/2026, Mattia: "ogni mese devi cercare e aggiornare le stime degli articoli", scelta "PR mensile da approvare" e "ok procedi")
1. **Quando**: un'attività pianificata di Claude parte il **1° di ogni mese alle 8:00** (ora italiana).
2. **Cosa fa ogni tornata**:
   - ricontrolla le stime già presenti (prezzari regionali dell'anno, listini e prezzi pubblici in rete, fatture e listini dei fornitori già nel CRM);
   - aggiunge le stime per circa **50 articoli nuovi**, un gruppo del listino alla volta (prima i gruppi più usati nei preventivi), finché tutti gli articoli hanno una stima;
   - per ogni stima scrive la **fonte** con il mese (es. "Prezzario Regione Lombardia 2027, voce …, gennaio 2027"). I prezzi da fornitore seguono la regola dell'Allegato M (costo × 1,584). Se una fonte non basta, la stima si segna come "STIMA" e si spiega nella fonte.
3. **Come arriva nel CRM**: la tornata apre una PR con il file `migrations/dati/stime/AAAA-MM.csv` (stesso formato di `stime_consigliate.csv`: `codice_articolo;importo;fonte`) e una migrazione di soli dati che chiama `migrations/stime.py` (`applica_tornata`). Nella PR c'è la tabella delle stime cambiate (prima, dopo, differenza in %). Le stime entrano nel CRM **solo quando Mattia unisce la PR**.
4. **Cosa cambia nel database**: per ogni articolo del file si aggiunge una riga di prezzo uguale a quella in vigore nel listino Tomellini, con la nuova stima, la nuova fonte e `cfg_prz_valido_dal` = data della tornata (Allegato R.4). Il **prezzo nostro non cambia mai** e la riga precedente resta nel database. Una stima uguale alla precedente non aggiunge righe.
5. **Esclusi**: le righe a tabella larghezza × altezza (la stima è a pezzo, al m² o al metro e non si applica a una griglia) e le varianti comprese nel prezzo (senza riga di prezzo): restano "= listino".
6. Nessuna colonna e nessuna tabella nuova.
7. **Da dove si prende la stima** (17/12/2026, Mattia: "se trovi un listino caricato da me i prezzi li carichi da listino, altrimenti cerca su internet" e "la posa inseriscila tu come stima"):
   - **prima** i listini e le fatture che Mattia ha caricato (elenco in `configuratore/listini-fornitori.md` nella cartella dei file del progetto). Calcolo: materiale da listino con gli sconti di Tomellini (AluK: 38% profili, 20% accessori; profili a €/kg con la verniciatura a cartella e i pesi dei manuali, +10% sfrido) **× 1,2** (Allegato M) + officina a 35 €/h + **posa stimata** (ore di cantiere dei tempi di riferimento a 35 €/h + materiali di posa) → **× 1,10** generali **× 1,20** utile;
   - **solo se manca il listino** si cercano prezzari regionali e prezzi in rete;
   - ogni fonte dice quale listino, lo sconto, cosa è STIMA (pesi mancanti, ferramenta non nel listino, ore) e quanta parte della stima è posa (€/m²). Il vetro resta fuori dalla stima dei profili, come nel listino Tomellini.
8. **Tornata di dicembre 2026** (migrazione 0024, file `stime/2026-12.csv`): profili AluK C77K, C77K CS, C67K (finestre e fissi), porta D77, scuri T34 (antone e a libro), lamelle 45P fisse e apribili, smontaggio del vecchio serramento. Esempio C77K a 2 ante 1.200 × 1.400 mm: profili 24,8 kg + 10% × 11,04 €/kg = 301 €; accessori AluK 48 €; ferramenta anta-ribalta 120 € (STIMA); materiale × 1,2 = 563 €; officina 5 h = 175 €; posa 4 h + 25 € = 165 €; totale × 1,32 = 1.192 € → 709 €/m² (a 1 anta 682 €/m²; stima 695 €/m², di cui posa 138 €/m²).
9. **Seconda tornata di dicembre 2026** (migrazione 0026, file `stime/2026-12-b.csv`, Mattia 17/12/2026: "vedo ancora che molti prezzi non hanno le tue stime (tipo inferriate), me la aggiungi?"): stima per tutti i 346 articoli rimasti con prezzo diverso da zero. Fonti: listini AluK dove servono (tinte, lamiere, incontro elettrico, serie dei profili), Prezzari Piemonte e Lombardia 2026 (porte REI, basculanti, serrande, maniglioni), prezzi di mercato pubblicati in rete nel 2026 (inferriate, parapetti, porte interne e blindate, tende, frangisole, zanzariere, tapparelle), e per analogia con le stime già fatte (profili PVC, legno, acciaio, vetri). Dove non c'è una fonte la stima è segnata STIMA. Restano "= listino" gli articoli a prezzo zero, le tabelle L × H e i due articoli "non usare" (PORTONESEZ, PERS 2 ANTE ANTONE).
10. **Stime con l'unità corretta** (migrazione 0028, file `stime/2026-12-c.csv`, 17/12/2026): dopo la correzione delle unità di misura (Allegato P.10, migrazione 0027) si rimettono le stime di 54 articoli nell'unità giusta: porte interne, REI, multiuso e blindate a pezzo (prezzo della porta con posa), battiscopa e parapetti in vetro al metro, 67CL TEST e policarbonato al m². Le stime di una tornata hanno l'ora esplicita, così a parità di data vincono sulle righe inserite prima.

### P.9 Colonna "Prezzo" nella tabella delle varianti (17/12/2026, approvato da Mattia)
- I prezzi del .LST si caricano così come sono (TARLISTINO1), senza maggiorazioni né ricarichi.
- Per gli articoli del listino Tomellini la terza colonna della tabella delle varianti si chiama **"Prezzo"** (non "Maggiorazione") e i valori si scrivono senza "+" (es. "550 €/m²"), perché sono i prezzi degli articoli. Cambia solo la schermata.

### P.10 Unità di misura dal listino (17/12/2026, Mattia)
- Errore trovato da Mattia ("hai importato i prezzi delle porte interne al mq, invece sono cadauno"): l'import seguiva la formula di quantità del programma invece dell'unità di misura (TARUM). Da ora decide l'**unità di misura**:
  - "pz" → a pezzo (anche con formula L×H o L): porte interne, porte REI e multiuso, porte blindate, Bandalux, attuatori REI;
  - "ml" senza formula → al metro di larghezza (L / 1000): battiscopa, parapetti in vetro;
  - "mq" senza formula → al m²: pannello policarbonato 10 mm, profilo 67CL TEST (minimo 2 m²);
  - le altre formule restano: tapparelle al m² con H + 150 mm, imbotte legno al metro di perimetro ((2L + H) / 1000, scelta di Mattia).
- La **scala monotrave** resta in sospeso (scelta di Mattia): per ora resta come importata.
- Migrazione `0027_unita_listino_tomellini` (solo dati): per i 57 articoli corretti si aggiunge una riga di prezzo con il tipo giusto, valida dal 17/12/2026; le righe vecchie restano. Il prezzo consigliato di queste righe torna "= listino" finché la stima non si rifà con l'unità giusta (P.8). Lo strumento `importa_listino_lst.py` segue la stessa regola per i prossimi listini; il file `listino_tomellini_2026.json` della migrazione 0020 resta com'era.

### P.11 Profilo e tinta della persiana sui serramenti (17/12/2026, Mattia)
- Problema trovato da Mattia ("quando aggiungo una persiana in una finestra non mi apre la selezione del gruppo profilo persiana e tinta"): nel listino del programma i serramenti hanno il gruppo "Persiane" ma non "Profilo per persiane" né "Tinta colore scuri", e la persiana come variante vale 0 €/m² (il prezzo sta nel profilo).
- Migrazione `0029_persiane_sulle_finestre` (solo inserimenti): a ogni articolo con il gruppo Persiane si aggiungono le opzioni TOM_PROFILO_PERSIAN e TOM_TINTA_SCURI_NEW con gli stessi articoli, prezzi e stime delle persiane vendute da sole; **nessun valore proposto, il profilo si sceglie ogni volta** (Mattia). Una regola che blocca: con una persiana scelta, profilo e tinta sono obbligatori.
- Nel Dettaglio, su un serramento, profilo e tinta sono righe rientrate sotto la persiana: scelta la persiana si apre il menu del profilo, scelto il profilo compare e si apre la tinta. Togliendo la persiana si tolgono anche profilo e tinta. Sulle persiane vendute da sole restano gruppi normali.

### P.12 Trasporto e smaltimento (18/12/2026, Mattia)
> Dal 29/12/2026 il **trasporto è tolto** (P.17): resta solo lo smaltimento.
- Richiesta di Mattia: "Trasporto metti 10€ a serramento di base, smaltimento 10 euro a mq di base, crea flag selezionabile per tutti i serramenti e persiane", poi "Ok facciamo 25€ al mq lo smaltimento" e "Segna trasporto e smaltimento come voce".
- Su tutti gli articoli dei gruppi serramenti (alluminio, PVC, legno, acciaio, REI) e persiane ci sono due opzioni facoltative con un solo valore: **Trasporto** (`TOM_TRASPORTO`, **10 € a pezzo**) e **Smaltimento** (`TOM_SMALTIMENTO`, **25 €/m²** sulla superficie vera L × H, **senza minimo**). Si moltiplicano per la quantità come le altre voci.
- Nel Dettaglio articolo sono due **caselle** in fondo alla tabella delle varianti, sempre visibili. Nelle configurazioni nuove il **trasporto è già spuntato** e si può togliere (come la serratura dell'Allegato V); lo **smaltimento parte non spuntato** e si spunta a mano (Mattia, 18/12/2026: "intanto lo smaltimento tienilo fuori").
- Non ricevono le maggiorazioni in percentuale della finestra e non hanno la nota "stima da internet". Non si ripetono nel testo dell'articolo: nel preventivo arrivano come **voci a sé** della posizione ("Trasporto", "Smaltimento").
- Prezzi nel listino `LIS-TOM-2026`, validi dal 18/12/2026, senza stima (consigliato "= listino"). Le configurazioni già salvate non cambiano.
- Migrazione `0030_trasporto_smaltimento`: solo inserimenti (opzioni, valori, prezzi). Nessuna colonna e nessuna tabella nuova.

### P.13 Fonte e composizione del prezzo consigliato (23/12/2026, Mattia)
- Richieste di Mattia: "a schermo nella colonna dei prezzi consigliati dobbiamo sapere tu da dove hai ricavato quel prezzo" e "nel consigliato vogliamo vedere costo materiale, ore officina, ore montaggio, 10% costi generali e 20% utile". Approvata con "Ok, composizione su tutti".
- Dal 29/12/2026 il calcolo segue P.17: niente +20% sui fornitori e ore a serramento intero.
- **Fonte breve**, sempre visibile sotto ogni prezzo consigliato: verde = listino o fattura caricati da Mattia, blu = prezzario o sito internet, arancione = "Stima IA: …". Il testo completo della fonte si legge passando con il mouse. Senza dato si legge "Fonte non indicata": non si deduce mai. Il listino interno del CRM (`LIS-…`) non è un listino fornitore.
- **Composizione**: (costo materiale + ore × 30 €, vedi P.14) + 10% costi generali, poi + 20% utile. Il costo materiale comprende il +20% sui fornitori (Allegato M). Si salvano le ore per unità di prezzo; materiale = consigliato ÷ 1,32 − ore × 30 €, così la somma torna sempre al centesimo. Le ore a zero non si scrivono. "(stima)" = ore stimate dall'IA su un prezzo già finito.
- **Riepilogo** sotto la tabella dei prezzi del Configuratore, per tutta la quantità: materiale, ore, generali, utile e, a parte, le voci senza stima o in percentuale.
- Dove si vede: Configuratore, scheda articolo, scheda variante. **I prezzi non cambiano.** Le ore stanno solo nel prezzo consigliato, mai nel prezzo Tomellini (Mattia, 22/12/2026). In stampa solo nel layout "Interno" di Preventivi.
- Colonne nuove in `configuratore.prezzi`, tutte facoltative: `cfg_prz_tipo_fonte_consigliato` (`listino_fornitore`, `internet`, `stima_ia`), `cfg_prz_fonte_breve_consigliato`, `cfg_prz_costo_materiale_consigliato`, `cfg_prz_ore_officina_consigliato`, `cfg_prz_ore_montaggio_consigliato`, `cfg_prz_composizione_consigliato` (`calcolata`, `stimata`).
- Migrazione `0036_fonte_composizione_consigliato`: aggiunge le colonne e le compila per i 377 articoli stimati (file `migrations/dati/fonti_composizioni.csv`), solo dove stima e fonte sono ancora quelle delle tornate del 2026.
- Prezzo consigliato cambiato a mano: si indicano provenienza, fonte breve e ore. Se il consigliato non cambia, resta tutto com'era.
- Tornate mensili (P.8) dal 2027: tipo di fonte, fonte breve, ore e composizione sono obbligatori nel file CSV (`migrations/dati/stime/LEGGIMI.md`); senza, la migrazione si ferma.
- Funzione pubblica in sola lettura `fonti_consigliate(sessione, cfg_cnf_id)`: per ogni voce della configurazione, per un'unità e con i prezzi di oggi, restituisce importo consigliato, fonte e composizione. Lista vuota se il prezzo non si può calcolare.

### P.14 Tariffa oraria a 30 €/h (23/12/2026, Mattia)
- Richieste di Mattia: "imposta di base per tutti i nostri listini tariffa oraria 30 €H, i nostri listini sono già comprensivi di tutto" e "si fai 30 anche per i consigliati".
- Nei prezzi consigliati le ore di officina e di montaggio valgono **30 €/h** (prima 35). Dove questa specifica cita 35 €/h per le stime, dal 23/12/2026 vale 30.
- **I prezzi Tomellini non cambiano** e comprendono tutto, anche il montaggio: il confronto con il consigliato è alla pari.
- **93 stime nate da materiale e ore** (listini AluK, fatture, calcoli e confronti con questi) si ricalcolano: stessi materiali e stesse ore, consigliato più basso, di solito del 5%. File `migrations/dati/stime/2026-12-d.csv`, migrazione `0037_stime_tariffa_30`: righe nuove valide dal 23/12/2026, quelle di prima restano.
- **Le stime prese da prezzari, internet, mercato o da un prezzo di Mattia** tengono il loro importo: cambia solo la divisione tra materiale e manodopera.
- I listini precedenti del CRM (Allegati J, K, M) non si ricalcolano.

### P.16 Quantità fatturate per Preventivi (28/12/2026, Mattia)
- Richiesta di Mattia: "se dal file .lst erano Articoli a pz devono restare pezzi, se erano mq restano mq". Le unità degli articoli coincidono già con quelle del file (`TARUM`).
- Ogni voce del calcolo del prezzo porta anche l'unità (mq, ml, pz) e la quantità fatturata per un pezzo, con il minimo già compreso. Percentuali e prezzi a tabella non hanno unità propria.
- Funzione pubblica in sola lettura `quantita_fatturate(sessione, cfg_cnf_id)`, con il listino di oggi. Vuota per gli articoli a pezzo. Senza un listino in vigore valgono le misure, senza minimo.
- Nessuna colonna nuova; i prezzi non cambiano.

### P.17 Prezzo consigliato a serramento intero e ore di cantiere (29/12/2026, Mattia)
- Richiesta di Mattia: "il listino lasci il nostro prezzo senza suddivisioni, mentre il consigliato lo facciamo con costi materiale, ore officina, 10% costi generali e 20% margine, il montaggio in cantiere lo calcoli tu come da allegato, per tutto quello non indicato lo calcoli tu come stima, vale per tutti i tipi di serramento. Elimina la voce trasporto dai preventivi." Approvata con "ok procedi".
- **Il listino Tomellini non cambia** e non si scompone.
- **Consigliato** = (materiale + ore officina × 30 € + ore cantiere × 30 €) + 10% costi generali, poi + 20% margine. Le stime si segnano "(stima)".
- **Materiale**: €/m² sulla superficie vera L × H, senza il minimo fatturato e **senza più il +20% sui fornitori** (Allegato M, per i consigliati). Per l'alluminio il costo al m² cambia con il tipo di anta secondo il preventivo AluK del 13/10/2026: fisso 0,31, 1 anta 1, 2 ante 1,12, porta finestra 0,66 e 0,70; 3 e 4 ante stimate. Per gli altri materiali è uguale per tutti i tipi.
- **Ore di officina a serramento intero** (foglio di Mattia del 23/12/2026; PVC, REI, 3 e 4 ante sono stime):

| Materiale | Fisso | 1 anta | 2 ante | 3 ante | 4 ante | Porta 1 | Porta 2 | Scorrevole |
|---|---|---|---|---|---|---|---|---|
| Alluminio | 3 | 5 | 7 | 9 | 11 | 8 | 10 | 24 |
| Legno | 11 | 16 | 20 | 24 | 28 | 25 | 30 | 40 |
| Acciaio | 5 | 10 | 20 | 30 | 40 | 20 | 30 | 30 |
| PVC | 3 | 4,5 | 6,5 | 8 | 10 | 7 | 9 | 21 |
| REI | 4,5 | 7,5 | 10,5 | 13,5 | 16,5 | 12 | 15 | 36 |

  Il tipo si legge dalle ante disegnate o dal nome dell'articolo. Ogni anta fissa accanto a quelle apribili aggiunge le ore del fisso; i profili curvi valgono × 1,5 (stime). Facciate, rivestimenti ed Europrofili restano a ore al m².
- **Ore di cantiere, trasporto compreso** (foglio "trasporto e montaggio" di Mattia del 29/12/2026), per ciascun operatore:

| Che cosa | Operatori | Ore | Origine |
|---|---|---|---|
| Serramenti, ogni 2 pezzi contati su tutto il preventivo | 2 | 4 | foglio |
| Scuri e persiane, a pezzo | 1 | 2 | foglio |
| Zanzariere, a pezzo | 1 | 1 | foglio |
| Porte blindate, a pezzo | 2 | 4 | foglio |
| Porte interne | 1 | 3 | stima |
| Porte REI e multiuso | 2 | 3 | stima |
| Portoni e serrande | 2 | 8 | stima |
| Tapparelle, cassonetti, tende e frangisole, controtelai, imbotti, monoblocchi | 1 | 1 | stima |
| Inferriate | 2 | 1 | stima |
| Parapetti e recinzioni, al metro | 2 | 1 | stima |
| Corrimano, al metro | 1 | 0,5 | stima |
| Scale | 2 | 16 | stima |
| Bancali, vetri e maniglie venduti da soli | 1 | 0,5 | stima |

- Le ore di cantiere dipendono da tutto il preventivo: il conto esatto e le correzioni a mano stanno in **Preventivi**. Il Configuratore mostra a parte una **media** (4 ore di lavoro a serramento) nel totale consigliato. Motori, automazioni e altri accessori tengono la loro posa nella voce. "Solo fornitura" = 0 ore.
- Funzione pubblica in sola lettura `ore_cantiere(sessione, righe)`. `fonti_consigliate` non comprende il montaggio in cantiere.
- **Trasporto tolto**: l'opzione `TOM_TRASPORTO` è archiviata, non cancellata. Le configurazioni già salvate lo mostrano ancora; se si modificano, la voce si toglie senza errori.
- Migrazioni di soli dati: `0038_consigliato_a_serramento` (tornata `2026-12-e.csv`, 377 articoli, righe nuove dal 29/12/2026, quelle di prima restano) e `0039_archivia_trasporto`. Nessuna colonna e nessuna tabella nuova; `cfg_prz_composizione_consigliato` accetta anche `serramento_calcolata` e `serramento_stimata`.
- Da migliorare quando ci saranno i documenti: preventivo AluK di uno scorrevole, listini fornitori di legno e acciaio.

## Allegato Q — Disegno e aperture (Revisione 15)

> Stato: **APPROVATA** (16/12/2026, Mattia: "Sì, procedi" sulla proposta rivista). Origine: tappa 1 "Disegno e aperture" del nuovo preventivatore: si prendono le funzioni dei software per serramentisti, senza marchio, grafica o testi di altri programmi.
> Risposte di Mattia: "calcola tu limiti di peso da schede tecniche dei serramenti", "ok inglesine nel disegno", "non caricare schemi disegni", "le foto per adesso teniamole in attesa".
> Nessuna colonna e nessuna tabella nuova, nessuna migrazione: le aperture sono valori dell'anta, traversi e inglesine stanno dentro `cfg_cnf_ante` (JSONB), i limiti di peso sono nel codice (`regole.py`).

### Q.1 Aperture nuove
Si scelgono con un clic sull'anta o nella riga "Anta n" della tabella, per gli articoli del listino Tomellini (i prodotti CRM con l'opzione APERTURA restano con le aperture di prima):
- **fissa nel telaio** (`fissa_telaio`, vetro nel telaio senza il profilo dell'anta); "fissa" resta e vale fisso nell'anta;
- **porta a spingere** (`battente_esterna`), con il lato delle cerniere; "battente" vale anche come porta a tirare;
- **ribalta con maniglia** in basso, a destra o a sinistra (`ribalta_maniglia_basso`, `_destra`, `_sinistra`); "ribalta" resta con la maniglia in alto;
- **scorrevole**, **alzante scorrevole**, **traslante** (`scorrevole`, `alzante_scorrevole`, `traslante`): il lato indica verso dove scorre l'anta per aprirsi ed è obbligatorio;
- **bilico orizzontale** e **verticale**.
- **Maniglione antipanico** per le ante battenti e a spingere (campo `antipanico` dell'anta).

Simboli neri: freccia orizzontale per le scorrevoli, con il gradino per l'alzante, con la ribalta per il traslante; rombo con l'asse tratteggiato per il bilico; punta verso la maniglia per i vasistas; linee tratteggiate dall'interno per le ante che si aprono verso l'esterno; barra per l'antipanico.
Per regole e listino dei prodotti CRM le aperture nuove valgono come quelle di prima: fisse come "fissa", vasistas come "ribalta", le altre come "battente".

### Q.2 Traversi, inglesine e quote
- Ogni anta può avere fino a 4 **traversi** orizzontali (`traversi_mm`, altezze in mm dal basso dell'anta) e le **inglesine** (`inglesine_righe` × `inglesine_colonne`, fino a 10 × 10). Si disegnano soltanto, tagliati sulla forma del vetro (arco e trapezio compresi): **il prezzo non cambia**, le inglesine restano la variante del listino al m².
- Un traverso fuori dall'anta blocca il salvataggio.
- **Quote**: con più ante il disegno scrive la larghezza di ogni anta sotto il disegno; scrive anche l'altezza del sopraluce o sottoluce (a sinistra) e quella di ogni traverso.
- La descrizione dei prodotti CRM nomina le aperture nuove, l'antipanico, i traversi e le inglesine.

### Q.3 Peso dell'anta (articoli del listino Tomellini)
Peso stimato di ogni anta apribile = larghezza × altezza dell'anta × 2,5 kg/m² per mm di vetro + perimetro × peso del profilo (alluminio e acciaio 3 kg/m, PVC 2,5, legno 2: stima). I mm di vetro si leggono dal nome della variante scelta nel gruppo Vetri (es. "Doppio vetro 3+3 camera con gas 3+3" = 12 mm; camere, PVB e classi EI non contano). Il materiale viene dal gruppo del profilo.

| Materiale | Battente / anta-ribalta | Porte | Scorrevoli e alzanti | Fonte |
|---|---|---|---|---|
| Alluminio | 180 kg | 180 kg (D77: 150) | 300 kg | C77K, Allegato A (kit peso compreso dal 14/12); D77, Allegato J; scorrevoli **stima** |
| Acciaio (Secco) | 150 kg (130 con cerniere a scomparsa) | 300 kg | 400 kg | Serramenti News 10/06/2015 (ferramenta AGB per EBE), scheda EBE 65 |
| PVC | 130 kg | 130 kg | 300 kg | **stima**: portata della ferramenta anta-ribalta standard (Veka non pubblica il dato) |
| Legno | 130 kg | 130 kg | 300 kg | **stima**: come sopra |

- Un profilo scorrevole (SC70, SC140, scorrevoli, Veka Move e Motion) usa sempre il limite delle scorrevoli.
- Il superamento dà un **avviso**, non blocca il salvataggio. REI e articoli senza vetro riconoscibile: nessun controllo.

### Q.4 Restano fuori
Schemi di apertura e disegni tipo del vecchio programma (Mattia: non caricarli); foto di articoli e varianti (in attesa); fuori squadra a 4 lati liberi e oblò; trasmittanza Uw (tappa 2).

## Allegato R — Sezione Articoli (Revisione 16)

> Stato: **APPROVATA** (16/12/2026). Mattia ha chiesto "un nuovo modulo chiamato articoli, collegato ai preventivi, dove sia possibile configurare gli articoli singolarmente e quelli esistenti", con descrizione interna e descrizione preventivo, unità di misura di vendita, tipo di calcolo del prezzo, "nascondi in PDF" e "inclusione importo in altro articolo". Ha scelto di farla come **sezione Articoli dentro il Configuratore**, sulle tabelle che esistono già, poi ha risposto alle domande e ha detto "Ok, procedi".
> Nessun modulo nuovo, nessuna tabella nuova: il registro di CLAUDE.md non cambia. Si aggiungono solo 4 colonne. Nulla si rinomina o si cancella; un articolo tolto si **archivia**.

### R.1 Cosa è un articolo
Un articolo è una **voce** del catalogo (`configuratore.prodotti`): i 350 articoli `TOM-…` del listino TOMELLINI NEW (Allegato P), quelli creati dalla sezione Articoli e i prodotti creati prima nel CRM. Le varianti (profili, vetri, colori…) restano valori dei gruppi di varianti, come oggi; il loro prezzo si modifica dentro l'articolo.

### R.2 Schermata "Articoli"
Voce di menu nel Configuratore (`/configuratore/articoli`).
- **Elenco** per gruppo, con ricerca per codice o descrizione e filtro attivi / archiviati.
- **Scheda articolo** con i campi di R.3, i prezzi della voce e delle varianti (R.4).
- Pulsanti: **Nuovo articolo**, **Duplica** (copia campi, gruppi di varianti con le varianti, regole e prezzi in vigore, con un codice nuovo), **Archivia** / **Ripristina**.
- Un articolo archiviato non compare più nel configuratore; le configurazioni e i preventivi già fatti restano come sono.
- Un articolo nuovo o duplicato riceve come codice esterno il proprio codice, così il configuratore lo mostra insieme agli articoli del listino Tomellini.

### R.3 Campi dell'articolo
| Campo sullo schermo | Colonna | Note |
|---|---|---|
| Codice | `cfg_prd_codice` | unico; si sceglie alla creazione e poi non cambia |
| Gruppo | `cfg_prd_cfg_cat_id` | |
| Nome breve | `cfg_prd_nome` | |
| Descrizione preventivo | `cfg_prd_descrizione` | testo che va nella riga del preventivo e nel PDF (come oggi) |
| **Descrizione interna** | `cfg_prd_descrizione_interna` | **nuova**, testo; vista solo da Ufficio e Amministratore, mai nel PDF |
| Unità di misura di vendita | `cfg_prd_unita_misura` | pz, mq, ml, mm, a corpo, ore. "mm" è solo l'unità mostrata, non un tipo di calcolo |
| Tipo di calcolo del prezzo | `cfg_prz_tipo` della riga base | vedi R.4 |
| Limiti di misura | `cfg_prd_larghezza_min_mm` … `cfg_prd_altezza_max_mm` | |
| **Nascondi nel PDF** | `cfg_prd_nascondi_pdf` | **nuova**, booleano, predefinito no |
| **Importo compreso in un altro articolo** | `cfg_prd_importo_compreso` | **nuova**, booleano, predefinito no |
| Stato | `cfg_prd_stato` | attivo / archiviato |

Le bandierine stanno solo sull'articolo, non sulle varianti (Mattia, 16/12/2026).

### R.4 Prezzi
- Si modificano il **prezzo nostro** e il **prezzo consigliato** con la sua fonte, per la voce e per ogni variante dell'articolo.
- Tipi di calcolo che si scelgono nella scheda: **pezzo**; **mq** = larghezza × altezza in m², in automatico dalle misure, con il minimo; **ml** = metri lineari in automatico dalla larghezza (tipo `ml_larghezza`, con il minimo); **a corpo** (tipo `corpo`, prezzo fisso a riga); **ore** (tipo `ore`, prezzo × ore scritte come quantità). Le righe a tabella L × H, a formula, a perimetro e le maggiorazioni restano come sono e si possono cambiare solo nell'importo.
- Un prezzo cambiato **non sovrascrive** quello vecchio: si aggiunge una riga con la data da cui vale, nella nuova colonna `cfg_prz_valido_dal` (data; vuota = vale da inizio listino). Per ogni voce o variante il calcolo usa la riga più recente con data uguale o precedente al giorno del calcolo; a parità di data vince l'ultima inserita. Le configurazioni già salvate tengono il prezzo che avevano.
- Per togliere un prezzo si mette 0.
- Un articolo nuovo riceve il prezzo nel listino pubblicato più recente in vigore; un articolo duplicato nello stesso listino dell'originale.

### R.5 Collegamento ai Preventivi
Il Configuratore espone le due bandierine in `ProdottoInfo` e in `ConfigurazionePrezzata` (`nascondi_pdf`, `importo_compreso`), e la descrizione interna in `ProdottoInfo`. Preventivi le legge solo tramite `service.py` e le usa come valore proposto della riga; l'ufficio può cambiarle riga per riga. In Preventivi servono due colonne, da approvare nel thread del modulo Preventivi: `pre_rig_nascondi_pdf` (la riga non si stampa, il totale non cambia) e `pre_rig_compresa_in_pre_rig_id` (la riga in cui è compreso l'importo: nel PDF la riga principale mostra il prezzo comprensivo, la riga compresa compare senza prezzo con "compreso").

### R.6 Permessi
- **Amministratore**: crea, modifica, duplica, archivia e ripristina articoli e cambia i prezzi.
- **Ufficio**: vede gli articoli (compresa la descrizione interna), non modifica (Mattia, 16/12/2026). Dal 29/12/2026 non li vede più: vedi Allegato AE.

### R.7 Funzioni ed endpoint
- `service.elenca_articoli(filtri)`, `get_articolo(cfg_prd_id)`, `crea_articolo(dati, utente_id)`, `modifica_articolo(cfg_prd_id, dati, utente_id)`, `duplica_articolo(cfg_prd_id, codice, nome, utente_id)`, `archivia_articolo` / `ripristina_articolo(cfg_prd_id, utente_id)`, `nuovo_prezzo_articolo(cfg_prd_id, dati, utente_id)`. Ogni modifica va in `core.audit`.
- API `/api/configuratore/articoli`: GET elenco e scheda (Ufficio), POST / PUT / duplica / archivia / ripristina / prezzi (solo Amministratore).
- Migrazione 0021: solo le 4 colonne nuove, facoltative (`cfg_prd_descrizione_interna`, `cfg_prd_nascondi_pdf` e `cfg_prd_importo_compreso` con predefinito falso, `cfg_prz_valido_dal`).

### R.8 Catalogo per gruppi, senza serrande e parapetti nei serramenti (17/12/2026)
Mattia: "i prodotti della sezione catalogo e listini devono essere modificabili e catalogati per i gruppi come da listino importato, inoltre nel configuratore nella sezione vetri e accessori togli serrande e parapetti", poi "ok procedi".
- **Catalogo e listini**: prodotti divisi per gruppo, prima i gruppi del listino Tomellini nell'ordine del listino, poi quelli creati prima nel CRM; ogni prodotto ha **Modifica**, che apre la sua scheda articolo (R.2).
- **Serrande e parapetti**: migrazione 0022 di soli dati. I gruppi di varianti "Serrande" (`TOM_SARACINESCE_NEW`) e "Parapetti - recinzioni - Cancelli" (`TOM_PARAPE_E_RECINZ`) sono **archiviati** come opzioni dei 15 articoli del gruppo "Serramenti alluminio"; non si cancella nulla. Le scale tengono i parapetti. Serrande e parapetti restano vendibili come articoli a sé.
- **Prezzo base a 0**: nel dettaglio prezzi del configuratore la riga "Prezzo base" non si mostra quando vale 0 (voci del listino Tomellini, dove il prezzo viene dalle varianti). Nella scheda articolo resta, per poterlo impostare (Mattia, 17/12/2026: "si nascondi").
- **Nome del gruppo tolto davanti alle varianti** (Mattia, 17/12/2026: "dai nomi degli articoli togli le voci dei gruppi", "ovunque"): per gli articoli del listino Tomellini (opzioni `TOM_…`) il dettaglio prezzi mostra solo il nome della variante, per esempio "B Box Duo 136mm Oscurante + filtrante e motore radio" invece di "Tende - Oscuranti - Veneziane - pellicole: B Box Duo …". Nella scheda articolo le varianti si scelgono divise per gruppo. I prodotti creati prima nel CRM restano "Opzione: valore". Per le voci dei preventivi lo stesso cambio lo fa il modulo Preventivi. I dati salvati non cambiano.

## Allegato S — Disegno per gruppo di articoli (Revisione 17)

> Stato: APPROVATA (17/12/2026, Mattia: "Ok, poi le porte").
> Richiesta di Mattia (17/12/2026): "le immagini delle finestre vanno bene solo selezionando i gruppi serramenti legno acciaio alluminio etc, per il gruppo porte devi creare configuratore porte, per inferriate configuratore [inferriate] etc etc". Precisazione: "se nel serramento aggiungo la voce inferriata, devo poter configurare l'inferriata, se aggiungo persiana devo poter modificare disegno persiana, se invece sono articoli singoli esempio solo persiana, disegna solo persiana".

### S.1 Disegno della finestra solo per i serramenti
- Il disegno della finestra, il numero di ante, le aperture (Allegato Q), i traversi e le inglesine valgono **solo** per gli articoli dei gruppi dei serramenti: Serramenti alluminio (`TOM_SERRAMENTI`), Serramenti PVC (`TOM_SERRAMENTI_PVC`), Serramenti legno (`TOM_SERRAMENT_LEGNO`), Serramento in acciaio (`TOM_SERRAMENT_ACCIA`), Serramenti REI (`TOM_SERR_REI`). I prodotti creati prima nel CRM (categorie `SERRAMENTI*`, es. C77K, D77) tengono il loro disegno.
- Negli altri gruppi il Dettaglio mostra solo voce, misure, quantità e varianti: niente disegno, niente ante. Le ante eventualmente inviate si ignorano (non si salvano e non danno avvisi di peso).
- `ProdottoInfo` ha il campo calcolato `con_disegno` (vero per i serramenti). Nessuna colonna e nessuna migrazione.
- `disegno_configurazione` e l'anteprima restituiscono un testo vuoto per gli articoli senza disegno: al preventivo e nel PDF non arriva il disegno della finestra (il PDF già salta un disegno vuoto; nella scheda del preventivo la miniatura va nascosta quando il disegno è vuoto, a cura del modulo Preventivi).

### S.2 Dopo: un disegno per ogni famiglia
Ogni famiglia avrà un solo disegno con le sue scelte, usato in due modi: **articolo da solo** (si disegna solo quello, es. solo la persiana) e **variante di un serramento** (compare nel disegno della finestra e le sue scelte stanno come righe rientrate sotto la variante). Una famiglia alla volta, ognuna con un allegato da approvare. Ordine scelto da Mattia: prima le **porte** (porte interne, blindate, REI e multiuso), poi inferriate, parapetti e cancelli, persiane, portoni e serrande, tapparelle/zanzariere/tende. Restano senza disegno vetri, maniglie, accessori, cassonetti, imbotti, monoblocchi, bancali, scale, corrimano, inglesine, pannelli, modifiche disegno.

## Allegato T — Configuratore porte (Revisione 18)

> Stato: APPROVATA (17/12/2026, Mattia: "Sì, procedi"). Prima famiglia dell'Allegato S, S.2.
> Decisioni: ante, tipo e pannello si leggono dal nome della voce; gli scorrevoli senza "a ridosso" sono a scomparsa; il "Portone scorrevole REI 120" resta con le porte (scorrevole a ridosso a 1 anta) finché non si fanno i portoni.

### T.1 Quali articoli

Gruppi del listino: **Porte interne** (33 voci), **Porte e portoncini blindati** (5), **Porte REI e multiuso** (15).
Hanno il disegno della porta solo le voci che sono porte (nel nome compare "porta", "portoncino" o "portone"). Le altre voci di questi gruppi restano senza disegno, come oggi: battiscopa, maggiorazione cassa alluminio, serratura motorizzata, elettromagnete.

### T.2 Cosa si legge dal nome della voce (niente da scegliere)

Le voci del listino dicono già com'è fatta la porta, per esempio "Porta interna lavorata scorrevole 2 ante A RIDOSSO" o "Porta interna REI 60 1 anta con oblò". Quindi il disegno parte da lì:

| Nel nome | Nel disegno |
|---|---|
| 1 anta / 2 ante | numero di ante (2 ante divise a metà) |
| battente (o niente) | anta a battente |
| scorrevole | scorrevole **a scomparsa** (controtelaio tratteggiato nel muro accanto) |
| scorrevole A RIDOSSO | scorrevole **esterno muro** (binario sopra, anta davanti al muro) |
| a libro / a SOFFIETTO | anta piegata (zig-zag) |
| ROTOTRASLANTE | anta che ruota e trasla (simbolo proprio) |
| liscia / lavorata | pannello liscio oppure con due riquadri (bugne) |
| CON VETRO | riquadro vetro nel pannello |
| con oblò | oblò rotondo |
| blindato | maniglia + pomolo, soglia |
| REI 60 / 120 / multiuso | maniglione o maniglia, sigla REI piccola nel disegno |

### T.3 Cosa si sceglie (nella sezione "Apertura", come per le finestre)

Per ogni anta, una tendina:
- **battente**: "a tirare, cerniere a sinistra", "a tirare, cerniere a destra", "a spingere, cerniere a sinistra", "a spingere, cerniere a destra" (vista dal lato da cui si tira);
- **2 ante battenti**: quale anta è la principale (con maniglia) e quale la semifissa;
- **scorrevole**: "apre verso sinistra" / "apre verso destra".

Misure: larghezza × altezza come oggi; una porta nuova parte da 900 × 2100 mm (1 anta) o 1400 × 2100 mm (2 ante). Le ante hanno sempre la stessa larghezza. Niente traversi, inglesine né peso dell'anta per le porte.
Il **prezzo non cambia**: resta quello della voce e delle varianti del listino.

### T.4 Come si salva e cosa arriva al preventivo

- Ante e verso si salvano nelle ante della configurazione (`cfg_cnf_ante`, colonna già esistente) con le aperture che ci sono già (battente, battente_esterna = a spingere, scorrevole) più "a libro" e "rototraslante".
- Il disegno della porta arriva al preventivo e al PDF come quello delle finestre.
- Nella descrizione della voce, sotto le misure, una riga "Apertura: a tirare, cerniere a sinistra" (con 2 ante anche principale/semifissa; per scorrevoli, libro e rototraslante "si apre verso …").
- **Nessuna colonna nuova e nessuna migrazione.**

### T.5 File che cambiano

| File | Cosa |
|---|---|
| `docs/specifiche/03-configuratore.md` | Allegato T (Revisione 18) |
| `backend/.../configuratore/porte.py` (nuovo) | lettura del nome della voce → ante, tipo, pannello |
| `backend/.../configuratore/disegno.py` | disegno della porta (cassa, anta, pannello, vetro/oblò, maniglia, simboli di apertura e scorrimento) |
| `backend/.../configuratore/schemas.py` | `ProdottoInfo.tipo_disegno` calcolato ("finestra", "porta" o vuoto); aperture "libro" e "rototraslante" |
| `backend/.../configuratore/service.py` | porte: ante proposte dal nome, controlli del verso, disegno porta |
| `backend/.../configuratore/tests/test_porte.py` (nuovo) | lettura dei nomi di tutte le 47 porte e disegni |
| `frontend/.../configuratore/Configura.tsx`, `api.ts` | per le porte: disegno + tendine di apertura della porta, senza numero di ante (viene dal nome) né traversi/inglesine |

## Allegato U — Configuratore inferriate (Revisione 19)

> Stato: APPROVATA (17/12/2026, Mattia: "Sì, procedi"). Seconda famiglia dell'Allegato S, S.2.
> Decisioni: "disegno semplice" fisso (barre a circa 120 mm, 2 traversi); nella vista interna della finestra l'inferriata si vede in grigio chiaro; colonna nuova `cfg_cnf_varianti_disegno` (migrazione 0025).

### U.1 Dove compaiono le inferriate

- **Articolo da solo**, gruppo Inferriate (3 voci): "Inferriata fissa a disegno semplice" (350 €/m²), "Inferriata apribile a disegno semplice" (550 €/m²), "Inferriata apribile a disegno semplice DOPPIO SNODO" (600 €/m²). In questo caso si disegna **solo l'inferriata**.
- **Variante di un serramento**: il gruppo di varianti "Inferriate" è già nei 38 serramenti in alluminio, PVC e legno. Quando lo si sceglie, l'inferriata compare **nel disegno della finestra** e le sue scelte stanno in righe rientrate sotto la variante.

### U.2 Disegno

- Telaio in piatto lungo il perimetro, **barre verticali** a passo di circa **120 mm** (il numero si calcola dalla larghezza) e **2 traversi orizzontali** a 1/3 e 2/3 dell'altezza: il "disegno semplice" del listino.
- **Fissa**: un solo pannello.
- **Apribile**: 1 o 2 ante con le cerniere sul lato scelto e la serratura al centro (o sul lato maniglia, con 1 anta).
- **Doppio snodo**: ogni anta si piega in due (linea di snodo tratteggiata), per aprirla tutta contro il muro.
- Colore grigio scuro (ferro verniciato); la tinta scelta nella variante "Tinta" non cambia il disegno.
- **Sopra la finestra**: vista esterna, inferriata davanti alla finestra in tratto pieno; vista interna, la stessa in grigio chiaro, dietro il vetro.

### U.3 Cosa si sceglie

| Scelta | Valori | Proposto |
|---|---|---|
| Ante | fissa (per la voce "fissa"); 1 o 2 ante (per le apribili) | 2 ante se larghezza oltre 1.000 mm, altrimenti 1 |
| Lato cerniere (1 anta) | sinistra / destra (vista dall'esterno) | sinistra |

Le misure sono quelle della voce: da sola si scrivono, come variante sono quelle della finestra. Il **prezzo non cambia**: resta quello al m² del listino.

### U.4 Come si salva

- Articolo da solo: ante e lato nelle ante della configurazione (`cfg_cnf_ante`, colonna già esistente), come per le porte.
- Variante di un serramento: le ante della configurazione sono già della finestra, quindi serve **una colonna nuova**, facoltativa, `cfg_cnf_varianti_disegno` (JSONB) con le scelte di disegno delle varianti, per esempio `{"TOM_INFERRIATE_NEW": {"ante": 2}}`. Servirà anche per persiane, tapparelle e zanzariere più avanti. Migrazione **0025**, che aggiunge solo la colonna.
- Il disegno arriva al preventivo e al PDF come quello di finestre e porte.

### U.5 File che cambiano

| File | Cosa |
|---|---|
| `docs/specifiche/03-configuratore.md` | Allegato U (Revisione 19) |
| `migrations/versions/0025_varianti_disegno.py` (nuovo) | colonna `cfg_cnf_varianti_disegno` JSONB facoltativa |
| `models.py`, `schemas.py` | colonna nuova; `DatiConfigurazione.varianti_disegno`; `ProdottoInfo.tipo_disegno = "inferriata"` |
| `disegno.py` | `svg_inferriata` (da sola) e inferriata sopra la finestra |
| `service.py` | inferriata da sola e come variante: ante proposte, controlli, disegno, salvataggio |
| `tests/test_inferriate.py` (nuovo) | disegni, scelte, salvataggio |
| `frontend/.../Configura.tsx`, `api.ts` | righe "Ante" e "Lato cerniere" (da sola) o rientrate sotto la variante Inferriate (nel serramento) |
- In `ConfigurazionePrezzata` e in `DatiConfigurazione` il campo `varianti_disegno` (per codice dell'opzione: `ante` 1 o 2, `lato` delle cerniere con 1 anta, visto dall'esterno). Nella descrizione una riga "Ante: …" (inferriata da sola) o "Inferriata: …" (variante), solo per le apribili.

## Allegato V — Serratura di sicurezza nelle porte dei serramenti (Revisione 20)

> Stato: APPROVATA (17/12/2026). Mattia: "inserisci sempre accessori serratura di sicurezza 3 punti", "in tutte le porte dei serramenti", "Sì, procedi" e poi "dai però la possibilità di toglierlo".

- **Accessorio**: "Serratura sicurezza per profilo D77 porta ingresso" (`SERR_SIC_ALL_D77`, gruppo Accessori ferramenta `TOM_ACCES_FERR`, "Serratura di sicurezza a 3 punti"), 150 € al pezzo dal listino. Nessun articolo nuovo.
- **Porte**: le 11 voci porta dei gruppi serramenti:
  - Alluminio: porta 1 anta e 2 ante.
  - PVC: porta 1 anta e 2 ante, Porta Uscita emergenza PVC.
  - Legno: porta ingresso e porta 2 ante.
  - Acciaio: porta ingresso.
  - REI: porta 1, 2 e 3 ante.

  Anche le porte in legno hanno questa serratura a 3 punti. Restano escluse le porte interne, REI e multiuso, i portoncini blindati (che hanno già la serratura) e le porte finestre.
- **Funzionamento**: in ogni configurazione nuova di queste porte la serratura è **già scelta** negli Accessori ferramenta e **si può togliere** come ogni altro accessorio. Il configuratore non la rimette da solo e le configurazioni già salvate non cambiano. `OpzioneInfo.valori_proposti` (campo calcolato) indica i valori già scelti. Nessuna colonna e nessuna migrazione.

## Allegato W — Persiana nel disegno del serramento (Revisione 21)

> Stato: APPROVATA (18/12/2026). Mattia: "non vedo la modifica al disegno se inserisco la persiana", poi "Sì, procedi" sulla proposta.

- **Cosa**: la persiana scelta nel gruppo "Persiane" (`TOM_PERSIANE_NEW`) di un serramento si disegna con le ante aperte ai lati della finestra, nel colore esterno, come lo scuro dell'Allegato H. Prima si disegnava solo con la vecchia scelta "Scuro" dei prodotti CRM.
- **Dal nome della voce** (`persiane.py`):
  - Ante: 1 anta tutta da un lato; 2 ante una per lato; 3 ante due da un lato e una dall'altro.
  - A libro ogni anta si piega in due: 1 anta (anche "e mezza") = 2 pannelli da un lato; 2 ante = 2 per lato; 3 ante = 2 + 1; 4 ante = 2 per lato.
  - Tipo: "lamelle apribili" = lamelle orientabili, "lamelle" = lamelle fisse; antone, doghe, bugnata e monegina = a doghe.
  - "Monegina interna": si disegna solo nella vista interna.
- **Lato persiana**: se le ante sono diverse sui due lati (1 anta, 1 anta e mezza, 3 ante) nel Dettaglio compare la riga rientrata "Lato persiana" (sinistra o destra, vista dall'esterno, proposta sinistra), salvata in `cfg_cnf_varianti_disegno` come per l'inferriata (Allegato U). La descrizione aggiunge "Persiana: 2 ante a sinistra, 1 anta a destra (viste dall'esterno)".
- Le configurazioni già salvate con una persiana la mostrano nel disegno, con il lato proposto. La persiana venduta da sola (articolo singolo) avrà il suo disegno con la famiglia persiane. Nessuna colonna e nessuna migrazione.

## Allegato X — Configuratore parapetti e cancelli (Revisione 22)

> Stato: APPROVATA (18/12/2026, Mattia: "1 ok 2 ok 3 ok 4 solo dritto"). Terza famiglia dell'Allegato S, S.2.
> Decisioni: compresi cancelli e recinzione (stesso gruppo del listino); inclinati con pendenza fissa di circa 30° e lunghezza misurata lungo la pendenza (quella del corrimano); cancello carraio battente a 2 ante o scorrevole; parapetto in vetro sempre dritto, su un solo lato (niente parapetto a L).

### X.1 Quali articoli

Gruppo del listino **Parapetti - recinzioni - cancelli** (`TOM_PARAPE_E_RECINZ`), 13 voci, **solo articoli a sé** (nei serramenti il gruppo è archiviato, Allegato R.8; le scale tengono i parapetti come variante ma restano senza disegno):
- parapetti in vetro 8+8: senza corrimano (profilo di protezione), con corrimano inox, con corrimano inox e LED (al metro);
- parapetti dritti in ferro o inox h 1000 o h 700 e inclinati in ferro h 1000, con corrimano ferro, legno o inox (al metro);
- recinzione in acciaio verniciato (al metro);
- cancello pedonale a 2 ante e cancello carraio manuale (al m²).

### X.2 Cosa si legge dal nome della voce

Vetro 8+8, materiale (ferro verniciato o acciaio inox), corrimano (inox, legno, ferro o nessuno), LED, dritto o inclinato, altezza (h1000mm / h700mm), recinzione, cancello pedonale (2 ante) o carraio. Niente da scegliere per queste cose.

### X.3 Disegno (vista di fronte)

- **Ferro/inox "disegno semplice"**: montanti a passo di circa 1.000 mm, traverso basso e alto, bacchette verticali con luce di circa 100 mm, corrimano sopra (marrone se in legno, grigio chiaro se inox, grigio scuro se ferro).
- **Vetro**: lastre azzurro chiaro a moduli di circa 1.000 mm, profilo di base, corrimano inox o profilo di protezione, LED come linea gialla sotto il corrimano.
- **Inclinato**: lo stesso disegno in pendenza di circa 30°, con le bacchette sempre verticali; la larghezza scritta è la lunghezza lungo la pendenza.
- **Recinzione**: pannelli bacchettati tra montanti a passo di circa 2.000 mm.
- **Cancello**: telaio, bacchette e traverso; 2 ante con cerniere ai lati e serratura al centro; lo scorrevole con il binario a terra e la freccia di scorrimento.
- Il disegno è lo stesso nella vista interna ed esterna; per i cancelli la vista interna è specchiata.

### X.4 Cosa si sceglie

| Voci | Scelta | Valori | Proposto |
|---|---|---|---|
| Parapetti inclinati | Sale verso | sinistra / destra (vista di fronte) | destra |
| Cancello carraio | Apertura | 2 ante battenti / scorrevole verso sinistra / scorrevole verso destra | 2 ante battenti |

Le altre voci non hanno scelte. Misure: per parapetti e recinzione la larghezza è la **lunghezza** (prezzo al metro) e l'altezza parte da quella del nome (1.000 o 700 mm, recinzione 1.500 mm) e serve solo al disegno; i cancelli partono da 1.500 × 1.800 mm (pedonale) e 4.000 × 1.800 mm (carraio). Il **prezzo non cambia**: resta quello della voce del listino.

### X.5 Come si salva e cosa arriva al preventivo

- Le scelte stanno nelle ante della configurazione (`cfg_cnf_ante`, colonna già esistente): inclinati = una sola voce con `lato` = verso in cui sale; cancelli = 2 ante battenti (cerniere a sinistra e a destra) oppure un'anta scorrevole con `lato` = verso di apertura. Gli altri parapetti non hanno ante.
- `ProdottoInfo.tipo_disegno` = "parapetto" (parapetti e recinzione) o "cancello", con `ProdottoInfo.parapetto` (`ParapettoInfo`: tipo, vetro, materiale, corrimano, led, inclinato, altezza_mm).
- Il disegno arriva al preventivo e al PDF come quello di finestre, porte e inferriate.
- Nella descrizione, sotto le misure, una riga solo dove c'è una scelta: "Sale verso destra" o "Apertura: scorrevole verso sinistra" / "Apertura: 2 ante battenti".
- **Nessuna colonna nuova e nessuna migrazione.**

### X.6 File

`parapetti.py` (nuovo, lettura del nome), `disegno.py` (`svg_parapetto`, `svg_cancello`), `schemas.py`, `service.py`, `tests/test_parapetti.py` (nuovo), frontend `Configura.tsx` e `api.ts`.

## Allegato Y — Configuratore zanzariere (Revisione 24)

> Stato: APPROVATA (18/12/2026). Mattia: "Facciamo le zanzariere", poi sulle domande "1 ok 2 esterno 3 fai come vuoi". Famiglia "Tapparelle, zanzariere, tende" dell'Allegato S, S.2 (le tapparelle hanno il loro allegato).

### Y.1 Quali articoli

Gruppo del listino **Zanzariere** (`TOM_ZANZARIERE_NEW`), 7 voci al m² con il loro minimo: verticale apribile (120 €/m², min 1,5), verticale ECOBONUS (150, min 1,5), orizzontale apribile (170, min 1,8), orizzontale ECOBONUS (200, min 1,8), verticale motorizzata (200, min 2), verticale motorizzata grandi dimensioni (200, min 3), fissa (50, min 1,5).

- **Articolo da solo**: si disegna solo la zanzariera.
- **Variante di un serramento**: il gruppo "Zanzariere" è tra le varianti dei serramenti del listino. Scelto, la zanzariera compare nel disegno della finestra (prima si disegnava solo la vecchia scelta Neoscenica dei prodotti CRM). Se se ne scelgono più d'una, si disegna la prima.

### Y.2 Dal nome della voce (`zanzariere.py`)

| Nel nome | Nel disegno |
|---|---|
| VERTICALE | cassonetto in alto, guide ai lati, barra maniglia in basso, freccia verso il basso |
| ORIZZONTALE | cassonetto di lato, guide sopra e sotto, barra maniglia dall'altra parte, freccia orizzontale |
| MOTORIZZATA | cassonetto da 100 mm invece di 50 e simbolo "M" del motore |
| FISSA | solo telaio con la rete |
| ECOBONUS | come la voce normale (cambia solo il prezzo) |

Rete grigia a trama fine su tutta la luce, colore neutro ("colore da campionario" non cambia il disegno). Sopra la finestra: rete sul vetro e cassonetto in alto o di lato, come i complementi dell'Allegato H, in **entrambe le viste**.

### Y.3 Cosa si sceglie

| Voci | Scelta | Valori | Proposto |
|---|---|---|---|
| Orizzontali | Ante | 1 anta / 2 ante con chiusura al centro (un cassonetto per lato) | 2 ante oltre 1.600 mm di larghezza, altrimenti 1 |
| Orizzontali a 1 anta | Lato cassonetto | sinistra / destra, **vista dall'esterno** | sinistra |
| Verticali, motorizzate, fissa | nessuna | — | — |

Il **prezzo non cambia**: resta quello al m² del listino con il minimo della voce.

### Y.4 Come si salva

Nessuna colonna e nessuna migrazione.
- Da sola: in `cfg_cnf_ante` (orizzontali: 1 o 2 ante "scorrevole", lato = cassonetto visto dall'esterno; le altre una parte fissa).
- Variante: in `cfg_cnf_varianti_disegno["TOM_ZANZARIERE_NEW"]` (`ante`, `lato`), come l'inferriata (Allegato U).
- Descrizione: "Apertura: 1 anta, cassonetto a destra (vista esterna)" (da sola) o "Zanzariera: 2 ante, chiusura al centro" (variante), solo per le orizzontali. `ProdottoInfo.tipo_disegno = "zanzariera"` e `ProdottoInfo.zanzariera` (tipo, motorizzata).
- Le configurazioni già salvate con una zanzariera la mostrano nel disegno, con le scelte proposte.

## Allegato Z — Configuratore tapparelle (Revisione 23)

> Stato: APPROVATA (18/12/2026). Mattia: "E anche le tapparelle", poi "tapparelle ok destra" sulla proposta.

- **Dove**: gruppo "Tapparelle in alluminio e pvc" (`TOM_TAPPARELLE`). Si disegnano solo i **teli** (voci il cui nome inizia con "Tapparella": PVC, alluminio coibentato, blindata SECURE 2 e 3, ELEPHANT acciaio). Guide, kit e motori venduti da soli restano senza disegno.
- **Dal nome della voce** (`tapparelle.py`): tipo del telo e passo delle stecche, solo per il disegno (PVC e alluminio 55 mm, blindata 40 mm, acciaio 80 mm). Motorizzata se tra le varianti scelte c'è un motore o un kit di motorizzazione.
- **Tapparella da sola**: cassonetto sopra, guide ai lati, telo tutto abbassato a stecche con il terminale, nel colore scelto in "Colore tapparella" (Allegato P.7; senza scelta grigio chiaro). Motore = simbolo "M" nel cassonetto; altrimenti cinghia con avvolgitore sul lato del comando, solo nella vista interna. L'altezza disegnata è quella inserita: i 150 mm in più del listino servono solo al prezzo.
- **Nel serramento**: scelto un telo nella variante Tapparelle, la finestra ha il cassonetto (come la vecchia scelta "Tapparella", senza guide: Mattia 14/12/2026); nella **vista esterna** il telo è abbassato di un terzo dell'altezza; nella vista interna si vede la cinghia (o il motore nel cassonetto). Con due teli si disegna il primo e compare un **avviso** che non blocca.
- **Lato comando**: sinistra o destra, **visto dall'interno**, proposto **destra** (Mattia, 18/12/2026). Da sola si salva nell'unica "anta" fissa di `cfg_cnf_ante`; nel serramento in `cfg_cnf_varianti_disegno["TOM_TAPPARELLE"]`. Nel Dettaglio una riga "Lato comando" (da sola) o rientrata sotto la variante Tapparelle. La descrizione aggiunge "Comando a destra (vista interna)" o "Tapparella: comando a destra (vista interna)".
- `ProdottoInfo.tipo_disegno = "tapparella"` e `ProdottoInfo.tapparella` (tipo, passo). Il prezzo non cambia. Le configurazioni già salvate con un telo lo mostrano nel disegno, con il comando a destra. Nessuna colonna e nessuna migrazione.

## Allegato AA — Trasmittanza termica Uw (Revisione 25)

> Stato: APPROVATA (18/12/2026). Mattia: "Ok facciamo la trasmittanza ma inserisci un flag per farla vedere a preventivo oppure no", poi "Ok" sulla proposta e "Mettilo disattivato di base" sul flag.

- **Cosa**: per ogni serramento (articoli con il disegno della finestra, Allegato S) il Configuratore calcola la trasmittanza termica **Uw** in W/m²K con la formula della UNI EN ISO 10077-1: Uw = (Ag·Ug + Af·Uf + lg·ψ) / (Ag + Af). Il calcolo è in `trasmittanza.py`.
- **Celle**: una per anta e una per il sopraluce/sottoluce. Sul perimetro del serramento si toglie il nodo "telaio" (anta apribile) o "fisso" (anta fissa, sopraluce); tra due ante metà del nodo "centrale"; tra ante e sopraluce metà del nodo "traverso"; ogni traverso dell'anta toglie un nodo "traverso" intero e divide il vetro.
- **Dati** (migrazione 0031, solo aggiunte):
  - `valori.cfg_val_trasmittanza` (JSONB) sulle varianti profilo (`TOM_PROFILI_NEW`, `TOM_PROFILI_PVC_NEW`, `TOM_PROFILI_ACCIAIO`): Uf e larghezza in mm dei nodi telaio, centrale, fisso, traverso; ψ per vetro doppio e triplo; fonte. Un nodo mancante prende i valori del telaio.
  - `valori.cfg_val_ug` (Numeric 4,2) sulle varianti vetro (`TOM_VETRI`).
  - `configurazioni.cfg_cnf_uw` (Numeric 4,2): Uw calcolata a ogni salvataggio; passa a Preventivi in `ConfigurazionePrezzata.uw`.
- **Fonti**:
  - C77K (C77K TEST, C77K VOLTO PORTE E F, C77K FISSO TEST, C77K FISSI VOLTO): catalogo tecnico AluK C77K v2.B, pagine 1.37-1.43. Telaio 95 mm Uf 1,38; centrale 152 mm Uf 1,38; fisso 53 mm Uf 1,29; traverso 82 mm Uf 1,37; ψ 0,035 doppio e 0,031 triplo. Controllo: L 1230 × H 1480 a 1 anta dà 1,19 (doppio, Ug 1,0) e 0,88 (triplo, Ug 0,6) come il catalogo; a 2 ante L 1540 dà 1,24 e 0,95 (catalogo 1,23 e 0,94).
  - Altri 18 profili (C77K CS, D77, C67K Infineo, SC140, SL50, SG50, Ikona RC3, Secco OS2/SA, Veka Motion 82): tabella Articoli_Trasmittanza del programma preventivi, una larghezza e una Uf per tutti i nodi. Il programma non ha la ψ: si usa il valore predefinito della UNI EN ISO 10077-1 per distanziatore metallico e vetro basso emissivo (metallo a taglio termico 0,11; PVC 0,08).
  - Vetri: Ug di 28 vetri del listino TOMELLINI NEW (1,0 i doppi, 0,6-0,7 i tripli). Vetro triplo = nome che contiene "triplo". Con più vetri scelti vale la Ug più alta.
- **Dati aggiunti il 19/12/2026** (migrazione 0033, solo dati; Mattia: "Dati ufficiali e di norma", poi "Ok procedi"). Regola: solo schede del produttore e valori di norma, niente stime ricavate da noi. La migrazione scrive solo sui profili ancora senza dati, così non tocca quelli già modificati dall'Amministratore (AC.4). La Uw si calcola ora anche con i Profili legno (`TOM_PROFI_LEGNO_NEW`) e il Profilo REI (`TOM_PROFILO_REI`).
  - Legno lamellare 68x90, 11 voci di abete e hemlock: Uf 1,82. È il valore tabellare UNI EN ISO 10077-1 per il legno tenero (1,9 a 60 mm, 1,8 a 70 mm), interpolato a 68 mm. Larghezza del nodo 90 mm, dalla sezione 68x90 del listino. ψ 0,08 (prospetto E.1: legno, vetro basso emissivo). I valori di norma sono prudenti. Controllo: L 1230 × H 1480 a 1 anta con Ug 1,0 dà Uw 1,41.
  - Legno lamellare rovere: Uf 2,12 (legno duro: 2,2 a 60 mm, 2,1 a 70 mm), stessa larghezza e stessa ψ. Uw 1,49 sulla stessa finestra.
  - REI in alluminio a taglio termico, 7 voci EI 60/90/120: Uf 2,2 e ψ 0,05 dal manuale tecnico del produttore dei profili (prestazioni EN 14351-1). Larghezza del nodo 125 mm, misurata in scala sul disegno di sezione dello stesso manuale. Uw 1,53 sulla stessa finestra.
  - Restano senza dati, perché online non ci sono le Uf dei nodi:
    - alluminio AluK 77IW, C67K, 67CL, 80iwood, BSF70, S146LM, Infinium e Palazzo;
    - 45N-55N e SC70 senza taglio termico (manca la larghezza);
    - acciaio balistico;
    - PVC Veka SoftLine 76 e Move 76 (Uf 1,1 dalla scheda Veka, manca la larghezza), Aluplast Ideal 4000, Schüco CT70 e Salamander;
    - acciaio Secco EBE 65/85, OS2 75, OS 40 e SA15;
    - rivestimenti in legno per Secco ed Europrofili.

    Si completano dalla scheda del profilo (AC.4) quando arrivano i cataloghi tecnici.
- **Senza dati** (profilo senza nodi, vetro senza Ug, anta più piccola dei nodi) la Uw resta vuota: nel Dettaglio sotto il disegno compare il motivo ("Uw non calcolabile: …"). Nessun valore inventato. Gli articoli che non sono serramenti non hanno Uw.
- **Dettaglio articolo**: sotto il disegno "Trasmittanza Uw 1,19 W/m²K".
- **Preventivi** (spec 04, chat [04]): flag sul preventivo "Mostra trasmittanza Uw nel PDF", **spento di base**; acceso, il PDF stampa sotto ogni posizione con la Uw "Trasmittanza termica Uw 1,19 W/m²K (UNI EN ISO 10077-1)".

## Allegato AB — Configuratore persiane (Revisione 26)

> Stato: APPROVATA (18/12/2026). Mattia: "ok procedi" sulla proposta, con sì alle tre domande (profilo obbligatorio, persiana disegnata chiusa, avviso sul profilo). Famiglia "Persiane" dell'Allegato S, S.2. La persiana come variante del serramento è nell'Allegato W.

- **Dove**: gruppo "Persiane" (`TOM_PERSIANE_NEW`), le 23 voci il cui nome contiene "persiana". La voce "OLD non usare" resta senza disegno. `ProdottoInfo.tipo_disegno = "persiana"` e `ProdottoInfo.persiana` (ante per lato, tipo, monegina, libro, `con_lato`).
- **Dal nome della voce** (`persiane.py`, come nell'Allegato W): ante per lato, a libro (ogni anta si piega in due pannelli), tipo (antone/doghe/bugnata/monegina = a doghe; lamelle fisse; lamelle apribili = orientabili).
- **Disegno** (`disegno.svg_persiana`): persiana **chiusa** vista dall'esterno, con il telaio lungo il perimetro, i pannelli affiancati disegnati come nel serramento, la piega delle ante a libro tratteggiata, i cardini sui lati esterni e la spagnoletta dove si chiude. Le quote sono sotto e a lato. Il colore è neutro (verde-grigio chiaro) e la tinta da campionario non cambia il disegno. Dall'interno il disegno è specchiato.
- **Lato persiana**: solo se le ante sono diverse sui due lati (1 anta, 1 anta e mezza, 3 ante, 1 anta a libro). Si sceglie sinistra o destra, vista dall'esterno, e di base è **sinistra**. Si salva nell'unica "anta" fissa di `cfg_cnf_ante`. La descrizione aggiunge "Persiana: 2 ante a sinistra, 1 anta a destra (viste dall'esterno)". Il prezzo non cambia.
- **Misure proposte** nel Dettaglio: 1.000 × 1.400 mm, per le porte finestre 1.000 × 2.200 mm.
- **Profilo obbligatorio**: quasi tutte le persiane valgono 0 €/m² e il prezzo sta nel "Profilo per persiane". La migrazione **0032** (solo dati) aggiunge a ogni persiana da sola una regola che blocca: "Scegli il profilo della persiana". La tinta era già obbligatoria. Nel Dettaglio la riga del profilo si vede sempre e non si può togliere.
- **Avviso sul profilo** (non blocca), nella persiana da sola e in quella del serramento: se il profilo è scritto "SOLO PERSIANE …" per un altro tipo (a libro, ad antone, a lamelle fisse, a lamelle apribili, bugnate), compare l'avviso "Profilo per persiane: "…" non corrisponde al tipo di persiana scelto". I profili senza "SOLO PERSIANE" (lamiera grecata, coibentazione T34, serratura) vanno bene per tutte.
- Nessuna colonna nuova. Il disegno arriva al preventivo e al PDF come quello delle altre famiglie.

## Allegato AC — Profili nell'elenco Articoli e profilo obbligatorio sui serramenti (Revisione 27)

> Stato: APPROVATA (18/12/2026). Mattia: "vorrei 1 e il profilo diventa sempre obbligatorio sui serramenti", poi "unisci tutto".

### AC.1 Perché i profili non si vedevano
Nel listino TOMELLINI NEW 8 gruppi esistono solo come varianti dei serramenti, mai come articoli da soli: Profili alluminio (`TOM_PROFILI_NEW`), Profili PVC (`TOM_PROFILI_PVC_NEW`), Profili legno (`TOM_PROFI_LEGNO_NEW`), Profili acciaio (`TOM_PROFILI_ACCIAIO`), Profilo REI (`TOM_PROFILO_REI`), Profilo per persiane (`TOM_PROFILO_PERSIAN`), Tinta colore (`TOM_TINTA_NEW`), Tinta colore scuri (`TOM_TINTA_SCURI_NEW`). Sono caricati come opzioni di ogni articolo che li usa (Allegato P): lo stesso profilo è copiato in ogni serramento, con il suo prezzo. L'elenco Articoli mostrava solo i gruppi di articoli che si vendono da soli.

### AC.2 Varianti nell'elenco Articoli
1. Il menu "Gruppo" dell'elenco Articoli ha due parti: "Gruppi di articoli" e "Varianti dei serramenti" (gli 8 gruppi sopra).
2. Scelto un gruppo di varianti, la tabella mostra una riga per variante (stesso codice in tutti gli articoli): codice, nome, prezzo nostro in vigore oggi, tipo di calcolo e "Usata in N articoli". Se gli articoli hanno prezzi diversi si legge "da X a Y". La ricerca testo cerca in codice, nome e descrizione. Il filtro Stato non serve e si nasconde.
3. Clic sulla riga: scheda della variante con descrizione ed elenco degli articoli che la usano (prezzo, calcolo, data da cui vale); clic sull'articolo apre la sua scheda.
4. Solo l'Amministratore: "Cambia prezzo in tutti gli articoli" (prezzo nostro, data da cui vale, tipo di calcolo facoltativo). In ogni articolo si aggiunge una riga di prezzo con la data (come R.4): i prezzi vecchi restano, le configurazioni salvate tengono il loro prezzo. Tipo di calcolo, minimi e prezzo consigliato restano quelli che l'articolo ha già; se una variante non ha ancora un prezzo in un articolo, il tipo va indicato.
5. API: `GET /api/configuratore/varianti/gruppi`, `GET /api/configuratore/varianti?gruppo=…&testo=…`, `GET /api/configuratore/varianti/{gruppo}/{codice}` (Ufficio e Amministratore); `POST /api/configuratore/varianti/{gruppo}/{codice}/prezzi` (solo Amministratore).

### AC.3 Profilo sempre obbligatorio sui serramenti
1. In ogni articolo dei 5 gruppi di serramenti il profilo del suo materiale è obbligatorio: Serramenti (`TOM_SERRAMENTI`) → Profili alluminio, Serramenti PVC → Profili PVC, Serramenti legno → Profili legno, Serramenti acciaio → Profili acciaio, Serramenti REI → Profilo REI.
2. Prima lo era già per alluminio, PVC, legno e REI; cambia per i serramenti in acciaio. Nel Dettaglio la riga del profilo si vede sempre, non si toglie e senza profilo la configurazione non si salva.
3. Sui serramenti in acciaio i Profili legno (rivestimento) restano facoltativi. Per l'acciaio nessun profilo è proposto di base: si sceglie ogni volta.
4. La regola sta nel codice (`regole.PROFILO_OBBLIGATORIO`) e vale per gruppo: la seguono anche gli articoli nuovi creati in questi gruppi. Niente migrazione: `cfg_opz_obbligatoria` non cambia, il servizio tratta l'opzione come obbligatoria.

Nessuna colonna, tabella o migrazione nuova. Nessun altro modulo toccato.

### AC.4 Modificare tutto dei profili e delle tinte (19/12/2026)
> APPROVATO il 19/12/2026. Mattia: "non riesco a modificare le voci dei profili", "devo poter modificare tutto", poi "ok procedi".

Solo l'Amministratore, nella scheda della variante; le modifiche valgono in tutti gli articoli che la usano.
1. **Campi**: nome, descrizione (testo del preventivo); solo profili: dati per la Uw (Uf e larghezza in mm dei nodi telaio, centrale, fisso, traverso; ψ vetro doppio e triplo; fonte), salvati in `cfg_val_trasmittanza` come nell'Allegato AA; solo tinte: colore del campione (`cfg_val_colore_hex`). Il codice non si cambia.
2. **Prezzo**: come AC.2, con in più minimo fatturato, prezzo consigliato e fonte (vuoti = ogni articolo tiene i suoi).
3. **Nuova variante**: codice (maiuscolo, unico nel gruppo), campi, tipo di calcolo, prezzo e minimo; si sceglie a quali articoli del gruppo aggiungerla (di base tutti). In ogni articolo si crea un valore nuovo con il suo prezzo da oggi.
4. **Archivia / ripristina**: il valore passa ad "archiviato" in tutti gli articoli e non si propone più nel Dettaglio; configurazioni e preventivi già fatti restano. Nell'elenco un filtro Attive / Archiviate.
5. Le configurazioni già salvate tengono descrizione e prezzo che avevano. Ogni modifica va in `core.audit`.
6. API (solo Amministratore): `PUT /api/configuratore/varianti/{gruppo}/{codice}`, `POST /api/configuratore/varianti/{gruppo}`, `POST …/{codice}/archivia`, `POST …/{codice}/ripristina`; per l'Ufficio anche `GET /api/configuratore/varianti/gruppi/{gruppo}/articoli`.

Nessuna colonna, tabella o migrazione nuova.

### AC.5 Profili e tinte tra gli articoli normali (19/12/2026)
> APPROVATO il 19/12/2026. Mattia: "perché varianti? possiamo spostarli negli articoli?", poi "ok procedi senza rompere tutto".

Nel database profili e tinte restano varianti dei serramenti (il serramento ne somma il prezzo e il Dettaglio li propone). Cambia solo l'elenco Articoli:
1. Il menu "Gruppo" ha un solo elenco in ordine alfabetico: gruppi di articoli e gli 8 gruppi di profili e tinte insieme (niente sezione "Varianti dei serramenti").
2. In "Tutti" e nella ricerca compaiono anche profili e tinte, una riga ciascuno, con codice, nome, gruppo, unità (dal tipo di calcolo), l'etichetta "Usato in N serramenti" e il prezzo. Il filtro Stato vale anche per loro.
3. Clic su un profilo o una tinta: si apre la sua scheda (AC.4). Con un gruppo di profili o tinte scelto, "Nuovo articolo" crea una variante nuova (AC.4, punto 3).
4. API: `GET /api/configuratore/varianti` senza `gruppo` legge tutti gli 8 gruppi; i prezzi delle varianti si leggono con poche query per tutti gli articoli.

Nessuna colonna, tabella o migrazione nuova.

## Allegato AD — Configuratore portoni e serrande (Revisione 28)

> Stato: APPROVATA (20/12/2026). Mattia: "Poi procedi con i portoni, di che tipo?" (19/12), risposte alle domande "1 si 2 si 3 si 4 correggi", poi "Ok procedi" sulle correzioni dei prezzi (20/12).
> Famiglia "Portoni e serrande" dell'Allegato S, sullo stesso modello di porte (T), inferriate (U), parapetti (X), zanzariere (Y), tapparelle (Z) e persiane (AB).

### AD.1 Voci
Gruppo "Portoni sezionali - basculanti - scorrevoli" (`TOM_PORTONI_NEW`) e gruppo "Serrande" (`TOM_SARACINESCE_NEW`), più il "Portone scorrevole REI 120" del gruppo Porte REI (AD.9). Il tipo si legge dal nome della voce (`portoni.py`):

| Tipo | Voci | Disegno (vista esterna) |
|---|---|---|
| Sezionale | Portone sezionale; sezionale CON PORTA (porta pedonale); "NON USARE" | pannelli orizzontali di circa 550 mm (almeno 3), maniglia; porta pedonale disegnata; simbolo del motore |
| Basculante | manuale in lamiera, motorizzata, motorizzata solo acciaio | lamiera a greche verticali (manuale e solo acciaio) o doghe orizzontali; maniglia; motore se motorizzata |
| Scorrevole | scorrevole cieco NO MOTORE; scorrevole REI 120 | anta con greche e traverso, guida in alto che sporge dal lato dove scorre, freccia; "REI 120" scritto |
| Porta rapida | porta rapida ad avvolgimento | cassonetto, guide, telo con due file di finestrature, motore sul lato |
| Serranda | cieca, a tubolari | cassonetto, guide, stecche o griglia a tubolari, motore |
| Battente | 1 anta e 2 ante in acciaio zincato (nuove, AD.8) | ante con greche, cerniere, maniglia, simbolo di apertura (tratteggiato se si apre lontano da chi guarda) |

Si vendono solo da soli: nessun portone è variante di un serramento (le serrande come variante sono archiviate dal 17/12, R.8). Colore del disegno: grigio, il listino non ha varianti colore.

### AD.2 Cosa si sceglie (lati visti dall'esterno)
| Scelta | Per | Valori | Proposto |
|---|---|---|---|
| Porta pedonale | sezionale CON PORTA | sinistra / centro / destra | sinistra |
| Scorre verso | scorrevole (anche REI) | sinistra / destra | sinistra |
| Lato motore | porta rapida | sinistra / destra | destra |
| Si apre | battente | verso l'interno (a tirare dall'esterno) / verso l'esterno | verso l'interno |
| Cerniere | battente a 1 anta | sinistra / destra | sinistra |

Il battente a 2 ante ha l'anta principale (con la maniglia) a destra e la sinistra semifissa. Sezionale senza porta, basculanti e serrande non hanno scelte. Le scelte non cambiano il prezzo.

### AD.3 Come si salva
Nelle ante della configurazione (`cfg_cnf_ante`, colonna già esistente), come porte e tapparelle: sezionale con porta = una voce fissa con il lato della porta (vuoto = al centro); scorrevole = una voce scorrevole con il verso; porta rapida = una voce fissa con il lato del motore; battente = 1 o 2 ante "battente" (verso l'interno) o "battente_esterna". Il disegno arriva al preventivo e al PDF come per le altre famiglie; la descrizione dell'articolo ha una riga con la scelta (es. "Porta pedonale al centro (vista esterna)").

### AD.4 Portoni a battente (AD.8 della proposta)
Due articoli nuovi nel gruppo `TOM_PORTONI_NEW`, creati dalla migrazione 0034 e poi modificabili dal Catalogo come gli altri:
- `TOM-PORTONE-BATT-1` "Portone a battente 1 anta in acciaio zincato", 290 €/m², minimo 2 m²;
- `TOM-PORTONE-BATT-2` "Portone a battente 2 ante in acciaio zincato", 290 €/m², minimo 3 m².

Prezzo = **STIMA** (nessun prezzario regionale con un prezzo chiaro al m²): parte dalla basculante manuale del listino (260 €/m²) più cerniere e ferramenta delle ante. Descrizione: telaio e ante in acciaio zincato, lamiera grecata o pannelli coibentati, cerniere, serratura e maniglia; posa compresa, opere murarie escluse. Nessuna variante collegata.

### AD.5 Portone scorrevole REI 120
Resta nel gruppo "Porte REI e MULTIUSO" con prezzo e varianti di prima, ma ha il disegno del portone scorrevole (AD.1) invece di quello della porta scorrevole a ridosso (Allegato T).

### AD.6 Tabelle L × H corrette
Le tabelle di sezionale, sezionale con porta e scorrevole cieco erano identiche e la riga e la colonna 1750 non seguivano il resto (1750 × 1750 costava 3.500 €, più di 2000 × 2000). Da 2000 mm in su tutte le celle seguono una regola: **3.200 € a 2000 × 2000, più 100 € ogni 250 mm in più di larghezza o di altezza**. La migrazione 0034 aggiunge righe nuove, valide dal 20/12/2026 (le vecchie restano, un prezzo passato non si sovrascrive):
1. Sezionale: stessa regola anche per la riga e la colonna 1750 (1750 × 1750 = 3.000 €, 1750 × 5000 = 4.300 €).
2. Sezionale con porta: tabella × 630/560 (rapporto tra i prezzi al m² scritti sulle due voci), arrotondata ai 10 € (3000 × 2500 = 4.280 €).
3. Scorrevole cieco: tabella × 530/560, arrotondata ai 10 € (3000 × 2500 = 3.600 €).

### AD.7 File
`portoni.py` (nuovo), `disegno.py` (`svg_portone`), `service.py` (tipo di disegno "portone", ante, descrizione, disegno salvato), `schemas.py` (`PortoneInfo`), migrazione `0034_portoni.py` (solo dati, dopo la 0033), `tests/test_portoni.py`, gestionale `Configura.tsx` e `api.ts`. `porte.py` non cambia: il REI scorrevole passa al portone prima del controllo delle porte.

Nessuna colonna o tabella nuova. Nessun altro modulo toccato.

## Allegato AE — Chi vede il Configuratore (Revisione 29)

> Stato: APPROVATA (29/12/2026). Mattia: "nessuno deve vedere il configuratore, solo io", poi "ok procedi". Il blocco vale per ruolo (Amministratore), non per persona.

- **Amministratore**: voce di menu, elenco delle configurazioni, Articoli, varianti, Catalogo e configurazione dei prodotti.
- **Ufficio**: solo la schermata di configurazione aperta da un preventivo (`/configuratore/nuova` e `/configuratore/configurazioni/{id}` con `?ritorno=/preventivi/…`), per aggiungere o modificare un prodotto. Niente voce di menu e niente tasto "Elenco".
- **Agente e Cantiere**: nessun accesso, come prima.
- **Server**: `GET /configurazioni` (elenco), `/articoli`, `/articoli/{id}`, `/varianti`, `/varianti/gruppi`, `/varianti/gruppi/{gruppo}/articoli` e `/varianti/{gruppo}/{codice}` rispondono 403 a chi non è Amministratore. Restano all'Ufficio, perché servono alla configurazione dal preventivo: `/categorie`, `/prodotti`, `/anteprima` e la singola configurazione.
- Nessuna colonna, tabella o migrazione. I service usati da Preventivi non cambiano.

## Allegato AF — Schede tecniche dei materiali (Revisione 30)

> Stato: APPROVATA (31/12/2026). Mattia: "vorrei inserire sempre nei preventivi dei privati le schede tecniche dei materiali usati", poi "Sì, procedi" sulla proposta.

### AF.1 Pagina "Schede tecniche"
Si apre dagli Articoli, solo per l'Amministratore.
1. **Carica schede PDF**: anche più file insieme; il titolo parte dal nome del file e si cambia. Solo PDF leggibili, senza password, fino a 5 MB; oltre 4 pagine un avviso, senza bloccare.
2. **Vale per**: una scheda si collega a più voci del listino. Il collegamento usa gruppo e codice (`cfg_val_codice_esterno`, `cfg_prd_codice_esterno`), così vale in tutti gli articoli che usano la voce, anche in quelli creati dopo.
3. Ogni voce ha una sola scheda: se si collega a un'altra, la pagina chiede conferma e sposta il collegamento.
4. **Sostituisci PDF**: vale dal preventivo successivo. Il PDF vecchio resta in `core.documenti` e si apre dalla scheda.
5. **Archivia / ripristina**: la scheda archiviata non si stampa; PDF e collegamenti restano.

### AF.2 Avviso di scheda mancante
- Avvisano: profili (alluminio, PVC, legno, acciaio, REI, persiane), vetri, maniglie, porte blindate, portoni, serrande, porte REI, porte interne, tapparelle, zanzariere, tende. I motori compresi in questi gruppi seguono la stessa regola.
- Non avvisano tutti gli altri gruppi. Una scheda si può collegare anche a loro: se c'è, si stampa.
- "Non serve" spegne l'avviso per una voce che non ha scheda.

### AF.3 Dati
Due tabelle nuove (migrazione 0040). `cfg_prd_cor_doc_id` e `cfg_val_cor_doc_id` restano per le immagini.

**configuratore.schede_tecniche** — prefisso `cfg_sch_`

| Colonna | Tipo | Note |
|---|---|---|
| `cfg_sch_id` | uuid | chiave primaria |
| `cfg_sch_titolo` | testo | |
| `cfg_sch_cor_doc_id` | uuid | PDF in vigore (core.documenti, riferito alla scheda) |
| `cfg_sch_pagine` | intero | |
| `cfg_sch_stato` | testo | attivo / archiviato |

**configuratore.schede_tecniche_voci** — prefisso `cfg_svo_`

| Colonna | Tipo | Note |
|---|---|---|
| `cfg_svo_id` | uuid | chiave primaria |
| `cfg_svo_cfg_sch_id` | uuid | scheda; vuota = "Non serve" |
| `cfg_svo_gruppo` | testo | codice del gruppo, es. `TOM_PROFILI_NEW` |
| `cfg_svo_codice_esterno` | testo | codice della voce nel listino |
| `cfg_svo_stato` | testo | attivo / archiviato; una sola riga attiva per voce |

### AF.4 Funzione per Preventivi
`schede_tecniche(sessione, cfg_cnf_ids)` restituisce:
- `schede`: `documento_id`, `titolo`, `tipo` (profilo, vetro, maniglia, altro) e `voci`; ognuna una volta sola, in quest'ordine;
- `mancanti`: gruppo, codice e nome delle voci senza scheda dei gruppi con avviso, tolte quelle "Non serve".

L'unione al PDF e l'avviso all'ufficio sono di Preventivi (specifica 04).

### AF.5 API (solo Amministratore)
`GET /schede-tecniche?stato=`, `GET /schede-tecniche/voci`, `POST /schede-tecniche`, `PUT /schede-tecniche/{id}`, `POST /schede-tecniche/{id}/pdf`, `POST …/archivia`, `POST …/ripristina`, `POST /schede-tecniche/voci/non-serve`.
