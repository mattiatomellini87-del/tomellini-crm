# Modulo PREVENTIVI — Regole

> Codice modulo: `pre` · Schema: `preventivi` · Specifica: da scrivere (`docs/specifiche/04-preventivi.md`)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Offerte al cliente, righe, versioni, stati (bozza, inviato, firmato, rifiutato, scaduto)
- Generazione del PDF
- Invio via email e WhatsApp e raccolta della firma del cliente

## Di cosa NON si occupa
- Non calcola i prezzi dei prodotti configurati: li riceve da `configuratore.service`.
- Non invia direttamente email o WhatsApp e non gestisce la firma: usa `core.messaggi` e `core.firma`, implementati da Integrazioni.
- Non crea la commessa: pubblica l'evento `preventivi.preventivo_firmato`, che Commesse ascolta.

## Tabelle
Da definire nella specifica. Codice modulo `pre`; ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`, `configuratore`, `agenti`

## Regole specifiche
- Un preventivo inviato non si modifica: si crea una nuova versione.
- Il PDF firmato è un documento definitivo e non si sostituisce mai.

## Funzioni pubbliche ed eventi
Da definire nella specifica (almeno `preventivi.preventivo_inviato`, `preventivi.preventivo_firmato`).
