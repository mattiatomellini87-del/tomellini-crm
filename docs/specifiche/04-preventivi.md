# Modulo Preventivi — Specifica

> Stato: BOZZA
> Codice modulo: `pre` · Schema Postgres: `preventivi`
> Regole del modulo: `backend/app/modules/preventivi/CLAUDE.md`
> Dipende da: `core`, `anagrafiche`, `configuratore`, `agenti`

## 1. Scopo

Preparare l'offerta al cliente partendo dai prodotti del Configuratore, generarne il PDF, inviarla via email o WhatsApp e raccogliere la firma (o il rifiuto) del cliente. Quando il cliente firma, il preventivo diventa definitivo e il modulo lo annuncia con un evento, così Commesse può aprire il lavoro e Agenti può calcolare la provvigione.

## 2. Sottosezioni

1. Elenco preventivi (filtri per stato, cliente, agente, periodo)
2. Scheda preventivo con le sue versioni (rev. 1, rev. 2…)
3. Righe dell'offerta (prodotti configurati, righe libere, testi, sconti)
4. Generazione del PDF
5. Invio via email e WhatsApp, con lo storico degli invii
6. Firma o rifiuto del cliente
7. Scadenze

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso. Importi in `numeric(12,2)`, mai in virgola mobile.

**Codici tabella da aggiungere al registro** (richiede approvazione del titolare):

| Schema.tabella | Codice | Prefisso colonne |
|---|---|---|
| preventivi.preventivi | `pre` | `pre_pre_` |
| preventivi.versioni | `ver` | `pre_ver_` |
| preventivi.righe | `rig` | `pre_rig_` |
| preventivi.invii | `inv` | `pre_inv_` |
| preventivi.firme | `fir` | `pre_fir_` |

### Come stanno insieme
Un **preventivo** è la pratica (numero, cliente, agente). Ha una o più **versioni**: ogni versione è un'offerta completa con le sue **righe**, il suo PDF, i suoi **invii** e la sua eventuale **firma**. Quando una versione viene inviata si blocca: per cambiare qualcosa si crea la versione successiva, copiando le righe.

### preventivi.preventivi — prefisso `pre_pre_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_pre_id` | uuid | chiave primaria |
| `pre_pre_numero` | testo | es. `2026/0001`, unico |
| `pre_pre_anno` | intero | anno della numerazione |
| `pre_pre_progressivo` | intero | progressivo nell'anno |
| `pre_pre_ana_sog_id` | uuid | cliente (Anagrafiche), senza foreign key |
| `pre_pre_ana_ref_id` | uuid | referente, facoltativo |
| `pre_pre_ana_ind_id` | uuid | indirizzo del lavoro, facoltativo |
| `pre_pre_age_age_id` | uuid | agente (Agenti), facoltativo, senza foreign key |
| `pre_pre_cor_ute_id` | uuid | responsabile interno |
| `pre_pre_oggetto` | testo | titolo breve dell'offerta |
| `pre_pre_stato` | testo | bozza / inviato / firmato / rifiutato / scaduto / archiviato |
| `pre_pre_corrente_pre_ver_id` | uuid | versione in vigore |
| `pre_pre_note_interne` | testo | non vanno nel PDF |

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
| `pre_ver_condizioni` | testo | pagamento, tempi, garanzia, note finali |
| `pre_ver_sconto_percentuale` | numerico | sconto sul totale, facoltativo |
| `pre_ver_totale_imponibile` | numerico(12,2) | |
| `pre_ver_totale_iva` | numerico(12,2) | |
| `pre_ver_totale` | numerico(12,2) | |
| `pre_ver_cor_doc_id` | uuid | PDF generato (core.documenti) |
| `pre_ver_bloccata_il` | timestamptz | momento del primo invio; da lì la versione non si modifica |

### preventivi.righe — prefisso `pre_rig_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_rig_id` | uuid | chiave primaria |
| `pre_rig_pre_ver_id` | uuid | versione |
| `pre_rig_ordine` | intero | posizione nel PDF |
| `pre_rig_tipo` | testo | prodotto_configurato / libera / sezione / testo / sconto |
| `pre_rig_cfg_configurazione_id` | uuid | configurazione del Configuratore; nome definitivo quando la specifica 03 fissa la sua tabella |
| `pre_rig_configurazione_snapshot` | jsonb | copia di opzioni e prezzi ricevuti dal Configuratore |
| `pre_rig_codice` | testo | |
| `pre_rig_descrizione` | testo | |
| `pre_rig_unita_misura` | testo | |
| `pre_rig_quantita` | numerico(12,3) | |
| `pre_rig_prezzo_listino` | numerico(12,2) | prezzo proposto dal Configuratore |
| `pre_rig_prezzo_unitario` | numerico(12,2) | prezzo applicato |
| `pre_rig_sconto_percentuale` | numerico | |
| `pre_rig_aliquota_iva` | numerico(5,2) | |
| `pre_rig_totale` | numerico(12,2) | |
| `pre_rig_opzionale` | booleano | voce facoltativa, esclusa dal totale (vedi domande) |

