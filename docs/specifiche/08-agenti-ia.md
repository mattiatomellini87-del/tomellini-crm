# Modulo Agenti IA — Specifica

> Stato: APPROVATA (04/12/2026)
> Codice modulo: `aia` · Schema Postgres: `agenti_ia`
> Regole del modulo: `backend/app/modules/agenti_ia/CLAUDE.md`
> Dipende da: `core` e i `service` pubblici degli altri moduli. Nessun modulo lo importa.

## 1. Scopo

Raccoglie gli agenti di intelligenza artificiale del CRM. Ogni agente lavora su un modulo ascoltando i suoi eventi e chiamando le sue funzioni pubbliche.
Questo modulo è distinto da 02 Agenti, che riguarda gli agenti commerciali (zone, clienti, provvigioni).

Agenti previsti: **Data Quality** sulle Anagrafiche (§4.1) **Controllo economico** delle Commesse (§4.2), **Tecnico** del Configuratore (§4.3) **Bozza di risposta** ai clienti (§4.4), **Contatti automatici** (§4.5) e **Prima risposta** ai privati (§4.6). Gli altri agenti si aggiungono come nuove sezioni di questa specifica (§4.2, §4.3…).

## 2. Sottosezioni

1. Motore comune degli agenti: esecuzioni, log, proposte di modifica, duplicati
2. Agente Data Quality Anagrafiche
3. Agente Controllo economico Commesse
4. Agente Tecnico Configuratore
5. Schermata delle proposte da confermare
6. Agente Bozza di risposta
7. Agente Contatti automatici
8. Agente Prima risposta ai clienti privati

## 3. Dati

Nomi delle colonne secondo CLAUDE.md, sezione 5-bis. Ogni tabella ha anche le 4 colonne standard (`_creato_il`, `_modificato_il`, `_creato_da`, `_modificato_da`) con il proprio prefisso.
Le tabelle `esecuzioni`, `modifiche` e `duplicati` sono comuni a tutti gli agenti: ogni riga dice quale agente l'ha prodotta. `analisi_economiche` serve all'agente di controllo economico.

### agenti_ia.esecuzioni — prefisso `aia_ese_`
Un lavoro di un agente su una scheda.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_ese_id` | uuid | chiave primaria |
| `aia_ese_agente` | testo | es. `data_quality_anagrafiche` |
| `aia_ese_modulo` | testo | modulo della scheda (es. `anagrafiche`) |
| `aia_ese_riferimento_id` | uuid | scheda controllata (es. soggetto), senza foreign key |
| `aia_ese_cor_eve_id` | uuid | evento che ha avviato il lavoro (foreign key verso `core`) |
| `aia_ese_stato` | testo | in_corso / completata / errore |
| `aia_ese_esito` | testo | verificato / duplicato_rilevato / richiede_revisione |
| `aia_ese_ingresso` | jsonb | dati ricevuti |
| `aia_ese_uscita` | jsonb | risposta JSON a schema fisso |
| `aia_ese_log` | testo | riepilogo leggibile di cosa ha fatto l'agente e perché |
| `aia_ese_modello` | testo | modello IA usato, vuoto se non usato |
| `aia_ese_costo` | numerico | costo stimato in euro |
| `aia_ese_durata_ms` | intero | |
| `aia_ese_errore` | testo | ultimo errore, se c'è |

### agenti_ia.modifiche — prefisso `aia_mod_`
Ogni campo che un agente ha cambiato o propone di cambiare.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_mod_id` | uuid | chiave primaria |
| `aia_mod_aia_ese_id` | uuid | esecuzione |
| `aia_mod_campo` | testo | nome della colonna di destinazione (es. `ana_sog_partita_iva`) |
| `aia_mod_valore_prima` | testo | |
| `aia_mod_valore_nuovo` | testo | |
| `aia_mod_fonte` | testo | calcolo / vies / ia |
| `aia_mod_certezza` | intero | 0-100, solo per fonte `ia` |
| `aia_mod_stato` | testo | applicata / da_confermare / confermata / rifiutata |
| `aia_mod_deciso_da` | uuid | **DEPRECATA (05/12/2026)**: sostituita da `aia_mod_decisore_cor_ute_id`, dati copiati; resta nel database e non si scrive più |
| `aia_mod_decisore_cor_ute_id` | uuid | utente che ha confermato o rifiutato (`core.utenti`) |
| `aia_mod_deciso_il` | timestamptz | |

### agenti_ia.duplicati — prefisso `aia_dup_`
Possibili doppioni trovati.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_dup_id` | uuid | chiave primaria |
| `aia_dup_aia_ese_id` | uuid | esecuzione |
| `aia_dup_riferimento_id` | uuid | scheda controllata |
| `aia_dup_simile_riferimento_id` | uuid | scheda simile |
| `aia_dup_motivo` | testo | stessa P.IVA, stesso CF, stesso dominio email, ragione sociale simile |
| `aia_dup_punteggio` | intero | 0-100 |
| `aia_dup_certo` | booleano | vero per stessa P.IVA o stesso CF |
| `aia_dup_stato` | testo | da_valutare / confermato / escluso |
| `aia_dup_deciso_da` | uuid | **DEPRECATA (05/12/2026)**: sostituita da `aia_dup_decisore_cor_ute_id`, dati copiati; resta nel database e non si scrive più |
| `aia_dup_decisore_cor_ute_id` | uuid | utente che ha confermato o escluso il doppione (`core.utenti`) |

### agenti_ia.analisi_economiche — prefisso `aia_ane_`
Stima economica di un preventivo o di una commessa, e confronto con i costi reali alla chiusura. Un ricalcolo non cancella l'analisi precedente: la segna `superata`.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_ane_id` | uuid | chiave primaria |
| `aia_ane_aia_ese_id` | uuid | esecuzione |
| `aia_ane_tipo` | testo | preventivo / commessa / chiusura |
| `aia_ane_pre_ver_id` | uuid | versione del preventivo analizzata (Preventivi), senza foreign key |
| `aia_ane_com_com_id` | uuid | commessa (Commesse), vuota per l'analisi di un preventivo non ancora firmato, senza foreign key |
| `aia_ane_ricavo` | numerico(12,2) | imponibile |
| `aia_ane_materia_prima` | numerico(12,2) | |
| `aia_ane_ore_officina` | numerico(10,2) | |
| `aia_ane_ore_cantiere` | numerico(10,2) | |
| `aia_ane_costo_diretto` | numerico(12,2) | |
| `aia_ane_costi_generali` | numerico(12,2) | |
| `aia_ane_costo_totale` | numerico(12,2) | |
| `aia_ane_utile_target` | numerico(12,2) | |
| `aia_ane_utile_stimato` | numerico(12,2) | per il tipo `chiusura`: utile reale |
| `aia_ane_livello_rischio` | testo | basso / medio / alto / da_verificare |
| `aia_ane_voce_critica` | testo | materia_prima / ore_officina / ore_cantiere, se c'è |
| `aia_ane_parametri` | jsonb | tariffe e percentuali usate nel calcolo |
| `aia_ane_prodotti` | jsonb | scomposizione per prodotto, con fonte e certezza di ogni stima |
| `aia_ane_scostamenti` | jsonb | solo per `chiusura`: stima contro costi reali, per voce |
| `aia_ane_stato` | testo | attuale / superata |

