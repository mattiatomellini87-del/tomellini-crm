# Modulo Integrazioni — Specifica

> Stato: APPROVATA (04/12/2026) · centralino aggiornato e approvato il 21/12/2026
> Codice modulo: `int` · Schema Postgres: `integrazioni`
> Regole del modulo: `backend/app/modules/integrazioni/CLAUDE.md`
> Dipende da: `core` e i `service` pubblici degli altri moduli (oggi: `anagrafiche`)

## 1. Scopo

Collegare il CRM ai servizi esterni senza mettere logica di business nei collegamenti.
Il modulo:

- **riceve** dall'esterno telefonate (centralino), messaggi WhatsApp ed email, li salva in una propria coda e li passa ad Anagrafiche con `anagrafiche.service.registra_contatto(...)`;
- **invia** email e messaggi WhatsApp per conto degli altri moduli, implementando l'interfaccia `core.messaggi`;
- **converte** i file DWG/DXF in PDF quando il Core lo segnala con l'evento `core.documento_salvato`;
- **parla con il calendario esterno** per conto di `core.calendario`, implementando l'interfaccia `core.calendario_esterno`;
- **chiama il modello IA** (Claude di Anthropic) per conto degli altri moduli, implementando l'interfaccia `core.modello_ia`;
- **verifica le partite IVA** con VIES, implementando l'interfaccia `core.dati_aziendali`;
- **trova il punto sulla mappa** di un indirizzo con Geoapify, implementando l'interfaccia `core.mappe`.

Ogni operazione verso l'esterno ha uno stato, un numero di tentativi e l'eventuale errore: **nessun messaggio va perso e nessun messaggio viene registrato due volte**.

## 2. Sottosezioni

