# Modulo CONFIGURATORE — Regole

> Codice modulo: `cfg` · Schema: `configuratore` · Specifica: da scrivere (`docs/specifiche/03-configuratore.md`)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Catalogo prodotti, opzioni e varianti
- Regole di compatibilità tra opzioni
- Calcolo prezzi e listini
- Restituisce una configurazione completa e prezzata da usare nell'offerta

## Di cosa NON si occupa
- Non crea né invia il preventivo, non genera il PDF finale: lo fa Preventivi.
- Non salva dati del cliente.

## Tabelle
Da definire nella specifica. Codice modulo `cfg`; ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`

## Regole specifiche
- Una configurazione già usata in un preventivo non si modifica: si crea una nuova versione.
- I listini hanno data di validità: un prezzo passato non si sovrascrive.

## Funzioni pubbliche ed eventi
Da definire nella specifica.