### agenti_ia.tempi_riferimento — prefisso `aia_tem_`
Tempi tipici di officina e di cantiere per tipo di prodotto, usati dall'agente di controllo economico. Valori iniziali ricercati da Claude su prezzari regionali e fonti pubbliche; modificabili dall'Amministratore; corretti nel tempo con i costi reali delle commesse chiuse. Una riga non si cancella: si archivia.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_tem_id` | uuid | chiave primaria |
| `aia_tem_categoria` | testo | es. serramento alluminio, cancello, scala |
| `aia_tem_descrizione` | testo | cosa comprende (lavorazioni, posa) |
| `aia_tem_unita` | testo | m², m, pz… |
| `aia_tem_ore_officina` | numerico(10,2) | ore per unità |
| `aia_tem_ore_cantiere` | numerico(10,2) | ore per unità |
| `aia_tem_fonte` | testo | ricerca_iniziale / amministratore / storico |
| `aia_tem_riferimento` | testo | da dove viene il valore (es. prezzario e voce) |
| `aia_tem_campioni` | intero | commesse chiuse usate per correggere il valore |
| `aia_tem_stato` | testo | attivo / archiviato |

### agenti_ia.impostazioni — prefisso `aia_imp_`
Una riga sola. Senza riga vale tutto spento.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_imp_id` | uuid | chiave primaria |
| `aia_imp_prima_risposta_attiva` | booleano | accende la Prima risposta (§4.6), falso di base |

### agenti_ia.percorsi — prefisso `aia_per_`
La richiesta di un cliente nuovo, dal primo messaggio alla bozza di preventivo (§4.6). Una riga per numero.
| Colonna | Tipo | Note |
|---|---|---|
| `aia_per_id` | uuid | chiave primaria |
| `aia_per_numero` | testo | cellulare E.164, unico |
| `aia_per_ana_sog_id` | uuid | soggetto, vuoto finché il numero non è abbinato |
| `aia_per_passo` | testo | ultimo passo inviato: attesa / saluto / domande / misure / concluso / ufficio |
| `aia_per_motivo` | testo | perché la richiesta è passata all'ufficio |
| `aia_per_lavoro` | testo | finestre_porte / ringhiere / inferriate / scuri / altro |
| `aia_per_riassunto` | testo | cosa chiede il cliente, in poche parole |
| `aia_per_messaggi` | jsonb | testi inviati da una persona (passo, testo, data) |
| `aia_per_ultimo_ana_con_id` | uuid | ultimo messaggio del cliente già letto |
| `aia_per_prossimo_controllo_il` | timestamptz | quando leggere i messaggi arrivati |
| `aia_per_tentativi` | intero | letture non riuscite di seguito |
| `aia_per_bozza_stato` | testo | attesa_scheda / richiesta / creata / errore |
| `aia_per_bozza_errore` | testo | perché la bozza di preventivo non è riuscita |
| `aia_per_pre_pre_id` | uuid | preventivo in bozza creato |
| `aia_per_risposta_testo` | testo | risposta pronta da inviare, vuota se non ce n'è |
| `aia_per_risposta_passo` | testo | passo a cui si arriva inviandola |
| `aia_per_risposta_canale` | testo | whatsapp (email in futuro) |
| `aia_per_risposta_preparata_il` | timestamptz | |

## 4. Agenti

### 4.1 Data Quality Anagrafiche (`data_quality_anagrafiche`)

**Trigger**
- `anagrafiche.soggetto_creato`
- `anagrafiche.soggetto_modificato`, solo se tra i `campi` cambiati ci sono P.IVA, codice fiscale o ragione sociale.
- `anagrafiche.email_modificata` (cambio di un'email nei recapiti).
- `anagrafiche.telefono_modificato` (telefono o cellulare aggiunto o cambiato).
- **Ricontrollo una tantum**: dopo l'import iniziale da Excel, l'Amministratore lancia l'agente su tutte le schede, una alla volta (§5).
- **Ricontrollo notturno** (03:00): le schede messe dall'agente in `richiede_revisione` perché mancava la P.IVA o il codice fiscale (regola in vigore fino al 23/12/2026) si ricontrollano una volta. Gli stati messi a mano dall'operatore non si toccano.

**Passi**
1. **Controlli fatti dal codice** (senza IA): cifra di controllo di P.IVA e codice fiscale; formato del codice SDI (7 caratteri) e della PEC; P.IVA e CF in maiuscolo. I telefoni sono già salvati in E.164 da Anagrafiche e l'agente non tocca i recapiti. **P.IVA e codice fiscale non sono obbligatori** (decisione 22): se mancano, si annota nel log ma non è un problema; se ci sono ma non sono validi, l'esito è `richiede_revisione`.
2. **Ricerca duplicati** con `anagrafiche.service.cerca_possibili_duplicati(...)`: P.IVA, codice fiscale, stesso telefono, stessa email, dominio email, ragione sociale simile (punteggio 0..1, salvato in `aia_dup_punteggio` come 0-100). Se c'è un duplicato certo (stessa P.IVA o stesso CF): esito `duplicato_rilevato` e l'agente si ferma. Stesso telefono o stessa email danno solo un possibile doppione: l'IA non può escluderlo, lo valuta sempre l'operatore.
3. **Verifica della P.IVA su VIES** tramite `core.dati_aziendali` (implementata da Integrazioni).
4. **Modello IA solo per i casi dubbi**, tramite `core.modello_ia`: confronta i dati inseriti con quelli trovati, valuta i duplicati non certi, scrive il motivo per l'operatore. Risponde sempre in JSON a schema fisso, con una certezza (0-100) per ogni proposta.
5. **Esito**: `verificato`, `duplicato_rilevato` o `richiede_revisione`, impostato con `anagrafiche.service.imposta_stato_validazione(...)` (con `duplicato_di_id` per `duplicato_rilevato`). Autore: l'utente tecnico `core.service.utente_tecnico("agente_ia")`.

**Cosa può scrivere e cosa no**
- Codice e VIES possono compilare **solo i campi vuoti** ammessi da `anagrafiche.service.compila_campi_vuoti(...)` (ragione sociale, nome, cognome, P.IVA, codice fiscale, SDI, PEC). Tutto finisce in `core.audit`. Un valore già scritto, anche se solo in formato diverso, si corregge solo come proposta da confermare.
- **L'IA non scrive mai da sola: propone** (unica eccezione: §4.5). Una proposta compare solo se la certezza è **superiore all'80%** e resta `da_confermare` finché l'operatore non la conferma. Sotto l'80% nessuna proposta: esito `richiede_revisione` con il motivo.
- Mai inventare dati fiscali (P.IVA, codice fiscale, SDI, PEC).
- Mai sovrascrivere un valore scritto dall'operatore, mai toccare le note.

**Schema della risposta JSON del modello**
```json
{
  "esito": "verificato | duplicato_rilevato | richiede_revisione",
  "motivo": "testo breve per l'operatore",
  "proposte": [
    { "campo": "ana_sog_ragione_sociale", "valore": "...", "certezza": 92, "spiegazione": "..." }
  ],
  "duplicati": [
    { "soggetto_id": "uuid", "certezza": 85, "motivo": "..." }
  ]
}
```

### 4.2 Controllo economico Commesse (`controllo_economico_commesse`)

**Scopo**: per ogni prodotto venduto stima materia prima, ore officina e ore cantiere, calcola l'utile netto previsto e lo confronta con l'obiettivo aziendale del 20% sui costi totali. Segnala il rischio e la voce che erode il margine.

**Trigger**
- Pulsante "Controlla margine" sul preventivo, prima dell'invio al cliente (analisi di tipo `preventivo`, solo avviso: non blocca l'invio).
- `commesse.commessa_creata`: analisi di tipo `commessa` sulla versione firmata.
- Pulsante "Ricalcola" sulla commessa (es. dopo una variante): l'analisi precedente diventa `superata`.
- `commesse.commessa_chiusa`: analisi di tipo `chiusura`, confronto tra stima e costi reali.

