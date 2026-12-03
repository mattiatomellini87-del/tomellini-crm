# Modulo Integrazioni — Specifica

> Stato: BOZZA
> Codice modulo: `int` · Schema Postgres: `integrazioni`
> Regole del modulo: `backend/app/modules/integrazioni/CLAUDE.md`
> Dipende da: `core` e i `service` pubblici degli altri moduli (oggi: `anagrafiche`)

## 1. Scopo

Collegare il CRM ai servizi esterni senza mettere logica di business nei collegamenti.
Il modulo:

- **riceve** dall'esterno telefonate (centralino), messaggi WhatsApp ed email, li salva in una propria coda e li passa ad Anagrafiche con `anagrafiche.service.registra_contatto(...)`;
- **invia** email e messaggi WhatsApp per conto degli altri moduli, implementando l'interfaccia `core.messaggi`;
- **converte** i file DWG/DXF in PDF, implementando l'interfaccia `core.conversioni`;
- **gestisce la firma** dei documenti con codice inviato via WhatsApp, implementando l'interfaccia `core.firma`;
- **parla con il calendario esterno** (Outlook) per conto di `core.calendario`, implementando l'interfaccia `core.calendario_esterno`.

Ogni operazione verso l'esterno ha uno stato, un numero di tentativi e l'eventuale errore: **nessun messaggio va perso e nessun messaggio viene registrato due volte**.

## 2. Sottosezioni

1. Centralino (Yeastar serie S, app Linkus)
2. WhatsApp (WhatsApp Business Platform, un solo numero)
3. Email (casella condivisa `commerciale@tomellini.com`)
4. Conversione DWG/DXF → PDF
5. Firma con codice via WhatsApp
6. Calendario esterno (Outlook), solo come canale tecnico per `core.calendario`
7. Code di lavoro, tentativi e pannello di controllo

Fuori da questa versione: contabilità e fatturazione (vedi sezione 8).

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.
I riferimenti verso altri moduli sono solo UUID, senza foreign key (tranne verso `core`).

### integrazioni.ricezioni — prefisso `int_ric_`
Tutto ciò che arriva dall'esterno, così com'è arrivato, prima di passarlo ad Anagrafiche.

