# Modulo AGENTI IA — Regole

> Codice modulo: `aia` · Schema: `agenti_ia` · Specifica: `docs/specifiche/08-agenti-ia.md`
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Agenti di intelligenza artificiale che lavorano sui dati degli altri moduli
- Agente Data Quality sulle Anagrafiche (duplicati, formati, verifica P.IVA, proposte)
- Agente Controllo economico sulle Commesse (stima di materia prima e ore, margine contro l'obiettivo del 20%)
- Agente Tecnico sul Configuratore (compatibilità, distinta valorizzata, prezzo consigliato; solo codici materiale del catalogo)
- Agente Bozza di risposta: scrive la bozza per rispondere ai clienti su WhatsApp; la invia sempre una persona, da Anagrafiche
- Agente Contatti automatici: inserisce in anagrafica chi scrive su WhatsApp o per email, dopo aver controllato se c'è già, e sceglie il ruolo delle schede che non ne hanno
- Agente Prima risposta: per i privati che scrivono per la prima volta prepara i testi approvati, che invia una persona, e fa preparare la bozza di preventivo
- Log delle esecuzioni, proposte di modifica, possibili duplicati

## Di cosa NON si occupa
- Agenti commerciali, zone, provvigioni: sono del modulo 02 Agenti.
- Non legge né scrive le tabelle degli altri moduli: solo i loro `service` ed eventi.
- Non chiama servizi esterni: usa `core.modello_ia` e `core.dati_aziendali`, implementate da Integrazioni.

## Tabelle
| Tabella | Prefisso |
|---|---|
| agenti_ia.esecuzioni | `aia_ese_` |
| agenti_ia.modifiche | `aia_mod_` |
| agenti_ia.duplicati | `aia_dup_` |
| agenti_ia.analisi_economiche | `aia_ane_` |
| agenti_ia.tempi_riferimento | `aia_tem_` |
| agenti_ia.impostazioni | `aia_imp_` |
| agenti_ia.percorsi | `aia_per_` |

Esecuzioni, modifiche e duplicati sono comuni a tutti gli agenti. Una tabella nuova per un agente va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core` e i `service` pubblici degli altri moduli.
- Nessun modulo importa `agenti_ia`.

## Regole specifiche
- Un agente nuovo si aggiunge prima come sezione della specifica 08, poi nel codice.
- L'IA non scrive mai da sola: propone, e solo con certezza superiore all'80%. L'operatore conferma. **Unica eccezione** (Mattia, 26/12/2026 e 01/01/2027): Contatti automatici scrive da solo nome, ditta, telefono, email e ruolo (mai Cliente) di chi ha scritto, sopra l'80%, solo in schede nuove o campi vuoti; il codice ricontrolla che siano scritti nei messaggi o nel profilo (il ruolo è una scelta del modello).
- La bozza di risposta non inventa prezzi, date o orari: li lascia tra parentesi quadre. Lo ricontrolla il codice, non solo le istruzioni. L'agente non chiama mai `core.messaggi`.
- **Nessun agente invia messaggi** (Mattia, 31/12/2026: "prepari solo i testi e io invio"). La Prima risposta prepara i testi fissi di `testi_prima_risposta.py`, mai scritti dall'IA: solo privati, mai prezzi, mai telefonate. Un testo nuovo o cambiato va approvato da Mattia.
- Mai inventare dati fiscali (P.IVA, codice fiscale, SDI, PEC).
- I calcoli economici li fa solo il codice; l'IA stima, non calcola. Tariffe e percentuali si leggono da Commesse e non si cambiano mai.
- Codice e fonti ufficiali compilano solo campi vuoti; mai sovrascrivere valori dell'operatore né toccare le note.
- Il modello IA risponde sempre in JSON a schema fisso; una risposta che non rispetta lo schema è un errore, non si interpreta.
- Ogni modifica passa dal `service` del modulo proprietario e finisce in `core.audit`.
- Chiavi e token solo nelle variabili d'ambiente di Railway.