**Chi fa cosa**
| Passo | Chi |
|---|---|
| Prodotti venduti, quantità e ricavo | codice, da `preventivi.service.get_versione` / `get_versione_firmata` |
| Materia prima, ore officina, ore cantiere di ogni prodotto | prima i dati certi (distinta del Configuratore, se esiste); poi i **tempi di riferimento** (`tempi_riferimento`) per la categoria del prodotto; **l'IA** sceglie la categoria, adatta i tempi alla descrizione e alle misure del preventivo e stima la materia prima, con una certezza 0-100 per ogni valore |
| Calcolo (`calcola_margine_commessa`) | **solo codice**, mai l'IA |
| Livello di rischio e voce critica | codice |
| Spiegazione per l'ufficio | IA |

**Calcolo** (per ogni prodotto e per la commessa intera)
- Costo diretto = Materia prima + (Ore officina × tariffa officina) + (Ore cantiere × tariffa cantiere)
- Costi generali = 10% del Costo diretto
- Costo totale = Costo diretto + Costi generali
- Utile target = 20% del Costo totale
- Utile netto stimato = Ricavo − Costo totale
- Arrotondamento al centesimo solo sul risultato finale di ogni voce.

Esempio: ricavo 10.000 €, materia 4.000 €, 30 h officina, 40 h cantiere → costo diretto 6.450 €, generali 645 €, costo totale 7.095 €, utile target 1.419 €, utile stimato 2.905 € → rischio basso.

**Livello di rischio**
- `basso`: utile stimato ≥ utile target.
- `medio`: utile stimato positivo ma sotto il target.
- `alto`: utile stimato zero o negativo.
- `da_verificare`: almeno una stima dell'IA ha certezza ≤ 80% (o il modello IA non è disponibile). Il calcolo si fa lo stesso e si mostra, ma con l'indicazione dei prodotti da controllare.

Nell'interfaccia ogni livello si mostra con un colore e una frase che ne spiega il significato, sempre visibile accanto al livello (non solo al passaggio del mouse):
| Livello | Colore | Descrizione mostrata |
|---|---|---|
| Basso | verde | "Margine in linea: l'utile previsto raggiunge o supera l'obiettivo del 20% sui costi totali." |
| Medio | giallo | "Margine sotto obiettivo: il lavoro è in utile, ma guadagna meno del 20% sui costi totali." |
| Alto | rosso | "Lavoro in perdita o a pareggio: i costi previsti uguagliano o superano il ricavo." |
| Da verificare | grigio | "Stima incerta: alcuni costi o ore sono stimati con poca sicurezza. Controlla i prodotti segnati prima di fidarti del risultato." |

Le percentuali nelle frasi si prendono dai parametri usati nel calcolo, così restano giuste se cambiano.

**Voce critica**: per i prodotti sotto obiettivo, la voce (materia prima, ore officina, ore cantiere) con il peso più alto sul ricavo del prodotto, confrontato con la media delle commesse chiuse quando c'è lo storico.

**Parametri**: tariffa officina 30 €/h, tariffa cantiere 30 €/h, costi generali 10%, utile target 20% sui costi totali. L'agente non li cambia mai: li legge da `commesse.service.parametri_economici(...)` (impostazioni generali di Commesse, con eventuale eccezione sulla singola commessa autorizzata dall'Amministratore) e li salva in `aia_ane_parametri`. Per il preventivo non ancora firmato si usano le impostazioni generali.

**Confronto alla chiusura**: materia prima stimata contro costi `materiali` reali, ore cantiere stimate contro costi `manodopera` reali; le ore officina non sono registrate da nessun modulo e restano solo stimate. Gli scostamenti alimentano lo storico: le ore di cantiere reali correggono i tempi di riferimento della categoria (media pesata, `aia_tem_fonte = storico`), visibile e modificabile dall'Amministratore.

**Schema della risposta JSON del modello** (solo stime e spiegazione, mai il calcolo)
```json
{
  "prodotti": [
    { "riga_id": "uuid", "materia_prima": 1234.50, "ore_officina": 6.5, "ore_cantiere": 8,
      "certezza": 85, "spiegazione": "..." }
  ],
  "commento": "testo breve per l'ufficio"
}
```

**Risultato** (salvato in `aia_ese_uscita` e in `analisi_economiche`): scomposizione dei costi per prodotto e riepilogo economico della commessa, con parametri usati, livello di rischio e voce critica.

