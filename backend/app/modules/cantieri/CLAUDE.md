# Modulo CANTIERI — Regole

> Codice modulo: `can` · Schema: `cantieri` · Specifica: da scrivere (`docs/specifiche/06-cantieri.md`)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Cantieri collegati alle commesse, con posizione (lat/lng) e stato (aperto/chiuso)
- Squadre, presenze, foto e note dal cantiere
- App ragazzi cantiere (cartella `/app-cantiere`): riconoscimento del cantiere per vicinanza tra quelli aperti

## Di cosa NON si occupa
- Non gestisce costi e ricavi della commessa: li manda a Commesse tramite eventi.
- Non gestisce i dati del cliente: li legge da `anagrafiche.service`.

## Tabelle
Da definire nella specifica. Codice modulo `can`; ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`, `commesse`

## Regole specifiche
- La posizione del telefono si usa solo per proporre il cantiere più vicino: non si traccia il dipendente in continuo (privacy e Statuto dei lavoratori).
- L'app deve funzionare anche senza connessione e sincronizzare dopo.
- L'app usa solo gli endpoint di questo modulo.

## Funzioni pubbliche ed eventi
Da definire nella specifica.