| Colonna | Tipo | Note |
|---|---|---|
| `int_ric_id` | uuid | chiave primaria |
| `int_ric_canale` | testo | telefono / whatsapp / email |
| `int_ric_tipo` | testo | es. chiamata, messaggio, stato_messaggio, email |
| `int_ric_id_esterno` | testo | id nel sistema di origine (id chiamata Yeastar, id messaggio Meta, Message-ID dell'email) |
| `int_ric_ricevuto_il` | timestamptz | quando il CRM l'ha ricevuto |
| `int_ric_dati` | jsonb | contenuto originale ricevuto, senza modifiche |
| `int_ric_stato` | testo | da_elaborare / elaborata / errore / scartata |
| `int_ric_tentativi` | intero | numero di tentativi di elaborazione |
| `int_ric_prossimo_tentativo_il` | timestamptz | quando riprovare |
| `int_ric_errore` | testo | ultimo errore |
| `int_ric_ana_con_id` | uuid | contatto creato in Anagrafiche, quando elaborata |

Indice unico su `int_ric_canale` + `int_ric_tipo` + `int_ric_id_esterno`: la stessa chiamata, lo stesso messaggio o la stessa email non si salvano due volte, anche se il servizio esterno li rimanda.

### integrazioni.invii — prefisso `int_inv_`
Email e messaggi WhatsApp in uscita, chiesti dagli altri moduli tramite `core.messaggi`.

| Colonna | Tipo | Note |
|---|---|---|
| `int_inv_id` | uuid | chiave primaria |
| `int_inv_canale` | testo | email / whatsapp |
| `int_inv_destinatario` | testo | email oppure numero in formato E.164 |
| `int_inv_oggetto` | testo | solo email |
| `int_inv_testo` | testo | |
| `int_inv_modello` | testo | nome del modello WhatsApp approvato da Meta, se usato |
| `int_inv_modello_parametri` | jsonb | valori da inserire nel modello |
| `int_inv_allegati_cor_doc_id` | uuid[] | documenti allegati, in `core.documenti` |
| `int_inv_modulo_origine` | testo | modulo che ha chiesto l'invio (es. preventivi) |
| `int_inv_riferimento_id` | uuid | oggetto del modulo di origine (es. il preventivo) |
| `int_inv_chiave_idempotenza` | testo | data dal modulo che chiede l'invio: la stessa richiesta non parte due volte |
| `int_inv_stato` | testo | in_coda / inviato / consegnato / letto / errore |
| `int_inv_tentativi` | intero | |
| `int_inv_prossimo_tentativo_il` | timestamptz | |
| `int_inv_errore` | testo | |
| `int_inv_id_esterno` | testo | id restituito da Meta o Message-ID dell'email |
| `int_inv_inviato_il` | timestamptz | |
| `int_inv_ana_con_id` | uuid | contatto registrato nella timeline di Anagrafiche |

Indice unico su `int_inv_chiave_idempotenza`.

### integrazioni.conversioni — prefisso `int_cnv_`
Conversioni di file chieste da `core.documenti` tramite `core.conversioni`.

| Colonna | Tipo | Note |
|---|---|---|
| `int_cnv_id` | uuid | chiave primaria |
| `int_cnv_origine_cor_doc_id` | uuid | file originale (DWG/DXF), foreign key verso `core.documenti` |
| `int_cnv_risultato_cor_doc_id` | uuid | PDF ottenuto, foreign key verso `core.documenti` |
| `int_cnv_formato` | testo | formato di arrivo, oggi solo `pdf` |
| `int_cnv_programma` | testo | programma e versione usati (es. `libredwg 0.13 + ezdxf 1.3`) |
| `int_cnv_stato` | testo | in_coda / completata / non_riuscita |
| `int_cnv_tentativi` | intero | |
| `int_cnv_errore` | testo | |
| `int_cnv_completata_il` | timestamptz | |

### integrazioni.firme — prefisso `int_fir_`
Richieste di firma di un documento con codice inviato via WhatsApp.

| Colonna | Tipo | Note |
|---|---|---|
| `int_fir_id` | uuid | chiave primaria |
| `int_fir_modulo_origine` | testo | modulo che chiede la firma (es. preventivi) |
| `int_fir_riferimento_id` | uuid | oggetto del modulo di origine (es. il preventivo) |
| `int_fir_cor_doc_id` | uuid | PDF da firmare, foreign key verso `core.documenti` |
| `int_fir_sha256` | testo | impronta del PDF al momento della richiesta |
| `int_fir_firmatario_nome` | testo | |
| `int_fir_firmatario_telefono` | testo | E.164: il codice arriva solo a questo numero |
| `int_fir_token_hash` | testo | impronta del link personale di firma (il link in chiaro non si salva) |
| `int_fir_link_scade_il` | timestamptz | scadenza del link |
| `int_fir_codice_hash` | testo | impronta del codice inviato (il codice in chiaro non si salva) |
| `int_fir_codice_scade_il` | timestamptz | |
| `int_fir_codice_tentativi` | intero | tentativi di inserimento del codice |
| `int_fir_codice_id_esterno` | testo | id del messaggio WhatsApp con il codice |
| `int_fir_stato` | testo | in_attesa / firmata / rifiutata / scaduta / annullata |
| `int_fir_firmata_il` | timestamptz | |
| `int_fir_ip` | testo | indirizzo IP del firmatario |
| `int_fir_user_agent` | testo | browser e dispositivo del firmatario |
| `int_fir_firmato_cor_doc_id` | uuid | PDF firmato (originale + pagina di attestazione), foreign key verso `core.documenti` |

## 4. Schermate e funzionamento

### 4.1 Regole comuni
- **Prima si salva, poi si elabora.** Ogni dato in arrivo viene prima scritto in `integrazioni.ricezioni` e il servizio esterno riceve subito la conferma. L'elaborazione (riconoscere il soggetto, salvare allegati, chiamare Anagrafiche) avviene dopo, in una coda.
- **Tentativi.** Se un passaggio fallisce, si riprova con attese crescenti (1 min, 5 min, 30 min, 2 ore, poi ogni 6 ore) fino a 10 tentativi. Dopo l'ultimo l'elemento resta in stato "errore" e compare nel pannello di controllo, da dove si può riprovare a mano. Nulla viene cancellato.
- **Niente doppioni.** L'id esterno è unico per canale; anche `registra_contatto` di Anagrafiche è idempotente sull'id esterno.
- **Dove gira la coda.** Il lavoro in coda gira dentro il servizio backend, non in un servizio separato: su Railway il volume `/data` è collegato a un solo servizio e gli allegati si salvano tramite `core.documenti`. La coda usa PostgreSQL (nessun servizio aggiuntivo).
- **File oltre 50 MB.** Un allegato più grande del limite non viene salvato: il contatto si registra comunque con la nota "allegato troppo grande", il nome e la dimensione del file.
- **Credenziali** solo nelle variabili d'ambiente di Railway (vedi 4.8).
- **Sicurezza dei webhook.** Ogni chiamata in arrivo viene verificata (firma di Meta, token del centralino) prima di essere salvata; quelle non valide vengono rifiutate.

### 4.2 Centralino (Yeastar serie S, app Linkus)
- Il centralino comunica la fine di ogni chiamata con l'evento **NewCdr** della sua API: numero chiamante e chiamato, interno, direzione, data e ora, durata, esito.
- Si registrano chiamate in entrata, in uscita e **perse in entrata** (esito "persa"). Le chiamate fatte o ricevute dall'app Linkus sul cellulare passano dal centralino e vengono registrate allo stesso modo.
- I numeri vengono portati in formato E.164 prima di passarli ad Anagrafiche.
- L'operatore si riconosce dall'interno telefonico (vedi domanda aperta 2).
- Il soggetto lo riconosce Anagrafiche; se il numero non è in anagrafica la chiamata va nella coda "da abbinare" di Anagrafiche.

### 4.3 WhatsApp (WhatsApp Business Platform)
- Un solo numero aziendale, collegato all'API Cloud di Meta **senza intermediari**.
- **Coexistence:** lo stesso numero resta utilizzabile anche dall'app WhatsApp Business sul telefono. I messaggi scritti dall'app arrivano comunque al CRM e si registrano come "in uscita".
- In entrata: testo, foto, documenti, audio. I file si scaricano da Meta e si salvano tramite `core.documenti`.
- Stati dei messaggi inviati (inviato, consegnato, letto) aggiornano `int_inv_stato`.
- **Finestra di 24 ore:** fuori dalle 24 ore dall'ultimo messaggio del cliente, Meta permette di scrivere solo con **modelli approvati**. I modelli necessari (es. invio preventivo, codice di firma) si definiscono con i moduli che li usano.

### 4.4 Email (casella condivisa)
- Una sola casella: `commerciale@tomellini.com`, creata con Aruba.
- **Collegamento:** IMAP per leggere e SMTP per inviare, che funzionano sia con la posta Aruba sia con Microsoft 365. Se la casella risulta essere Microsoft 365, si può passare a Microsoft Graph senza cambiare le tabelle (vedi domanda aperta 1).
- Si leggono la posta in arrivo e la posta inviata, così si registrano anche le email scritte da Outlook e non dal CRM. Il controllo avviene ogni 2 minuti.
- Id esterno: il Message-ID dell'email.
- Le email inviate dal CRM vengono salvate anche nella cartella "Inviata" della casella.
- Gli allegati si salvano tramite `core.documenti`. I DWG/DXF vengono poi convertiti come da 4.5, su richiesta di `core.documenti`.

### 4.5 Conversione DWG/DXF → PDF
- Programma: **LibreDWG** (gratuito, open source) per leggere i DWG e trasformarli in DXF, poi **ezdxf** (libreria Python gratuita) per disegnare il DXF in PDF. I DXF passano direttamente a ezdxf.
- I programmi vengono installati nell'immagine del backend e chiamati come programmi esterni.
- Il PDF viene salvato tramite `core.documenti` come file derivato, collegato all'originale con `cor_doc_origine_cor_doc_id`. L'originale resta sempre scaricabile.
- Se la conversione non riesce: stato "non_riuscita", l'allegato viene segnato come "conversione non riuscita" e l'originale resta scaricabile.
- La resa di LibreDWG non è perfetta su tutti i disegni. Il programma si potrà cambiare in futuro (es. ODA File Converter) senza toccare gli altri moduli: cambia solo il valore di `int_cnv_programma`.

### 4.6 Firma con codice via WhatsApp
Funzionamento lato cliente:
1. Un modulo (es. Preventivi) chiede la firma di un PDF tramite `core.firma`, indicando nome e cellulare del firmatario.
2. Il cliente riceve su WhatsApp un **link personale** alla pagina di firma.
3. Sulla pagina vede il PDF, preme "Ricevi il codice" e riceve su WhatsApp un **codice di 6 cifre**, valido 10 minuti (modello Meta di tipo "autenticazione").
4. Inserisce il codice e conferma con "Accetto e firmo". Massimo 5 tentativi per codice; poi serve un nuovo codice.
5. Il CRM crea il **PDF firmato**: il documento originale più una pagina di attestazione con le prove (vedi sotto). Lo salva tramite `core.documenti` e lo invia al cliente su WhatsApp.

Prove raccolte e salvate:
- impronta SHA-256 del PDF, controllata di nuovo al momento della firma (se il PDF fosse cambiato, la firma si blocca);
- data e ora della richiesta, dell'invio del codice e della firma;
- numero di cellulare e id del messaggio WhatsApp con il codice;
- indirizzo IP e browser del firmatario;
- testo della dichiarazione accettata.

Natura legale: è una **firma elettronica semplice**. Ha valore legale, ma in caso di contestazione ha meno forza di una firma elettronica avanzata. Il costo è quello dei messaggi WhatsApp di autenticazione di Meta.

Il link scade dopo un periodo stabilito dal modulo che chiede la firma (proposta: 30 giorni). La firma può essere annullata dal modulo di origine finché non è completata.

**Altri modi di accettazione.** Il cliente può accettare anche con una **email scritta da lui** o inviando un **PDF firmato da lui**. Questi casi non passano dal codice WhatsApp: l'email (con l'eventuale PDF allegato) arriva come qualsiasi altra email (punto 4.4), si registra nella timeline del cliente e l'allegato si salva in `core.documenti`. Collegarla al preventivo e considerarla come accettazione spetta al modulo Preventivi.