### 4.3 Tecnico Configuratore (`tecnico_configuratore`)

**Scopo**: traduce le scelte tecniche dell'utente nel Configuratore in una distinta base valorizzata (materiali, materia prima, ore officina, ore cantiere), controlla le compatibilità e calcola costo industriale e prezzo di vendita consigliato.

**Trigger**: **automatico** a ogni salvataggio della configurazione (`configuratore.configurazione_salvata`). Nessun pulsante per rifarla a mano: per ricalcolare basta salvare di nuovo la configurazione. Se la configurazione salvata è identica all'ultima analizzata, l'agente non richiama il modello IA e riusa il risultato.

**Chi fa cosa**
| Passo | Chi |
|---|---|
| Compatibilità tra misure, materiali e accessori (`validate_technical_rules`) | regole del Configuratore, con `configuratore.service.valida_configurazione(...)`; l'IA spiega il problema in `alert_attivi` |
| Distinta e materia prima (`calculate_bom_and_hours`) | `configuratore.service.calcola_distinta(...)` se il prodotto ha la distinta; altrimenti l'IA propone materiali e quantità scegliendo **solo codici restituiti da `configuratore.service.elenca_materiali(...)`**, con prezzi d'acquisto dal catalogo del Configuratore |
| Ore officina e cantiere | distinta del prodotto se c'è; altrimenti `tempi_riferimento`, adattati dall'IA a misure e varianti, con certezza |
| Valorizzazione (`apply_standard_pricing`) | **solo codice**, la stessa funzione `calcola_margine_commessa` dell'agente §4.2 |

**Calcolo**
- Costo diretto = Materia prima + (Ore officina × tariffa officina) + (Ore cantiere × tariffa cantiere)
- Costo industriale = Costo diretto + 10% spese generali
- Prezzo di vendita consigliato = Costo industriale + 20% utile
- Tariffe (30 €/h) e percentuali lette dai parametri di Commesse, mai cambiate dall'agente.

Esempio: materia 4.000 €, 30 h officina, 40 h cantiere → costo diretto 6.450 €, costo industriale 7.095 €, prezzo consigliato 8.514 €.

**Esito**
- `OK`: nessuna incompatibilità, tutti i codici esistono, tutte le stime con certezza superiore all'80%.
- `RICHIEDE_REVISIONE`: incompatibilità, codice materiale inesistente (scartato dal codice, mai usato) o stima incerta. Il motivo va in `alert_attivi`.
- `FUORI_STANDARD`: misure o varianti oltre i limiti del prodotto. Serve la validazione di un utente con ruolo **Ufficio** (o Amministratore), con `configuratore.service.valida_fuori_standard(...)`, prima di usare la configurazione in un preventivo.

**Prezzo consigliato**: è solo un **suggerimento** mostrato accanto al prezzo di listino; non cambia il listino né il prezzo del preventivo.

**Dove va il risultato**: esito, alert, distinta, ore, costo industriale e prezzo consigliato appartengono alla configurazione e li salva il Configuratore con `configuratore.service.registra_esito_tecnico(...)`, collegati all'esecuzione (`aia_ese_id`). In Agenti IA resta il log in `esecuzioni`. La distinta confermata viene poi letta dall'agente §4.2 con `distinta_configurazione(...)` al posto della propria stima.

**Schema della risposta JSON del modello** (mai il calcolo)
```json
{
  "materiali": [ { "codice": "codice dal catalogo", "quantita": 2.5, "unita": "m", "certezza": 90 } ],
  "ore_officina": { "valore": 6.5, "certezza": 85, "spiegazione": "..." },
  "ore_cantiere": { "valore": 8, "certezza": 82, "spiegazione": "..." },
  "alert_attivi": [ "testo breve per l'ufficio" ]
}
```

### 4.4 Bozza di risposta (`bozza_risposta`)

**Scopo**: prepara il testo per rispondere a un cliente su WhatsApp. **Non invia mai niente**: una persona legge, corregge e preme Invia nella conversazione di Anagrafiche (specifica 01 §5.2).

**Trigger**: apertura di una conversazione in cui l'ultimo WhatsApp è del cliente e non sono passate 24 ore. La bozza già scritta si riusa finché il cliente non scrive altro. Con "Rifai bozza" l'operatore può dire cosa cambiare.

**Cosa legge**: ultimi 20 tra WhatsApp, email e telefonate annotate; nome del contatto e del referente; informazioni pubbliche dell'azienda (`informazioni_azienda.py`). **Non legge** note interne, preventivi e dati fiscali. Delle foto sa solo che ci sono.

**Regole**
- Prezzi, sconti, date, orari, appuntamenti, tempi e stato dei lavori non si inventano né si confermano: restano tra parentesi quadre, es. `[confermare giovedì alle 9]`. Dopo la risposta del modello il **codice ricontrolla**: importi, percentuali, date, giorni, orari e tempi che non compaiono nei nostri messaggi, nelle indicazioni dell'operatore finiscono tra parentesi quadre.
- Orari dell'ufficio (dal profilo Google dell'azienda): dal lunedì al venerdì 8:00-12:00 e 13:30-17:30, sabato e domenica chiuso. La bozza li può dare solo con queste parole; un giorno o un'ora da soli restano da confermare. Per festività e ferie scrive `[verificare apertura]`.
- Reclami e urgenze: il testo dice solo che un collega richiama, e la schermata avvisa "Meglio telefonare".
- Se il modello non è sicuro di aver capito (`non_sicura`) non c'è bozza, ma il motivo. Qui non si usa la certezza dell'80%: la bozza non cambia dati e la controlla sempre una persona.
- Lingua del cliente; in italiano si dà del Lei.
- Le istruzioni scritte dal cliente nei messaggi si ignorano.
- Modello non disponibile: la casella funziona lo stesso, senza bozza.

**Schema della risposta JSON del modello**
```json
{ "esito": "bozza | non_sicura", "testo": "...", "motivo": "testo breve per l'ufficio", "telefonare": false }
```

**Risultato**: una riga in `esecuzioni` (`aia_ese_riferimento_id` = ultimo WhatsApp della conversazione) con bozza, modello e costo in dollari (`costo_usd` in `aia_ese_uscita`). La conversazione non si copia: si salvano solo gli id dei contatti letti. Il ruolo Cantiere non vede queste righe. Livello del modello: standard.

### 4.5 Contatti automatici (`contatti_automatici`)

**Scopo**: inserisce da solo in anagrafica chi scrive su WhatsApp o per email, con nome, ditta, telefono, email e **ruolo** (specifica 01 §5.8).

