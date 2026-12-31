# Gestionale (frontend) — Specifica

> Stato: APPROVATA (06/12/2026)
> Cartella: `frontend/` · Nessuno schema Postgres, nessuna tabella, nessuna colonna
> Usa: le API HTTP del backend (`/api/core`, `/api/<modulo>`)

## 1. Scopo

Il gestionale è il programma che l'ufficio, l'amministratore e gli agenti usano dal browser del computer per lavorare nel CRM: clienti, preventivi, commesse, cantieri, calendario e utenti.

Non è un modulo di business: non ha dati propri e non ha logica di business. Mostra i dati e invia le richieste alle API del backend, che restano le uniche a decidere cosa è permesso e a scrivere nel database.

L'app per i ragazzi del cantiere (PWA, cartella `/app-cantiere`, specifica 06 §4.2) è un progetto separato e non fa parte di questa specifica.

## 2. Sottosezioni

1. Base comune: accesso, uscita, menu, collegamento alle API, componenti condivisi
2. Schermate del Core: accesso, utenti, calendario
3. Schermate dei moduli: una cartella per modulo, riempita seguendo la specifica approvata di quel modulo

## 3. Dati

Nessuno. Il gestionale non ha tabelle e non salva dati sul server. Sul computer dell'utente conserva solo il token di accesso (nel browser), che scade come stabilito dal backend.

## 4. Funzionamento

### 4.1 Accesso e uscita
- Pagina di accesso con email e password (API `POST /api/core/login`).
- Dopo l'accesso il gestionale legge l'utente e il suo ruolo (`GET /api/core/me`).
- Se il token scade o il backend risponde "non autorizzato", si torna alla pagina di accesso con un messaggio chiaro.
- Pulsante "Esci" sempre visibile in alto, con il nome dell'utente (il ruolo compare passando il mouse sul nome).

### 4.2 Menu per ruolo
Il menu mostra solo le voci che il ruolo può usare. È solo una comodità: i permessi veri li controlla sempre il backend.

| Voce | Amministratore | Ufficio | Agente | Cantiere |
|---|---|---|---|---|
| Calendario | sì | sì | sì | sì |
| Anagrafiche | sì | sì | sì | sola lettura |
| Configuratore | sì | solo da un preventivo | — | — |
| Preventivi | sì | sì | sì | — |
| Commesse | sì | sì | sola lettura | — |
| Cantieri | sì | sì | — | sì |
| Proposte IA (Agenti IA) | sì | sì | — | — |
| Utenti | sì | — | — | — |

Il modulo 02 Agenti commerciali è in pausa: la sua voce non compare finché non riparte.

Il ruolo Cantiere lavora soprattutto dall'app sul telefono: nel gestionale vede soltanto Calendario, Anagrafiche in sola lettura e Cantieri.

### 4.3 Schermate del Core
- **Accesso:** sezione 4.1.
- **Utenti** (solo Amministratore): elenco, nuovo utente con ruolo, disattiva e riattiva.
- **Calendario:** vista mese, settimana e giorno; nuovo appuntamento, modifica, annulla. Tutti i comandi stanno in una riga in alto; la griglia riempie lo schermo e, se un giorno ha troppi appuntamenti, scorre solo quel giorno. In settimana ogni appuntamento mostra ora di inizio e fine, titolo e luogo. Il pulsante "Calendario sul telefono" apre il proprio link .ics personale, da copiare nel telefono o in Outlook e da rigenerare se serve.

### 4.4 Schermate dei moduli
Ogni modulo ha le sue schermate in `frontend/src/modules/<modulo>/`, descritte nella sua specifica (per esempio Cantieri §4.1, Preventivi riquadro "Margine previsto"). Si fanno un modulo alla volta, con un commit per modulo. Ordine: Anagrafiche, poi Configuratore, Preventivi, Commesse, Cantieri, Proposte IA.