### 4.7 Calendario esterno (Outlook)
- Il calendario e il collegamento tra appuntamenti ed eventi Outlook stanno solo in `core.calendario` (decisione del 03/12/2026).
- Integrazioni si limita a leggere e scrivere gli eventi sul calendario esterno per conto del core, tramite l'interfaccia `core.calendario_esterno`, e passa le modifiche ricevute a `core.calendario.registra_da_esterno(...)`.
- Il canale tecnico (Microsoft Graph o altro) dipende dalla risposta alla domanda aperta 1.

### 4.8 Variabili d'ambiente (Railway)
Nomi indicativi, i valori non vanno mai nel repository:
- `INT_YEASTAR_URL`, `INT_YEASTAR_UTENTE`, `INT_YEASTAR_PASSWORD`, `INT_YEASTAR_TOKEN_WEBHOOK`
- `INT_WA_TOKEN`, `INT_WA_NUMERO_ID`, `INT_WA_APP_SECRET`, `INT_WA_VERIFY_TOKEN`
- `INT_EMAIL_IMAP_HOST`, `INT_EMAIL_SMTP_HOST`, `INT_EMAIL_UTENTE`, `INT_EMAIL_PASSWORD`
- `INT_FIRMA_URL_PUBBLICO`

### 4.9 Schermate
- **Pannello integrazioni** (solo Amministratore): stato di ogni collegamento (ultimo dato ricevuto, ultimo errore); elenco degli elementi in errore di ricezioni, invii, conversioni e firme, con il pulsante "Riprova".
- **Pagina pubblica di firma** (per il cliente, senza login): PDF, richiesta del codice, inserimento del codice, conferma. Funziona da telefono.