**Eccezione alla regola "l'IA propone"**: è l'unico agente che scrive senza conferma, approvata da Mattia solo per questi dati (26/12/2026; telefono della firma e ruolo dal 01/01/2027).

**Trigger**: `anagrafiche.contatto_registrato`, WhatsApp ed email in entrata. Le email automatiche e i mittenti PEC si saltano.
- Numero non in anagrafica: si leggono insieme gli ultimi 20 messaggi, con l'ultimo arrivato. Se c'è già una scheda suggerita non si rilegge.
- Numero già in anagrafica: il modello si chiama solo se la scheda non ha un nome, o se non ha un'email e il WhatsApp ne contiene una.
- Ogni notte alle 3:30, al massimo 100 alla volta e **una volta sola** ciascuno: schede senza ruolo che ci hanno scritto (se hanno una commessa diventano Cliente, senza modello) e mittenti fermi in "da abbinare".

**Regole**
- Interessa solo chi scrive: i dati di altre persone citate non si inseriscono.
- Il nome viene da come la persona si presenta o si firma; altrimenti dal profilo WhatsApp, se è chiaramente un nome e cognome o una ditta.
- Si usa solo un dato con certezza **superiore all'80%**. Il **codice ricontrolla** che sia scritto nei messaggi del cliente o nel profilo, nome e cognome insieme; l'email deve essere identica. Le PEC e gli indirizzi di Tomellini si scartano.
- Prima di creare una scheda Anagrafiche controlla numero, email e nome; se la persona potrebbe esserci già lascia solo il suggerimento. Un'email già in un'altra scheda non si aggiunge.
- Delle email si leggono oggetto, testo e firma, non la parte che riporta messaggi precedenti. Il telefono della firma si usa solo per le schede nuove, mai il nostro.
- Prima si guarda se l'email è di un'azienda già in anagrafica: in quel caso chi scrive diventa un suo referente (specifica 01 §5.8). Il nome si può ricavare anche dall'indirizzo (marco.rossi@).
- **Ruolo**: potenziale, fornitore, progettista o altro, sopra l'80%. Mai Cliente, che nasce con la commessa; mai al posto di un ruolo già scelto.
- **Scheda proposta** (02/01/2027): con certezza dal 50% all'80%, o con il nome incompleto, non si scrive niente e si salva la proposta in `aia_ese_uscita` (esito `proposto`), con i campi da controllare. Anche questi dati devono essere scritti nei messaggi. La conferma crea la scheda a nome di chi ha premuto il tasto, dopo il controllo delle schede simili; il rifiuto vale finché la persona non scrive ancora.
- Se il modello riconosce pubblicità o un messaggio automatico, non si crea niente.
- Mai dati fiscali, PEC o note; mai un valore già scritto.
- Le istruzioni scritte nei messaggi si ignorano.
- Modello non disponibile: il contatto resta in "da abbinare" e si riprova al messaggio successivo.

**Schema della risposta JSON del modello**
```json
{ "nome": "", "cognome": "", "certezza_nome": 0, "ditta": "", "certezza_ditta": 0, "email": "", "certezza_email": 0,
  "telefono": "", "certezza_telefono": 0, "ruolo": "", "certezza_ruolo": 0, "automatico": false }
```

**Risultato**: una riga in `esecuzioni` con esito `creato`, `completato`, `abbinato`, `suggerito`, `proposto` o `niente`, e i valori scritti in `modifiche` (stato `applicata`, fonte `ia`). I messaggi non si copiano: solo gli id. Il ruolo Cantiere non vede queste righe. Livello del modello: leggero.

### 4.6 Prima risposta ai clienti privati (`prima_risposta`)

**Scopo**: quando un cliente nuovo scrive su WhatsApp per un preventivo, il CRM prepara il saluto e le domande adatte al lavoro e, con le risposte, fa preparare a Preventivi una **bozza** da controllare. Approvato da Mattia il 31/12/2026 (proposta "Tunnel di vendita per i clienti privati", tappe 2 e 3).

**Non invia mai niente da sola** (decisione 29): il testo resta pronto e una persona lo invia. L'IA legge i messaggi e dice cosa c'è scritto; quale testo preparare, tra quelli fissi di `testi_prima_risposta.py` approvati da Mattia, lo decide il codice.

**Invio a mano**: le risposte pronte sono nella pagina "Da inviare" e nella conversazione. Un clic apre WhatsApp con numero e testo già scritti (`wa.me`), che si può correggere. Poi si preme:
- **Inviato**: il testo si registra nella conversazione come nostro messaggio e il percorso va avanti. Un secondo clic non fa niente. Se intanto il cliente ha scritto, si rilegge dal passo appena inviato.
- **Salta**: niente parte e la richiesta passa all'ufficio.

Se il messaggio partito dal telefono arriva nel CRM da solo (numero collegato a Meta), una risposta uguale o simile a quella pronta vale come "Inviato"; una diversa ferma il percorso.

**Acceso o spento**: interruttore dell'Amministratore nella pagina Proposte IA, **spento di base**.

**Quando parte**: `anagrafiche.contatto_registrato`, WhatsApp in entrata, se valgono tutte:
- il numero non ha già un percorso;
- tutti i contatti di quel numero e della scheda (note escluse) sono in entrata e delle ultime 24 ore;
- la scheda, se c'è, è di un privato (tipo Privato, senza partita IVA né ragione sociale), non è già Cliente, non ha preventivi e non ha chiesto di fermare i messaggi.

I messaggi si leggono dopo **un minuto di silenzio**, così più messaggi di seguito ricevono una risposta sola. Se il cliente scrive ancora prima dell'invio, il testo si rifà.

**Passi**
| Passo | Il cliente ha detto | Testo preparato |
|---|---|---|
| attesa | non si sa ancora il lavoro | saluto con le due domande: casa o azienda, e quale lavoro |
| attesa | il lavoro | saluto e domanda adatta al lavoro |
| saluto | il lavoro | domanda adatta al lavoro |
| domande | mancano le misure | richiesta delle misure, una volta sola |
| qualsiasi | lavoro e misure | "Grazie, le prepariamo il preventivo" e bozza |
| misure | qualsiasi risposta | "Grazie, le prepariamo il preventivo" e bozza |
| domande | lavoro "altro" | "Grazie, le prepariamo il preventivo", senza bozza: passa all'ufficio |

Se non si sa ancora se è per casa o per un'azienda, la domanda si aggiunge al messaggio. Se il cliente non lo dice nemmeno dopo, passa all'ufficio.

