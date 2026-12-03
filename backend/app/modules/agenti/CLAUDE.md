# Modulo AGENTI — Regole

> Codice modulo: `age` · Schema: `agenti` · Specifica: da scrivere (`docs/specifiche/02-agenti.md`)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Anagrafica degli agenti, zone, clienti assegnati
- Provvigioni

## Di cosa NON si occupa
- Non modifica i dati dei clienti: li legge da `anagrafiche.service`.
- Non crea preventivi: riceve gli eventi da Preventivi e Commesse per calcolare le provvigioni.

## Tabelle
Da definire nella specifica. Codice modulo `age`; ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`
- Ascolta gli eventi di `preventivi` e `commesse` (senza importarli).

## Funzioni pubbliche ed eventi
Da definire nella specifica.
