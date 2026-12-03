# Modulo COMMESSE — Regole

> Codice modulo: `com` · Schema: `commesse` · Specifica: da scrivere (`docs/specifiche/05-commesse.md`)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Commessa creata da un preventivo firmato
- Fasi e avanzamento, costi e ricavi, margine reale rispetto al preventivo
- Documenti di commessa

## Di cosa NON si occupa
- Non modifica il preventivo: lo legge da `preventivi.service`.
- Non gestisce la squadra e il lavoro sul posto: lo fa Cantieri.

## Tabelle
Da definire nella specifica. Codice modulo `com`; ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`, `preventivi`
- Ascolta l'evento `preventivi.preventivo_firmato`.

## Funzioni pubbliche ed eventi
Da definire nella specifica.