1. Centralino (Yeastar S20 V4, app Linkus, ponte in ufficio)
2. WhatsApp (WhatsApp Business Platform, un solo numero)
3. Email (casella condivisa `commerciale@tomellini.com`)
4. Conversione DWG/DXF → PDF
5. Accettazione del preventivo (la firma con codice via WhatsApp è eliminata dal 25/12/2026)
6. Calendario esterno, solo come canale tecnico per `core.calendario`
7. Code di lavoro, tentativi e pannello di controllo
8. Modello IA (Claude di Anthropic)
9. Verifica partita IVA (VIES)
10. Ricerca degli indirizzi sulla mappa (Geoapify)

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
| `int_ric_tipo` | testo | es. chiamata, squillo, messaggio, stato_messaggio, email (squillo: stato di una chiamata in corso, dal 21/12/2026) |
| `int_ric_id_esterno` | testo | id nel sistema di origine (id chiamata Yeastar, id messaggio Meta, Message-ID dell'email) |
| `int_ric_ricevuto_il` | timestamptz | quando il CRM l'ha ricevuto |
| `int_ric_dati` | jsonb | contenuto originale ricevuto, senza modifiche |
| `int_ric_stato` | testo | da_elaborare / elaborata / errore / scartata |
| `int_ric_tentativi` | intero | numero di tentativi di elaborazione |
| `int_ric_prossimo_tentativo_il` | timestamptz | quando riprovare |
| `int_ric_errore` | testo | ultimo errore |
| `int_ric_ana_con_id` | uuid | contatto creato in Anagrafiche, quando elaborata |
| `int_ric_trascrizione` | testo | solo chiamate in entrata registrate: testo trascritto dal ponte. Non lo vede nessun utente; si svuota appena le proposte dell'IA sono confermate o scartate, e comunque dopo 3 giorni dalla chiamata (aggiunta del 21/12/2026, punto 4.2) |
| `int_ric_trascrizione_cancellata_il` | timestamptz | quando il testo trascritto è stato svuotato |

Indice unico su `int_ric_canale` + `int_ric_tipo` + `int_ric_id_esterno`: la stessa chiamata, lo stesso messaggio o la stessa email non si salvano due volte, anche se il servizio esterno li rimanda.

### integrazioni.invii — prefisso `int_inv_`
Email e messaggi WhatsApp in uscita, chiesti dagli altri moduli tramite `core.messaggi`. Dal 21/12/2026 anche le richieste "chiama dal CRM" (canale `centralino`), prese ed eseguite dal ponte del centralino (punto 4.2).

| Colonna | Tipo | Note |
|---|---|---|
| `int_inv_id` | uuid | chiave primaria |
| `int_inv_canale` | testo | email / whatsapp / centralino |
| `int_inv_destinatario` | testo | email oppure numero in formato E.164 |
| `int_inv_oggetto` | testo | solo email |
| `int_inv_testo` | testo | |
| `int_inv_modello` | testo | nome del modello WhatsApp approvato da Meta, se usato |
| `int_inv_modello_parametri` | jsonb | valori da inserire nel modello |
| `int_inv_allegati_cor_doc_id` | uuid[] | documenti allegati, in `core.documenti` |
| `int_inv_modulo_origine` | testo | modulo che ha chiesto l'invio (es. preventivi) |
| `int_inv_riferimento_id` | uuid | oggetto del modulo di origine (es. il preventivo) |
| `int_inv_chiave_idempotenza` | testo | dal campo `chiave_idempotenza` di `RichiestaMessaggio`: la stessa richiesta non parte due volte. Se il modulo non la passa, la genera Integrazioni |
| `int_inv_stato` | testo | in_coda / inviato / consegnato / letto / errore |
| `int_inv_tentativi` | intero | |
| `int_inv_prossimo_tentativo_il` | timestamptz | |
| `int_inv_errore` | testo | |
| `int_inv_id_esterno` | testo | id restituito da Meta o Message-ID dell'email |
| `int_inv_inviato_il` | timestamptz | |
| `int_inv_ana_con_id` | uuid | contatto registrato nella timeline di Anagrafiche |

Indice unico su `int_inv_chiave_idempotenza`.

### integrazioni.conversioni — prefisso `int_cnv_`
Conversioni di file segnalate dal Core con l'evento `core.documento_salvato` (`da_convertire` = vero).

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

### integrazioni.firme — prefisso `int_fir_` (ELIMINATA il 25/12/2026)
Prevista per la firma con codice via WhatsApp, eliminata dal progetto il 25/12/2026 (decisione 27). La tabella non è mai stata creata nel database. Il codice `fir` resta nel registro di CLAUDE.md.

### integrazioni.richieste_ia — prefisso `int_ria_`
Una riga per ogni chiamata al modello IA. **Non si salvano** il testo inviato né la risposta: il risultato lo conserva il modulo che l'ha chiesto.

| Colonna | Tipo | Note |
|---|---|---|
| `int_ria_id` | uuid | chiave primaria |
| `int_ria_modulo_origine` | testo | modulo che ha chiesto la chiamata (es. agenti_ia) |
| `int_ria_riferimento_id` | uuid | oggetto del modulo di origine (es. l'esecuzione dell'agente) |
| `int_ria_schema` | testo | nome e versione dello schema JSON richiesto |
| `int_ria_tipo_dato` | testo | testo / immagine / documenti: cosa è stato mandato al modello (aggiunta del 05/12/2026; "documenti" dal 17/12/2026) |
| `int_ria_modello` | testo | modello che ha dato la risposta (se è intervenuto il modello di riserva, quello di riserva) |
| `int_ria_token_entrata` | intero | |
| `int_ria_token_uscita` | intero | |
| `int_ria_costo_stimato` | numerico | in dollari, calcolato dai token e dal listino |
| `int_ria_durata_ms` | intero | |
| `int_ria_stato` | testo | completata / rifiutata / errore |
| `int_ria_tentativi` | intero | |
| `int_ria_errore` | testo | |

### integrazioni.interni — prefisso `int_itr_`
Interni del centralino abbinati agli utenti del CRM (aggiunta del 21/12/2026). Li gestisce l'Amministratore.

| Colonna | Tipo | Note |
|---|---|---|
| `int_itr_id` | uuid | chiave primaria |
| `int_itr_numero` | testo | numero dell'interno sul centralino (es. "201"), unico |
| `int_itr_descrizione` | testo | es. "Ufficio Mattia", "Produzione" |
| `int_itr_cor_ute_id` | uuid | utente del CRM che usa l'interno, foreign key verso `core.utenti`; vuoto se nessuno |
| `int_itr_avvisi` | booleano | vero = l'utente riceve la finestra delle chiamate in arrivo (di base vero; falso per il telefono della produzione) |
| `int_itr_attivo` | booleano | falso = interno archiviato (non si cancella) |

Indice unico su `int_itr_numero`.

## 4. Schermate e funzionamento

### 4.1 Regole comuni
- **Prima si salva, poi si elabora.** Ogni dato in arrivo viene prima scritto in `integrazioni.ricezioni` e il servizio esterno riceve subito la conferma. L'elaborazione (riconoscere il soggetto, salvare allegati, chiamare Anagrafiche) avviene dopo, in una coda.
- **Tentativi.** Se un passaggio fallisce, si riprova con attese crescenti (1 min, 5 min, 30 min, 2 ore, poi ogni 6 ore) fino a 10 tentativi. La coda si controlla a ogni nuovo arrivo o invio e comunque ogni ora (lavori a orario del Core): un tentativo parte al primo controllo dopo la sua ora. Dopo l'ultimo l'elemento resta in stato "errore" e compare nel pannello di controllo, da dove si può riprovare a mano. Nulla viene cancellato.
- **Niente doppioni.** L'id esterno è unico per canale; anche `registra_contatto` di Anagrafiche è idempotente sull'id esterno.
- **Dove gira la coda.** Il lavoro in coda gira dentro il servizio backend, non in un servizio separato: su Railway il volume `/data` è collegato a un solo servizio e gli allegati si salvano tramite `core.documenti`. La coda usa PostgreSQL (nessun servizio aggiuntivo).
- **File oltre 50 MB.** Un allegato più grande del limite non viene salvato: il contatto si registra comunque con la nota "allegato troppo grande", il nome e la dimensione del file.
- **Invii nella timeline.** Ogni email o messaggio WhatsApp in uscita, una volta partito, viene registrato da Integrazioni nella timeline del cliente con `anagrafiche.service.registra_contatto(...)` (direzione "uscita"); il modulo che chiede l'invio non lo fa.
- **Credenziali** solo nelle variabili d'ambiente di Railway (vedi 4.8).
- **Sicurezza dei webhook.** Ogni chiamata in arrivo viene verificata (firma di Meta, token del centralino) prima di essere salvata; quelle non valide vengono rifiutate.

### 4.2 Centralino (Yeastar S20 V4, app Linkus)
Riscritto il 21/12/2026 (decisione 24). Impianto: centralino **Yeastar S20 V4** in ufficio, **5 telefoni Fanvil** (1 X6U, 4 X4U), **un interno per persona**. Le chiamate in entrata squillano **su tutti i telefoni insieme** (gruppo di chiamata), tranne quello della produzione. Si registrano **solo le chiamate in entrata**, con avviso al cliente, per far proporre all'IA promemoria, appuntamenti e aggiornamenti di anagrafiche e cantieri (decisione 25, vedi "Registrazione" qui sotto).

**Ponte in ufficio**
- Le API del centralino (versione 2.0.0) richiedono che chi le usa faccia il login sul centralino e rinnovi il token ogni 30 minuti; gli eventi il centralino li manda in HTTP non cifrato. Per questo il CRM **non** parla direttamente con il centralino.
- Un piccolo programma, il **ponte**, gira sul PC sempre acceso dell'ufficio. Nella rete dell'ufficio fa il login sul centralino, tiene vivo il token e riceve gli eventi. Verso il CRM usa solo HTTPS in uscita, con il token `INT_YEASTAR_TOKEN_PONTE`: **non si apre nessuna porta** sul router dell'ufficio.
- Il ponte non ha database e non conserva dati: se il CRM non risponde tiene gli eventi in memoria e riprova; se resta spento, alla ripartenza recupera dal centralino le chiamate mancanti (registro chiamate del centralino) e le manda al CRM. Le chiamate già ricevute non si duplicano grazie all'indice unico di `integrazioni.ricezioni`.
- Codice del ponte nel repository, dentro il modulo: `backend/app/modules/integrazioni/ponte_centralino/` (programma a sé, senza accesso al database). L'accesso alle API va attivato nella pagina web del centralino, con un utente API dedicato.

**Eventi usati**
- **CallStatus** (chiamata in corso): squilla, risposta, fine. Si salva in `integrazioni.ricezioni` con tipo "squillo" e serve solo per la finestra delle chiamate in arrivo.
- **NewCdr** (fine chiamata): numero chiamante e chiamato, interno, direzione, data e ora, durata, esito. Si salva con tipo "chiamata" e si passa ad Anagrafiche con `registra_contatto`.
- Si registrano chiamate in entrata, in uscita e **perse in entrata** (esito "persa"), anche quelle fatte o ricevute dall'app Linkus. I numeri vengono portati in formato E.164. L'utente si ricava dall'interno tramite `integrazioni.interni` e si passa come operatore del contatto.
- Il soggetto lo riconosce Anagrafiche; se il numero non è in anagrafica la chiamata va nella coda "da abbinare".

**Finestra delle chiamate in arrivo** (gestionale)
- Il gestionale chiede ogni 2 secondi le chiamate in arrivo per l'utente collegato (solo utenti con un interno con `int_itr_avvisi` vero).
- **Mentre squilla**, la finestra si apre a **tutti** gli utenti dei telefoni che squillano. **Quando uno risponde**, resta aperta solo a lui e si chiude agli altri. Se nessuno risponde si chiude, e la chiamata diventa una persa.
- Numero conosciuto: nome del cliente, ultimi contatti e link alla scheda (dati letti da Anagrafiche).
- Numero sconosciuto: "Numero nuovo +39…" con le caselle **Nome, Cognome, Ditta** e "Salva". Il soggetto si crea in Anagrafiche con quel numero tra i recapiti; quando arriva la fine della chiamata, Anagrafiche la riconosce da sola.
- A fine chiamata la finestra chiede una **nota di esito** (testo breve), salvata sul contatto in Anagrafiche.
- Il telefono della produzione non riceve la finestra, ma le sue chiamate vanno comunque nella timeline.

**Chiama dal CRM**
- Clic su un numero di telefono nel gestionale: si crea una riga in `integrazioni.invii` con canale `centralino`. Il ponte chiede al CRM le richieste nuove ogni 1-2 secondi e le esegue con l'API `call/dial`: prima squilla il telefono dell'utente che ha cliccato, poi parte la chiamata al cliente.
- Funziona solo per gli utenti con un interno attivo; per gli altri il numero resta solo da copiare.

**Nome sul display**
- I telefoni Fanvil leggono una rubrica dal CRM con nome (o ragione sociale) e numeri delle anagrafiche, così sul display compare chi chiama. Il modo esatto si sceglie in prova: rubrica remota dei Fanvil (indirizzo protetto da token) oppure rubrica del centralino aggiornata dal ponte.

**Registrazione delle chiamate in entrata** (decisione 25, 21/12/2026)
- **Avviso:** sul centralino si imposta un messaggio automatico di circa 3 secondi prima di passare la chiamata ai telefoni: "La chiamata può essere registrata, informativa su tomellini.com". Le chiamate in uscita **non** si registrano.
- **Registrazione:** si attiva sul centralino solo per le chiamate in entrata. Serve uno spazio di archiviazione sul centralino (scheda di memoria o disco di rete), da verificare con l'installatore.
- **Trascrizione in ufficio:** a fine chiamata il ponte scarica la registrazione dal centralino (API `recording/get_random`, rete dell'ufficio) e la trascrive **sul server dell'ufficio** con un programma di trascrizione locale (Whisper). L'audio **non esce dall'ufficio** e non arriva al CRM. L'audio resta sul server dell'ufficio (e sul centralino) **al massimo 3 giorni** dalla chiamata, senza che nessuno lo ascolti, poi il ponte lo cancella in automatico; sul centralino si imposta anche la pulizia automatica più breve possibile.
- **Testo:** il ponte manda al CRM solo il testo, che si salva in `int_ric_trascrizione`. **Nessun utente lo vede**, nemmeno l'Amministratore: non compare nelle schermate né nelle API del gestionale.
- **Proposte:** Integrazioni pubblica l'evento `integrazioni.chiamata_trascritta` (id della ricezione, id del contatto in Anagrafiche, numero; **senza il testo**). Il nuovo agente di Agenti IA (thread [08]) legge il testo con `integrazioni.service.trascrizione(ricezione_id)`, chiede al modello IA le proposte (promemoria, appuntamenti, aggiornamenti dell'anagrafica e del cantiere) e le mostra da confermare. Le conferme le applicano i moduli proprietari dei dati.
- **Cancellazione:** quando tutte le proposte sono confermate o scartate, Agenti IA chiama `integrazioni.service.cancella_trascrizione(ricezione_id)`; in ogni caso Integrazioni svuota il testo **dopo 3 giorni** dalla chiamata (Mattia, 21/12/2026). Si svuota la colonna (resta la riga della chiamata) e si segna `int_ric_trascrizione_cancellata_il`. È un'eccezione voluta dal titolare alla regola "mai cancellare dati" (CLAUDE.md, regola zero 5), per motivi di privacy.
- **Prima di accendere la registrazione:** informativa del sito aggiornata (sezione "Registrazione delle telefonate"); accordo sindacale o autorizzazione dell'Ispettorato del Lavoro e informativa ai dipendenti (art. 4 Statuto dei lavoratori), perché si registra anche la voce di chi risponde. Finché non ci sono, la registrazione resta spenta sul centralino; il resto del collegamento funziona lo stesso.

**Fuori da questo modulo** (si fanno nei thread dei moduli giusti)
- Anagrafiche: pulsante **Crea nuovo soggetto** nella coda "da abbinare" (Nome, Cognome, Ditta; il numero e tutte le sue chiamate passano al nuovo soggetto); elenco delle **perse da richiamare** con il tasto "Richiamato" (una chiamata in uscita verso lo stesso numero le segna richiamate); salvataggio della nota di esito.
- Agenti IA: agente che trasforma il testo trascritto in proposte (promemoria, appuntamenti, anagrafiche, cantieri) e chiama `cancella_trascrizione` a lavoro finito.
- Privacy: informativa del sito aggiornata (registro delle telefonate e registrazione delle chiamate in entrata) e informativa ai dipendenti. Nessuna statistica per singolo dipendente.

### 4.3 WhatsApp (WhatsApp Business Platform)
- Un solo numero aziendale, collegato all'API Cloud di Meta **senza intermediari**.
- **Coexistence:** lo stesso numero resta utilizzabile anche dall'app WhatsApp Business sul telefono. I messaggi scritti dall'app arrivano comunque al CRM e si registrano come "in uscita".
- In entrata: testo, foto, documenti, audio. I file si scaricano da Meta e si salvano tramite `core.documenti`.
- Stati dei messaggi inviati (inviato, consegnato, letto) aggiornano `int_inv_stato`.
- **Finestra di 24 ore:** fuori dalle 24 ore dall'ultimo messaggio del cliente, Meta permette di scrivere solo con **modelli approvati**. Modelli da far approvare a Meta:
  - **invio preventivo** (`invio_preventivo`): PDF del preventivo nell'intestazione; variabili numero del preventivo, revisione, valido fino al (chiesto da Preventivi);
  - **promemoria scadenza** (`promemoria_scadenza`): 3 giorni prima della scadenza del preventivo, stesse variabili (chiesto da Preventivi).
- **Collegamento del numero (18/12/2026).** Il numero già usato sull'app WhatsApp Business (versione 2.24.17 o successiva) si collega all'API Cloud con la procedura "coexistence" di Meta. Servono: portfolio business Meta verificato, app WhatsApp Business aggiornata, metodo di pagamento sull'account WhatsApp. Se Meta non permette il collegamento senza intermediari, si sceglie tra un fornitore ufficiale (es. 360dialog) e un numero nuovo solo per il CRM: lo decide il titolare.
- **Pagina "Collega WhatsApp"** (solo Amministratore, 18/12/2026): avvia la procedura di Meta ("Embedded Signup", variante per i numeri dell'app) con l'app Meta di Tomellini, di cui il titolare è amministratore. Alla fine il CRM scambia il codice di Meta con un token usato solo in quel momento e mai salvato, iscrive l'app ai messaggi dell'account WhatsApp e avvia la sincronizzazione dei contatti dell'app, che Meta chiede entro 24 ore. La pagina mostra l'id del numero da copiare in `INT_WA_NUMERO_ID`; il token permanente (utente di sistema Meta) si mette a mano in `INT_WA_TOKEN`. Il pulsante che avvia la procedura sta nella barra in alto (23/12/2026, schermate compatte, specifica 09 §4.5).
- **Limiti della coexistence:** l'app va aperta almeno ogni 13 giorni; WhatsApp per Windows si scollega; messaggi effimeri, visualizzazione singola e posizione in tempo reale non sono supportati; le liste broadcast diventano di sola lettura. Lo storico delle chat precedenti non si importa.
- **Messaggi scritti dall'app:** arrivano al CRM come "echi" (campo webhook `smb_message_echoes`) e si registrano nella timeline come "in uscita". Meta li consegna "al meglio": la timeline non è garantita completa per i messaggi scritti dall'app.
- **Invio dal CRM:** testo libero solo dentro la finestra di 24 ore; fuori finestra serve un modello approvato (`modello_meta` + `parametri_modello` di `RichiestaMessaggio`). Gli allegati (`cor_doc_id`) partono come documenti: con un modello, il primo allegato va nell'intestazione del modello; senza modello, ogni allegato è un messaggio a sé dopo il testo.
- **Nome del profilo** (26/12/2026): Meta manda con ogni messaggio il nome del profilo WhatsApp di chi scrive; Integrazioni lo passa ad Anagrafiche con il messaggio (`nome_mittente`).
- **Risposte dal CRM** (23/12/2026): il testo lo scrive e lo invia una persona dalla conversazione in Anagrafiche. Integrazioni salva chi ha inviato in `int_inv_creato_da`, lo riporta nella timeline e mostra nel gestionale i messaggi in attesa, consegnati, letti o non riusciti, con "Riprova" (`GET /api/integrazioni/whatsapp/risposte`, `POST .../{id}/riprova`; Amministratore, Ufficio, Agente). Si riprova entro 24 ore dalla scrittura.
- **Costi (listino Meta, aggiornato il 23/12/2026):** dal 1° ottobre 2026 Meta fa pagare anche le risposte entro 24 ore; i primi 1.000 messaggi al mese del numero sono gratis, poi circa 0,025 € l'uno in Italia (da ricontrollare sul listino). Senza metodo di pagamento, oltre i 1.000 i messaggi non partono. Per i messaggi scritti a mano dall'app non risulta un costo; circa 0,025 € per i modelli di servizio e di autenticazione e circa 0,066 € per quelli promozionali, solo se inviati fuori finestra.
- **Indirizzo per Meta (webhook):** `https://<indirizzo del CRM>/api/integrazioni/whatsapp/webhook`. La verifica iniziale usa `INT_WA_VERIFY_TOKEN`; ogni chiamata deve avere la firma `X-Hub-Signature-256` calcolata con `INT_WA_APP_SECRET`, altrimenti si rifiuta.

### 4.4 Email (casella condivisa)
- Una sola casella: `commerciale@tomellini.com`, su **Zimbra in cloud di Dorella** (Tecnica Informatica), webmail `zimbra.dorella.com`. Fino a dicembre 2026 era su posta Aruba (decisione 33).
- **Collegamento:** IMAP di Zimbra (`zimbra.dorella.com`) per leggere; per inviare le API di Brevo (decisione 33) o, in alternativa, SMTP. Se in futuro la casella passasse a un altro fornitore, cambia solo il collegamento, non le tabelle.
- Si leggono la posta in arrivo e la posta inviata, così si registrano anche le email scritte dal programma di posta e non dal CRM. Il controllo avviene ogni 2 minuti.
- Id esterno: il Message-ID dell'email.
- Le email inviate dal CRM partono da `commerciale@tomellini.com` (es. invio del preventivo con PDF allegato) e vengono salvate anche nella cartella "Inviata" della casella.
- Gli allegati si salvano tramite `core.documenti`. I DWG/DXF vengono poi convertiti come da 4.5, su richiesta di `core.documenti`.
- **Prima implementazione (31/12/2026, decisione 32):**
  - La casella si apre **in sola lettura**: il CRM non segna niente come letto e non sposta né cancella email. Si guardano le email degli ultimi 3 giorni (`INT_EMAIL_GIORNI`); per quelle già salvate si legge solo il Message-ID, senza scaricarle di nuovo. Alla prima accensione entrano quindi le email degli ultimi 3 giorni.
  - La cartella della posta inviata si trova da sola (segno `\Sent` di IMAP, altrimenti i nomi più comuni); si può indicare con `INT_EMAIL_CARTELLA_INVIATA`.
  - L'email originale (.eml) si salva in `core.documenti` e il suo id in `int_ric_dati`; gli allegati si salvano a parte e vanno nella timeline. Oltre 50 MB si tengono intestazioni e testo, e gli allegati restano nella casella.
  - Le email in arrivo scritte dalla casella stessa si saltano: si registrano dalla posta inviata.
  - Ogni email inviata dal CRM ha un Message-ID fisso per invio (`<crm-<int_inv_id>@tomellini.com>`): se si riprova, il cliente non la riceve due volte, e la copia letta da "Inviata" non crea un secondo contatto.
  - **Spedizione:** con le **API di Brevo** (HTTPS) se c'è `INT_EMAIL_BREVO_CHIAVE`: funziona con il piano Hobby di Railway, che blocca l'SMTP. Senza chiave si usa SMTP (`INT_EMAIL_SMTP_HOST`, porta 465), che Railway permette solo dal piano Pro. In entrambi i casi la copia in "Inviata" si fa con IMAP. Brevo richiede il dominio `tomellini.com` verificato (record DNS nel pannello Aruba del dominio).
  - **Firma:** in fondo a ogni email parte la firma aziendale fissa (Tomellini Corporation Srl, logo, sede, telefono, P.IVA, REA, SDI, PEC, Tomellini.com), in versione testo e HTML. Il logo è l'immagine `logo-tomellini.png` del gestionale (`INT_EMAIL_LOGO_URL` per cambiarne l'indirizzo). Nella timeline resta solo il testo scritto, senza firma (decisione 34).
  - **Accesso rifiutato:** se la casella rifiuta utente o password, i controlli si fermano fino al riavvio del CRM (Railway lo riavvia quando cambiano le variabili), per non far bloccare la casella dal server.
- **Email automatiche** (decisione 35): mittente "noreply", "newsletter" e simili, oppure intestazioni `List-Unsubscribe`, `List-Id`, `Auto-Submitted` o `Precedence: bulk`. Vanno nella timeline con esito "email automatica", così non creano schede. Le richieste dal sito non lo sono mai.
- **Richieste dal modulo del sito** ("Richiedi preventivo"): l'email che manda il sito si riconosce con `INT_EMAIL_SITO_MITTENTI` (indirizzi da cui arriva) o `INT_EMAIL_SITO_OGGETTO` (testo dell'oggetto). Se nessuna delle due è impostata, si riconosce da sola: oggetto con "preventivo", "contatt", "modulo" o "richiesta" e, scritti come campi, almeno il nome e un'email o un telefono.
  - Si leggono i campi scritti come "Etichetta: valore" (anche in una tabella HTML): nome, cognome, ditta, email, telefono, comune, provincia, CAP, indirizzo, prodotto, messaggio. Si salvano in `int_ric_dati` (chiave `richiesta_sito`).
  - Nella timeline il contatto va **a nome del cliente** (email e nome scritti nel modulo), con oggetto "Richiesta dal sito". Se l'email del cliente non c'è, finisce in "da abbinare".
  - Integrazioni pubblica `integrazioni.richiesta_sito_ricevuta`. Creare la scheda o rispondere al cliente spetta ad altri moduli (Anagrafiche, Agenti IA).