## 5. Cosa NON fa questo modulo

- Non decide nulla su clienti, preventivi, commesse: riceve, trasforma e passa i dati.
- Non riconosce il soggetto da numero o email: lo fa Anagrafiche in `registra_contatto`.
- Non scrive nelle tabelle degli altri moduli e non scrive direttamente sul disco: i file passano da `core.documenti`.
- Non decide quando inviare un preventivo o chiedere una firma: lo decide il modulo che lo chiede.
- Non salva il collegamento tra appuntamenti ed eventi Outlook: sta in `core.calendario`.
- Non gestisce contabilità e fatturazione (fuori da questa versione).

## 6. Funzioni pubbliche

Nessun modulo di business importa Integrazioni (CLAUDE.md, sezione 4.5). Per questo il modulo non offre funzioni proprie agli altri moduli: all'avvio registra le proprie implementazioni delle interfacce del core.

### 6.1 Interfacce del core implementate
Le firme esatte si decidono nella specifica del Core (`00-core.md`). Qui c'è solo ciò che serve a Integrazioni.

| Interfaccia | Cosa fa Integrazioni |
|---|---|
| `core.messaggi.invia(canale, destinatario, testo, allegati, modello, modulo_origine, riferimento_id, chiave_idempotenza)` | mette in coda in `integrazioni.invii` e restituisce l'id dell'invio |
| `core.conversioni.converti(cor_doc_id, formato)` | mette in coda in `integrazioni.conversioni` |
| `core.firma.richiedi(cor_doc_id, firmatario_nome, firmatario_telefono, modulo_origine, riferimento_id, scadenza)` | crea la richiesta in `integrazioni.firme` e invia il link |
| `core.firma.annulla(firma_id)` | annulla una richiesta non ancora firmata |
| `core.calendario_esterno` (leggi, crea, modifica, cancella evento) | parla con Outlook per conto di `core.calendario` |

