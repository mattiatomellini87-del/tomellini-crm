# Modulo Anagrafiche — Specifica

> Stato: APPROVATA (03/12/2026)
> Schema Postgres: `anagrafiche`
> Dipende da: `core`

## 1. Scopo

Archivio di tutti i soggetti con cui l'azienda ha rapporti e storico in ordine cronologico di ogni contatto avuto con loro (telefonate, WhatsApp, email, note).

## 2. Sottosezioni

1. Soggetti (aziende e privati)
2. Referenti (persone di contatto di un'azienda)
3. Indirizzi e sedi
4. Recapiti (telefoni ed email, usati anche per riconoscere chi chiama o scrive)
5. Storico contatti (timeline)
6. Appuntamenti (salvati nel calendario di `core`)
7. Documenti del soggetto

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.

### anagrafiche.soggetti — prefisso `ana_sog_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_sog_id` | uuid | chiave primaria |
| `ana_sog_tipo` | testo | azienda / privato |
| `ana_sog_ruoli` | testo[] | cliente, potenziale, fornitore, progettista, altro |
| `ana_sog_ragione_sociale` | testo | per le aziende |
| `ana_sog_nome` | testo | per i privati |
| `ana_sog_cognome` | testo | per i privati |
| `ana_sog_partita_iva` | testo | |
| `ana_sog_codice_fiscale` | testo | |
| `ana_sog_codice_sdi` | testo | |
| `ana_sog_pec` | testo | |
| `ana_sog_age_age_id` | uuid | agente (modulo Agenti), facoltativo, senza foreign key |
| `ana_sog_stato` | testo | attivo / archiviato |
| `ana_sog_note` | testo | |
| `ana_sog_stato_validazione` | testo | da_verificare / verificato / duplicato_rilevato / richiede_revisione (vedi sezione 11-bis) |
| `ana_sog_validazione_nota` | testo | motivo breve dell'ultimo stato |
| `ana_sog_validato_il` | timestamptz | momento dell'ultima valutazione |
| `ana_sog_duplicato_ana_sog_id` | uuid | scheda di cui questo soggetto è doppione (solo con stato duplicato_rilevato) |
| `ana_sog_messaggi_consenso_il` | timestamptz | quando il privato ha dato il consenso ai messaggi automatici (sezione 5.9) |
| `ana_sog_messaggi_stop_il` | timestamptz | quando ha chiesto di non ricevere altri messaggi automatici (sezione 5.9) |

**Dati per tipo di soggetto** (decisione del 03/12/2026). La scheda mostra i campi giusti per il tipo, ma **nessun dato è obbligatorio**: si può salvare un soggetto anche incompleto.
- **Azienda:** ragione sociale, partita IVA, PEC (`ana_sog_pec`), codice SDI, indirizzo di tipo "sede legale". Le persone che lavorano nell'azienda sono i **referenti** (nome, cognome, email, cellulare).
- **Privato:** nome, cognome, codice fiscale, indirizzo di tipo "residenza", email e cellulare (nella tabella recapiti).

### anagrafiche.referenti — prefisso `ana_ref_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_ref_id` | uuid | chiave primaria |
| `ana_ref_ana_sog_id` | uuid | soggetto di appartenenza |
| `ana_ref_nome` | testo | |
| `ana_ref_cognome` | testo | |
| `ana_ref_ruolo` | testo | titolare, tecnico, amministrazione… |
| `ana_ref_note` | testo | |

Email e cellulare del referente stanno nella tabella `recapiti`, collegati con `ana_rec_ana_ref_id`: così servono anche a riconoscere chi chiama o scrive.

### anagrafiche.indirizzi — prefisso `ana_ind_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_ind_id` | uuid | chiave primaria |
| `ana_ind_ana_sog_id` | uuid | soggetto |
| `ana_ind_tipo` | testo | sede legale, sede operativa, residenza, altro |
| `ana_ind_via` | testo | |
| `ana_ind_cap` | testo | |
| `ana_ind_comune` | testo | |
| `ana_ind_provincia` | testo | |
| `ana_ind_nazione` | testo | |
| `ana_ind_lat` | numerico | |
| `ana_ind_lng` | numerico | |
| `ana_ind_posizione_origine` | testo | automatica / manuale (aggiunta il 26/12/2026, sezione 5.7) |
| `ana_ind_posizione_cercata_il` | timestamptz | ultima ricerca automatica del punto, riuscita o no (aggiunta il 26/12/2026) |

### anagrafiche.recapiti — prefisso `ana_rec_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_rec_id` | uuid | chiave primaria |
| `ana_rec_ana_sog_id` | uuid | soggetto |
| `ana_rec_ana_ref_id` | uuid | referente, facoltativo |
| `ana_rec_tipo` | testo | telefono, cellulare, email (la PEC sta solo in `ana_sog_pec`) |
| `ana_rec_valore` | testo | telefoni in formato E.164 |
| `ana_rec_whatsapp` | booleano | |
| `ana_rec_principale` | booleano | |

### anagrafiche.contatti (la timeline) — prefisso `ana_con_`
| Colonna | Tipo | Note |
|---|---|---|
| `ana_con_id` | uuid | chiave primaria |
| `ana_con_ana_sog_id` | uuid | soggetto (vuoto se "da abbinare") |
| `ana_con_ana_ref_id` | uuid | referente, facoltativo |
| `ana_con_cor_ute_id` | uuid | operatore |
| `ana_con_canale` | testo | telefono / whatsapp / email / nota / cantiere (sezione 5.6) |
| `ana_con_direzione` | testo | entrata / uscita |
| `ana_con_data_ora` | timestamptz | momento reale dell'evento: la timeline si ordina su questo |
| `ana_con_oggetto` | testo | |
| `ana_con_testo` | testo | |
| `ana_con_durata_sec` | intero | solo telefonate |
| `ana_con_esito` | testo | es. "appuntamento fissato", "persa" (chiamata in entrata senza risposta), "email automatica" |
| `ana_con_id_esterno` | testo | id nel sistema di origine: evita doppioni |
| `ana_con_mittente` | testo | numero (E.164) o email di provenienza: serve per la coda "da abbinare" |
| `ana_con_cor_cal_id` | uuid | appuntamento creato nel calendario, se c'è |
| `ana_con_nome_mittente` | testo | nome con cui si presenta chi ha scritto, es. profilo WhatsApp (aggiunta il 26/12/2026) |
| `ana_con_suggerito_ana_sog_id` | uuid | scheda che sembra la stessa persona, da confermare in "da abbinare" (aggiunta il 26/12/2026) |

Indice unico su `ana_con_canale` + `ana_con_id_esterno`: lo stesso messaggio o la stessa chiamata non si registra due volte.

### anagrafiche.contatti_documenti — prefisso `ana_cdo_`
Collega un contatto ai suoi allegati (un contatto può averne molti).
| Colonna | Tipo | Note |
|---|---|---|
| `ana_cdo_id` | uuid | chiave primaria |
| `ana_cdo_ana_con_id` | uuid | contatto |
| `ana_cdo_cor_doc_id` | uuid | documento in core |
| `ana_cdo_provenienza` | testo | da dove arriva il file, es. "Cantiere C-2026/004 · prima" (aggiunta il 26/12/2026) |

## 4. Schermate

Disposizione a colonne come un programma di messaggistica (approvata il 23/12/2026, decisione 13). Da sinistra a destra:

1. **Viste**, con il numero di elementi: Tutte, Da rispondere, Da inviare, Da abbinare; WhatsApp, Email, Telefonate, Note; tutti i contatti, Clienti, Potenziali, Fornitori, Progettisti, Archiviati.
2. **Elenco delle conversazioni**: un elemento per soggetto con il suo ultimo contatto; in cima chi ha scritto o chiamato per ultimo. La ricerca trova anche i soggetti senza contatti.
3. **Conversazione**: tutte le comunicazioni del soggetto in ordine cronologico, **la più recente in basso**. Il cliente a sinistra, noi a destra, le note in giallo al centro, con icona del canale e allegati scaricabili; le foto si vedono in piccolo. Un clic apre PDF e foto in una nuova scheda, qui e nel riquadro Documenti, con ⤓ per scaricarli; gli altri file si scaricano. "Filtri" contiene canale, direzione, operatore, periodo e il pulsante per invertire l'ordine. Sotto si scrive una nota o si registra una telefonata.
4. **Scheda del soggetto**: recapiti, referenti, indirizzi, dati, foto e video (sezione 5.6), documenti, validazione. In alto Modifica, Aggiungi (recapito, indirizzo, referente, file), Validazione, Archivia. Ogni riga modificabile ha la matita ✎; nei riquadri vuoti la matita apre l'inserimento. Niente matita su foto e documenti, né per chi ha la sola lettura.

- Le viste dei contatti mostrano al posto delle colonne 2, 3 e 4 una **tabella**: nome, ruoli, telefono, email, comune, ultimo contatto, validazione. Un clic apre la conversazione.
- **Da rispondere** (pallino rosso): l'ultimo contatto, escluse le note, è un messaggio in entrata o una chiamata persa in entrata. Si calcola dai contatti, non si salva. Una telefonata con risposta non conta.
- **Da inviare** (31/12/2026): i messaggi preparati dal CRM, da correggere e inviare a mano. Sono di Agenti IA (spec 08 §4.6) e di Preventivi (spec 04 §4.10); elenco e numero arrivano da `App.tsx`. Non c'è per il ruolo Cantiere.
- **Da abbinare**: i contatti sconosciuti sono raggruppati per mittente e si aprono come una conversazione, con il pulsante "Abbina". Accanto al numero c'è il nome del profilo WhatsApp; se la persona potrebbe essere già in anagrafica si vede la scheda suggerita, con "Sì, abbina".
- Un soggetto archiviato non compare nelle conversazioni, ma ritorna se scrive o chiama dopo l'archiviazione.
- Tasti in alto e niente scorrimento della pagina su un monitor 1920 × 1080 (specifica 09 §4.5): scorrono solo le colonne. Sotto i 1200 px si vede una colonna alla volta.
- Importazione e vista ridotta del ruolo Cantiere (sezione 10) restano pagine a parte.
- Sotto la conversazione si risponde anche su WhatsApp (sezione 5.2).

## 5. Canali

### 5.1 Telefonate
- Si registrano le chiamate **in entrata** e **in uscita**, comprese le chiamate **perse in entrata**, con esito "persa".
- Dati: numero, direzione, data e ora, durata, operatore.
- Fonte: centralino VoIP Yeastar serie S con app Linkus, tramite API o webhook (modulo Integrazioni). In mancanza, inserimento manuale.
- Il soggetto si riconosce dal numero di telefono. Se il numero non è in anagrafica, la chiamata va nella coda "da abbinare".
- **Appuntamento:** se nella telefonata si fissa un appuntamento, l'operatore sceglie l'esito "appuntamento fissato" e compila data, ora, luogo e partecipanti. Il sistema crea l'evento nel calendario, collegato al soggetto e alla telefonata.

### 5.2 WhatsApp
- Si salvano i messaggi in entrata e in uscita e le foto (le foto vanno in `core.documenti`).
- Fonte: **un solo numero aziendale** su WhatsApp Business Platform, l'API ufficiale di Meta, tramite il modulo Integrazioni.
- Il soggetto si riconosce dal numero; i numeri sconosciuti vanno nella coda "da abbinare".
- **Rispondere dal CRM** (23/12/2026): sotto la conversazione, anche di un numero non abbinato, la voce **WhatsApp** permette di scrivere al cliente. **Invia lo preme sempre una persona** (Amministratore, Ufficio, Agente).
  - Si risponde con un testo libero solo entro **24 ore** dall'ultimo messaggio del cliente (regola di Meta). La casella mostra fino a quando; dopo si spegne e consiglia di telefonare o di scrivere dall'app.
  - Il messaggio va al numero che ha scritto per ultimo; se hanno scritto più numeri si sceglie.
  - La bozza la prepara Agenti IA (specifica 08 §4.4). Le parti da completare sono tra parentesi quadre: finché ce n'è una non si invia, nemmeno tramite le API.
  - Si può allegare un file. Un doppio clic non invia due volte.
  - Il messaggio parte tramite `core.messaggi`; lo registra nella conversazione Integrazioni, con il nome di chi l'ha inviato. I messaggi in attesa o non riusciti si vedono sopra la casella, con "Riprova".

### 5.3 Email
- Si salvano le email in entrata e in uscita con i loro allegati.
- Fonte: posta Aruba via IMAP/SMTP, **solo la casella condivisa** aziendale, tramite il modulo Integrazioni.
- Il soggetto si riconosce dall'indirizzo email del mittente o del destinatario.
- **File DWG e DXF:** vengono convertiti automaticamente in PDF. Nella scheda si vede il PDF e si può scaricare il file originale.
- Il programma di conversione e le relative licenze si scelgono nella specifica di Integrazioni.
- Se la conversione non riesce, l'allegato viene segnato come "conversione non riuscita" e l'originale resta scaricabile.

### 5.4 Note manuali
- L'operatore può aggiungere note libere alla timeline.

### 5.5 Appuntamenti
- Gli appuntamenti si salvano nel calendario di `core`, consultabile da ogni utente con il suo link .ics personale.

### 5.6 Cantieri, foto e video (26/12/2026)
Richiesta di Mattia: vedere nella scheda del cliente l'apertura dei cantieri e tutte le sue foto. Anagrafiche non legge Cantieri: ascolta i suoi eventi, che portano tutti i dati.
- **Cantiere aperto / Cantiere chiuso:** dagli eventi `cantieri.cantiere_aperto` e `cantieri.cantiere_chiuso` nasce una voce della conversazione con canale `cantiere`, la data, il codice, il nome e l'indirizzo del cantiere, e un clic che apre il cantiere. Se il cantiere non ha cliente non succede nulla. Lo stesso evento ricevuto due volte non crea doppioni. Le voci di cantiere non si inseriscono a mano.
- **Foto e video:** l'evento `cantieri.foto_salvata` (foto di "Foto e video" e del diario di cantiere, anche video) collega lo stesso file di `core.documenti` alla scheda del cliente, **senza copie**, con la provenienza (es. "Cantiere C-2026/004 · prima"). Le foto di uno stesso cantiere stanno in un'unica voce della conversazione, "Foto del cantiere C-…".
- Nella scheda, **Foto e video** mostra tutte le foto e i video del cliente, una volta sola, con la provenienza: "Scheda cliente", "WhatsApp", "Email" o il cantiere. Foto e video si riconoscono dall'estensione del file.
- **Uso interno:** il cliente non le vede mai (né PDF, né email, né WhatsApp, né link). Le vedono Amministratore, Ufficio e Agente; il ruolo Cantiere come da sezione 10.
- **Clienti con coordinate:** l'elenco degli indirizzi con latitudine e longitudine dei soggetti attivi, per proporre sul telefono il cliente vicino a dove si scatta. Solo Ufficio e Amministratore.

### 5.7 Posizione degli indirizzi sulla mappa (26/12/2026)
Scelta di Mattia: Geoapify, tramite `core.mappe` (implementata da Integrazioni). Il servizio resta spento finché Geoapify non conferma che le coordinate si possono salvare.
- Quando si salva o si cambia un indirizzo, il CRM ne cerca il punto **in sottofondo**, senza far aspettare. Al servizio vanno **solo via, CAP, comune, provincia e nazione**, mai nome o altri dati.
- Il punto si salva solo se il servizio trova il **numero civico**. Se trova solo la via o il comune, non si salva niente e la ricerca non si ripete per 30 giorni.
- Un punto messo a mano non viene **mai** sostituito. Se cambia l'indirizzo, il punto vecchio si toglie e si cerca di nuovo; se l'indirizzo non cambia, il punto resta.
- **Di notte** (02:30) si cercano pochi indirizzi alla volta tra quelli senza punto.
- Se il servizio non risponde o è spento, il CRM funziona come prima.
- Nella scheda, sotto l'indirizzo: "Posizione trovata", "Posizione inserita a mano" o "Posizione non trovata"; con un punto automatico compare la scritta "Powered by Geoapify · © OpenStreetMap".

### 5.8 Contatti automatici (26/12/2026)
Chi scrive su WhatsApp o per email (dal 01/01/2027) si inserisce da solo in anagrafica. I messaggi li legge l'agente "Contatti automatici" (specifica 08 §4.5); qui stanno il controllo di chi c'è già e la scrittura.

| Caso | Cosa succede |
|---|---|
| Il numero è già in anagrafica | nessuna scheda nuova; si aggiungono solo il nome o l'email che mancano |
| Numero nuovo, nome trovato, nessuna scheda simile | si crea la scheda con nome, recapito da cui scrive ed eventuale email o telefono, e tutti i messaggi di quel mittente passano lì |
| Mittente nuovo, ma email, telefono, dominio email dell'azienda o nome (uguale o simile, anche di un referente) già presenti | non si crea e non si collega: resta in "da abbinare" con la scheda suggerita |
| Nome poco sicuro o incompleto | resta in "da abbinare" con una **scheda proposta** già compilata: Crea scheda, Correggi o No |
| Nessun nome | resta in "da abbinare"; si riprova al messaggio successivo |
| Email da un'azienda già in anagrafica (01/01/2027), riconosciuta dal dominio: è quello di un'altra sua email o è uguale al suo nome, es. marco.rossi@ferramentaveneta.com e Ferramenta Veneta | nessuna scheda nuova: chi scrive diventa un suo **referente**, con email e telefono. Senza nome (info@) l'email va all'azienda. Con più aziende possibili resta il suggerimento |

- Per creare la scheda servono **nome e cognome**, oppure la **ditta**. Con la ditta nasce un'azienda, e la persona è un suo referente.
- **Ruolo** (01/01/2027): potenziale, fornitore, progettista o altro, scelto dall'agente sopra l'80%. Se non è sicuro resta **potenziale** per chi scrive su WhatsApp e vuoto per chi scrive per email.
- **Cliente** lo mette solo il CRM quando nasce una commessa (`commesse.commessa_creata`): aggiunge Cliente e toglie Potenziale, gli altri ruoli restano.
- Le schede già presenti **senza ruolo** lo ricevono una volta sola dall'agente, di notte; un ruolo già scelto non si cambia mai.
- L'autore è l'utente tecnico "Agente IA" e tutto va nell'audit.
- Mai partita IVA, codice fiscale, SDI, PEC o note; mai un valore già scritto.
- Le email automatiche (newsletter, avvisi, "noreply") si registrano con esito "email automatica" e non creano schede. Le telefonate restano fuori.

### 5.9 Messaggi automatici ai privati (31/12/2026)
Per il tunnel di vendita ai privati (specifica 04): Anagrafiche registra solo il consenso e lo stop; i messaggi li manda Preventivi.

- **Solo clienti privati:** tipo Privato, senza partita IVA né ragione sociale. Per gli altri il consenso non si può segnare; lo stop sì.
- `imposta_messaggi(soggetto_id, consenso, stop, utente)`: `True` segna data e ora attuali, `False` toglie, `None` lascia com'è. Ogni modifica va nell'audit e pubblica `soggetto_modificato`.
- `ha_scritto_dal(soggetto_id, dal)`: vero se il soggetto ha scritto su WhatsApp o per email (contatti in entrata) da `dal` in poi. Telefonate e note non contano.
- Nella scheda del privato, riquadro **Messaggi automatici** con due caselle: "Ha dato il consenso" e "Non vuole altri messaggi", con la data.

### 5.10 Scrivi al cliente (01/01/2027)
Nella conversazione c'è sempre la voce **Scrivi**, accanto a Nota e Telefonata, anche se il cliente non ha mai scritto. Si sceglie Email o WhatsApp e il destinatario tra i recapiti del soggetto e dei referenti (per l'email anche la PEC). Invia sempre una persona; il ruolo Cantiere non la vede.