### 4.5 Conversione DWG/DXF → PDF
- Programma: **LibreDWG** (gratuito, open source) per leggere i DWG e trasformarli in DXF, poi **ezdxf** (libreria Python gratuita) per disegnare il DXF in PDF. I DXF passano direttamente a ezdxf.
- I programmi vengono installati nell'immagine del backend e chiamati come programmi esterni.
- **Giro completo:**
  1. Al salvataggio di un DWG/DXF il Core segna il documento "in corso" e pubblica `core.documento_salvato` {documento_id, modulo, riferimento_id, estensione, da_convertire}.
  2. Integrazioni ascolta l'evento e, se `da_convertire` è vero, mette la conversione in coda in `integrazioni.conversioni`.
  3. Legge il file con `documenti.leggi(sessione, documento_id)` e lo converte.
  4. Consegna il risultato con `documenti.registra_conversione(sessione, documento_id, pdf, errore)`: il PDF se è riuscita, l'errore se non è riuscita dopo l'ultimo tentativo. Il Core salva il PDF collegato all'originale con `cor_doc_origine_cor_doc_id`, restituisce il suo id (salvato in `int_cnv_risultato_cor_doc_id`) e pubblica `core.conversione_completata` {documento_id, pdf_id, esito: riuscita / non_riuscita}.
