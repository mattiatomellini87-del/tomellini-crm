# Modulo CONFIGURATORE — Regole

> Codice modulo: `cfg` · Schema: `configuratore` · Specifica: `docs/specifiche/03-configuratore.md` (BOZZA)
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
Descritte nella specifica, sezione 3: categorie, prodotti, opzioni, valori, regole, materiali, prezzi_materiali, distinte, listini, prezzi, configurazioni, configurazioni_righe, configurazioni_distinte. Ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`

## Regole specifiche
- Una configurazione già usata in un preventivo non si modifica: si crea una nuova versione.
- I listini hanno data di validità: un prezzo passato non si sovrascrive.

## Funzioni pubbliche ed eventi
Vedi la specifica, sezioni 6 e 7.

## Agente tecnico
L'agente IA tecnico non sta in questo modulo: vive in `agenti_ia` (specifica 08) e usa solo le funzioni di `service.py`. Al preventivo passa sempre il prezzo di listino; il prezzo consigliato dall'agente è solo un suggerimento.