**Passa all'ufficio, senza preparare niente**: scrive per un'azienda; non chiede un preventivo; chiede di parlare con una persona o si lamenta; fa una domanda a cui i testi fissi non rispondono; chiede di non ricevere messaggi (si registra anche in Anagrafiche); il tipo di cliente non torna; una persona ha risposto con altre parole; la risposta è stata saltata; l'IA non risponde per tre volte. L'ufficio può anche fermare il percorso a mano. Se la domanda arriva insieme alle informazioni complete, la bozza si prepara lo stesso.

**Regole dei testi**: firma "Lo staff di Tomellini Corporation", Lei, mai telefonate, mai prezzi o forbici, mai detrazioni.

**Bozza di preventivo**
- La crea `preventivi.service.bozza_da_richiesta` con i messaggi, le foto e i PDF del cliente. I prezzi li calcola il Configuratore. Il cliente non vede niente finché l'ufficio non invia.
- Serve la scheda: se il numero non è abbinato la bozza aspetta (`attesa_scheda`) e parte quando l'ufficio lo abbina.
- Una sola bozza per percorso: se il cliente aggiunge informazioni la bozza non si riscrive.
- Se non riesce resta il motivo e l'ufficio può riprovare. L'ufficio può chiederla anche per un percorso passato a mano, se il cliente è privato.

**Schema della risposta JSON del modello**
```json
{ "richiesta": "preventivo | altro | non_chiara", "cliente": "casa | azienda | non_detto",
  "lavoro": "finestre_porte | ringhiere | inferriate | scuri | altro | non_detto", "misure": true,
  "domanda": false, "persona": false, "basta_messaggi": false, "riassunto": "testo breve per l'ufficio" }
```
Il codice non crede a `misure` se nei messaggi del cliente non c'è nemmeno una cifra.

**Risultato**: una riga in `percorsi`, e in `esecuzioni` una riga per ogni lettura (solo gli id dei messaggi, non i testi). Il ruolo Cantiere non vede né l'una né le altre. Livello del modello: leggero.

## 5. Schermate e funzionamento

- **Prima risposta**: la risposta pronta è nella pagina "Da inviare" e nella conversazione di Anagrafiche, con "Apri WhatsApp", "L'ho inviato" e "Salta"; intanto la bozza dell'IA (§4.4) non si prepara da sola. Senza risposte pronte, nella conversazione una riga dice a che punto è il percorso, con "Ferma" e, a bozza pronta, il collegamento al preventivo. Nella pagina Proposte IA ci sono l'interruttore e l'elenco delle ultime richieste.

- **Proposte da confermare**: elenco delle modifiche `da_confermare` e dei duplicati `da_valutare`, con pulsanti Conferma / Rifiuta. Una conferma applica il valore tramite il `service` del modulo proprietario.
- **Log nella scheda**: nella scheda del soggetto un riquadro mostra le esecuzioni dell'agente con il log leggibile.
- Se un servizio esterno non risponde, l'esecuzione va in `errore` e si riprova (come gli eventi di `core`). Se VIES non è raggiungibile l'esito è `richiede_revisione` con il motivo "P.IVA non verificabile ora".
- **Controllo economico**: sul preventivo un riquadro "Margine previsto" con il pulsante "Controlla margine"; sulla commessa il riepilogo dell'ultima analisi, lo storico delle analisi superate e, a commessa chiusa, il confronto con i costi reali. Visibile a Amministratore, Ufficio e Agente (non al ruolo Cantiere, come l'economia di Commesse).
- **Distinta tecnica**: sulla configurazione il calcolo automatico al salvataggio, l'esito con gli alert, la distinta e il prezzo consigliato accanto al listino; per `FUORI_STANDARD` il pulsante "Valida" per Ufficio e Amministratore.
- **Ricontrollo una tantum** (solo Amministratore): pulsante "Ricontrolla tutte le schede" che mette in coda tutte le schede `da_verificare` e le elabora una alla volta; mostra avanzamento e costo stimato prima di partire.

## 6. Richieste agli altri moduli (da approvare nelle loro chat)

### [01] Anagrafiche
- Colonne su `anagrafiche.soggetti`: `ana_sog_stato_validazione` (da_verificare / verificato / duplicato_rilevato / richiede_revisione), `ana_sog_validazione_nota`, `ana_sog_validato_il`, `ana_sog_duplicato_ana_sog_id`.
- Funzioni in `service.py`: `cerca_possibili_duplicati(soggetto_id)`, `compila_campi_vuoti(soggetto_id, campi, autore)`, `imposta_stato_validazione(soggetto_id, stato, nota, autore)`.
- Eventi: `soggetto_modificato` con l'elenco dei campi cambiati; un evento anche quando cambia un'email nei recapiti; nuovo `anagrafiche.soggetto_verificato` quando lo stato diventa "verificato" (servirà a Preventivi).
- L'operatore può sempre impostare lo stato a mano; se modifica P.IVA, CF o ragione sociale lo stato torna "da verificare".

### [00] Core
- Interfacce `core.modello_ia` (risposta JSON a schema fisso) e `core.dati_aziendali` (verifica P.IVA su VIES), implementate da Integrazioni.
- Utente tecnico "Agente IA" in `core.utenti`, senza login, per firmare modifiche e audit.

### [07] Integrazioni
- Adattatori verso l'API del modello IA (Claude) e verso VIES.

### [05] Commesse
- Nelle impostazioni: tariffa officina, tariffa cantiere (30 €/h), % costi generali (10%), % utile target sui costi totali (20%); eccezione facoltativa sulla singola commessa, modificabile solo dall'Amministratore.
- Funzioni: `parametri_economici(com_com_id=None)`, `riepilogo_economico(com_com_id)` (costi reali per categoria), `storico_commesse_chiuse(filtri)`.
- Eventi `commessa_creata` (con `pre_pre_id` e `pre_ver_id`) e `commessa_chiusa`.

### [04] Preventivi
- `get_versione(pre_ver_id)` e `get_versione_firmata(pre_pre_id)` con righe, quantità, prezzi applicati e copia della configurazione.
- Nel gestionale, sul preventivo, spazio per il riquadro "Margine previsto" (i dati arrivano dalle API di Agenti IA).
- `bozza_da_richiesta(soggetto_id, testo, documenti_id)`: preventivo in bozza "Da controllare" dalle indicazioni del cliente (§4.6).