- **Email:** parte dal CRM tramite `core.messaggi` (Integrazioni), con allegato facoltativo; resta nella conversazione da sola. Solo verso un'email del soggetto; senza oggetto si usa "Tomellini Corporation".
- **WhatsApp entro 24 ore** dall'ultimo messaggio del cliente su quel numero: parte dal CRM, come le risposte della sezione 5.2.
- **WhatsApp negli altri casi:** Meta non permette testi liberi. Si apre l'app WhatsApp con il testo pronto; dopo l'invio, "L'ho inviato" lo salva nella conversazione (WhatsApp in uscita, esito "inviato dall'app WhatsApp"). Solo verso un telefono del soggetto; la stessa chiave non lo salva due volte.

## 6. Documenti

- Tutti gli allegati vengono salvati sul volume Railway tramite `core.documenti` (vedi CLAUDE.md, sezione 6).
- I file non vengono mai sovrascritti né cancellati fisicamente.

## 7. Cosa NON fa questo modulo

- Non si collega direttamente a WhatsApp, alla posta o al centralino: riceve i dati già pronti dal modulo Integrazioni tramite `anagrafiche.service.registra_contatto(...)`.
- Non converte file: chiede la conversione a `core.documenti`, che la affida a Integrazioni.
- Non gestisce il calendario: crea gli eventi tramite `core.calendario`.