### preventivi.invii — prefisso `pre_inv_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_inv_id` | uuid | chiave primaria |
| `pre_inv_pre_ver_id` | uuid | versione inviata |
| `pre_inv_canale` | testo | email / whatsapp / a_mano |
| `pre_inv_destinatario` | testo | email o numero E.164 |
| `pre_inv_ana_rec_id` | uuid | recapito usato, facoltativo |
| `pre_inv_messaggio` | testo | testo di accompagnamento |
| `pre_inv_stato` | testo | in_coda / inviato / consegnato / letto / errore |
| `pre_inv_data_ora` | timestamptz | |
| `pre_inv_id_esterno` | testo | id restituito da `core.messaggi` |
| `pre_inv_errore` | testo | |

### preventivi.firme — prefisso `pre_fir_`
| Colonna | Tipo | Note |
|---|---|---|
| `pre_fir_id` | uuid | chiave primaria |
| `pre_fir_pre_ver_id` | uuid | versione |
| `pre_fir_metodo` | testo | codice_whatsapp / email_cliente / pdf_firmato_cliente |
| `pre_fir_stato` | testo | richiesta / firmata / rifiutata / annullata / scaduta |
| `pre_fir_richiesta_il` | timestamptz | |
| `pre_fir_esito_il` | timestamptz | |
| `pre_fir_firmatario_nome` | testo | |
| `pre_fir_firmatario_cognome` | testo | |
| `pre_fir_firmatario_recapito` | testo | numero WhatsApp (E.164) a cui è arrivato il codice, oppure email da cui il cliente ha scritto |
| `pre_fir_motivo_rifiuto` | testo | |
| `pre_fir_id_esterno` | testo | id della richiesta in `core.firma` |
| `pre_fir_cor_doc_id` | uuid | documento di accettazione definitivo: PDF firmato oppure email del cliente salvata come file |
| `pre_fir_prova_cor_doc_id` | uuid | prova della firma (registro del codice WhatsApp), se c'è |
| `pre_fir_ana_con_id` | uuid | contatto della timeline (Anagrafiche) da cui arriva l'email o il PDF del cliente, facoltativo |

## 4. Schermate e funzionamento

### 4.1 Creazione
- Da elenco o dalla scheda del cliente in Anagrafiche: "Nuovo preventivo".
- Il numero si assegna al primo salvataggio (`anno/progressivo`, riparte ogni anno).
- L'agente si propone in automatico dall'agente del cliente (`agenti.service`), modificabile.

### 4.2 Righe
- "Aggiungi prodotto" apre il Configuratore; al ritorno arriva una configurazione prezzata (`configuratore.service`), salvata come riga con la sua copia (snapshot).
- Righe libere, titoli di sezione e righe di solo testo per voci fuori catalogo.
- Il prezzo proposto dal Configuratore si può cambiare: restano visibili sia il prezzo di listino sia quello applicato.
- Totali, sconti e IVA si ricalcolano a ogni modifica.

### 4.3 Stati
```
bozza ──invio──▶ inviato ──firma──▶ firmato
                   │  ├──rifiuto──▶ rifiutato
                   │  └──data di validità passata──▶ scaduto
                   └──modifica──▶ nuova versione in bozza (la precedente diventa "superata")
qualsiasi stato non firmato ──▶ archiviato (cancellazione logica)
```
- Una versione inviata non si modifica più. "Modifica" crea la versione successiva copiando le righe.
- Quando si invia una nuova versione, una richiesta di firma ancora aperta sulla precedente viene annullata.
- Un preventivo firmato non si modifica e non si archivia.
- Ogni notte un controllo segna come scadute le versioni oltre `pre_ver_valida_fino`.

