# Modulo INTEGRAZIONI — Regole

> Codice modulo: `int` · Schema: `integrazioni` · Specifica: da scrivere (`docs/specifiche/07-integrazioni.md`)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Collegamenti con servizi esterni: WhatsApp Business Platform, posta, centralino VoIP, firma elettronica, futura contabilità/fatturazione
- Conversione DWG/DXF → PDF
- Implementa le interfacce `core.messaggi`, `core.firma`, `core.conversioni`
- Riceve messaggi, chiamate ed email e li passa a `anagrafiche.service.registra_contatto`

## Di cosa NON si occupa
- Nessuna logica di business: non decide nulla su clienti, preventivi o commesse, si limita a ricevere, trasformare e passare i dati.
- Non scrive nelle tabelle degli altri moduli.

## Tabelle
Da definire nella specifica (es. log delle chiamate ai servizi, stato delle sincronizzazioni). Codice modulo `int`; ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core` e i `service` pubblici di tutti gli altri moduli.
- Nessun altro modulo importa Integrazioni.

## Regole specifiche
- Credenziali e token solo nelle variabili d'ambiente di Railway.
- Ogni messaggio ricevuto ha un id esterno: mai registrarlo due volte.
- Se un servizio esterno non risponde, si riprova: nessun messaggio va perso.