## 8. Funzioni pubbliche (service.py)

- `trova_soggetto_da_telefono(numero)`
- `trova_soggetto_da_email(indirizzo)`
- `registra_contatto(dati)` — idempotente su `ana_con_id_esterno`
- `get_soggetto(id)`, `cerca_soggetti(filtri)`, `conversazioni(filtri)`, `conteggi_viste()`, `finestre_whatsapp(soggetto_id o numero)`, `prepara_risposta(...)`, `invia_risposta(...)`
- `cerca_possibili_duplicati(soggetto_id)`, `compila_campi_vuoti(soggetto_id, campi, autore)`, `imposta_stato_validazione(soggetto_id, stato, nota, autore)` (sezione 11-bis)
- `cerca_schede_esistenti(dati)`, `inserisci_mittente(contatto_id, dati, autore)` (sezione 5.8)
- `imposta_messaggi(soggetto_id, consenso, stop, utente)`, `ha_scritto_dal(soggetto_id, dal)` (sezione 5.9)
- `prepara_email(dati, utente, file)`, `registra_whatsapp_da_app(soggetto_id, dati, utente)` (sezione 5.10)

## 9. Eventi pubblicati

- `anagrafiche.soggetto_creato`
- `anagrafiche.soggetto_modificato` — con l'elenco dei campi cambiati
- `anagrafiche.email_modificata` — email aggiunta o cambiata nei recapiti
- `anagrafiche.telefono_modificato` — telefono fisso o cellulare aggiunto o cambiato nei recapiti (aggiunto il 25/12/2026)
- `anagrafiche.soggetto_verificato` — lo stato di validazione diventa "verificato"
- `anagrafiche.contatto_registrato`
- `anagrafiche.appuntamento_fissato`