- Integrazioni non scrive mai il file sul disco e non pubblica eventi sulla conversione: lo fa il Core.
- Se la conversione non riesce, l'originale resta scaricabile e il Core lo segna "conversione non riuscita".
- La resa di LibreDWG non è perfetta su tutti i disegni. Il programma si potrà cambiare in futuro (es. ODA File Converter) senza toccare gli altri moduli: cambia solo il valore di `int_cnv_programma`.

### 4.6 Accettazione del preventivo
La firma con codice via WhatsApp è **eliminata dal 25/12/2026** (decisione 27): Integrazioni non gestisce firme. L'invio di messaggi e preventivi via WhatsApp resta (punto 4.3).

Il cliente accetta con una **email scritta da lui** o inviando un **PDF firmato da lui**. L'email (con l'eventuale PDF allegato) arriva come qualsiasi altra email (punto 4.4), si registra nella timeline del cliente e l'allegato si salva in `core.documenti`. Collegarla al preventivo e considerarla come accettazione spetta al modulo Preventivi.

### 4.7 Calendario esterno
- Il calendario e il collegamento tra appuntamenti ed eventi esterni stanno solo in `core.calendario` (decisione del 03/12/2026).
- Integrazioni si limita a leggere e scrivere gli eventi sul calendario esterno per conto del core, tramite l'interfaccia `core.calendario_esterno`, e passa le modifiche ricevute a `core.calendario.registra_da_esterno(...)`.
- La casella non è Microsoft 365 (prima Aruba, ora Zimbra), quindi non c'è un calendario Microsoft 365 da collegare con Microsoft Graph. Quale calendario esterno sincronizzare e con quale canale tecnico (es. CalDAV) lo decide la specifica del Core; Integrazioni implementerà quello che verrà scelto.