### 6.2 Funzioni di altri moduli usate
- `anagrafiche.service.registra_contatto(dati)` — per ogni telefonata, messaggio ed email
- `core.documenti` — salvataggio di allegati, PDF convertiti e PDF firmati
- `core.calendario.registra_da_esterno(...)` — modifiche arrivate da Outlook
- `core.audit` — registrazione delle modifiche

### 6.3 Richieste al Core (da portare nella chat [00] Core)
1. Le interfacce della tabella 6.1, con i nomi e i parametri indicati.
2. Gli eventi della sezione 7, definiti nel core, così i moduli di business possono ascoltarli senza importare Integrazioni.
3. Un modo per abbinare l'interno telefonico all'utente (vedi domanda aperta 2).

## 7. Eventi pubblicati e ascoltati

### Pubblicati (tramite `core.eventi`)
Proposta: i nomi e i dati degli eventi sono definiti nel core, insieme alle interfacce; Integrazioni li pubblica.

| Evento | Quando |
|---|---|
| `core.messaggi.inviato` | un invio è partito (con id esterno) |
| `core.messaggi.consegnato` / `core.messaggi.letto` | aggiornamento di stato da WhatsApp |
| `core.messaggi.non_riuscito` | invio in errore dopo l'ultimo tentativo |
| `core.conversioni.completata` / `core.conversioni.non_riuscita` | fine conversione |
| `core.firma.firmata` | il cliente ha firmato (con id del PDF firmato) |
| `core.firma.scaduta` / `core.firma.annullata` | la richiesta non è più valida |

### Ascoltati
- Nessuno per ora: le richieste arrivano tramite le interfacce del core.

## 8. Decisioni prese

Il 03/12/2026:
1. Centralino: Yeastar serie S con app Linkus, tramite API (evento NewCdr). Le chiamate perse in entrata si registrano con esito "persa".
2. WhatsApp: un solo numero aziendale su WhatsApp Business Platform; lo stesso numero si usa anche dall'app sul telefono (coexistence).
3. Email: solo la casella condivisa `commerciale@tomellini.com`, creata con Aruba.
4. Calendario: nel CRM, sincronizzato con Outlook in entrambe le direzioni; il collegamento tra appuntamenti ed eventi Outlook sta solo in `core.calendario`.
5. Conversione DWG/DXF: per ora LibreDWG.
6. Firma: con codice inviato via WhatsApp.
7. Contabilità e fatturazione: fuori da questa versione.
8. File: massimo 50 MB ciascuno.
9. Accettazione anche con email scritta dal cliente o con PDF firmato dal cliente: arrivano come email normali; il collegamento al preventivo spetta a Preventivi.

## 9. Domande aperte

1. **Casella `commerciale@tomellini.com`:** è posta Aruba normale (si apre da webmail.aruba.it) o Microsoft 365 comprato tramite Aruba (si apre da outlook.office.com)? Con la posta Aruba, la sincronizzazione del calendario con Outlook va ripensata nella chat Core, perché manca un calendario Microsoft 365 da collegare.
2. **Interno telefonico → utente:** per sapere quale operatore ha fatto la chiamata serve abbinare ogni interno del centralino a un utente del CRM. Proposta: una colonna in `core.utenti` (da chiedere al Core).
3. **Centralino raggiungibile:** il centralino è in ufficio o nel cloud di Yeastar? Il CRM su Railway deve poterlo raggiungere, oppure il centralino deve poter chiamare il CRM. Va verificato anche che l'API sia attivabile sul vostro modello.
4. **Conservazione dei dati originali** (`int_ric_dati`): per regola non si cancella nulla. Va bene conservarli per sempre, o per il GDPR preferite oscurarli dopo un certo periodo, lasciando intatto il contatto in Anagrafiche?
5. **PDF firmato:** basta la pagina di attestazione, oppure volete anche un sigillo elettronico aziendale (un certificato a pagamento) che rende evidente ogni modifica successiva al PDF?