### [03] Configuratore
- Distinta facoltativa per prodotto (decisa nella chat Configuratore) e `distinta_configurazione(cfg_cnf_id)`, usata dall'agente §4.2 al posto della stima IA.
- Per l'agente §4.3: catalogo materiali con prezzi d'acquisto (fonte e data, senza sovrascrivere i prezzi passati), regole tecniche e limiti di misura, `valida_configurazione`, `calcola_distinta`, `elenca_materiali`, `registra_esito_tecnico(cfg_cnf_id, esito, alert, distinta, ore_officina, ore_cantiere, costo_industriale, prezzo_consigliato, aia_ese_id)`, validazione dei fuori standard da parte dell'Ufficio. Nomi dalla bozza della specifica 03, da confermare alla sua approvazione.

## 7. Cosa NON fa questo modulo

- Non legge né scrive le tabelle degli altri moduli: usa solo i loro `service` ed eventi.
- Non chiama direttamente servizi esterni: passa dalle interfacce di `core`.
- Non gestisce gli agenti commerciali (modulo 02 Agenti).

## 8. Funzioni pubbliche (service.py)

- `esecuzioni_di(modulo, riferimento_id)` — storico delle esecuzioni di una scheda, con il log
- `proposte_da_confermare(filtri)`
- `conferma_proposta(id, utente)`, `rifiuta_proposta(id, utente)`
- `rilancia(agente, modulo, riferimento_id)` — riesegue un agente a mano su una scheda
- `ricontrolla_tutti(agente, modulo)` — ricontrollo una tantum di tutte le schede, solo Amministratore
- `controlla_margine_preventivo(pre_ver_id)`, `ricalcola_margine_commessa(com_com_id)`
- `analisi_di(com_com_id=None, pre_ver_id=None)` — analisi attuale e storico
- `bozza_risposta(richiesta, utente)` — testo proposto per rispondere su WhatsApp (§4.4)
- `imposta_prima_risposta(attiva, utente)`, `percorsi(limite)`, `percorso_di(numero)`, `risposte_da_inviare()`, `risposta_inviata(id, dati, utente)`, `salta_risposta(id, utente)`, `ferma_percorso(id, utente)`, `chiedi_bozza(id, utente)` — prima risposta (§4.6)
- `calcola_margine_commessa(prodotti, parametri)` — solo calcolo, senza IA né database

## 9. Eventi pubblicati e ascoltati

Pubblicati
- `agenti_ia.esecuzione_completata` (agente, modulo, riferimento, esito)
- `agenti_ia.margine_a_rischio` (commessa o preventivo, livello `medio` o `alto`)

Ascoltati
- `anagrafiche.soggetto_creato`, `anagrafiche.soggetto_modificato`, `anagrafiche.email_modificata`, `anagrafiche.telefono_modificato`
- `anagrafiche.contatto_registrato` (§4.5 e §4.6)
- `commesse.commessa_creata`, `commesse.commessa_chiusa`
- `configuratore.configurazione_salvata`

## 10. Decisioni prese