### 4.5 Aspetto e convenzioni
- Tutto in italiano.
- Date e ore mostrate in ora italiana (Europe/Rome), formato `gg/mm/aaaa` e `hh:mm`.
- Importi in euro con la virgola (es. `1.234,50 €`).
- Numeri di telefono salvati in formato internazionale e mostrati in modo leggibile.
- Menu in una riga in alto, con nome utente ed "Esci" (22/12/2026, prima era a sinistra). Il tasto Indietro è un pulsante [←] subito a sinistra del titolo della pagina (23/12/2026, decisione 10). Sotto i 1200 px di larghezza diventa un menu a scomparsa.
- **Schermate compatte** (22/12/2026): pensate per un monitor da 1920 × 1080 (Philips 273V), cioè circa 1920 × 900 utili nel browser al 100%. Titolo e pulsanti stanno in una barra fissa in alto (`core/Pagina.tsx`); la pagina non scorre, scorrono solo gli elenchi e i riquadri più lunghi dello spazio (`Scorre`). Sotto i 1200 px la pagina scorre normalmente. Preventivi, Configuratore, Anagrafiche, Calendario, Utenti e WhatsApp (23/12/2026) sono già così; gli altri moduli si adeguano uno alla volta.
- **Telefono** (29/12/2026): sotto i 768 px il menu è una barra fissa in basso (Preventivi, Commesse, Calendario, Anagrafiche e "Altro", con le voci rimaste ed Esci). In alto restano fissi il tasto Indietro e il titolo. Le pagine adeguate al telefono hanno lì anche il pulsante principale (`principale` di `core/Pagina.tsx`) e aprono gli altri con ⋯, in un foglio che sale dal basso; nelle altre i pulsanti restano sotto il titolo. Campi con carattere da 16 px (sotto, l'iPhone ingrandisce la pagina da solo) e pulsanti alti 42 px. Gli elenchi si mostrano come schede (`SchedaElenco` in `core/Telefono.tsx`) al posto delle tabelle: i moduli si adeguano uno alla volta. Dai 768 px in su non cambia niente.
- Carattere **Montserrat** ovunque, quote dei disegni comprese: testi 11-12 px, titoli 16 px. Il carattere è dentro il gestionale (pacchetto `@fontsource-variable/montserrat`, licenza OFL), non si scarica da siti esterni. Misure e carattere stanno in `core/tema.ts`.
- Niente testi di spiegazione dove il pulsante o il campo si capisce da solo.
- Logo e colori aziendali presi dal sito tomellini.com (logo: `https://www.tomellini.com/assets/images/logo.png`). Il file del logo si salva nel repository, in `frontend/public/`, e il rosso `#E30613` resta solo nel logo; testi in nero.
- **Colori con un solo significato** (26/12/2026, decisione 11). Le tonalità stanno in `core/tema.ts`; PDF e stampe non cambiano.

  | Colore | Significato | Esempi |
  |---|---|---|
  | Blu (principale) | dove sei, cosa puoi premere | voce attiva, pulsante principale, collegamenti, riga scelta |
  | Verde | va a buon fine | Invia, Aggiungi al preventivo, Firmato |
  | Arancione | aspetta te, da controllare | da rispondere, Scaduto, avvisi |
  | Rosso | elimina, rifiutato o errore | Elimina, Rifiutato, chiamata persa |
  | Grigio | neutro | Bozza, pulsanti secondari |
  | Giallo | note interne e avvisi leggeri | note nelle conversazioni |
- Le cancellazioni sono sempre "archivia": il gestionale non offre mai una cancellazione definitiva.
- I messaggi di errore del backend si mostrano così come arrivano, in italiano.

### 4.6 Base tecnica
- React + TypeScript con Vite (deciso il 03/12/2026).
- Libreria grafica: Mantine (tabelle, moduli, date in italiano).
- Pagine con React Router; chiamate alle API con TanStack Query.
- In sviluppo Vite inoltra le chiamate `/api` al backend locale.
- In produzione il gestionale gira **dentro lo stesso servizio Railway del backend**: il backend serve i file del gestionale già compilati, sullo stesso indirizzo delle API. Questo richiede una piccola modifica a `backend/app/main.py` (Core), da proporre e approvare a parte nella chat del Core.
- La CI controlla i tipi e la compilazione del gestionale.

### 4.7 Confini tra moduli nel gestionale
Valgono le stesse regole del backend (CLAUDE.md §4), adattate:
1. La cartella di un modulo chiama le API del proprio modulo (`/api/<modulo>`) e del Core (`/api/core`). Può anche **leggere** le API dei moduli che il suo modulo usa nel backend, secondo la tabella delle dipendenze di CLAUDE.md §4.5 (per esempio Preventivi legge Anagrafiche, Configuratore e Agenti; Commesse legge Anagrafiche e Preventivi). Le scritture passano sempre dalle API del proprio modulo.
2. Una cartella di modulo non importa niente dalla cartella di un altro modulo. Le parti comuni (menu, collegamento alle API, componenti condivisi) stanno in `frontend/src/core/`.
3. Per un dato di un modulo che non è tra le dipendenze si usa quello che restituisce l'API del proprio modulo, oppure un collegamento alla pagina dell'altro modulo.
4. Il controllo è automatico: la CI fallisce se una cartella di modulo importa da un'altra.

## 5. Cosa NON fa

- Non salva dati propri e non decide i permessi.
- Non parla con servizi esterni (WhatsApp, posta, IA): passa sempre dal backend.
- Non comprende l'app dei ragazzi del cantiere.

## 6. Funzioni pubbliche

Nessuna: il gestionale non offre funzioni agli altri moduli.

## 7. Eventi

Nessuno.

## 8. Decisioni prese

1. (06/12/2026) Il gestionale gira nello stesso servizio Railway del backend, la libreria grafica è Mantine e dopo il Core si fanno le schermate delle Anagrafiche (Mattia: "procedi come è meglio e più facile").
2. (06/12/2026) L'Agente vede le Commesse in sola lettura.
3. (06/12/2026) Il ruolo Cantiere usa soprattutto l'app; nel gestionale vede solo Calendario, Anagrafiche in sola lettura e Cantieri.
4. (06/12/2026) Logo e colori aziendali si prendono dal sito tomellini.com.
5. (06/12/2026) Specifica approvata da Mattia ("ok procedi").
6. (06/12/2026) Una cartella di modulo può leggere le API dei moduli da cui il suo modulo dipende nel backend (§4.7), per esempio il nome del cliente nei Preventivi. Scelta di Mattia.
7. (17/12/2026) Ogni schermata ha in alto a sinistra un tasto "← Indietro", messo nella cornice comune. Torna alla schermata precedente; se la pagina è stata aperta direttamente va alla pagina principale della sezione (es. dalla scheda preventivo all'elenco Preventivi); nelle pagine principali del menu senza pagina precedente resta grigio. Richiesta di Mattia.
8. (22/12/2026) Schermate compatte: menu e tutti i pulsanti in alto, dati visibili senza scorrere la pagina su un monitor 1920 × 1080, carattere Montserrat ovunque, via i testi superflui (Mattia, approvato sulle anteprime). Il tasto "← Indietro" della decisione 7 sta ora nella riga del menu. Vedi §4.5.
9. (23/12/2026) Calendario compatto, con il link personale in una finestra al posto del riquadro in fondo (§4.3): approvato da Mattia sulle anteprime.
10. (23/12/2026) Il tasto Indietro delle decisioni 7 e 8 si sposta dalla riga del menu a sinistra del titolo della pagina, come pulsante con il bordo. Funziona come prima; non compare nelle pagine principali del menu. Richiesta di Mattia.
11. (26/12/2026) Meno rosso: ogni colore ha un solo significato (§4.5) e il rosso aziendale resta solo nel logo. Sostituisce i colori della decisione 4. Approvato da Mattia sulle anteprime.
12. (28/12/2026) Commesse e Cantieri sono una sola voce di menu, "Commesse". La pagina sta in `frontend/src/modules/cantieri/` (Cantieri può leggere le API di Commesse, §4.7). Il ruolo Cantiere vede la voce "Le mie ore". Nel preventivo ci sono i tasti "Trasforma in commessa" e "Apri la commessa": portano a `/commesse?preventivo=<id>`, senza leggere le API di Commesse. Approvato da Mattia sulle anteprime.
13. (29/12/2026) La voce Configuratore la vede solo l'Amministratore. L'Ufficio apre la schermata di configurazione solo da un preventivo (indirizzo con `?ritorno=/preventivi/…`); senza, torna alla prima voce del menu. Il tasto Indietro lì porta ai Preventivi. Richiesta di Mattia. Vedi specifica 03, Allegato AE.
13. (29/12/2026) Gli inserti del Calendario ricevono anche `Viste`: viste in più accanto a Mese, Settimana e Giorno. Coprono due settimane da lunedì. Il Calendario passa alla vista il primo giorno, gli appuntamenti già caricati e gli utenti. Il Core non sa nulla di squadre. La prima vista è "Squadre" di Cantieri, solo per Ufficio e Amministratore. Approvato da Mattia sulla bozza.
14. (29/12/2026) Nel Calendario gli appuntamenti si trascinano su un altro giorno, in Mese e Settimana (orari uguali). Con Ctrl premuto, o con Ctrl+C e Ctrl+V, oppure con ⧉ e «Incolla», si copiano; nella vista Giorno si copia e si incolla. Valgono gli stessi permessi della modifica; copiare vuol dire creare. Gli appuntamenti di un modulo si spostano con l'inserto `spostaPerModulo` (per Cantieri: le uscite, solo Ufficio e Amministratore). Richiesta di Mattia.
15. (29/12/2026) Vista per telefono sotto i 768 px (§4.5), in tappe: menu e cornice, Preventivi, Cantieri, poi il resto. Sul computer non cambia niente. Approvato da Mattia sulle anteprime.
16. (31/12/2026) Voce di menu "Da inviare" (Amministratore, Ufficio, Agente): i messaggi preparati dal CRM, che una persona corregge e invia aprendo WhatsApp o la posta. La pagina è `core/DaInviare.tsx`, ogni modulo aggiunge i suoi in `App.tsx` con il riquadro comune `core/BozzaMessaggio.tsx`. Scelta di Mattia. Vedi specifica 04, §4.10.
17. (31/12/2026) "Da inviare" si sposta dal menu alle viste di Anagrafiche, `/anagrafiche/da-inviare`; `/da-inviare` ci porta. `App.tsx` passa ad Anagrafiche l'elenco e il numero dei messaggi; `core/DaInviare.tsx` non serve più. Ok di Mattia. Vedi specifica 01, §4.

## 9. Domande aperte

Nessuna.
