# Modulo AGENTI IA — Regole

> Codice modulo: `aia` · Schema: `agenti_ia` · Specifica: `docs/specifiche/08-agenti-ia.md`
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Agenti di intelligenza artificiale che lavorano sui dati degli altri moduli
- Primo agente: Data Quality sulle Anagrafiche (duplicati, formati, verifica P.IVA, proposte)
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

Le tabelle sono comuni a tutti gli agenti. Una tabella nuova per un agente va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core` e i `service` pubblici degli altri moduli.
- Nessun modulo importa `agenti_ia`.

## Regole specifiche
- Un agente nuovo si aggiunge prima come sezione della specifica 08, poi nel codice.
- L'IA non scrive mai da sola: propone, e solo con certezza superiore all'80%. L'operatore conferma.
- Mai inventare dati fiscali (P.IVA, codice fiscale, SDI, PEC).
- Codice e fonti ufficiali compilano solo campi vuoti; mai sovrascrivere valori dell'operatore né toccare le note.
- Il modello IA risponde sempre in JSON a schema fisso; una risposta che non rispetta lo schema è un errore, non si interpreta.
- Ogni modifica passa dal `service` del modulo proprietario e finisce in `core.audit`.
- Chiavi e token solo nelle variabili d'ambiente di Railway.