### 4.8 Variabili d'ambiente (Railway)
Nomi indicativi, i valori non vanno mai nel repository:
- `INT_YEASTAR_TOKEN_PONTE` (token con cui il ponte del centralino si presenta al CRM). Indirizzo, utente e password API del centralino stanno solo sul PC del ponte, non su Railway (21/12/2026).
- `INT_WA_TOKEN` (token permanente di un utente di sistema Meta), `INT_WA_NUMERO_ID`, `INT_WA_APP_SECRET`, `INT_WA_VERIFY_TOKEN`, facoltativo `INT_WA_VERSIONE_API` (versione della Graph API); per la pagina "Collega WhatsApp" `INT_WA_APP_ID` e `INT_WA_CONFIG_ID` (id dell'app Meta e della configurazione di collegamento). WhatsApp si attiva solo se ci sono token e numero.
- `INT_EMAIL_IMAP_HOST` (`zimbra.dorella.com`), `INT_EMAIL_UTENTE`, `INT_EMAIL_PASSWORD`: senza questi tre la posta è spenta. `INT_EMAIL_BREVO_CHIAVE` (chiave API di Brevo) oppure `INT_EMAIL_SMTP_HOST`: senza nessuna delle due si legge ma non si invia. Facoltative: `INT_EMAIL_IMAP_PORTA` (993), `INT_EMAIL_SMTP_PORTA` (465), `INT_EMAIL_INDIRIZZO` (di base l'utente), `INT_EMAIL_NOME_MITTENTE` (di base "Tomellini Corporation"), `INT_EMAIL_CARTELLA_INVIATA`, `INT_EMAIL_GIORNI` (3), `INT_EMAIL_SITO_MITTENTI`, `INT_EMAIL_SITO_OGGETTO`, `INT_EMAIL_LOGO_URL` (indirizzo del logo nella firma).
- `INT_IA_CHIAVE`, `INT_IA_MODELLO` (livello standard, di base Claude Sonnet 5.5), `INT_IA_MODELLO_LEGGERO` (livello leggero, di base Claude Haiku 5.5)
- `INT_MAPPE_CHIAVE` (chiave di Geoapify). Senza chiave la ricerca degli indirizzi è spenta.

### 4.9 Schermate
- **Pannello integrazioni** (solo Amministratore): stato di ogni collegamento (ultimo dato ricevuto, ultimo errore); elenco degli elementi in errore di ricezioni, invii e conversioni, con il pulsante "Riprova"; riepilogo di chiamate, costo e durata del modello IA per mese e per modulo.
- **Interni del centralino** (solo Amministratore): elenco degli interni con numero, descrizione, utente abbinato, "riceve gli avvisi" e attivo; nel pannello integrazioni anche lo stato del ponte (ultimo contatto).
- **Finestra delle chiamate in arrivo** e **numeri cliccabili** per chiamare: vedi 4.2.

### 4.10 Modello IA (Claude di Anthropic)
> Si possono inviare al modello i dati dei clienti (decisione 17). Prima dell'uso in produzione: accettare l'accordo sul trattamento dei dati (DPA) di Anthropic e aggiornare l'informativa privacy.

- Implementa `core.modello_ia`: riceve istruzioni, dati e lo **schema JSON** atteso dal modulo che chiede (es. Agenti IA) e restituisce una risposta che rispetta sempre quello schema (funzione "structured outputs" dell'API). Una risposta che non rispetta lo schema è un errore, mai un risultato.
- Si usa l'SDK ufficiale Anthropic per Python. Chiave (`INT_IA_CHIAVE`) e nome del modello (`INT_IA_MODELLO`) solo nelle variabili d'ambiente di Railway: il modello si cambia senza toccare il codice.
- Ogni chiamata si registra in `integrazioni.richieste_ia` con modulo, modello, token, costo stimato, durata ed esito. Il testo inviato e la risposta non si salvano.
- Se il modello rifiuta la richiesta, Anthropic la passa da sola a un **modello di riserva** (funzione "server-side fallback", configurazione predefinita di Anthropic). Se rifiuta anche quello, lo stato è "rifiutata" e il modulo che chiede riceve un errore chiaro. (17/12/2026)
- Se il servizio non risponde, si riprova **subito un paio di volte** (2 nuovi tentativi a pochi secondi di distanza). Dopo l'ultimo tentativo l'errore torna al modulo che ha chiesto, che riprova con la propria coda di lavori: Integrazioni non tiene una coda per il modello IA. `int_ria_tentativi` conta i tentativi fatti. (17/12/2026)
- Il modulo che chiede la chiamata si ricava dal codice chiamante (`int_ria_modulo_origine`); `int_ria_riferimento_id` resta vuoto finché il Core non lo passa nell'interfaccia. Il nome dello schema è il suo `title`, se c'è, altrimenti un'impronta breve dello schema.
- Integrazioni non decide cosa chiedere al modello né cosa fare del risultato: lo decide il modulo che lo chiede.
- **Lettura da immagine** (es. scontrini di Cantieri): implementa `genera_json_da_immagine(istruzioni, immagine, tipo_mime, schema) -> dict`, con lo stesso controllo dello schema e lo stesso `ErroreModelloIA` di `genera_json`.
  - Una sola immagine per chiamata, nei formati JPEG, PNG o WebP; un altro formato dà l'errore "formato non supportato". La foto può arrivare fino al limite dei file del Core (50 MB).
  - Se la foto è più grande di quanto il modello accetta, Integrazioni la riduce in memoria prima dell'invio; l'originale non cambia.
  - Integrazioni non salva né la foto né la risposta: la foto resta in `core.documenti`, a carico del modulo che la carica.
  - La chiamata si registra in `integrazioni.richieste_ia` come le altre, con `int_ria_tipo_dato` = immagine.
- **Lettura di documenti** (es. disegni tecnici allegati ai preventivi, chiesta da Preventivi il 17/12/2026): implementa `genera_json_da_documenti(istruzioni, documenti: list[DocumentoIA], schema) -> dict` del Core, con lo stesso controllo dello schema e lo stesso `ErroreModelloIA`. Ogni `DocumentoIA` ha contenuto, tipo e nome del file.
  - In una sola chiamata più documenti insieme, tra i formati `FORMATI_DOCUMENTI_IA` del Core: PDF (anche scansioni e PDF di più pagine) e immagini JPEG, PNG o WebP. Un altro formato dà l'errore "formato non supportato".
  - Limiti del modello per una chiamata: circa **32 MB** in tutto e **600 pagine** di PDF. Oltre, errore chiaro ("documenti troppo grandi" / "troppe pagine") prima di chiamare il modello, senza tagliare niente di nascosto.
  - Le immagini troppo grandi si riducono in memoria come per `genera_json_da_immagine`; i PDF si mandano così come sono. Niente si salva: i file restano in `core.documenti`.
  - La chiamata si registra in `integrazioni.richieste_ia` con `int_ria_tipo_dato` = documenti.
  - `testo` facoltativo: la parte che cambia (es. risposte dell'ufficio), messa dopo i documenti.
- **Costo contenuto** (decisione 23, 19/12/2026): ragionamento interno del modello al livello "basso" (si paga come testo in uscita); modello scelto dal `livello` del Core: `standard` = `INT_IA_MODELLO` (di base Claude Sonnet 5.5), `leggero` = `INT_IA_MODELLO_LEGGERO` (di base Claude Haiku 5.5, senza modello di riserva); istruzioni e documenti restano in memoria presso Anthropic per 5 minuti (prompt caching), così un secondo giro con gli stessi documenti li paga circa il 5%. Il costo stimato conta i token letti e scritti in memoria al loro prezzo. Se il modulo passa `uso`, riceve modello, token e costo di ogni chiamata.
- **Pagina come immagine** (`core.anteprima_documenti`): implementa `pagina_come_immagine(contenuto_pdf, pagina, dpi=150) -> bytes`, che trasforma una pagina di un PDF in un'immagine PNG con la libreria pypdfium2, senza chiamare il modello. Le pagine si contano da 1. Pagina inesistente o PDF illeggibile: `ValueError`, come da Core. Serve al modulo che chiede per prendere il disegno dall'allegato quando non riesce a ricavarne uno proprio. Il PNG non si salva: se serve, lo salva il modulo che lo chiede in `core.documenti` come file derivato. Non si registra in `integrazioni.richieste_ia`, perché non è una chiamata al modello.

### 4.11 Verifica partita IVA (VIES)
- Implementa `core.dati_aziendali`: dato il codice paese e la partita IVA, interroga **VIES**, il servizio gratuito della Commissione Europea, e restituisce se la partita IVA è valida, la ragione sociale e l'indirizzo registrati.
- Nessuna tabella: il risultato torna subito al modulo che chiede. Se VIES non risponde (succede quando il servizio del singolo Stato è fermo), si restituisce "non verificabile ora", senza indovinare.
- Non si usano servizi camerali né codici ATECO (decisione del 04/12/2026).

### 4.12 Ricerca degli indirizzi sulla mappa (Geoapify)
- Implementa `core.mappe`: riceve via, CAP, comune, provincia e nazione e restituisce latitudine, longitudine e precisione (**civico**, **via** o **comune**), oppure niente se l'indirizzo non si trova.
- **Dati inviati:** solo i cinque campi dell'indirizzo. Mai nome, telefono o altri dati del cliente. Si usa il collegamento europeo `api-eu.geoapify.com`. Indirizzo e chiave non si scrivono nei log né nei messaggi di errore.
- **Precisione "civico"** solo se il numero e il nome della via trovati sono quelli scritti nell'indirizzo, il CAP non è diverso e l'affidabilità dichiarata da Geoapify è almeno 0,8 (sotto, Geoapify ha cambiato via o comune, oppure ha stimato un civico che non conosce: prova del 29/12/2026 con indirizzi pubblici). Chi chiama salva il punto solo in questo caso.
- Nessuna tabella e nessuna coda: se Geoapify non risponde, l'errore torna al modulo che chiede, con l'indicazione se ha senso riprovare.
- **Costo:** piano gratuito, 3.000 ricerche al giorno. Dove si mostra la posizione va scritto "Powered by Geoapify · © OpenStreetMap".
- **Prima di usarlo con indirizzi di clienti:** contratto sul trattamento dei dati (DPA) di Geoapify e informativa privacy aggiornata.

## 5. Cosa NON fa questo modulo

- Non decide nulla su clienti, preventivi, commesse: riceve, trasforma e passa i dati.
- Non riconosce il soggetto da numero o email: lo fa Anagrafiche in `registra_contatto`.
- Non scrive nelle tabelle degli altri moduli e non scrive direttamente sul disco: i file passano da `core.documenti`.
- Non decide quando inviare un preventivo: lo decide il modulo che lo chiede.
- Non salva il collegamento tra appuntamenti ed eventi esterni: sta in `core.calendario`.
- Non gestisce contabilità e fatturazione (fuori da questa versione).

## 6. Funzioni pubbliche

Nessun modulo di business importa Integrazioni (CLAUDE.md, sezione 4.5). Per questo il modulo non offre funzioni proprie ai moduli di business: all'avvio registra le proprie implementazioni delle interfacce del core. Unica eccezione, per Agenti IA (che può usare i `service` di tutti): `trascrizione(ricezione_id) -> str | None` e `cancella_trascrizione(ricezione_id)` (punto 4.2, 21/12/2026).

### 6.1 Interfacce del core implementate
Le firme esatte si decidono nella specifica del Core (`00-core.md`). Qui c'è solo ciò che serve a Integrazioni.

| Interfaccia | Cosa fa Integrazioni |
|---|---|
| `messaggi().invia_messaggio(RichiestaMessaggio)` — campi: canale, destinatario, oggetto, testo, allegati (lista di `cor_doc_id`), modello_meta, parametri_modello, modulo_origine, riferimento_id, chiave_idempotenza (facoltativa) | mette in coda in `integrazioni.invii` e restituisce subito l'id dell'invio nel CRM (`int_inv_id`, come testo). L'id esterno (WhatsApp o Message-ID dell'email) esiste solo dopo la partenza e arriva con `core.messaggio_aggiornato` |
| `core.calendario_esterno` (leggi, crea, modifica, cancella evento) | parla con il calendario esterno per conto di `core.calendario` |
| `core.modello_ia` (`genera_json`, `genera_json_da_immagine`, `genera_json_da_documenti`) | chiama Claude, registra in `integrazioni.richieste_ia` e restituisce il JSON validato |
| `core.anteprima_documenti().pagina_come_immagine(contenuto_pdf, pagina, dpi)` | trasforma una pagina di PDF in PNG (punto 4.10), senza salvare nulla |
| `core.dati_aziendali` (verifica partita IVA) | interroga VIES e restituisce validità, ragione sociale e indirizzo |
| `core.mappe().trova_posizione(via, cap, comune, provincia, nazione)` | cerca l'indirizzo su Geoapify e restituisce il punto con la precisione (punto 4.12) |

La vecchia funzione `invia`, che il Core mantiene, passa a `invia_messaggio`. L'interfaccia `core.firma` non è implementata: la firma è eliminata dal 25/12/2026.

### 6.2 Funzioni di altri moduli usate
- `anagrafiche.service.registra_contatto(dati)` — per ogni telefonata, messaggio ed email
- `anagrafiche.service.trova_soggetto_da_telefono(numero)` — nome del cliente nella finestra delle chiamate in arrivo; elenco dei soggetti e dei loro numeri per la rubrica dei telefoni
- `core.documenti` — salvataggio di allegati; `documenti.leggi` e `documenti.registra_conversione` per la conversione DWG/DXF
- `core.calendario.registra_da_esterno(...)` — modifiche arrivate dal calendario esterno
- `core.audit` — registrazione delle modifiche

## 7. Eventi pubblicati e ascoltati

### Pubblicati (tramite `core.eventi`)
I nomi e i dati degli eventi sono definiti nel Core (`app/core/events.py`); Integrazioni li pubblica.

| Evento | Quando |
|---|---|
| `core.messaggio_aggiornato` | ogni cambio di stato di un invio: inviato, consegnato, letto, errore (dopo l'ultimo tentativo). Dati: {invio_id, id_esterno, canale, stato, data_ora, errore, modulo_origine, riferimento_id} |

Pubblicato da `integrazioni/events.py` (31/12/2026): `integrazioni.richiesta_sito_ricevuta` — {ricezione_id, contatto_id, soggetto_id, e i campi letti: nome, cognome, ditta, email, telefono, comune, provincia, cap, indirizzo, prodotto, messaggio (solo quelli presenti)}; quando arriva una richiesta dal modulo "Richiedi preventivo" del sito (punto 4.4).

Pubblicato da `integrazioni/events.py` (21/12/2026): `integrazioni.chiamata_trascritta` — {ricezione_id, ana_con_id, numero, data_ora}, **senza il testo**; quando il ponte ha mandato la trascrizione di una chiamata in entrata.

### Ascoltati
- `core.documento_salvato` — per avviare la conversione dei DWG/DXF (punto 4.5).
- Le altre richieste arrivano tramite le interfacce del Core.

## 8. Decisioni prese

Il 03/12/2026:
1. Centralino: Yeastar serie S con app Linkus, tramite API (evento NewCdr). Le chiamate perse in entrata si registrano con esito "persa".
2. WhatsApp: un solo numero aziendale su WhatsApp Business Platform; lo stesso numero si usa anche dall'app sul telefono (coexistence).
3. Email: solo la casella condivisa `commerciale@tomellini.com`, su posta Aruba normale (non Microsoft 365), collegata con IMAP/SMTP.
4. Calendario: il collegamento tra appuntamenti ed eventi esterni sta solo in `core.calendario`. Con la posta Aruba la sincronizzazione con Outlook va ridefinita nella specifica del Core.
5. Conversione DWG/DXF: per ora LibreDWG.
6. Firma: con codice inviato via WhatsApp. *(superata il 25/12/2026 dalla decisione 27)*
7. Contabilità e fatturazione: fuori da questa versione.
8. File: massimo 50 MB ciascuno.
9. Accettazione anche con email scritta dal cliente o con PDF firmato dal cliente: arrivano come email normali; il collegamento al preventivo spetta a Preventivi.

Il 04/12/2026:
10. Casella email su posta Aruba normale (non Microsoft 365): IMAP/SMTP. Il calendario esterno da sincronizzare lo decide il Core.
11. Un solo interno telefonico: nessun abbinamento interno → utente. *(Superata il 21/12/2026, decisione 24.)*
12. Centralino in ufficio: è il centralino a inviare gli eventi al CRM. *(Superata il 21/12/2026, decisione 24: gli eventi passano dal ponte.)*
13. Dati originali ricevuti (`int_ric_dati`) conservati per sempre; la copia di backup sul server aziendale si decide nella specifica del Core.
14. Nessun sigillo elettronico sul PDF firmato: basta la pagina di attestazione. *(superata dalla decisione 27)*
15. Allineamento con Preventivi: modelli WhatsApp "invio preventivo" e "promemoria scadenza"; scadenza del link passata da Preventivi; annullamento della firma alla nuova versione o all'archiviazione; registrazione degli invii nella timeline fatta da Integrazioni.
16. Nuovi collegamenti chiesti da Agenti IA: modello IA (Claude di Anthropic) con risposta JSON a schema fisso e registro di costi e durata in `integrazioni.richieste_ia` (senza salvare testo inviato e risposta); verifica partita IVA con VIES. Niente servizi camerali né ATECO.
17. GDPR e modello IA: si possono inviare al fornitore del modello i dati dei clienti necessari al lavoro richiesto. Prima dell'uso in produzione si accetta il DPA di Anthropic e si aggiorna l'informativa privacy.
18. Allineamento con il Core approvato (04/12/2026): messaggi e firma usano i nomi del Core (`invia_messaggio`, `avvia_firma`, `annulla`, `core.messaggio_aggiornato`, `core.firma_completata`, `core.firma_rifiutata`). `invia_messaggio` restituisce l'id dell'invio nel CRM e accetta una `chiave_idempotenza` facoltativa. La conversione DWG/DXF resta in coda: parte da `core.documento_salvato`, si chiude con `documenti.registra_conversione` e l'evento di fine lo pubblica il Core (`core.conversione_completata`).
19. (05/12/2026) Lettura di immagini per gli scontrini di Cantieri: Integrazioni implementa `genera_json_da_immagine` del Core (JPEG/PNG/WebP, una immagine, riduzione in memoria, nessun salvataggio della foto né della risposta). Nuova colonna `int_ria_tipo_dato` (testo / immagine).

Il 17/12/2026:
20. Lettura di disegni e documenti, chiesta da Preventivi: `genera_json_da_documenti` (PDF anche scansionati o di più pagine, più immagini, fino a circa 32 MB e 600 pagine per chiamata) e `core.anteprima_documenti().pagina_come_immagine` (pagina di PDF → PNG con pypdfium2). `int_ria_tipo_dato` vale anche "documenti". Se il servizio non risponde si riprova subito 2 volte, poi l'errore torna al modulo che chiede. Se il modello rifiuta, interviene il modello di riserva di Anthropic. Prima implementazione del modulo: tabella `integrazioni.richieste_ia` e collegamento a Claude, attivo solo se c'è `INT_IA_CHIAVE`.

Il 18/12/2026:
21. WhatsApp: si collega lo stesso numero dell'app con la coexistence di Meta, senza intermediari se Meta lo permette (altrimenti decide il titolare tra fornitore e numero nuovo). Prima implementazione: tabelle `ricezioni` e `invii`, indirizzo webhook con firma, coda con tentativi, messaggi in entrata ed echi dell'app nella timeline di Anagrafiche, file ricevuti in `core.documenti`, `core.messaggi` per WhatsApp. L'email resta da implementare: chiederla dà l'errore "canale non ancora attivo". Firma con codice, email e pannello di controllo nei passi successivi.
22. (18/12/2026) Collegamento del numero dell'app: si prova senza intermediari, con un'app Meta di Tomellini e la pagina "Collega WhatsApp" del gestionale. Se Meta non lo permette, il titolare sceglie tra un fornitore ufficiale e un numero nuovo.
23. (19/12/2026) Costo del modello IA (Mattia, dopo 1,67 $ per un preventivo da allegati): ragionamento "basso", Claude Sonnet 5.5 per il livello standard e Claude Haiku 5.5 per il livello leggero (sostituibili con le variabili su Railway), prompt caching su istruzioni e documenti, costo restituito a chi chiama. Vedi 4.10.

Il 21/12/2026:
24. Centralino (Mattia): Yeastar S20 V4, 5 telefoni Fanvil con un interno per persona, chiamate in entrata su tutti insieme tranne la produzione. Niente registrazione delle telefonate *(superato lo stesso giorno dalla decisione 25)*. Collegamento tramite un ponte sul PC sempre acceso dell'ufficio, senza porte aperte. Funzioni: finestra delle chiamate in arrivo (a tutti mentre squilla, poi solo a chi risponde) con Nome, Cognome, Ditta per i numeri nuovi; chiama dal CRM; perse da richiamare; nota a fine chiamata; nome sul display. Nuova tabella `integrazioni.interni` (`itr`). Vedi 4.2.
25. Registrazione (Mattia, 21/12/2026): si registrano **solo le chiamate in entrata**, con avviso automatico di circa 3 secondi ("La chiamata può essere registrata, informativa su tomellini.com"). Trascrizione sul server dell'ufficio, l'audio non esce dall'ufficio. Il testo completo non lo vede nessuno: servono solo le proposte dell'IA (promemoria, appuntamenti, aggiornamenti di anagrafiche e cantieri). Il testo si svuota a proposte confermate o scartate, e comunque dopo 3 giorni; l'audio resta solo in ufficio e si cancella dopo 3 giorni. Nuove colonne `int_ric_trascrizione` e `int_ric_trascrizione_cancellata_il`; evento `integrazioni.chiamata_trascritta`; funzioni `trascrizione` e `cancella_trascrizione` per Agenti IA. La registrazione si accende solo dopo l'informativa del sito e l'accordo o autorizzazione per i dipendenti (art. 4 Statuto dei lavoratori).

Il 23/12/2026:
26. Risposte ai clienti dal CRM (Mattia): invio sempre di una persona, operatore nella timeline, stato di consegna e "Riprova" nel gestionale. Nessuna colonna nuova. Aggiornati i costi di WhatsApp. Vedi 4.3.

Il 25/12/2026:
27. Firma con codice via WhatsApp eliminata (Mattia). Integrazioni non implementa `core.firma` e non pubblica `core.firma_completata` né `core.firma_rifiutata`; la tabella `integrazioni.firme` non si crea; tolti pagina pubblica di firma, modello "codice di firma" e `INT_FIRMA_URL_PUBBLICO`. L'invio di messaggi e preventivi via WhatsApp resta. Il cliente accetta con email scritta da lui o PDF firmato da lui, registrati in Preventivi.

Il 26/12/2026:
28. Ricerca degli indirizzi sulla mappa (Mattia): servizio Geoapify, piano gratuito. Google escluso perché obbliga a cancellare le coordinate dopo 30 giorni; il servizio pubblico di OpenStreetMap perché chiede di non inviare dati personali. Il servizio resta spento finché non ci sono contratto sul trattamento dei dati e informativa. Vedi 4.12.
29. Il nome del profilo WhatsApp si passa ad Anagrafiche, per i contatti automatici (Mattia). Nessuna colonna nuova. Vedi 4.3.

Il 31/12/2026:
32. Posta (Mattia, "procedi con tutto", tunnel di vendita ai privati): lettura della casella Aruba in sola lettura ogni 2 minuti, richieste dal modulo del sito a nome del cliente con l'evento `integrazioni.richiesta_sito_ricevuta`, invio con SMTP di Aruba e copia in "Inviata". L'invio richiede il piano Pro di Railway oppure un servizio esterno: lo sceglie il titolare. Nessuna colonna nuova. Vedi 4.4.

33. (31/12/2026, Mattia) La posta è passata da Aruba a Zimbra in cloud di Dorella. Railway resta sul piano Hobby e l'invio delle email passa dal servizio esterno **Brevo** (azienda francese, dati in UE, gratis fino a 300 email al giorno), con il dominio `tomellini.com` verificato. Se la casella rifiuta la password, i controlli si fermano. Nessuna colonna nuova. Vedi 4.4.
34. (01/01/2027, Mattia) Ogni email inviata dal CRM porta la firma aziendale di Tomellini Corporation con il logo sotto il nome dell'azienda. Nessuna colonna nuova. Vedi 4.4.
35. (01/01/2027, Mattia) Le email automatiche si segnano, perché le schede nascono anche dalle email (specifica 01 §5.8). Nessuna colonna nuova. Vedi 4.4.

## 9. Domande aperte

Nessuna.