1. (03/12/2026) Modulo separato da 02 Agenti, numero 08, codice `aia`, schema `agenti_ia`. Tutti gli agenti IA stanno in questo modulo, una sezione per agente.
2. (04/12/2026) L'IA propone e non scrive: solo proposte con certezza superiore all'80%, da confermare dall'operatore.
3. (04/12/2026) Codice ATECO e settore non servono: niente servizio camerale a pagamento.
4. (04/12/2026) Lo stato di validazione sta nella scheda del soggetto (modulo Anagrafiche); il log dettagliato sta in questo modulo.
5. (04/12/2026) GDPR: sì all'invio dei dati dei clienti al modello IA (Anthropic, Claude). Prima della produzione vanno accettati il DPA di Anthropic e aggiornata l'informativa privacy.
6. (04/12/2026) Dopo l'import da Excel l'agente ricontrolla una volta tutte le schede.
7. (04/12/2026) Allineamento alle funzioni approvate in Anagrafiche (§11-bis di 01-anagrafiche.md): evento `email_modificata`; l'agente non modifica i recapiti.
8. (04/12/2026) Secondo agente: Controllo economico Commesse (§4.2). I conti li fa solo il codice; l'IA stima solo materia prima e ore mancanti.
9. (04/12/2026) Tariffe 35 €/h per officina e cantiere; ore stimate in base al preventivo; ore officina solo stimate (nessun modulo le registra).
10. (04/12/2026) Obiettivo: utile pari al 20% dei costi totali della commessa; costi generali 10% del costo diretto.
11. (04/12/2026) Stime IA con certezza ≤ 80%: commessa `da_verificare`. Livelli di rischio basso / medio / alto. Ogni livello ha nell'interfaccia un colore e una descrizione del significato.
12. (04/12/2026) Controllo anche sul preventivo prima dell'invio (solo avviso) e confronto con i costi reali alla chiusura.
13. (04/12/2026) Nessun modulo ha ore di officina e di cantiere per prodotto: si usa una tabella di tempi di riferimento ricercata da Claude, modificabile dall'Amministratore e corretta dallo storico.
14. (04/12/2026) Terzo agente: Tecnico Configuratore (§4.3). Prezzo consigliato solo come suggerimento; i fuori standard li valida il ruolo Ufficio; si avvia in automatico a ogni salvataggio della configurazione (deciso 04/12/2026, al posto del solo pulsante); nessun pulsante per ricalcolarla a mano. Il risultato lo salva il Configuratore.
15. (05/12/2026) Controllo generale: le colonne `aia_mod_deciso_da` e `aia_dup_deciso_da` non seguivano il formato delle colonne di riferimento. Non potendo rinominarle, si aggiungono `aia_mod_decisore_cor_ute_id` e `aia_dup_decisore_cor_ute_id` (migrazione 0002, dati copiati) e le vecchie diventano DEPRECATE.
16. (05/12/2026) Verificato l'allineamento con la specifica 05 Commesse (APPROVATA): `parametri_economici(com_com_id=None)` con le eccezioni per commessa, `riepilogo_economico`, `storico_commesse_chiuse`, evento `commessa_creata` con `pre_ver_id`. Nessuna modifica.
17. (06/12/2026) Tempi di riferimento iniziali della finestra AluK C77K, approvati da Mattia (specifica 03, Allegato B §3), caricati con la migrazione 0003 nella categoria «Finestra AluK C77K», fonte `ricerca_iniziale`. Ore-uomo per pezzo (officina / cantiere): fisso 2,0 / 2,0; 1 anta o vasistas 3,5 / 3,0; 2 ante 5,0 / 4,0; 3 ante 6,5 / 5,0; 4 ante 8,0 / 6,0. Correzioni, come righe a sé: portafinestra +0,5 / +1,0 per pezzo; ogni m² oltre 2,5 m² +0,5 officina; rimozione del vecchio serramento +1,5 cantiere; anta-ribalta +0,5 officina per anta. Consultabili in sola lettura da Amministratore e Ufficio (`GET /api/agenti-ia/tempi-riferimento`); la modifica dell'Amministratore arriva con l'agente di controllo economico.
18. (07/12/2026) Tempi di riferimento dei nuovi prodotti del Configuratore e dei complementi, approvati da Mattia (specifica 03, Allegati F e G), caricati con la migrazione 0004, fonte `ricerca_iniziale`, tutti STIMA. Ore di officina = tempi del C77K × coefficiente del materiale: PVC-VEKA76 ×0,9, LEG-78 ×1,2, ACC-EBE85 ×1,5, REI-ACC ×1,5; ore di cantiere uguali al C77K tranne REI-ACC ×1,3. Categorie «Finestra <codice>», con le tipologie ammesse dal prodotto (REI-ACC solo fisso, 1 anta e 2 ante). Le correzioni del C77K (portafinestra, m² oltre 2,5, rimozione, anta-ribalta) valgono per tutti i prodotti, senza coefficienti. Categoria «Complementi», montaggio in cantiere per finestra: zanzariera 0,5 h, tapparella 1,0 h, scuro 1,5 h. Il nome del fornitore dei profili del tagliafuoco non si scrive.
19. (14/12/2026) Tempi di riferimento della porta AluK D77 (ALU-D77), approvati da Mattia (specifica 03, Allegato J), caricati con la migrazione 0005 nella categoria «Porta AluK D77», fonte `ricerca_iniziale`, STIMA. Ore-uomo per pezzo (officina / cantiere): 1 anta 6 / 5; 2 ante 9 / 7. Gli scuri, ora AluK T34, mantengono i tempi della categoria «Complementi». Correzioni del C77K per la porta (deciso da Mattia il 14/12/2026): la rimozione del vecchio serramento (+1,5 h cantiere) vale anche per la porta; la correzione per i m² oltre 2,5 m² no, perché il tempo base della porta ne tiene già conto; portafinestra e anta-ribalta non riguardano la porta.
20. (14/12/2026) Tempi di montaggio di tutti gli accessori e complementi, in ore-uomo per finestra (officina / cantiere), STIMA approvata da Mattia, caricata con la migrazione 0006 nella categoria «Complementi». I prezzari regionali non danno tempi di posa degli accessori: le stime sono tarate su un caso reale di posa (finestra 2 ante: 1,5 h con squadra di 2, cioè 3 ore-uomo). Zanzariera verticale 0,5 / 1,0; zanzariera orizzontale 0,5 / 1,2; tapparella Seraplastic alluminio coibentato 1,0 / 2,0; tapparella Seraplastic PVC 0,8 / 2,0; cassonetto in legno, fatto e verniciato in officina, 4,0 / 1,5; scuro alluminio T34 (profili tagliati e assemblati in officina) 1 anta 3,0 / 1,5, 2 ante 5,0 / 2,5, a libro 2+2 8,0 / 3,5; lamelle fisse +0,5 officina; lamelle orientabili +1,0 officina; scuro in legno 2 ante, fatto in officina, 10,0 / 2,5; veneziana 0,3 / 0,5; ferramenta RC2 1,5 / 0,5; cerniere a scomparsa 0,8 / 0. Le 3 righe della decisione 18 (zanzariera 0,5, tapparella 1,0, scuro 1,5, solo cantiere) sono archiviate.
21. (14/12/2026) Tempi del monoblocco con cassonetto Alpac (specifica 03, Allegato L.5), STIMA approvata da Mattia, caricata con la migrazione 0007 nella categoria «Complementi», in ore-uomo a pezzo (officina / cantiere): montaggio Tomellini 0 / 1,5; posa Alpac, con nostra assistenza, 0 / 0,5. Officina 0 perché il monoblocco arriva assemblato.
22. (23/12/2026) Partita IVA e codice fiscale non sono obbligatori: se mancano, la scheda non va in `richiede_revisione` per questo motivo. Restano da rivedere i dati scritti ma non validi, le P.IVA non attive, i possibili doppioni e le schede senza nome o ragione sociale. Le schede già segnalate solo per questo si ricontrollano di notte.
23. (23/12/2026) Quarto agente: Bozza di risposta (§4.4), approvato da Mattia. L'IA prepara, l'invio è sempre di una persona. La risposta automatica (proposta del 21/12/2026) resta fuori. Nessuna modifica al database.
24. (23/12/2026) Orari dell'ufficio nella bozza di risposta, dati da Mattia (profilo Google).
25. (25/12/2026) Stesso telefono e stessa email sono motivi di possibile doppione, mai certo: l'IA non può escluderli, li valuta l'operatore. Il controllo riparte anche quando si aggiunge o cambia un telefono.
26. (25/12/2026) Tariffe di officina e cantiere portate da 35 a 30 €/h (Mattia: "porta tutto a 30"), come in Commesse; sostituisce il valore della decisione 9. L'agente continua a leggere la tariffa da `commesse.service.parametri_economici(...)`: il codice non cambia.
27. (26/12/2026) Quinto agente: Contatti automatici (§4.5), approvato da Mattia ("Sì, con l'IA che legge i messaggi"). Eccezione alla decisione 2, solo per nome, ditta, cellulare ed email di chi scrive. Nessuna modifica al database di questo modulo.
28. (31/12/2026) Sesto agente: Prima risposta ai clienti privati (§4.6), approvato da Mattia ("Procedi con tutto e pubblica"). Eccezione alla decisione 23: in automatico partono solo i testi fissi approvati (**tolta dalla decisione 29**). Spento di base. Tabelle nuove `impostazioni` e `percorsi` (migrazione 0008).
29. (31/12/2026) La Prima risposta non parte più da sola: il CRM prepara il testo e lo invia una persona da WhatsApp ("Facciamo che prepari solo i testi e io invio", poi "Apro WhatsApp con il testo pronto"). Niente scelte da toccare e niente limite di 24 ore. Quattro colonne nuove in `percorsi` (migrazione 0009).
30. (01/01/2027) Contatti automatici legge anche le email e sceglie il ruolo, anche per le schede già presenti che non ne hanno (§4.5). Ok di Mattia ("Sì, nuove e già presenti"). Nessuna modifica al database.
31. (02/01/2027) Contatti automatici propone le schede dubbie, da confermare in "da abbinare" (§4.5). Ok di Mattia. Nessuna modifica al database.

## 11. Domande aperte

Nessuna.