Eventi ascoltati (26/12/2026): `cantieri.cantiere_aperto`, `cantieri.cantiere_chiuso`, `cantieri.foto_salvata` (sezione 5.6).

## 10. Permessi

- Amministratore, Ufficio, Agente e Cantiere vedono tutti i soggetti (gli agenti non sono limitati ai propri clienti).
- Il ruolo Cantiere vede una scheda ridotta (decisione del 18/12/2026, aggiornata il 26/12/2026): nome e cognome o ragione sociale, numeri di telefono fissi e cellulari, referenti (nome, cognome, ruolo e i loro numeri di telefono) e le foto del soggetto, cioè le immagini caricate nella scheda o arrivate come allegati della timeline (WhatsApp compreso). Dal 26/12/2026 non vede gli indirizzi del cliente: vede solo l'indirizzo del cantiere, nel modulo Cantieri. Non vede email, PEC, partita IVA, codice fiscale, codice SDI, note, agente, stato di validazione, timeline, contatti da abbinare, possibili duplicati e documenti che non sono immagini.

## 11. Importazione da Excel

- Import iniziale dei soggetti esistenti da un file Excel.
- Controllo dei doppioni su partita IVA, codice fiscale, email e telefono (in E.164). Le righe dubbie finiscono in una lista da controllare a mano.
- I dati mancanti non bloccano l'import (nessun dato è obbligatorio).
- Nei test si usa solo un file di esempio, senza dati reali di clienti.

