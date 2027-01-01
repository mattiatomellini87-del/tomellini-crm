# Modulo Preventivi — Specifica

> Stato: APPROVATA (04/12/2026)
> Codice modulo: `pre` · Schema Postgres: `preventivi`
> Regole del modulo: `backend/app/modules/preventivi/CLAUDE.md`
> Dipende da: `core`, `anagrafiche`, `configuratore`, `agenti`

## 1. Scopo

Preparare l'offerta al cliente partendo dai prodotti del Configuratore, generarne il PDF, inviarla via email o WhatsApp e registrare l'accettazione del cliente. Quando il cliente accetta, il preventivo diventa definitivo e il modulo lo annuncia con un evento, così Commesse può aprire il lavoro e Agenti può calcolare la provvigione.

## 2. Sottosezioni

1. Elenco preventivi (filtri per stato, cliente, agente, periodo)
2. Scheda preventivo con le sue versioni (rev. 1, rev. 2…)
3. Righe dell'offerta (prodotti configurati, righe libere, testi, sconti)
4. Generazione del PDF
5. Invio via email e WhatsApp, con lo storico degli invii
6. Accettazione del cliente
7. Scadenze e promemoria
8. Testi modello (introduzioni, condizioni, pagamenti, messaggi di invio)

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso. Importi in `numeric(12,2)`, mai in virgola mobile.

**Codici tabella nel registro di CLAUDE.md** (approvati dal titolare il 03/12/2026 e il 04/12/2026):

| Schema.tabella | Codice | Prefisso colonne |
|---|---|---|
| preventivi.preventivi | `pre` | `pre_pre_` |
| preventivi.versioni | `ver` | `pre_ver_` |
| preventivi.righe | `rig` | `pre_rig_` |
| preventivi.invii | `inv` | `pre_inv_` |
| preventivi.firme | `fir` | `pre_fir_` |
| preventivi.testi_modello | `tmo` | `pre_tmo_` |

### Come stanno insieme
Un **preventivo** è la pratica (numero, cliente, agente). Ha una o più **versioni**: ogni versione è un'offerta completa con le sue **righe**, il suo PDF, i suoi **invii** e la sua eventuale **firma**. Quando una versione viene inviata si blocca: per cambiare qualcosa si crea la versione successiva, copiando le righe.

### preventivi.preventivi — prefisso `pre_pre_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_pre_id` | uuid | chiave primaria |
| `pre_pre_numero` | testo | es. `2026/0001`, unico (anche senza distinguere maiuscole); dal 10/12/2026 si può scrivere a mano |
| `pre_pre_anno` | intero | anno della numerazione |
| `pre_pre_progressivo` | intero | progressivo nell'anno |
| `pre_pre_ana_sog_id` | uuid | cliente (Anagrafiche), senza foreign key |
| `pre_pre_ana_ref_id` | uuid | referente, facoltativo; con più referenti è il primo |
| `pre_pre_ana_ind_id` | uuid | indirizzo del lavoro, facoltativo |
| `pre_pre_age_age_id` | uuid | agente (Agenti), facoltativo, senza foreign key |
| `pre_pre_cor_ute_id` | uuid | responsabile interno |
| `pre_pre_oggetto` | testo | titolo breve dell'offerta |
| `pre_pre_stato` | testo | bozza / inviato / firmato / rifiutato / scaduto / archiviato |
| `pre_pre_corrente_pre_ver_id` | uuid | versione in vigore |
| `pre_pre_note_interne` | testo | non vanno nel PDF |
| `pre_pre_variante_di_pre_pre_id` | uuid | facoltativo: preventivo originale di cui questo è una variante in corso d'opera |
| `pre_pre_archiviato_il` | timestamptz | aggiunta 10/12/2026: quando il preventivo è stato messo in archivio; vuota se non è in archivio |
| `pre_pre_messaggi_fermati_il` | timestamptz | aggiunta 31/12/2026: l'ufficio non vuole altri messaggi pronti per questo preventivo (§4.10) |
| `pre_pre_rifiuto_motivo` | testo | aggiunta 31/12/2026: prezzo / tempi / altro_fornitore / lavoro_rimandato / altro |
| `pre_pre_rifiuto_nota` | testo | aggiunta 31/12/2026: nota libera sul rifiuto |
| `pre_pre_da_richiesta_il` | timestamptz | aggiunta 31/12/2026: bozza creata dal CRM dalle indicazioni del cliente (§4.11) |
| `pre_pre_foto` | jsonb | aggiunta 26/12/2026: foto e video del lavoro, solo interni: elenco di `{cor_doc_id, spuntata, provenienza}`; vuota se non ce ne sono |
| `pre_pre_referenti` | jsonb | aggiunta 29/12/2026: elenco ordinato degli id dei referenti (Anagrafiche); vuota nei preventivi di prima, dove vale `pre_pre_ana_ref_id` |

### preventivi.versioni — prefisso `pre_ver_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_ver_id` | uuid | chiave primaria |
| `pre_ver_pre_pre_id` | uuid | preventivo |
| `pre_ver_numero` | intero | 1, 2, 3… (rev.) |
| `pre_ver_stato` | testo | bozza / inviata / firmata / rifiutata / scaduta / superata |
| `pre_ver_data_emissione` | data | |
| `pre_ver_valida_fino` | data | dopo questa data la versione diventa scaduta |
| `pre_ver_cliente_snapshot` | jsonb | copia dei dati del cliente al momento dell'invio: il PDF resta fedele anche se l'anagrafica cambia |
| `pre_ver_testo_introduttivo` | testo | |
| `pre_ver_condizioni` | testo | tempi, garanzia, note finali |
| `pre_ver_pagamento` | testo | condizioni di pagamento (es. acconto alla firma) |
| `pre_ver_sconto_percentuale` | numerico | sconto sul totale, facoltativo |
| `pre_ver_mostra_uw` | booleano | trasmittanza Uw delle posizioni nel PDF, di base no (18/12/2026) |
| `pre_ver_layout` | testo | layout del PDF e dei messaggi: privato / casa ("Privato - da convincere", §4.12) / azienda; vuoto = dal tipo di cliente in Anagrafiche, all'invio si salva quello usato (23/12/2026) |
| `pre_ver_mostra_iva` | booleano | nel PDF anche IVA e totale IVA compresa; senza, solo imponibile con la nota "IVA esclusa" (14/12/2026) |
| `pre_ver_schema_iva_agevolata` | booleano | IVA calcolata con lo schema dei beni significativi sul totale e schema nel PDF (14/12/2026) |
| `pre_ver_quota_manodopera` | numerico(5,2) | quota di manodopera dello schema, % dell'imponibile, di partenza 20 (14/12/2026) |
| `pre_ver_ore_cantiere` | jsonb | ore di cantiere corrette a mano, `{gruppo: {operatori, ore}}`; vuota = stima (29/12/2026, §4.2-decies) |
| `pre_ver_base_prezzi` | testo | prezzo delle posizioni nuove: listino / consigliato; vuota = listino (29/12/2026, §4.2-terdecies) |
| `pre_ver_detrazione_percentuale` | numerico(5,2) | detrazione fiscale da mostrare nel layout "Privato - da convincere": 50, 36 o vuota = non mostrare (31/12/2026, §4.12) |
| `pre_ver_totale_imponibile` | numerico(12,2) | |
| `pre_ver_totale_iva` | numerico(12,2) | |
| `pre_ver_riepilogo_iva` | jsonb | imponibile e imposta per aliquota (22%, 10%), compresa la ripartizione dei beni significativi |
| `pre_ver_totale` | numerico(12,2) | |
| `pre_ver_cor_doc_id` | uuid | PDF generato (core.documenti) |
| `pre_ver_bloccata_il` | timestamptz | momento del primo invio; da lì la versione non si modifica |
| `pre_ver_promemoria_inviato_il` | timestamptz | invio del promemoria di scadenza al cliente: evita di mandarlo due volte |

### preventivi.righe — prefisso `pre_rig_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_rig_id` | uuid | chiave primaria |
| `pre_rig_pre_ver_id` | uuid | versione |
| `pre_rig_ordine` | intero | posizione nel PDF |
| `pre_rig_tipo` | testo | prodotto_configurato / voce_prodotto / libera / sezione / testo / sconto |
| `pre_rig_cfg_cnf_id` | uuid | configurazione del Configuratore (`configuratore.configurazioni`, `cfg_cnf_id`), senza foreign key |
| `pre_rig_configurazione_snapshot` | jsonb | copia di opzioni e prezzi ricevuti dal Configuratore |
| `pre_rig_codice` | testo | |
| `pre_rig_descrizione` | testo | |
| `pre_rig_unita_misura` | testo | |
| `pre_rig_quantita` | numerico(12,3) | |
| `pre_rig_prezzo_listino` | numerico(12,2) | prezzo proposto dal Configuratore |
| `pre_rig_prezzo_unitario` | numerico(12,2) | prezzo applicato |
| `pre_rig_sconto_percentuale` | numerico | |
| `pre_rig_regime_iva` | testo | ordinaria_22 / ridotta_10 / mista_10_22 |
| `pre_rig_aliquota_iva` | numerico(5,2) | 22 o 10; vuota per la mista |
| `pre_rig_bene_significativo` | booleano | riga con un bene significativo (es. serramenti) |
| `pre_rig_valore_bene_significativo` | numerico(12,2) | valore del bene, base per la ripartizione 10/22 |
| `pre_rig_totale` | numerico(12,2) | |
| `pre_rig_nascondi_pdf` | booleano | la riga non si stampa nel PDF; il totale non cambia (17/12/2026) |
| `pre_rig_compresa_in_pre_rig_id` | uuid | riga della stessa versione in cui è compreso l'importo (17/12/2026) |
| `pre_rig_locale` | testo | locale della posizione nel Riepilogo, facoltativo (16/12/2026) |
| `pre_rig_disegno_cor_doc_id` | uuid | disegno della posizione ritagliato dall'allegato (immagine in `core.documenti`), usato quando il Configuratore non disegna la posizione (§4.8, 17/12/2026) |
| `pre_rig_voce` | testo | aggiunta 10/12/2026 (§4.2-quater): `SERRAMENTO` sulla riga del serramento, codice dell'opzione del Configuratore sulle voci separate (es. `TAPPARELLA`, `POSA`); vuota sulle righe di prima |
| `pre_rig_costo_materiale` | numerico(12,2) | aggiunta 10/12/2026: costo del materiale per unità; tolta e rimessa in uso lo stesso giorno (vedi decisioni) |
| `pre_rig_ore_officina` | numerico(8,2) | aggiunta 10/12/2026: ore di officina per unità; tolta e rimessa in uso lo stesso giorno (vedi decisioni) |
| `pre_rig_ore_montaggio` | numerico(8,2) | aggiunta 10/12/2026: ore di montaggio ("ore cantiere" nel gestionale) per unità; tolta e rimessa in uso lo stesso giorno (vedi decisioni) |
| `pre_rig_costi_stimati` | booleano | aggiunta 10/12/2026: costo e ore sono la stima automatica (falso quando qualcuno li corregge); tolta e rimessa in uso lo stesso giorno (vedi decisioni) |

| `pre_rig_base_prezzo` | testo | aggiunta 29/12/2026 (§4.2-terdecies): prezzo scelto per la posizione, listino / consigliato; vuota = listino |
| `pre_rig_prezzo_consigliato` | numerico(12,2) | aggiunta 29/12/2026: consigliato per unità usato per la voce, con la quota di montaggio; vuota = la voce è a listino. Se il prezzo unitario è diverso, è stato scritto a mano |
| `pre_rig_detraibile` | booleano | aggiunta 31/12/2026 (§4.12), sulla prima riga della posizione: contata nella detrazione; vuota = proposta del CRM |