### 4.4 PDF
- Generato dal modulo con un modello HTML convertito in PDF; salvato con `documenti.salva(file, modulo="preventivi", nome_originale, riferimento_id=pre_ver_id)` (`/data/documenti/preventivi/<anno>/<mese>/<uuid>.pdf`).
- Contenuto: intestazione aziendale e logo, numero e revisione, data e validità, cliente e indirizzo del lavoro, righe, totali con IVA, condizioni, spazio per la firma.
- Il PDF di una versione bloccata non si rigenera.
- Il PDF firmato (o il file di accettazione del cliente) è un documento nuovo, salvato con `riferimento_id` = la versione; il collegamento sta in `pre_fir_cor_doc_id`. Non sostituisce mai il PDF originale (`pre_ver_cor_doc_id`).

### 4.5 Invio
- Dalla scheda: "Invia" → scelta del canale (email, WhatsApp o entrambi) e del recapito tra quelli del cliente.
- L'invio passa da `core.messaggi.invia(...)`, implementato da Integrazioni. Il modulo non parla mai direttamente con la posta o con WhatsApp.
- Email: PDF in allegato più il link per firmare, inviata dalla casella `commerciale@tomellini.com` (Aruba).
- WhatsApp: messaggio con il link per firmare e il PDF. Meta richiede un **modello di messaggio approvato** per scrivere a chi non ci ha scritto nelle ultime 24 ore: il modello va registrato da Integrazioni.
- Ogni invio resta nello storico con il suo stato (in coda, inviato, consegnato, letto, errore).
- "Consegnato a mano": si registra l'invio senza spedire nulla (es. preventivo stampato).

### 4.6 Firma
- Insieme all'invio si apre una richiesta di firma tramite `core.firma.richiedi_firma(...)`, implementata da Integrazioni.
- Il cliente apre il link, legge il PDF, riceve un codice usa e getta **via WhatsApp** sul numero del cliente e firma inserendolo, oppure rifiuta indicando un motivo.
- Quando la firma è completata, Integrazioni restituisce il PDF firmato e la prova della firma (data e ora, numero WhatsApp a cui è arrivato il codice, indirizzo IP); il modulo li salva come documenti definitivi, segna versione e preventivo come firmati e pubblica `preventivi.preventivo_firmato`.

Il cliente può accettare in tre modi, tutti validi allo stesso modo per il CRM:

| Metodo | Come funziona | Cosa resta come prova |
|---|---|---|
| `codice_whatsapp` | firma dal link con il codice via WhatsApp (sopra) | PDF firmato + registro del codice |
| `email_cliente` | il cliente risponde per email scrivendo che accetta il preventivo | l'email salvata come file (.eml) con il PDF che accetta |
| `pdf_firmato_cliente` | il cliente rimanda il PDF firmato a mano (scansione o foto) o con firma digitale, per email, WhatsApp o di persona | il PDF del cliente, così com'è |

- Per email e PDF del cliente l'ufficio apre la versione e preme "Registra accettazione": sceglie il metodo, indica chi ha firmato e collega il messaggio ricevuto (dalla timeline del cliente) oppure carica il file.
- Il messaggio arrivato su commerciale@tomellini.com o su WhatsApp resta anche nella timeline del cliente, come ogni altro contatto.
- L'accettazione si registra solo sulla versione in vigore e non ancora scaduta. Se il cliente accetta una versione superata o scaduta, il sistema lo segnala e chiede conferma prima di registrarla.
- Qualunque sia il metodo, il modulo segna versione e preventivo come firmati, chiude un'eventuale richiesta di firma via WhatsApp ancora aperta e pubblica `preventivi.preventivo_firmato`. Il file del cliente non si sostituisce mai.
- Il codice arriva sempre via WhatsApp (decisione del 03/12/2026), anche se il preventivo è stato inviato per email.

### 4.7 Permessi
- admin e ufficio: tutti i preventivi.
- agente: da decidere (vedi domande).
- cantiere: nessun accesso.
- Ogni modifica finisce in `core.audit`.

## 5. Cosa NON fa questo modulo

- Non calcola i prezzi dei prodotti configurati: li riceve da `configuratore.service`.
- Non invia email o WhatsApp e non gestisce la firma: usa `core.messaggi` e `core.firma`, implementati da Integrazioni.
- Non crea la commessa: pubblica `preventivi.preventivo_firmato`, che Commesse ascolta.
- Non calcola le provvigioni: le calcola Agenti ascoltando gli eventi.
- Non registra l'invio nella timeline del cliente: lo fa Integrazioni tramite `anagrafiche.service.registra_contatto(...)`, come per ogni messaggio in uscita.
- Non scrive sul disco: i file passano da `core.documenti`.

## 6. Funzioni pubbliche (service.py)