## 11-bis. Validazione dei dati

Richiesta dal modulo Agenti IA (agente "Data Quality", specifica 08), approvata il 03/12/2026.

- Ogni soggetto ha uno **stato di validazione**: `da_verificare` (valore iniziale, anche per l'import), `verificato`, `duplicato_rilevato`, `richiede_revisione`.
- `cerca_possibili_duplicati`: cerca altri soggetti con stessa partita IVA, stesso codice fiscale, stesso dominio email (esclusi i domini generici come gmail, libero, hotmail e quelli PEC) o ragione sociale/nome simile. La somiglianza si calcola nel programma, senza estensioni del database.
- Dal 25/12/2026 `cerca_possibili_duplicati` controlla anche lo **stesso telefono** (fisso o cellulare) e la **stessa email** esatta, compresi i domini generici. Sono solo doppioni possibili, da valutare: il loro punteggio resta sotto quello di partita IVA e codice fiscale, che restano gli unici segnali sicuri.
- `compila_campi_vuoti`: scrive solo nei campi vuoti (ragione sociale, nome, cognome, partita IVA, codice fiscale, codice SDI, PEC), mai nelle note; ogni scrittura va nell'audit con l'autore.
- `imposta_stato_validazione`: l'operatore può sempre impostare lo stato a mano. Con `duplicato_rilevato` si indica la scheda originale; con gli altri stati il collegamento si svuota.
- Se cambiano partita IVA, codice fiscale o ragione sociale, lo stato torna `da_verificare`.
- L'IA propone e non scrive: scrive solo con certezza superiore all'80% (regola del modulo Agenti IA; unica eccezione i contatti automatici, sezione 5.8). Niente codice ATECO né settore.

## 12. Decisioni prese (03/12/2026)

1. Timeline: dal più recente in basso, come in una chat, con pulsante per invertire l'ordine (aggiornato il 23/12/2026; prima era in alto).
2. Telefonate: centralino Yeastar serie S (app Linkus); si registrano anche le chiamate perse in entrata, con esito "persa".
3. Calendario: nel CRM, con link .ics personale per ogni utente (aggiornato il 04/12/2026).
4. WhatsApp: un solo numero aziendale su WhatsApp Business Platform.
5. Email: posta Aruba via IMAP/SMTP, solo la casella condivisa (aggiornato il 04/12/2026).
6. DWG/DXF: programma di conversione e licenze si decidono nella specifica di Integrazioni.
7. Permessi: tutti i ruoli vedono tutti i soggetti; il ruolo Cantiere solo nella scheda ridotta della sezione 10 (aggiornato il 18/12/2026).
8. Dati esistenti: import da Excel.
9. Dati per tipo: azienda (ragione sociale, partita IVA, PEC, sede legale, referenti con nome, cognome, email, cellulare); privato (nome, cognome, codice fiscale, residenza, email, cellulare). Nessun dato è obbligatorio.
10. Correzioni allo schema: nuova colonna `ana_con_mittente`; indice unico su canale + id esterno; PEC solo in `ana_sog_pec`; tipo di indirizzo "residenza".
11. Validazione dei dati per l'agente Data Quality (sezione 11-bis): 4 nuove colonne su `soggetti`, 3 funzioni, eventi `email_modificata` e `soggetto_verificato`.
12. (23/12/2026) Schermate compatte con tutti i pulsanti in alto (sezione 4): approvate da Mattia sulle anteprime. Dati, permessi e database non cambiano.
13. (23/12/2026) Disposizione delle schermate come Superchat (sezione 4): viste, conversazioni, conversazione, scheda. Approvata da Mattia sulle anteprime. Nessuna modifica al database. Sostituisce la disposizione della decisione 12.
14. (23/12/2026) Risposte WhatsApp dal CRM con bozza dell'IA e invio sempre di una persona (sezione 5.2), approvate da Mattia. Nessuna modifica al database. Le email restano fuori finché la posta non è collegata.
15. (23/12/2026) Un clic su PDF e foto li apre in una nuova scheda invece di scaricarli (sezione 4). Scelta di Mattia.
16. (26/12/2026) Cantiere aperto/chiuso e foto e video di cantiere nella scheda del cliente, dagli eventi di Cantieri (sezione 5.6); elenco dei clienti con coordinate per l'ufficio. Nuova colonna `ana_cdo_provenienza`, nuovo canale `cantiere`. Richiesta e ok di Mattia.
17. (26/12/2026) Il ruolo Cantiere non vede più gli indirizzi del cliente, solo quello del cantiere in Cantieri (sezione 10). Scelta di Mattia.
18. (26/12/2026) Posizione automatica degli indirizzi con Geoapify tramite `core.mappe` (sezione 5.7): nuove colonne `ana_ind_posizione_origine` e `ana_ind_posizione_cercata_il`. Scelta e ok di Mattia.
19. (26/12/2026) Contatti automatici da WhatsApp (sezione 5.8), con controllo di chi è già in anagrafica: approvati da Mattia. Due colonne nuove su `contatti`.
20. (29/12/2026) Matita ✎ su tutti i campi modificabili della scheda, anche nei riquadri vuoti (sezione 4). Richiesta e ok di Mattia sulla bozza.
21. (31/12/2026) Consenso e stop ai messaggi automatici, solo per i privati (sezione 5.9): colonne `ana_sog_messaggi_consenso_il` e `ana_sog_messaggi_stop_il`. Tappa 1 del tunnel di vendita, ok di Mattia ("Procedi con tutto e pubblica").
22. (01/01/2027) Voce "Scrivi al cliente" nella conversazione (sezione 5.10): email dal CRM, WhatsApp dal CRM entro 24 ore e dall'app negli altri casi. Nessuna modifica al database. Richiesta e ok di Mattia.
22. (31/12/2026) "Da inviare" sta tra le viste di Anagrafiche e non più nel menu (sezione 4). Idea e ok di Mattia.
23. (01/01/2027) Le schede nascono anche dalle email e il ruolo lo sceglie il CRM, per le schede nuove e per quelle già presenti senza ruolo (sezione 5.8). Chi scrive dal dominio di un'azienda già presente diventa un suo referente. Ok di Mattia ("Sì, nuove e già presenti"; referenti: "tu lo butti dentro"). Nessuna modifica al database.
24. (02/01/2027) Le schede dubbie si propongono già compilate e le conferma una persona (sezione 5.8); con una scheda simile si può scegliere "No, è una persona nuova". Scelta di Mattia ("Solo quelle dubbie", "Ok, procedi"). Nessuna modifica al database.

## 13. Domande aperte

Nessuna.