### preventivi.invii — prefisso `pre_inv_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_inv_id` | uuid | chiave primaria |
| `pre_inv_pre_ver_id` | uuid | versione inviata |
| `pre_inv_tipo` | testo | preventivo / promemoria_scadenza / sollecito / feedback / grazie (gli ultimi tre dal 31/12/2026, §4.10) |
| `pre_inv_canale` | testo | email / whatsapp / a_mano |
| `pre_inv_destinatario` | testo | email o numero E.164 |
| `pre_inv_ana_rec_id` | uuid | recapito usato, facoltativo |
| `pre_inv_messaggio` | testo | testo di accompagnamento |
| `pre_inv_stato` | testo | in_coda / inviato / consegnato / letto / errore / saltato (31/12/2026, §4.10) |
| `pre_inv_data_ora` | timestamptz | |
| `pre_inv_id_esterno` | testo | id restituito da `core.messaggi` |
| `pre_inv_errore` | testo | |

### preventivi.firme — prefisso `pre_fir_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_fir_id` | uuid | chiave primaria |
| `pre_fir_pre_ver_id` | uuid | versione |
| `pre_fir_metodo` | testo | email_cliente / pdf_firmato_cliente (`codice_whatsapp` eliminato il 25/12/2026) |
| `pre_fir_stato` | testo | firmata (gli altri valori erano della firma con codice) |
| `pre_fir_richiesta_il` | timestamptz | |
| `pre_fir_esito_il` | timestamptz | |
| `pre_fir_firmatario_nome` | testo | |
| `pre_fir_firmatario_cognome` | testo | |
| `pre_fir_firmatario_recapito` | testo | recapito di chi ha accettato, es. email da cui il cliente ha scritto |
| `pre_fir_motivo_rifiuto` | testo | DEPRECATA 25/12/2026: era della firma con codice WhatsApp |
| `pre_fir_id_esterno` | testo | DEPRECATA 25/12/2026: era l'id della richiesta in `core.firma` |
| `pre_fir_cor_doc_id` | uuid | documento di accettazione definitivo: PDF firmato oppure email del cliente salvata come file |
| `pre_fir_prova_cor_doc_id` | uuid | DEPRECATA 25/12/2026: era della firma con codice WhatsApp, mai compilata |
| `pre_fir_ana_con_id` | uuid | contatto della timeline (Anagrafiche) da cui arriva l'email o il PDF del cliente, facoltativo |

### preventivi.testi_modello — prefisso `pre_tmo_`
Testi standard da scegliere quando si prepara una versione. Il testo scelto viene **copiato** nella versione: se il modello cambia, i preventivi già fatti restano com'erano.
| Colonna | Tipo | Note |
|---|---|---|
| `pre_tmo_id` | uuid | chiave primaria |
| `pre_tmo_nome` | testo | nome breve, es. "Acconto 30% alla firma" |
| `pre_tmo_tipo` | testo | introduzione / condizioni / pagamento / messaggio_invio / messaggio_promemoria |
| `pre_tmo_testo` | testo | |
| `pre_tmo_predefinito` | booleano | proposto in automatico per il suo tipo (uno solo per tipo) |
| `pre_tmo_stato` | testo | attivo / archiviato |

## 4. Schermate e funzionamento

### 4.1 Creazione
- Da elenco o dalla scheda del cliente in Anagrafiche: "Nuovo preventivo".
- Il numero si assegna al primo salvataggio (`anno/progressivo`, riparte ogni anno).
- **Numero manuale** (10/12/2026): alla creazione si può scrivere il numero a mano; vuoto, resta automatico. Si può cambiare dalla scheda finché il preventivo è in bozza. Deve essere unico: se è già usato da un altro preventivo il CRM lo rifiuta. Il progressivo automatico continua a contare anche quando si scrive il numero a mano.
- **Archivio** (10/12/2026), diverso da "Elimina": "Archivia" mette da parte il preventivo, in qualsiasi stato (anche firmato), che tiene il suo stato. Esce dall'elenco e si ritrova col filtro "Archiviati"; resta nell'elenco della scheda del cliente. Mentre è in archivio non si modifica, non si invia e non partono promemoria al cliente: "Ripristina" lo rimette negli elenchi. "Elimina" resta l'eliminazione logica di prima (stato archiviato, firmati esclusi).
- **Variante in corso d'opera:** su un preventivo firmato c'è il pulsante "Nuova variante". Crea un nuovo preventivo, con numero proprio, per lo stesso cliente e indirizzo del lavoro, con `pre_pre_variante_di_pre_pre_id` = il preventivo originale. Si prepara, invia e firma come ogni altro preventivo. La scheda dell'originale mostra l'elenco delle sue varianti; la scheda della variante mostra il collegamento all'originale.
- L'agente si propone in automatico dall'agente del cliente (`agenti.service`), modificabile.

### 4.2 Righe
- "Aggiungi prodotto" apre il Configuratore, che crea o riapre la configurazione con `configuratore.service.salva_configurazione(dati)`. Preventivi legge poi la configurazione prezzata a listino con `get_configurazione(cfg_cnf_id)` e la salva come riga, con la sua copia (snapshot) e il riferimento `pre_rig_cfg_cnf_id`.
- Al primo invio della versione, per ogni configurazione usata si chiama `segna_in_uso(cfg_cnf_id)`: da lì la configurazione non si modifica più (si cambia solo creandone una nuova versione nel Configuratore).
- Nella riga entra il prezzo di listino. Dal 29/12/2026 Amministratore e Ufficio possono scegliere il consigliato (§4.2-terdecies).
- Righe libere, titoli di sezione e righe di solo testo per voci fuori catalogo.
- Il prezzo proposto dal Configuratore si può cambiare: restano visibili sia il prezzo di listino sia quello applicato.
- Totali, sconti e IVA si ricalcolano a ogni modifica.
- **Margine previsto:** sulla versione in bozza c'è il riquadro "Margine previsto" con il pulsante "Controlla margine". Il gestionale chiede l'analisi all'agente IA di controllo economico (specifica 08, §4.2) tramite le API di `agenti_ia` e mostra costi stimati, utile e livello di rischio. È solo un avviso: non blocca mai l'invio. Il backend di Preventivi non importa nulla da `agenti_ia`.
- Introduzione, condizioni e pagamento si scelgono dai testi modello (proposto quello predefinito) e si possono ritoccare nella singola versione.

### 4.2-quinquies Riepilogo delle posizioni (16/12/2026)
- La scheda del preventivo ha tre schede: **Riepilogo** (di partenza), **Righe dettagliate** (la tabella di §4.2 con prezzi, voci, costi e ore) e **Testi, sconto e PDF** (testi, sconto sul totale, validità, caselle del PDF, invii e firme, note interne). Disposizione in §4.2-octies.
- Il Riepilogo mostra una riga per posizione (prodotto con le sue voci, oppure riga con importo; titoli e testi senza numero): Pos., Voce, Locale, Qtà, Mq (larghezza × altezza × quantità per i prodotti; la quantità per le righe in mq), Sconto, Accessori (somma delle voci tolto il serramento), Importo; in fondo i totali di Qtà, Mq, Accessori e Importo.
- A destra, sempre in vista: disegno e descrizione della posizione scelta e i totali del preventivo.
- Pulsanti (solo in bozza): Aggiungi riga (prodotto salvato, prodotto nuovo dal Configuratore, riga libera), Modifica (prodotti: Configuratore con ritorno, come §4.2; altre righe: Righe dettagliate; anche con doppio clic), Duplica, Sposta su/giù (tutta la posizione), Elimina riga con conferma. Ogni azione salva subito.
- **Locale**: colonna `pre_rig_locale` (testo libero, migrazione 0007) sulla prima riga della posizione; resta quando il prodotto si rifà dal Configuratore e si copia duplicando e nelle nuove versioni.

### 4.2-terdecies Vista da telefono (29/12/2026)
Sotto i 768 px (specifica 09, §4.5); da computer non cambia niente.
- **Elenco:** una scheda per preventivo con cliente, totale, oggetto, stato, numero e data.
- **Preventivo:** in alto numero, stato e "Invia" (o "Commessa" se firmato); gli altri pulsanti si aprono con ⋯. "Pagamento" sta nella scheda "Testi, sconto e PDF".
- **Riepilogo:** una scheda per posizione, totale sempre visibile in basso con "+ Aggiungi". Toccando una posizione si vedono disegno, descrizione e Locale, con Modifica, Duplica, Sposta ed Elimina. La modifica in blocco resta solo sul computer.
- Le Righe dettagliate sono ancora la tabella del computer: si adeguano in una tappa successiva.