- `get_preventivo(pre_pre_id)` — dati del preventivo e versione corrente
- `get_versione(pre_ver_id)` — versione con righe, totali e documenti
- `cerca_preventivi(filtri)` — per stato, cliente, agente, periodo
- `elenca_preventivi_soggetto(ana_sog_id)` — per la scheda del cliente
- `get_versione_firmata(pre_pre_id)` — per Commesse: righe, importi, metodo e documento di accettazione

### Usa da altri moduli
- `anagrafiche.service`: `get_soggetto`, recapiti e indirizzi del cliente, lettura di un contatto della timeline per collegare l'email o il PDF di accettazione
- `agenti.service`: agente del cliente (nome della funzione da fissare in 02)
- `configuratore.service`: apertura e prezzatura della configurazione (nomi da fissare in 03)
- `core.documenti`, `core.messaggi`, `core.firma`, `core.eventi`, `core.audit`

## 7. Eventi pubblicati e ascoltati

### Pubblicati
| Evento | Quando | Dati principali |
|---|---|---|
| `preventivi.preventivo_creato` | primo salvataggio | pre_pre_id, ana_sog_id, age_age_id |
| `preventivi.preventivo_inviato` | invio di una versione | pre_pre_id, pre_ver_id, canale, totale |
| `preventivi.preventivo_firmato` | firma o accettazione registrata | pre_pre_id, pre_ver_id, ana_sog_id, age_age_id, metodo, totale imponibile, totale, cor_doc_id del documento di accettazione |
| `preventivi.preventivo_rifiutato` | rifiuto del cliente | pre_pre_id, pre_ver_id, motivo |
| `preventivi.preventivo_scaduto` | validità superata | pre_pre_id, pre_ver_id |

### Ascoltati (da definire con Core)
- esito della firma (firmata / rifiutata) pubblicato tramite `core.firma`
- aggiornamento di stato dei messaggi inviati tramite `core.messaggi`

## 8. Decisioni prese

- 03/12/2026 — La firma del cliente avviene con un codice usa e getta inviato via WhatsApp.
- 04/12/2026 — Il cliente può accettare anche con un'email scritta da lui o rimandando il PDF firmato; l'ufficio la registra sul preventivo.
- 03/12/2026 — Le email partono dalla casella `commerciale@tomellini.com` (Aruba); WhatsApp usa il numero aziendale già in uso.
- 03/12/2026 — La contabilità e la fatturazione restano fuori: il modulo non invia nulla a gestionali contabili.

## 9. Domande aperte

1. **Firma:** il codice via WhatsApp è deciso. Resta da scegliere chi lo gestisce: una pagina di firma fatta da noi (più economica) o un servizio esterno che accetta codici via WhatsApp (prova della firma più solida). Da chiudere nella chat Integrazioni.
2. **Firma sul posto:** l'agente deve far firmare il cliente sul tablet durante la visita?
3. **Numerazione:** va bene `2026/0001` con revisione `rev. 2`, ripartendo ogni anno?
4. **Validità:** quanti giorni di default? Serve un promemoria automatico al cliente o all'agente prima della scadenza?
5. **IVA:** quali aliquote usate (22%, 10% ristrutturazioni, 4%)? Servono note per detrazioni fiscali?
6. **Prezzi e sconti:** chi può cambiare il prezzo del Configuratore? C'è uno sconto massimo per l'agente oltre il quale serve l'approvazione dell'ufficio?
7. **Voci opzionali:** il cliente deve poter scegliere voci facoltative al momento della firma, o si firma sempre tutto?
8. **Acconto e pagamenti:** condizioni standard da proporre? Testi standard (condizioni generali) da gestire come modelli?
9. **PDF:** avete un modello grafico attuale da riprodurre (logo, dati aziendali, condizioni generali)?
10. **Agenti:** un agente vede solo i propri preventivi?
11. **WhatsApp:** inviamo il PDF come allegato, solo il link, o entrambi?
12. **Dati esistenti:** ci sono preventivi da importare da un altro gestionale?

### Punti da concordare con gli altri moduli (non si modificano da qui)
- **Core (00):** firme di `core.messaggi.invia` e `core.firma.richiedi_firma`, e gli eventi con cui comunicano esito della firma e stato dei messaggi.
- **Integrazioni (07):** come si genera e verifica il codice di firma via WhatsApp; modelli di messaggio WhatsApp approvati da Meta (invio preventivo e codice di firma).
- **Configuratore (03):** funzioni per aprire e prezzare una configurazione, nome della tabella delle configurazioni.
- **Agenti (02):** funzione che restituisce l'agente del cliente; ascolto di `preventivo_firmato` per le provvigioni.
- **Commesse (05):** ascolto di `preventivo_firmato` e uso di `get_versione_firmata`.