### 4.2-sexies Righe nascoste e importi compresi (17/12/2026)
- Collegamento con gli articoli del Configuratore (spec 03, Allegato R.5).
- **Nascondi nel PDF** (`pre_rig_nascondi_pdf`): la riga non si stampa; il suo importo resta nei totali e nel "Totale posizione".
- **Importo compreso in** (`pre_rig_compresa_in_pre_rig_id`): la riga principale va scelta tra le righe con importo della stessa versione, non compresa a sua volta. Nel PDF la riga principale mostra prezzo e totale comprensivi (senza la nota di sconto) e la riga compresa esce senza prezzo, con "compreso". Imponibile, IVA e totale non cambiano.
- Nelle API la riga principale si indica con la posizione (`compresa_in`, da 1, nell'elenco inviato); in lettura arrivano `compresa_in` e `compresa_in_id`. Nella nuova versione il collegamento punta alla copia della riga principale.
- I valori di partenza vengono dall'articolo del Configuratore e si cambiano riga per riga in "Righe dettagliate": `nascondi_pdf` vale per tutte le righe del prodotto aggiunto; con `importo_compreso` le righe del prodotto aggiunto sono comprese nell'ultima riga prodotto (o libera) precedente non compresa. Rifacendo un prodotto dal Configuratore restano le scelte già fatte sulla riga.

### 4.2-septies Modifica in blocco (22/12/2026)
- **Chi e dove:** Amministratore e Ufficio, sulla versione in bozza. Nel Riepilogo e nelle Righe dettagliate ogni posizione con un prodotto del Configuratore ha una casella; "Seleziona tutte" le prende tutte e "Modifica selezionate (n)" apre la finestra. Le righe libere, i titoli e i testi non si selezionano.
- **Cosa si cambia:** Gruppo e Voce (l'articolo) e una o più varianti. Quello che non si tocca resta com'è. Misure, quantità, locale, sconto, IVA e scelte per il PDF restano.
- **Cambio di articolo:** restano le varianti che il nuovo articolo ha; per le altre vale la scelta di base dell'articolo. Le ante si rifanno solo se cambia il numero di ante o il tipo di disegno.
- **Variante non presente** in un articolo selezionato: quella posizione resta com'è e la finestra lo dice.
- **Prezzi e testi scritti a mano** sulle posizioni modificate tornano a quelli del listino: la finestra lo avvisa prima.
- **Anteprima:** prima di applicare si vede, posizione per posizione, l'importo di ora e quello nuovo, calcolato dal Configuratore, con problemi e avvisi. Se una posizione ha un problema che blocca non si applica nulla.
- **Applica** salva subito tutte le posizioni insieme (tutto o niente). Una configurazione già usata in un preventivo inviato non si tocca: si crea la sua nuova versione.
- API: `POST /versioni/{id}/blocco/anteprima` (non salva nulla) e `POST /versioni/{id}/blocco`. Nessuna colonna nuova.

### 4.2-octies Disposizione compatta (22/12/2026)
- Tutti i pulsanti stanno in due righe fisse in alto: nella prima numero, stato, cliente, lavoro, versioni e pulsanti del preventivo; nella seconda le schede, il pagamento e i pulsanti della scheda aperta ("Salva righe" e "Salva testi e sconto" compresi). La pagina non scorre su un monitor 1920 × 1080: scorrono solo le tabelle lunghe e i testi (specifica 09, §4.5).
- **Righe dettagliate:** una sola intestazione delle colonne, sempre visibile. A sinistra di ogni posizione casella di selezione, disegno, locale, misure, "Modifica", "Misure" e "Testo" (apre la descrizione del prodotto e il testo completo del Configuratore).
- **Posizioni chiuse:** la freccia su una posizione, o "Chiudi tutte", la riduce a una riga di sola lettura con il totale; le frecce su e giù spostano tutta la posizione con le sue voci. È solo un modo di vedere le righe: non si salva e non cambia il PDF.

### 4.2-nonies Foto e video interni (26/12/2026)
Richiesta di Mattia: le foto del lavoro si vedono anche nel preventivo, ma "il cliente non deve vedere le foto".
- **Scheda "Foto"** del preventivo, solo per Amministratore e Ufficio: foto e video della scheda del cliente (Anagrafiche) e quelli arrivati dal cantiere, con miniatura, data e provenienza. I file non si copiano: stanno in `core.documenti`.
- **Mai al cliente:** né nel PDF, né in email, WhatsApp o link. L'invio allega solo il PDF della versione. Le foto non compaiono nemmeno nei dati del preventivo (`get_preventivo`, `get_versione`).
- **Quali foto sono del preventivo:** se il cliente ha un solo preventivo valgono tutte; se ne ha più di uno, quelle spuntate dall'ufficio (i preventivi eliminati non contano).
- **Già spuntate:** quelle caricate dal preventivo (il file va nella scheda del cliente) e quelle arrivate con `cantieri.foto_salvata`: sul preventivo indicato oppure, senza cantiere, sull'unico preventivo aperto del cliente. Con più preventivi aperti sceglie l'ufficio. Una spunta tolta non torna da sola.
- Alla firma Commesse legge le foto con `foto_preventivo` e le collega alla commessa, senza copie. Cambiando cliente le spunte si azzerano.
- Dati: colonna `pre_pre_foto` (migrazione 0012). Limite per file: quello del Core (oggi 50 MB).
- API: `GET` e `POST /{id}/foto`, `PUT /{id}/foto/{documento}`, `GET /{id}/foto/{documento}/miniatura`.

### 4.2-decies Ore di cantiere e voce Trasporto (29/12/2026)
Regola di Mattia: il montaggio in cantiere si calcola dal suo foglio "trasporto e montaggio", con le ore modificabili; la voce Trasporto si elimina dai preventivi.
- **Riquadro "Ore di cantiere"** nel Riepilogo, solo per Amministratore e Ufficio: una riga per tipo di lavoro con pezzi, operatori, ore per ciascun operatore e ore di lavoro (operatori × ore). Mai nel PDF, nei messaggi o per gli Agenti.
- **Stima:** arriva da `configuratore.service.ore_cantiere` (spec 03, P.16), che riceve tutte le posizioni del preventivo: lo scaglione dei serramenti si conta sull'intero preventivo. I tempi che il foglio non indica sono segnati "stima". "Solo fornitura" = 0 ore.
- **Correzioni:** in bozza operatori e ore di ogni riga si cambiano e si salvano subito in `pre_ver_ore_cantiere`. Una riga corretta resta com'è anche se cambiano i pezzi, con la stima scritta accanto; "Torna alla stima" la toglie. La nuova versione copia le correzioni.
- **"Altro lavoro":** riga senza stima per le ore delle righe scritte a mano.
- **Nel consigliato:** ore × 30 €, più 10% di costi generali e 20% di utile, una volta sola nel riassunto della stampa Interno. Nelle singole voci restano solo le ore di posa degli accessori che la tabella non conta (motori, chiudiporta, smontaggio…). Prezzi e totali del preventivo cambiano solo per le posizioni a consigliato (§4.2-terdecies).
- **Righe dettagliate:** la colonna "Ore cantiere" non si mostra più. `pre_rig_ore_montaggio` resta nel database con i valori già scritti, che non entrano in questo conto.
- **Trasporto:** la voce `TOM_TRASPORTO` non entra più nelle righe. Nelle bozze che ce l'hanno si toglie alla prima apertura, con un avviso; le altre righe, i prezzi a mano e gli sconti restano. Vale anche per la nuova versione di un preventivo già inviato. Versioni inviate e firmate non cambiano. Lo smaltimento resta.
- API: `GET` e `PUT /versioni/{id}/ore-cantiere` (Amministratore e Ufficio), `POST /versioni/{id}/togli-trasporto`.

### 4.2-undecies Una configurazione per ogni preventivo (29/12/2026)
Regola di Mattia: modificare un preventivo non deve mai cambiarne un altro.
- **Scelta tra le configurazioni salvate:** il preventivo riceve sempre una copia con un codice nuovo, mai l'originale. Prodotto nuovo, Duplica e "Da allegati" creano già la loro.
- **All'apertura di una bozza** (chi può modificarla), una volta sola e prima di togliere il trasporto:
  - configurazione in comune con un altro preventivo, in qualsiasi stato: la bozza riceve la sua copia; testi, prezzi e sconti non cambiano. Se nel frattempo era stata cambiata, la copia si fa com'era in questo preventivo e un avviso lo dice; lo stesso vale subito per le altre bozze che la usano;
  - configurazione solo di questo preventivo, cambiata nel Configuratore con "Registra": le righe si rifanno come con "Aggiungi al preventivo" (restano IVA, sconto, locale, disegno e "nascondi nel PDF"), con un avviso e l'imponibile di prima e dopo;
  - se quella posizione ha prezzi, testi o costi scritti a mano non si tocca nulla: un avviso dice di aprirla con Modifica e salvarla.
- **Quando una posizione è cambiata:** prodotto, misure, quantità, ante, scelte o disegno diversi dalla copia salvata nella riga (`pre_rig_configurazione_snapshot`). Un prezzo di listino nuovo da solo non conta.
- **Salvando le altre righe** una posizione da aggiornare tiene la copia di prima, così resta riconoscibile.
- Preventivi inviati, firmati, eliminati o in archivio non si toccano. Nessuna colonna nuova.
- API: `da_allineare` nella versione, `POST /versioni/{id}/allinea`.

### 4.2-duodecies Referenti (29/12/2026)
Richiesta di Mattia: inserire nel preventivo i referenti e i loro dati, visibili "ovunque".
- **Pulsante "Referenti"** in alto nella scheda: elenco dei referenti del cliente con nome, ruolo, telefono ed email. Se ne spuntano uno o più; l'ordine è quello in cui si spuntano. Alla creazione e in "Cambia cliente" se ne possono già scegliere più d'uno.
- **Nuovo o da correggere:** si scrive dalla stessa finestra e si salva nella scheda del cliente, tramite `anagrafiche.service`. Le note del referente non si toccano. Telefono ed email si correggono ma non si svuotano. Una correzione si vede in tutte le bozze con quel referente.
- **Solo in bozza.** All'invio i dati si copiano in `pre_ver_cliente_snapshot` (`referenti`): versioni inviate e firmate non cambiano più, e il pulsante li mostra in sola lettura. La nuova versione riapre la scelta; la variante parte con gli stessi referenti.
- **Stampe:** PDF per il cliente (Privato e Azienda) e stampa Interno mostrano nome, ruolo, telefono ed email sotto i dati del cliente, che tiene il proprio telefono e la propria email. Il primo referente resta il nome usato nei messaggi (`{nome}`).
- **Tecnici:** la scheda lavoro (§4.9) porta nome, ruolo e telefono, mai l'email.
- Colonna `pre_pre_referenti` (migrazione 0014). API: `GET` e `POST /{id}/referenti`, `PUT /{id}/referenti/{referente}`; la scelta si salva con `PATCH /{id}` (`referenti_id`).

### 4.2-terdecies Listino o consigliato (29/12/2026)
Richiesta di Mattia: "Serve un tasto per poter scegliere se tenere il prezzo listino o prezzo consigliato", "Uno per tutto e anche per le singole posizioni", "Se uno sceglie il consigliato aggiungi già le ore di cantiere". Proposta approvata il 29/12/2026.
- **Dove:** nel Riepilogo un tasto per tutto il preventivo, con l'imponibile dell'uno e dell'altro, e uno su ogni posizione del Configuratore. Anche da telefono. Solo Amministratore e Ufficio, solo in bozza. Si parte dal listino e si può tornare indietro.
- Il prezzo scelto è quello per il cliente: righe, totali, IVA, PDF e invio. Le posizioni aggiunte dopo seguono l'ultima scelta fatta per tutto il preventivo.
- **Montaggio:** il listino lo comprende già, il consigliato no. Le ore si contano su tutto il preventivo (§4.2-decies, correzioni comprese) e ogni lavoro si divide per i suoi pezzi. Solo le posizioni a consigliato ricevono la loro quota (ore × 30 €, +10%, +20%), divisa tra le voci in base all'importo. Cambiando ore o pezzi i loro prezzi si aggiornano. Le ore di "Altro lavoro" si dividono tra le posizioni a consigliato in base all'importo.
- **Voci senza consigliato** (o incompleto): restano a listino. La quota di montaggio entra in proporzione al listino delle voci passate al consigliato. Una posizione senza nessun consigliato resta a listino e il suo tasto è spento.
- **Prezzi scritti a mano**, righe libere e sconti in euro: non cambiano mai. Le righe con il prezzo a mano non ricevono montaggio. Il valore del bene significativo resta quello scritto: un avviso ricorda di controllarlo.
- **Sconti:** il limite del 20% si misura sul prezzo scelto. Sul consigliato, oltre il 16,7% (sconto di riga e sul totale insieme) un avviso dice che si vende sotto i costi; non blocca.
- **Aggiornamenti:** modificando un articolo, in blocco o con l'allineamento al Configuratore la scelta resta e i prezzi si rifanno. Consigliati cambiati nel frattempo: la bozza non cambia da sola, un avviso mostra il nuovo imponibile e i prezzi entrano alla modifica successiva o con "Aggiorna". Se il consigliato di oggi non si può calcolare restano i prezzi già scelti.
- I consigliati letti dal Configuratore si tengono in memoria al massimo 2 minuti.
- Versioni inviate e firmate non cambiano; la nuova versione copia scelte e prezzi.
- **Mai al cliente:** nel PDF non compaiono la parola "consigliato", le ore, i costi o la scelta. Gli Agenti vedono il prezzo finale ma non la scelta, e salvando le righe non la cambiano.
- Colonne `pre_ver_base_prezzi`, `pre_rig_base_prezzo`, `pre_rig_prezzo_consigliato` (migrazione 0015). API: `GET` e `PUT /versioni/{id}/prezzi`. Calcolo in `base_prezzi.py`.

### 4.2-quater Voci separate, costo materiale e ore (10/12/2026)
- **Prodotto diviso in voci.** Quando si aggiunge un prodotto del Configuratore compaiono subito, tutte modificabili: un titolo di sezione (prodotto e codice), la riga del **serramento** (`prodotto_configurato`, voce `SERRAMENTO`) e una riga `voce_prodotto` per ogni opzione scelta con un prezzo proprio: tapparella, zanzariera, scuro, maggiorazioni (apertura, finiture, accessori…) e posa. Restano nel serramento le opzioni di forma e misura (tipologia, uso, forma) e quelle con prezzo negativo. Tutte le righe del gruppo portano la stessa `pre_rig_cfg_cnf_id`.
- **Prezzi scorporati.** Il prezzo di listino di ogni voce è quello dell'opzione nel Configuratore (`opzioni[].prezzo`); il serramento ha il resto. La somma delle voci è il prezzo di listino della configurazione. Il limite di sconto del 20% vale voce per voce. Il backend ricalcola sempre il listino di ogni voce dal Configuratore.
- **Costo materiale e ore di ogni voce (per unità):** costo materiale, ore officina e ore cantiere (colonna `pre_rig_ore_montaggio`), modificabili. Non si mostrano costi generali, utile né margine (Mattia, 10/12/2026).
- **Stime di partenza** (segnate "stima"). Ore: tempi di riferimento approvati in specifica 08 (decisioni 17 e 18), copiati qui perché Preventivi non legge le tabelle di Agenti IA: officina del serramento per tipologia (fisso 2,0; 1 anta o vasistas 3,5; 2 ante 5,0; 3 ante 6,5; 4 ante 8,0) × coefficiente del materiale (PVC ×0,9, legno ×1,2, acciaio e tagliafuoco ×1,5), più portafinestra +0,5, ogni m² (o frazione) oltre 2,5 m² +0,5, anta-ribalta +0,5 per anta. Cantiere (montaggio del serramento), sulla riga del serramento dal 12/12/2026: fisso 2,0; 1 anta 3,0; 2 ante 4,0; 3 ante 5,0; 4 ante 6,0 (tagliafuoco ×1,3), portafinestra +1,0. Sulla voce Posa solo la rimozione del vecchio serramento, 1,5. Complementi: zanzariera 0,5, tapparella 1,0, scuro 1,5. Ore cantiere sempre, tranne con "solo fornitura". Costo materiale stimato = prezzo di listino ÷ 1,32 − ore × 30 €/h (non sotto zero; 35 €/h fino al 25/12/2026). Quando arriveranno stime migliori da Agenti IA o dal Configuratore prenderanno il loro posto.
- **Articoli del listino caricato: nessuna stima automatica** (22/12/2026, Mattia). Per gli articoli del listino Tomellini (.LST) e per quelli creati nella sezione Articoli (articoli con codice esterno) ore officina, ore cantiere e costo materiale restano vuoti; si possono scrivere a mano e i valori scritti a mano restano. Le stime qui sopra valgono solo per gli altri prodotti e nelle stime dell'IA. Nei preventivi in bozza le stime automatiche già presenti su questi articoli spariscono al primo salvataggio delle righe; le versioni inviate non cambiano.
- **Chi vede costo e ore:** Amministratore e Ufficio. Gli Agenti vedono solo i prezzi; se salvano le righe, costo e ore già presenti restano quelli (o la stima per le righe nuove). Nel PDF il cliente vede solo i prezzi delle voci.
- **Righe prodotto di prima** (senza voce): aprendo il preventivo in bozza si dividono da sole in serramento e voci separate, con le stime, tenendo IVA e sconto, e si salvano (12/12/2026; prima c'era il pulsante "Dividi in voci"). Nei preventivi già inviati restano come sono: si dividono creando una nuova versione.

### 4.2-bis Sconti
- Tutti i ruoli che preparano preventivi possono fare sconti fino al **20%**.
- Il 20% si misura rispetto al prezzo del Configuratore scelto per la posizione, listino o consigliato (§4.2-terdecies), sia sulla singola riga (prezzo applicato e sconto riga insieme) sia sul totale della versione (righe e sconto sul totale insieme).
- Oltre il 20% il salvataggio è bloccato; solo l'Amministratore può superarlo, e la deroga finisce in `core.audit`.
- Le righe libere non hanno un prezzo del Configuratore: per loro vale solo il limite sullo sconto percentuale.

### 4.2-ter IVA
- Aliquote usate: **22%**, **10%** e **mista 10/22** per i beni significativi negli interventi sulle abitazioni (es. serramenti). Il 4% non si usa.
- Schema IVA agevolata (decisione di Mattia del 14/12/2026): con la casella sulla versione tutto l'imponibile è l'intervento, la manodopera è imponibile × `pre_ver_quota_manodopera` (di partenza 20%) ed è al 10%; il bene significativo (il resto) va al 10% fino al valore della manodopera e al 22% per la parte che supera. Le aliquote delle singole righe non contano. Il PDF mostra la tabella (manodopera, bene al 10%, bene al 22%: imponibile, IVA %, IVA, totale) e il "Totale IVA compresa". Esempio: 4.150 € → 830 + 830 al 10%, 2.490 al 22%, totale 4.863,80 €.
- Per la mista la riga si segna come bene significativo indicando il valore del bene. Il sistema applica il 10% al valore del bene fino alla differenza tra il totale dell'intervento al 10% e il valore del bene stesso; la parte che supera va al 22%.
- Il PDF mostra il riepilogo per aliquota (`pre_ver_riepilogo_iva`).

### 4.3 Stati
```
bozza ──invio──▶ inviato ──firma──▶ firmato
                   │  ├──rifiuto──▶ rifiutato
                   │  └──data di validità passata──▶ scaduto
                   └──modifica──▶ nuova versione in bozza (la precedente diventa "superata")
qualsiasi stato non firmato ──▶ archiviato (cancellazione logica)
```
- Una versione inviata non si modifica più, tranne la data in un reinvio (§4.5). "Modifica" crea la versione successiva copiando le righe.
- Un preventivo firmato non si modifica e non si archivia.
- Validità standard: **30 giorni di calendario dalla data del preventivo** (data di emissione all'invio), modificabile sulla singola versione; in "Testi e condizioni" la data calcolata si vede già in bozza e, se non la si cambia, all'invio si calcola dalla data di emissione (decisione 18/12/2026, sostituisce i 30 giorni lavorativi del 07/12/2026).
- Ogni notte un controllo segna come scadute le versioni oltre `pre_ver_valida_fino`.
- **Promemoria al cliente:** 3 giorni prima della scadenza, se la versione è inviata e non ancora firmata o rifiutata, il CRM prepara il testo in "Da inviare" e lo manda una persona, una sola volta (dal 31/12/2026, §4.10; prima partiva da solo).

### 4.4 PDF
- Nelle righe prodotto il PDF mostra il disegno della finestra (vista interna, dal Configuratore con `disegno_configurazione`) accanto alla descrizione; nella scheda c'è la stessa anteprima, apribile in grande con vista interna ed esterna (decisione 07/12/2026).
- Le condizioni della versione vanno nel PDF come allegato, su una pagina a parte "CONDIZIONI GENERALI DI VENDITA", con la firma del cliente ("Il sottoscritto … Timbro, data e firma") (decisione 07/12/2026).
- Generato dal modulo con la libreria reportlab (decisione 05/12/2026); salvato con `documenti.salva(file, modulo="preventivi", nome_originale, riferimento_id=pre_ver_id)` (`/data/documenti/preventivi/<anno>/<mese>/<uuid>.pdf`).
- Layout aziendale Tomellini (decisione 14/12/2026, dal modello di Mattia): intestazione con logo, dati dell'azienda e certificazione SOA; "Spett." cliente con indirizzo, telefono ed email; data, numero (revisione solo dalla 2), cantiere, oggetto, pagamento e introduzione. Righe raggruppate in posizioni (prodotto con le sue voci, nell'ordine delle opzioni del Configuratore, e disegno), colonne Pos., disegno, Descrizione, Pz, Qtà, U.m., Prezzo, Totale, con "Totale posizione". Articoli a pezzi: Pz e Qtà sono i pezzi. Articoli a mq o a ml: Pz sono i pezzi, Qtà i metri fatturati (minimo compreso) e Prezzo quello al metro, come nei preventivi di Mattia (28/12/2026); le voci a pezzo, come il trasporto, restano in pz. Totali: sconto, imponibile e, con `pre_ver_mostra_iva`, IVA per aliquota e totale. Poi note ("IVA esclusa" se l'IVA non si mostra, IVA agevolata, immagini illustrative, validità, sopralluogo), firma dell'azienda e numero di pagina "Pagina x / y".
- **Due layout** (Mattia, 23/12/2026), scelti in "Testi, sconto e PDF" finché la versione è in bozza (`pre_ver_layout`, migrazione 0011) e copiati nelle nuove versioni. Di partenza Azienda se in Anagrafiche il cliente è un'azienda, altrimenti Privato.
  - *Privato*: prima pagina di presentazione (foto di realizzazioni Tomellini in `risorse/foto`, sei vantaggi, dati dell'azienda), offerta con saluto personale, "Cosa succede dopo la sua conferma" in cinque passi, invito a chiamare.
  - *Azienda*: nessun testo di marketing; formula di cortesia, P.IVA del cliente, "Distinti saluti".
  - In comune: intestazione compatta (azienda, loghi e numero SOA, fascia con numero, oggetto, cantiere, pagamento, validità e cliente), posizioni, totali, note in un solo paragrafo, condizioni in allegato con la firma. Sostituisce l'intestazione del 14/12/2026.
  - Montserrat 7,5; condizioni 6,5; note 6,8; più grandi solo i titoli; interlinea più ampia nella fascia con i dati del preventivo e del cliente (sostituisce la dimensione 9 del 15/12/2026).
  - I testi stanno in `vendita.py`. Garanzie, tempi e percentuali si scrivono solo con una fonte certa. L'introduzione scritta nella versione sostituisce quella del layout.
  - Dal 31/12/2026 c'è anche **"Privato - da convincere"** (§4.12). Nel layout Privato la posa si descrive come "in qualità certificata ISO 9001" e a montare sono "le nostre squadre" (sono tre).
- **Schede tecniche** (Mattia, 31/12/2026): nei layout per i privati (Privato e "Privato - da convincere", mai Azienda) il PDF finisce, dopo le condizioni generali, con la pagina "Schede tecniche" (`pdf_schede.py`): per ogni materiale, una volta sola, anteprima della prima pagina, pulsante "Clicca qui per vedere la scheda tecnica" e codice QR per chi legge su carta. Sostituisce le schede intere in fondo al PDF, quindi non serve più il controllo del peso. Arrivano da `configuratore.service.schede_tecniche` (spec 03, Allegato AF.4), chiamata una volta con tutte le configurazioni stampate. Se manca una scheda il PDF si fa lo stesso e la scheda del preventivo dice quale.
- **Link delle schede** (31/12/2026): `GET /api/preventivi/schede/{codice}` si apre senza accesso, perché il cliente non ne ha uno. Il codice contiene l'id del documento firmato con la chiave segreta del CRM: non si indovina e apre solo quella scheda, mai altri documenti, prezzi o dati del cliente. Non scade; se la scheda viene sostituita, i preventivi già inviati aprono ancora quella di allora. L'indirizzo è quello del CRM, modificabile con la variabile `PRE_INDIRIZZO_CRM`. Cambiando indirizzo va tenuto attivo anche il vecchio, e cambiando `CRM_CHIAVE_SEGRETA` i link già inviati smettono di funzionare.
- **Stampa "Interno"** (Mattia, 23-24/12/2026): terzo layout, solo per l'ufficio, dal pulsante "Stampa interna" (`GET /api/preventivi/versioni/{id}/stampa-interna`, solo Amministratore e Ufficio). Foglio in orizzontale (`pdf_interno.py`).
  - Ogni voce con un prezzo ha due righe con le stesse colonne, **Listino** (prezzo del preventivo) e **Consigliato** (prezzo di confronto del Configuratore, spec 03 P.13): costo materiale, ore officina, ore montaggio, manodopera, costi generali 10%, utile 20%, prezzo, totale, fonte.
  - Il listino Tomellini comprende già tutto e non si divide (Mattia, 29/12/2026): le sue colonne della composizione restano con il trattino.
  - Il montaggio in cantiere è una riga del riassunto, contata una volta sola nel totale consigliato (§4.2-decies). Dal 29/12/2026 non comprende la parte delle voci senza consigliato, contate a listino, che lo comprende già.
  - Sul foglio c'è scritto se i prezzi per il cliente sono a listino, a consigliato o misti (§4.2-terdecies). La riga Listino mostra sempre il listino, o il prezzo scritto a mano.
  - Fonte del consigliato: "Listino fornitore", "Internet", "Stima IA", "Fonte non indicata"; "Nessun consigliato" se la voce non ne ha uno; "Consigliato incompleto" se manca per una parte della voce; "Fonti diverse" se la voce somma prezzi di tipo diverso. La composizione stimata è segnata.
  - Totali di listino e consigliato per posizione e per tutto il preventivo, prima dello sconto sul totale (indicato a parte). Le voci senza consigliato contano al prezzo di listino, ed è scritto sul foglio. In fondo il riassunto per fonte.
  - Si stampano anche le righe nascoste al cliente, con una nota. Niente testi di vendita, condizioni e firma; il margine del preventivo non si calcola.
  - Si genera al momento con i consigliati del giorno, anche per versioni già inviate, e non si salva: non è un valore di `pre_ver_layout`, quindi nessun invio può usarla. Fascia rossa "USO INTERNO · NON INVIARE AL CLIENTE" su ogni pagina.
  - Fonti e composizione arrivano da `configuratore.service.fonti_consigliate`, abbinate alla riga con i codici di opzione e valore. Per gli articoli a mq o a ml i prezzi restano a pezzo e sotto si leggono i metri fatturati e il prezzo al metro. I layout Privato e Azienda non le mostrano mai.
- Il PDF di una versione bloccata non si rigenera.
- Il PDF firmato (o il file di accettazione del cliente) è un documento nuovo, salvato con `riferimento_id` = la versione; il collegamento sta in `pre_fir_cor_doc_id`. Non sostituisce mai il PDF originale (`pre_ver_cor_doc_id`).
- **Trasmittanza Uw** (18/12/2026): casella "Mostra trasmittanza Uw nel PDF" sulla versione (`pre_ver_mostra_uw`, migrazione 0010), spenta di base e copiata nelle nuove versioni. Accesa, sotto la descrizione di ogni posizione con la Uw calcolata dal Configuratore (spec 03, Allegato X; letta dalla copia della configurazione nella riga) si stampa "Trasmittanza termica Uw 1,19 W/m²K (UNI EN ISO 10077-1)". Le posizioni senza Uw non stampano nulla. Nessuna colonna per il valore.

### 4.5 Invio
- Dalla scheda: "Invia" → scelta del canale (email, WhatsApp o entrambi) e del recapito tra quelli del cliente.
- L'invio passa da `core.service.messaggi().invia_messaggio(RichiestaMessaggio)` (schema in `core.schemas`: canale, destinatario, oggetto, testo, allegati come `cor_doc_id`, modello Meta e parametri, `modulo_origine="preventivi"`, `riferimento_id=pre_inv_id`, cioè il singolo invio), implementato da Integrazioni; restituisce l'id esterno salvato in `pre_inv_id_esterno`. Il modulo non parla mai direttamente con la posta o con WhatsApp.
- Email: PDF in allegato, inviata dalla casella `commerciale@tomellini.com` (Aruba).
- WhatsApp: messaggio con il PDF in allegato. Meta richiede un **modello di messaggio approvato** per scrivere a chi non ci ha scritto nelle ultime 24 ore: il modello va registrato da Integrazioni.
- Ogni invio resta nello storico con il suo stato (in coda, inviato, consegnato, letto, errore).
- **Testi dei messaggi** (23/12/2026): vale il messaggio scritto a mano, poi il testo modello predefinito, poi quello del layout (`vendita.py`, privato o azienda, per invio e promemoria). In tutti, e nell'introduzione del PDF, il CRM riempie `{nome}`, `{cliente}`, `{numero}`, `{revisione}`, `{scadenza}`, `{oggetto}`. Il modello Meta `invio_preventivo` e i suoi tre parametri non cambiano.
- **Data del preventivo** (01/01/2027): nella finestra di invio, di base è oggi e si può cambiare. La scadenza è a 30 giorni da quella data, salvo che sia stata messa a mano. Una data che farebbe nascere il preventivo già scaduto viene rifiutata.
- **Invia di nuovo** (01/01/2027): sulla versione corrente inviata e non scaduta. Di base parte lo stesso PDF, con la stessa revisione, data e scadenza; canale e recapito si scelgono ogni volta e ogni invio resta nello storico. Se si cambia la data nasce un PDF nuovo con gli stessi prezzi e quello di prima resta tra i documenti. Se un invio è ancora in coda, la finestra avvisa che il cliente potrebbe riceverlo due volte. Un preventivo scaduto richiede una nuova versione.
- **Nome del PDF** (01/01/2027): numero, cliente, cantiere e data del preventivo, es. `2027-0001 - Rossi Mario - Via Roma 1, Verona - 01-01-2027.pdf`; dalla seconda revisione `rev 2` dopo il numero; senza cantiere quella parte si salta. Lo stesso nome vale per l'allegato, per il file salvato nel CRM e per "Scarica PDF" nella scheda. I PDF già salvati tengono il loro nome.
- "Consegnato a mano": si registra l'invio senza spedire nulla (es. preventivo stampato).

### 4.6 Accettazione del cliente
> **La firma con codice WhatsApp non esiste più** (Mattia, 23/12/2026: "togli da tutto firma whatsapp"; 25/12/2026: "elimina firma su WhatsApp"). Il servizio di firma non era mai stato collegato, quindi nessun cliente ha mai firmato così. Il preventivo si può sempre inviare via WhatsApp.

Il cliente accetta in due modi, validi allo stesso modo per il CRM:

| Metodo | Come funziona | Cosa resta come prova |
|---|---|---|
| `email_cliente` | il cliente risponde per email scrivendo che accetta il preventivo | l'email salvata come file (.eml) con il PDF che accetta |
| `pdf_firmato_cliente` | il cliente rimanda il PDF firmato a mano (scansione o foto) o con firma digitale, per email, WhatsApp o di persona | il PDF del cliente, così com'è |

- L'ufficio apre la versione e preme "Registra accettazione": sceglie il metodo, indica chi ha firmato e collega il messaggio ricevuto (dalla timeline del cliente) oppure carica il file.
- Il messaggio arrivato su commerciale@tomellini.com o su WhatsApp resta anche nella timeline del cliente, come ogni altro contatto.
- L'accettazione si registra solo sulla versione in vigore e non ancora scaduta. Se il cliente accetta una versione superata o scaduta, il sistema lo segnala e chiede conferma prima di registrarla.
- Qualunque sia il metodo, il modulo segna versione e preventivo come firmati e pubblica `preventivi.preventivo_firmato`. Il file del cliente non si sostituisce mai.
- Non è prevista la firma sul tablet dell'agente durante la visita.
- Il cliente firma sempre il preventivo intero: non ci sono voci opzionali.

### 4.7 Permessi
- Amministratore e Ufficio: tutti i preventivi; gestiscono anche i testi modello.
- Agente: vede, crea e invia tutti i preventivi (come per i clienti).
- cantiere: nessun accesso.
- Ogni modifica finisce in `core.audit`.

### 4.8 Preventivo da allegati (17/12/2026)
Richiesta di Mattia: "inserisco uno o più allegati e tu inserisci i prezzi dagli articoli, chiedendomi cosa inserire".
- **Chi:** Amministratore e Ufficio, sulla versione in bozza. Pulsante "Da allegati" nel Riepilogo.
- **Allegati:** PDF (anche scansionati e con più pagine), foto (JPG, PNG, WEBP), Excel (.xlsx), CSV e testo. Si salvano in `core.documenti`, legati alla versione, e non si cancellano mai. Excel, CSV e testo li legge il CRM e li passa all'IA come testo; PDF e foto li legge l'IA (`core.modello_ia().genera_json_da_documenti`, implementato da Integrazioni).
- **Proposta dell'IA:** per ogni posizione: cosa ha letto, articolo del catalogo (solo codici esistenti del listino aziendale), larghezza e altezza in mm, quantità, locale, varianti, sicurezza (0-100), ipotesi e, se c'è, dove si trova il disegno nell'allegato (allegato, pagina, riquadro). Le varianti si traducono nelle opzioni dell'articolo con una seconda richiesta all'IA, solo con i codici delle opzioni dell'articolo; quelle che non corrispondono si segnalano sulla posizione ("Non trovato nel listino: …"), senza domande.
- **Prezzi:** sempre dal listino del Configuratore (`configuratore.calcola_prezzo` e `valida_configurazione`), mai dall'IA. Scelte obbligatorie non indicate: il valore predefinito dell'articolo, mostrato con il bordo blu; senza predefinito (es. profilo delle persiane) la posizione non si inserisce finché non si sceglie. Sono già scelte anche le varianti che il Configuratore propone già spuntate (trasporto, serratura di sicurezza delle porte); si possono togliere. Il numero di ante di partenza viene dal nome dell'articolo, come nel Configuratore. Articoli al m² o al metro senza misure: "Mancano le misure". Articoli a pezzo senza misure: si calcolano con 1000 × 1000 mm (il prezzo non dipende dalle misure).
- **Poche domande** (22/12/2026, Mattia; sostituisce la regola delle domande sotto l'80%): l'IA chiede solo se non capisce quale articolo serve o se mancano le misure, al massimo 5 domande in tutto. Per il resto sceglie il valore più probabile e lo scrive come **ipotesi** sulla posizione. Rispondere è facoltativo: si può correggere direttamente la tabella. "Rispondi e rileggi" rifà la proposta con le risposte e gli stessi allegati. La sicurezza resta visibile su ogni posizione.
- **Correzioni:** su ogni posizione si cambiano articolo, misure, quantità, locale e tutte le varianti ("Cambia varianti"); le varianti scelte si possono applicare a tutte le posizioni dello stesso gruppo. Il prezzo si ricalcola dal Configuratore; si tolgono le posizioni che non servono.
- **Inserisci nel preventivo:** per ogni posizione si crea una configurazione (`configuratore.salva_configurazione`) e si aggiungono in fondo le sue righe, come "Aggiungi prodotto" (§4.2-quater e §4.2-sexies), con il locale. Se una posizione ha errori non si inserisce nulla.
- **Disegno dall'allegato** (Mattia): se il Configuratore non sa disegnare la posizione e l'IA ha indicato dove si trova il disegno, il CRM ritaglia quella parte dell'allegato (pagina del PDF resa come immagine da `core.anteprima_documenti()`, implementato da Integrazioni, oppure la foto), la salva in `core.documenti` e la collega alla prima riga della posizione (`pre_rig_disegno_cor_doc_id`). Si vede nel Riepilogo, nelle Righe dettagliate e nel PDF al posto del disegno del Configuratore; si copia nelle nuove versioni.
- La proposta non si salva: nessuna tabella nuova. Senza IA attiva il CRM lo dice e non propone nulla.
- **Costo contenuto** (19/12/2026, Mattia): le istruzioni fisse (regole, catalogo, allegati di testo) e i documenti vanno al modello come parte fissa, che resta in memoria presso il fornitore; note e risposte dell'ufficio vanno in fondo come parte variabile, così "Rispondi e rileggi" non ripaga tutto. L'abbinamento delle varianti usa il livello leggero di `core.modello_ia` (modello economico). Sotto il totale la finestra mostra il costo stimato della lettura in dollari (campo `costo_ia` della proposta, non salvato) e il totale dei giri fatti.

### 4.9 Scheda lavoro senza prezzi (26/12/2026)
Richiesta di Mattia: i tecnici vedono il preventivo firmato senza i prezzi ("Vedi lavoro" in Cantieri).
- **Cosa contiene:** numero, revisione, oggetto, data della firma, cliente, referenti con ruolo e telefono (`referenti`; `referente` e `telefono` restano e sono quelli del primo); per ogni posizione numero, locale, articolo, misure, quantità, descrizione, disegno e voci (colore, vetro, accessori); titoli e testi tra le posizioni.
- **Cosa non contiene mai:** prezzi, sconti (anche le righe di tipo sconto), IVA, totali, costi, ore, pagamento, condizioni, introduzione e testi di vendita, note interne, email e P.IVA del cliente. Nessun indirizzo preso dal preventivo: i tecnici vedono solo quello del cantiere (Mattia), che Cantieri passa al PDF tramite Commesse (`indirizzo_cantiere`); se manca, il PDF non ne stampa. Gli importi non ci sono proprio nei dati (`SchedaLavoro` non ha i campi), quindi non arrivano al telefono.
- Le righe con "Nascondi nel PDF" non si vedono, come nella stampa del cliente; la numerazione delle posizioni è la stessa (una riga di sconto non si mostra ma conta).
- Per i prodotti con le misure la quantità è in pezzi ("pz"), anche se l'articolo si vende al mq.
- La descrizione è testo libero e resta com'è: i prezzi si scrivono solo nei campi dei prezzi.
- **PDF "Scheda lavoro"** (`pdf_lavoro.py`): stesso stile della stampa, senza colonne Prezzo e Totale. Si genera al momento e non si salva. Può unire più versioni firmate, per esempio il preventivo e le sue varianti.
- Solo versioni firmate. Nessun endpoint in Preventivi: il ruolo Cantiere continua a non avere accesso al modulo. I tecnici ci arrivano da Cantieri, tramite Commesse. Nessuna colonna nuova.

### 4.10 Messaggi al cliente dopo il preventivo (31/12/2026)
Il CRM prepara i testi, li invia una persona. Mattia, 31/12/2026: "Facciamo che prepari solo i testi e io invio", poi sulla scheda ha scelto "Apro WhatsApp con il testo pronto". Sostituisce gli invii automatici approvati la notte prima. Codice in `sequenza.py`, testi in `vendita.py`.

| Bozza pronta | Tipo di invio | A chi |
|---|---|---|
| dal giorno 4 al 13 dal primo invio (non dalla data scritta, 01/01/2027) | `sollecito` | privati |
| dal giorno 14 al 20 | `feedback` | privati |
| da 3 giorni prima della scadenza (prima, se cade in un giorno non lavorativo) | `promemoria_scadenza` | tutti |
| nei 7 giorni dopo la conferma | `grazie` | privati |

- **Non parte niente da solo**, nemmeno il promemoria di scadenza, che prima era automatico. Niente modelli Meta né variabile `PRE_MESSAGGI_DAL`. Senza scelte da toccare: il cliente risponde scrivendo.
- **Dove:** Anagrafiche, vista "Da inviare", e scheda del preventivo. Il testo si corregge, poi "Apri WhatsApp" (`wa.me`) o "Apri la posta" (`mailto:`) lo portano già scritto nell'altra app. "L'ho inviato" lo registra tra gli invii e nella conversazione del cliente; "Salta" lo toglie dall'elenco.
- **Le bozze non si salvano:** si calcolano quando si apre la pagina. In `preventivi.invii` resta solo l'esito, `inviato` o `saltato`.
- **Canale:** quello con cui il cliente ha scritto per ultimo (Mattia: "Se il cliente scrive mail prepara bozze mail se scrive whatapp prepara bozza whatapp"). Se non ha scritto, quello con cui è stato inviato il preventivo; poi cellulare o email della scheda. Senza PDF allegato.
- **Privato** = tipo Privato, senza partita IVA né ragione sociale, layout non Azienda. Nel dubbio non si prepara niente e la scheda scrive "Controlla il tipo di cliente".
- **Niente bozza** se il cliente scrive dopo l'invio, se il preventivo è firmato (solo il grazie), rifiutato, scaduto, in archivio o eliminato, se l'ufficio preme "Non preparare altri messaggi", o se in Anagrafiche il cliente non vuole messaggi. Una versione nuova li fa ripartire.
- **Testi:** li firma "Lo staff di Tomellini Corporation". Niente telefonate, prezzi, soluzioni a confronto o frasi su come fermare i messaggi (Mattia).
- **Quando il numero WhatsApp aziendale sarà collegato**, lo stesso messaggio potrà arrivare anche da Meta: da lì va evitato il doppione nella conversazione (Integrazioni).
- **Rifiutato:** "Segna come rifiutato" su un preventivo inviato o scaduto, con motivo e nota. Pubblica `preventivi.preventivo_rifiutato`. Si riparte con una nuova versione.
- **Endpoint:** `GET /api/preventivi/da-inviare`, `POST /api/preventivi/da-inviare/{versione_id}`, `GET` e `PUT /api/preventivi/{id}/messaggi`, `POST /api/preventivi/{id}/rifiutato` (Amministratore, Ufficio, Agente).

### 4.11 Bozza dalle indicazioni del cliente (31/12/2026)
Mattia: "vorrei inoltre che tu facessi bozza preventivo dalle indicazioni del cliente".
- Funzione pubblica `bozza_da_richiesta(sessione, soggetto_id, testo, documenti_id)`, chiamata da Agenti IA in sottofondo. Codice in `bozza.py`.
- Riusa "Da allegati" (§4.8): i messaggi diventano un file di testo e le foto o i PDF si copiano come allegati della bozza; gli originali restano nella timeline. Audio, video e altri formati non si leggono.
- I prezzi li calcola sempre il Configuratore. Una posizione senza misure, articolo o scelte obbligatorie entra come riga "DA COMPLETARE" a 0 €: finché ce n'è una il preventivo **non si può inviare** né trasformare in commessa.
- Ipotesi, scelte di base non chieste dal cliente e domande aperte vanno nelle note interne. La scheda mostra l'avviso "Da controllare" e l'elenco un'etichetta.
- Se la lettura non riesce o non c'è nessun lavoro da preventivare, non si crea niente e chi chiama riceve l'errore.
- Il cliente non riceve niente in automatico: controlla e invia l'ufficio. Mai forbici di prezzo.

### 4.12 Layout "Privato - da convincere" (31/12/2026)
Approvato da Mattia il 31/12/2026. Terzo layout per il cliente, valore interno `casa`, scelto a mano in "Testi, sconto e PDF": di partenza resta Privato. Il nome si vede solo nel gestionale, mai nel PDF, nel nome del file o nei messaggi.

**Regole sui testi**
- Parla e firma "lo staff Tomellini", al plurale. Le squadre di montaggio sono tre. I testi non dicono mai che chiamiamo o contattiamo il cliente, non danno forbici di prezzo e non propongono due soluzioni a confronto.
- Sono frasi pronte in `vendita.py` e `articoli.py`, scelte in base alle voci del preventivo; nessuna IA. Una frase compare solo se quella scelta c'è davvero. Un articolo non riconosciuto entra con il suo nome, senza riquadro.
- Restano fuori: consegna garantita, garanzia completa, protezione di pavimenti e mobili, isolamento acustico in dB. Per le finestre mai "posa certificata RINA": quel certificato è di una persona e vale per le chiusure tagliafuoco (UNI 11473-3).

**Pagina 1**: foto del prodotto con l'importo più alto, nome e indirizzo del lavoro, validità, saluto che nomina articoli e luoghi (l'introduzione scritta nella versione lo sostituisce), fino a quattro riquadri "Cosa prevede la nostra proposta" a partire dagli importi più alti, sei riquadri "Perché affidarsi a noi", dati dell'azienda.

**Pagina 2**: per ogni posizione disegno, locale (o "Posizione 1"…), descrizione, misure, vetro e maniglia scelti nel Configuratore, le altre voci stampate e l'importo. Smontaggio e smaltimento hanno una riga loro. Poi sconto, imponibile, IVA, totale IVA compresa (sempre), detrazione se scelta, "Già compreso nel prezzo" e "Non compreso". Le righe nascoste contano nel totale della posizione, come negli altri layout.

**Pagina 3**: sei passi dopo la conferma e riquadro per la firma. Percentuale di anticipo e giorni lavorativi si leggono dal pagamento e dalle condizioni della versione; se non ci sono, il testo rimanda alle condizioni. Seguono condizioni generali e schede tecniche.

| Voce | Quando è compresa |
|---|---|
| Smaltimento | se nel preventivo c'è `TOM_SMALTIMENTO` (o lo smontaggio con trasporto a demolizione); se è solo su alcune posizioni il testo le nomina; altrimenti "Non compreso" |
| Smontaggio | se c'è la voce "Smontaggio serramenti esistenti" (`SMONT_SERRAMENT`); altrimenti "Non compreso" e il passo 4 ricorda di toglierli prima |
| Posa, pulizia, controllo | sempre, tranne le posizioni "solo fornitura" |
| Coprifili | solo serramenti, con la posa |
| Ricambi per 10 anni | tutti gli articoli tranne ringhiere, inferriate, cancelli, recinzioni, scale e corrimano |
| Pratica ENEA | a parte, 250 € più IVA, per serramenti, persiane e scuri; compresa se c'è una riga che la nomina |

Smontaggio e smaltimento si citano solo per serramenti e persiane, o se la voce c'è.

**Detrazione**: l'ufficio sceglie non mostrare (di partenza), 50% o 36% (`pre_ver_detrazione_percentuale`). Il CRM propone le posizioni detraibili (serramenti, persiane e scuri, inferriate) e l'ufficio può cambiarle dal Riepilogo (`pre_rig_detraibile`). Si calcola sulla spesa IVA compresa di quelle posizioni, al massimo 96.000 €, e si scrive "Detrazione fiscale possibile … fino a", mai "costo reale". Niente se il preventivo vale oltre il 31/12/2027: aliquote da aggiornare.

**Rate con Compass**: tasso zero in 12 mesi, al massimo 30.000 € (oltre, il resto si paga direttamente), prima rata un mese dopo approvazione e firma del contratto Compass, ultima rata con gli arrotondamenti. Nessun importo minimo. TAN e TAEG 0%. Il riquadro "Bozza di rateazione" è **acceso** dal 31/12/2026, dopo la conferma del TAEG e del testo; se la convenzione cambia si spegne con `vendita.COMPASS_ATTIVO` (art. 123 TUB). Solo in questo layout.

**Avvisi per l'ufficio** (`GET /versioni/{id}/controllo-pdf`): schede tecniche mancanti, maniglia non scelta, nessun articolo riconosciuto. Non bloccano.

## 5. Cosa NON fa questo modulo

- Non calcola i prezzi dei prodotti configurati: li riceve da `configuratore.service`.
- Non invia direttamente email o WhatsApp: usa `core.messaggi`, implementato da Integrazioni.
- Non crea la commessa: pubblica `preventivi.preventivo_firmato`, che Commesse ascolta.
- Non calcola le provvigioni: le calcola Agenti ascoltando gli eventi.
- Non registra l'invio nella timeline del cliente: lo fa Integrazioni tramite `anagrafiche.service.registra_contatto(...)`, come per ogni messaggio in uscita.
- Non scrive sul disco: i file passano da `core.documenti`.
- Non importa preventivi da altri gestionali: l'import si farà in una fase successiva.

## 6. Funzioni pubbliche (service.py)

- `get_preventivo(pre_pre_id)` — dati del preventivo e versione corrente
- `get_versione(pre_ver_id)` — versione con righe, totali e documenti
- `cerca_preventivi(filtri)` — per stato, cliente, agente, periodo
- `elenca_preventivi_soggetto(ana_sog_id)` — per la scheda del cliente
- `get_preventivo` restituisce anche `pre_pre_variante_di_pre_pre_id` e l'elenco delle varianti collegate
- `get_versione_firmata(pre_pre_id)` — per Commesse: righe, importi, metodo e documento di accettazione
- `foto_preventivo(pre_pre_id)` — per Commesse: `cor_doc_id` di foto e video del preventivo (§4.2-nonies)
- `scheda_lavoro(pre_ver_id)` — per Commesse: il lavoro di una versione firmata senza importi (§4.9); vuoto se non è firmata
- `scheda_lavoro_pdf(pre_ver_id, ..., indirizzo_cantiere=...)` — il PDF "Scheda lavoro" di una o più versioni firmate
- In `get_versione` e `get_versione_firmata`, ogni riga contiene almeno: `pre_rig_id`, tipo, descrizione, quantità, unità di misura, prezzo applicato, imponibile della riga e copia della configurazione (snapshot). Servono anche all'agente IA di controllo economico (specifica 08).

### Usa da altri moduli
- `anagrafiche.service`: `aggiungi_referente`, `modifica_referente`, `aggiungi_recapito`, `modifica_recapito` per i referenti (§4.2-duodecies)
- `anagrafiche.service`: `get_soggetto`, recapiti e indirizzi del cliente, lettura di un contatto della timeline per collegare l'email o il PDF di accettazione
- `agenti.service`: `agente_del_cliente(ana_sog_id)`, facoltativo; finché il modulo Agenti è in pausa non si chiama e l'agente si sceglie a mano
- `configuratore.service`: `salva_configurazione(dati)`, `get_configurazione(cfg_cnf_id)`, `segna_in_uso(cfg_cnf_id)`
- `configuratore.service` per il preventivo da allegati (§4.8): `elenca_articoli`, `get_prodotto`, `calcola_prezzo`, `valida_configurazione`, `disegno_configurazione`
- `configuratore.service` per le unità di misura (§4.4): `quantita_fatturate(cfg_cnf_id)`, schema `QuantitaFatturate`
- `configuratore.service` per la stampa "Interno" (§4.4): `fonti_consigliate(cfg_cnf_id)`, schema `FonteConsigliata`
- `configuratore.service` per le ore di cantiere (§4.2-decies): `ore_cantiere(righe)`, schema `MontaggioCantiere`
- `core.service`: `modello_ia().genera_json` / `genera_json_da_documenti` (con `livello`, `uso` e `testo`, schemi `LivelloIA` e `UsoIA`) e `anteprima_documenti().pagina_come_immagine` (§4.8); `documenti`, `messaggi().invia_messaggio`, `eventi`, `audit`; schema `RichiestaMessaggio` da `core.schemas`

## 7. Eventi pubblicati e ascoltati

### Pubblicati
| Evento | Quando | Dati principali |
|---|---|---|
| `preventivi.preventivo_creato` | primo salvataggio | pre_pre_id, ana_sog_id, age_age_id |
| `preventivi.preventivo_inviato` | invio di una versione | pre_pre_id, pre_ver_id, canali, totale |
| `preventivi.preventivo_firmato` | accettazione registrata | pre_pre_id, pre_ver_id, ana_sog_id, age_age_id, variante_di_pre_pre_id (vuoto se non è una variante), metodo, totale imponibile, totale, cor_doc_id del documento di accettazione |
| `preventivi.preventivo_rifiutato` | rifiuto del cliente (dal 25/12/2026 non si pubblica: arrivava solo dalla firma con codice) | pre_pre_id, pre_ver_id, motivo |
| `preventivi.preventivo_scaduto` | validità superata | pre_pre_id, pre_ver_id |

### Ascoltati
Costanti in `core.events`, pubblicati da Integrazioni per conto del Core. Preventivi considera solo quelli con `modulo_origine = "preventivi"`.
| Evento | Dati | Cosa fa Preventivi |
|---|---|---|
| `core.messaggio_aggiornato` | id_esterno, canale, stato (inviato / consegnato / letto / errore), data_ora, errore, modulo_origine, riferimento_id | aggiorna `pre_inv_stato` ed eventualmente `pre_inv_errore` dell'invio indicato da `riferimento_id` (= `pre_inv_id`) |
| `cantieri.foto_salvata` | documento_id, soggetto_id, cantiere_id, codice, fase, tipo, preventivo_id | spunta la foto sul preventivo (§4.2-nonies) |

## 8. Decisioni prese

- 03/12/2026 — La firma del cliente avviene con un codice usa e getta inviato via WhatsApp.
- 04/12/2026 — Il cliente può accettare anche con un'email scritta da lui o rimandando il PDF firmato; l'ufficio la registra sul preventivo.
- 03/12/2026 — Le email partono dalla casella `commerciale@tomellini.com` (Aruba); WhatsApp usa il numero aziendale già in uso.
- 03/12/2026 — La contabilità e la fatturazione restano fuori: il modulo non invia nulla a gestionali contabili.
- 04/12/2026 — La pagina di firma è del CRM (Integrazioni): link e codice di 6 cifre via WhatsApp, prove nella pagina di attestazione del PDF firmato, firma elettronica semplice.
- 04/12/2026 — Niente firma sul tablet durante la visita.
- 04/12/2026 — Numerazione `2026/0001`, revisioni `rev. 2`, `rev. 3`…; il progressivo riparte ogni anno.
- 04/12/2026 — Validità standard 30 giorni; promemoria al cliente 3 giorni prima della scadenza.
- 04/12/2026 — Aliquote IVA: 22%, 10% e mista 10/22 per i beni significativi.
- 04/12/2026 — Tutti possono fare sconti fino al 20% rispetto al prezzo del Configuratore; oltre, solo l'Amministratore.
- 04/12/2026 — Il cliente firma sempre il preventivo intero, senza voci opzionali.
- 04/12/2026 — Introduzione, condizioni, pagamenti e messaggi si gestiscono come testi modello.
- 04/12/2026 — PDF con impaginazione provvisoria finché non arriva il modello grafico aziendale.
- 04/12/2026 — Gli agenti vedono tutti i preventivi.
- 04/12/2026 — Su WhatsApp si mandano sia il PDF sia il link per firmare.
- 04/12/2026 — L'import dei preventivi esistenti si farà più avanti, fuori da questa versione.
- 04/12/2026 — Sulla versione in bozza c'è il controllo del margine previsto dell'agente IA (specifica 08 §4.2): solo avviso, non blocca l'invio.
- 04/12/2026 — Una variante in corso d'opera è un nuovo preventivo firmato collegato all'originale (`pre_pre_variante_di_pre_pre_id`); `preventivo_firmato` porta il collegamento, così Commesse aggiunge il ricavo alla commessa esistente.
- 04/12/2026 — Allineati i nomi di funzioni ed eventi a Core (in main) e Configuratore (specifica 03).
- 04/12/2026 — Il riferimento alla configurazione si chiama `pre_rig_cfg_cnf_id` (tabella `configuratore.configurazioni`); il nome provvisorio non è mai arrivato nel database.
- 05/12/2026 — Il PDF si genera con la libreria reportlab, senza modello HTML.
- 05/12/2026 — Finché il Configuratore non ha il codice, il preventivo accetta solo righe libere, titoli, testi e sconti; la colonna `pre_rig_cfg_cnf_id` esiste già e le righe `prodotto_configurato` si abilitano quando arriva `configuratore.service`.
- 05/12/2026 — Per i messaggi il `riferimento_id` è l'invio (`pre_inv_id`), non la versione: una versione può avere più invii e promemoria, e lo stato va aggiornato su quello giusto.
- 05/12/2026 — Nei dati degli eventi gli importi viaggiano come testo (es. `"1220.00"`), per non perdere i centesimi.
- 07/12/2026 — Con il Configuratore in main (PR 35) si abilitano le righe `prodotto_configurato`: codice, descrizione, misure, quantità e prezzo di listino arrivano da `get_configurazione`, il prezzo applicato parte dal listino; l'IVA la sceglie l'operatore. Una configurazione sostituita o archiviata non si aggiunge. All'invio una configurazione fuori standard non validata dall'Ufficio blocca l'invio. Gli Agenti scelgono tra le configurazioni salvate dall'elenco del modulo (`/api/preventivi/configurazioni`).
- 07/12/2026 — La validità standard diventa di 30 giorni lavorativi (sostituisce i 30 giorni del 04/12/2026).
- 07/12/2026 — Pagamento con menu a tendina dalle modalità salvate nei testi modello; predefinita "50% anticipo, saldo a fine lavori". "Altro" per scriverla a mano.
- 07/12/2026 — Le condizioni generali di vendita fornite da Mattia sono il testo modello predefinito delle condizioni (migrazione 0002, con tre refusi corretti) e vanno nel PDF come allegato con la firma del cliente.
- 07/12/2026 — Anteprima della finestra nella scheda e nel PDF delle righe prodotto (libreria svglib per il PDF).
- 07/12/2026 — Righe prodotto con testo essenziale nella scheda e nel PDF: prodotto, misure, ante e apertura, cerniere, colore, vetro. La descrizione completa resta nella riga ("Mostra dettagli" nella scheda). Se l'ufficio riscrive la descrizione, si mostra quella intera.
- 07/12/2026 — "Elimina" preventivo = eliminazione logica (stato archiviato, etichetta "Eliminato"): sparisce dagli elenchi e dalla scheda cliente, resta nel database e si ritrova col filtro di stato. I firmati non si eliminano. Togliere una riga salva subito le righe e ricalcola i totali.
- 09/12/2026 — Righe prodotto: "Modifica misure" (per tutti i ruoli dei preventivi, aggiornato in giornata) tramite le funzioni pubbliche del Configuratore: una bozza si risalva, una configurazione già in uso passa a nuova versione; prezzo riportato al nuovo listino, sconto % invariato. Pulsante rosso "Elimina" con conferma su ogni riga. Condizioni generali predefinite senza il punto 1 "Condizioni di pagamento" (migrazione 0003, 12 punti). Pagamento con menu a tendina in cima alla scheda e, nel PDF, sotto l'oggetto.
- 09/12/2026 — Tutte le voci della riga sono modificabili: codice (anche sulle righe libere), descrizione, unità di misura, quantità, prezzo, sconto e IVA. I prodotti partono dal testo breve, modificabile; sotto resta il testo completo del Configuratore con "Usa questo testo". Fisso solo il prezzo di listino del Configuratore (serve per il limite di sconto del 20%).
- 10/12/2026 — Prodotti divisi in voci (serramento e ogni accessorio scelto) con prezzi scorporati; per ogni voce costo materiale, ore officina e ore montaggio con stime di partenza modificabili, manodopera 35 €/h, costi generali 10%, utile 20% e margine. Costi visibili solo ad Amministratore e Ufficio (scelta di Mattia); nel PDF solo i prezzi. Vedi §4.2-quater.
- 10/12/2026 — Su richiesta di Mattia tolti dai preventivi costo materiale, ore officina, ore montaggio, costi generali 10%, utile 20% e margine (gestionale, API e calcoli). Restano le voci separate con i prezzi scorporati. Le colonne `pre_rig_costo_materiale`, `pre_rig_ore_officina`, `pre_rig_ore_montaggio`, `pre_rig_costi_stimati` sono DEPRECATE: restano nel database e non si scrivono più.
- 10/12/2026 — Mattia ha richiesto di nuovo, per ogni voce, costo materiale, ore officina e ore cantiere con stime di partenza (senza generali, utile e margine): le quattro colonne tornano in uso. Pulsante "Dividi in voci" per le righe prodotto salvate prima delle voci separate. Vedi §4.2-quater.
- 10/12/2026 — Numero del preventivo scrivibile a mano (unico, cambiabile in bozza) e archivio separato da "Elimina" con "Ripristina" e filtro "Archiviati" (scelta di Mattia). Colonna `pre_pre_archiviato_il` (migrazione 0005). Vedi §4.1.
- 12/12/2026 — Ore cantiere del montaggio sulla riga del serramento (sulla Posa solo la rimozione), stimate sempre tranne con "solo fornitura"; righe prodotto vecchie divise in voci da sole all'apertura della bozza; nel PDF tolta la colonna Codice (Mattia).
- 14/12/2026 — Aggiungendo o duplicando un prodotto dal Configuratore non si crea più il titolo di sezione (Mattia). Su ogni prodotto il pulsante "Modifica" (Amministratore e Ufficio, che usano il Configuratore) apre la configurazione nel Configuratore; al ritorno prodotto e voci si rifanno con i nuovi prezzi, IVA e sconto restano; sostituisce il link "apri nel Configuratore". Le stime non corrette a mano ("stima") si ricalcolano a ogni salvataggio delle righe.
- 14/12/2026 — PDF nel layout aziendale di Mattia (§4.4), non più provvisorio; voci dei prodotti nell'ordine delle opzioni del Configuratore (`get_prodotto`); nel cliente del PDF anche indirizzo, telefono ed email. Casella "Mostra IVA" per versione: colonna `pre_ver_mostra_iva` (migrazione 0006), di partenza no ("IVA esclusa"), copiata nelle nuove versioni. Casella "Schema IVA agevolata" con quota di manodopera per preventivo (20% di partenza): colonne `pre_ver_schema_iva_agevolata` e `pre_ver_quota_manodopera` (migrazione 0006), vedi §4.2-ter.
- 15/12/2026 — PDF: la voce Posa sempre ultima nella posizione; schema IVA e totali allineati alle posizioni; loghi SOA Laghi e ISO 9001 TÜV separati da una barra; tutti i testi in Montserrat (SIL OFL, file in `risorse/font`) a dimensione 9 (Mattia).
- 16/12/2026 — Riepilogo delle posizioni nella scheda del preventivo sul modello del gestionale di Mattia, con colonna Locale (`pre_rig_locale`, migrazione 0007). Vedi §4.2-quinquies.
- 17/12/2026 — Righe "nascondi nel PDF" e "importo compreso in un'altra riga" (migrazione 0008), per gli articoli del Configuratore (Mattia). Vedi §4.2-sexies.
- 17/12/2026 — Voci delle righe nuove: le varianti del listino Tomellini (opzioni con codice `TOM_`) senza il nome del gruppo davanti (es. solo "B Box Duo 136mm…"); gli altri prodotti restano "Opzione: valore"; le righe salvate non cambiano. Nessuna miniatura per i prodotti senza disegno (persiane, porte, tende…) (Mattia).
- 17/12/2026 — Preventivo da allegati: l'IA legge gli allegati e propone le posizioni, i prezzi vengono dal listino del Configuratore, le domande sotto l'80% di sicurezza; se il Configuratore non disegna la posizione si usa il disegno ritagliato dall'allegato (colonna `pre_rig_disegno_cor_doc_id`, migrazione 0009). Lettura dei PDF e pagine in immagine aggiunte a Core e Integrazioni (Mattia). Vedi §4.8.
- 18/12/2026 — Casella "Mostra trasmittanza Uw nel PDF", spenta di base (Mattia), colonna `pre_ver_mostra_uw` (migrazione 0010). La Uw la calcola il Configuratore. Vedi §4.4.
- 18/12/2026 — Validità di 30 giorni di calendario dalla data del preventivo (sostituisce i 30 giorni lavorativi del 07/12/2026); la data calcolata si vede già in "Testi e condizioni". Righe dettagliate compatte come nel gestionale di Mattia: per ogni prodotto disegno piccolo e tabella fitta delle voci, testo completo sotto; tolto il riquadro "Totali" a destra della scheda (Mattia).
- 18/12/2026 — Cambio del cliente di un preventivo ("Cambia cliente" nella scheda), solo finché il preventivo è in bozza: referente e indirizzo del lavoro del cliente precedente si svuotano (o si scelgono quelli del nuovo cliente); righe, prezzi e testi restano. Dopo l'invio il cliente resta quello del PDF (Mattia).
- 19/12/2026 — Nelle righe dettagliate ogni prodotto ha la riga dell'articolo (voce `ARTICOLO`), una riga per anta (`ANTA_n`, 0 €) e una voce per OGNI variante scelta, anche a 0 € (profilo compreso), nell'ordine del Configuratore; trasporto e smaltimento solo se spuntati. Restano nella riga dell'articolo solo forma, tipologia, uso, misure e prezzi negativi. Il totale non cambia. Nel PDF le righe del prodotto a 0 € mostrano solo il testo. Le righe salvate prima (voce `SERRAMENTO`) restano valide con i prezzi di allora; si rifanno con "Modifica" o "Modifica misure" (Mattia).
- 19/12/2026 — Costo del preventivo da allegati ridotto (Mattia, dopo 1,67 $ per un PDF): parte fissa in memoria, risposte in fondo, varianti con il modello leggero, costo della lettura mostrato nella finestra. Vedi §4.8.
- 22/12/2026 — Preventivo da allegati con meno domande: solo articolo sconosciuto o misure mancanti, al massimo 5 e facoltative; il resto sono ipotesi correggibili; varianti tutte modificabili prima di inserire (Mattia). Vedi §4.8.
- 22/12/2026 — Nessuna ora officina, ora cantiere o costo materiale automatico sugli articoli del listino caricato (.LST): solo nelle stime dell'IA (Mattia). Vedi §4.2-quater.
- 22/12/2026 — Modifica in blocco di gruppo, voce e varianti dal Riepilogo e dalle Righe dettagliate (Mattia). Vedi §4.2-septies.
- 22/12/2026 — Schermate compatte: pulsanti in alto, pagina che non scorre, terza scheda "Testi, sconto e PDF", posizioni che si chiudono a una riga (Mattia, approvato sulle anteprime). Vedi §4.2-octies.
- 23/12/2026 — Nuova stampa con layout Privato (presentazione con foto, vantaggi, passi dopo la conferma) e Azienda (senza testi di marketing), proposto dal tipo di cliente e modificabile in bozza; caratteri 7,5 e condizioni 6,5; colonna `pre_ver_layout` (migrazione 0011). Testi di email e promemoria per i due layout, con le parti tra graffe riempite dal CRM (Mattia). Vedi §4.4 e §4.5.
- 23/12/2026 — Tolta la firma con codice WhatsApp dall'invio (Mattia); sostituisce la decisione del 03/12/2026. Le richieste già aperte restano valide. Vedi §4.6.
- 24/12/2026 — Stampa "Interno" con listino e consigliato nello stesso formato, composizione, fonte e totali di entrambi; solo Amministratore e Ufficio, mai al cliente (Mattia). Nessuna colonna nuova. Vedi §4.4.
- 25/12/2026 — Eliminata del tutto la firma con codice WhatsApp dal modulo (Mattia): tolti gli ascoltatori di `core.firma_completata` e `core.firma_rifiutata` e l'annullamento delle richieste. Sostituisce le decisioni del 03 e 04/12/2026 su codice, pagina di firma e link per firmare. Colonne e dati restano. Vedi §4.6.
- 25/12/2026 — Tariffa oraria delle stime da 35 a 30 €/h (Mattia); sostituisce quella del 10/12/2026. Cambia solo il costo materiale stimato, non i prezzi. Versioni inviate o firmate invariate; nelle bozze le righe con l'etichetta "stima" si aggiornano quando si risalvano. Vedi §4.2-quater.
- 26/12/2026 — Foto e video interni nel preventivo, mai al cliente (Mattia); colonna `pre_pre_foto` (migrazione 0012). Con più preventivi dello stesso cliente valgono le foto spuntate dall'ufficio: scelta proposta, da confermare con Mattia prima di unire. Vedi §4.2-nonies.
- 26/12/2026 — Scheda lavoro per i tecnici: preventivo firmato senza prezzi, dati e PDF, per Cantieri tramite Commesse (Mattia). Nessuna colonna nuova. Vedi §4.9.
- 28/12/2026 — Unità di misura come nel file .LST: gli articoli a pezzi restano pz, quelli a mq restano mq, con i metri quadri fatturati al posto del numero di pezzi (Mattia). Nella stampa per il cliente il prezzo è al mq; nelle schermate e nella stampa Interno resta a pezzo, con quello al mq sotto. Quantità con decimali o unità scritte a mano restano come sono. Totali, dati salvati e PDF già inviati non cambiano. I tecnici vedono i pezzi con le misure. Vedi §4.4.
- 28/12/2026 — "Trasforma in commessa" (Mattia: non è obbligatorio firmare e caricare il preventivo). Solo Amministratore e Ufficio. La versione corrente diventa firmata con il metodo `conferma_ufficio`, senza file e senza firmatario, registrando chi e quando. Se non era stata inviata, si blocca come al primo invio. Funzione `trasforma_in_commessa`, endpoint `POST /versioni/{id}/trasforma-in-commessa`. `preventivo_firmato` porta anche `titolo` (l'oggetto) e `indirizzo_id`. Nessuna colonna nuova.
- 29/12/2026 — Ore di cantiere di tutto il preventivo dal foglio di Mattia, modificabili, contate una volta sola nel consigliato; voce Trasporto tolta dai preventivi nuovi e dalle bozze (Mattia). Colonna `pre_ver_ore_cantiere` (migrazione 0013). Sostituisce, per il trasporto, la decisione del 18-19/12/2026. Vedi §4.2-decies.
- 29/12/2026 — Ogni preventivo ha le sue configurazioni e le bozze si aggiornano da sole dopo una modifica nel Configuratore (Mattia). Vedi §4.2-undecies.
- 29/12/2026 — Più referenti nel preventivo, con ruolo, telefono ed email, a schermo e in tutte le stampe; ai tecnici senza email (Mattia). Colonna `pre_pre_referenti` (migrazione 0014). Vedi §4.2-duodecies.
- 29/12/2026 — Vista da telefono di elenco, preventivo e Riepilogo (Mattia, approvata sulle anteprime). Vedi §4.2-terdecies.
- 29/12/2026 — Listino o consigliato come prezzo per il cliente, per tutto il preventivo e per posizione; con il consigliato le ore di cantiere entrano già nel prezzo (§4.2-terdecies, Mattia).
- 31/12/2026 — Messaggi automatici ai privati ai giorni 4 e 14, solo il grazie alla conferma, preventivo rifiutato con il motivo, promemoria di scadenza alle 10:00 (Mattia: "Procedi con tutto e pubblica"). Colonne `pre_pre_messaggi_fermati_il`, `pre_pre_rifiuto_motivo`, `pre_pre_rifiuto_nota` (migrazione 0016). Vedi §4.10.
- 31/12/2026 — Bozza di preventivo creata dal CRM dalle indicazioni del cliente, da controllare e inviare a mano (Mattia). Colonna `pre_pre_da_richiesta_il` (migrazione 0016). Vedi §4.11.
- 31/12/2026 — Nessun messaggio parte più da solo: il CRM prepara i testi e li invia una persona, aprendo WhatsApp o la posta con il testo pronto (Mattia: "Facciamo che prepari solo i testi e io invio"). Vale anche per il promemoria di scadenza. Canale: quello con cui ha scritto il cliente. Nessuna migrazione. Sostituisce la parte automatica della decisione sui messaggi ai privati. Vedi §4.10.
- 31/12/2026 — Terzo layout per il cliente "Privato - da convincere" (Mattia, "Sì, procedi"), con testi secondo gli articoli, vetro e maniglia, compreso e non compreso secondo le voci, passi dopo la conferma e detrazione facoltativa. Colonne `pre_ver_detrazione_percentuale` e `pre_rig_detraibile` (migrazione 0017). Vedi §4.12.
- 31/12/2026 — Schede tecniche dei materiali sempre in fondo ai preventivi per i privati, una volta sola ciascuna (Mattia). Vedi §4.4.
- 31/12/2026 — Al posto delle schede tecniche intere: anteprima, pulsante "Clicca qui per vedere la scheda tecnica" e codice QR (Mattia, "Sì, procedi"). Vedi §4.4.
- 31/12/2026 — Rate a tasso zero in 12 mesi con Compass, massimo 30.000 € (Mattia): TAEG 0%, nessun importo minimo e testo confermati da Mattia lo stesso giorno: riquadro acceso. Vedi §4.12.
- 01/01/2027 — Invio dello stesso preventivo più volte, con la stessa data e lo stesso PDF salvo che si cambi la data; data del preventivo modificabile all'invio; nome del PDF con numero, cliente, cantiere e data (Mattia). Nessuna migrazione. Vedi §4.5.

## 9. Domande aperte

Nessuna.

### Punti da concordare con gli altri moduli (non si modificano da qui)
- **Integrazioni (07):** modello di messaggio WhatsApp approvato da Meta per l'invio del preventivo; riconoscere i messaggi già segnati come inviati (§4.10) quando il numero aziendale sarà collegato.
- **Agenti (02):** funzione che restituisce l'agente del cliente; ascolto di `preventivo_firmato` per le provvigioni.
- **Commesse (05):** ascolto di `preventivo_firmato` e uso di `get_versione_firmata`; con `variante_di_pre_pre_id` pieno aggiunge un ricavo "variante" alla commessa esistente.
