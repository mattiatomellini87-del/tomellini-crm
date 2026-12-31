# Modulo CONFIGURATORE — Regole

> Codice modulo: `cfg` · Schema: `configuratore` · Specifica: `docs/specifiche/03-configuratore.md` (APPROVATA 06/12/2026)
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
Descritte nella specifica, sezione 3: categorie, prodotti, opzioni, valori, regole, materiali, prezzi_materiali, distinte, listini, prezzi, configurazioni, configurazioni_righe, configurazioni_distinte, schede_tecniche, schede_tecniche_voci (Allegato AF). Ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`

## Regole specifiche
- Una configurazione già usata in un preventivo non si modifica: si crea una nuova versione.
- I listini hanno data di validità: un prezzo passato non si sovrascrive.
- Permessi: Ufficio e Amministratore configurano; Catalogo e listini e la validazione dei fuori standard solo Amministratore (Allegato H, 09/12/2026). Dal 29/12/2026 (Allegato AE) anche la voce di menu, l'elenco delle configurazioni, gli Articoli e le varianti: l'Ufficio configura solo da un preventivo.

## Funzioni pubbliche ed eventi
Vedi la specifica, sezioni 6 e 7. Funzioni principali per gli altri moduli: `get_configurazione` (snapshot prezzato per la riga del preventivo), `segna_in_uso` (all'invio del preventivo: da lì la configurazione non si modifica), `nuova_versione`, `duplica_configurazione` (copia indipendente per "Duplica prodotto"), `registra_esito_tecnico` e `distinta_configurazione` (per agenti_ia), `schede_tecniche` (PDF dei materiali usati e voci senza scheda, per la stampa del preventivo).

## Agente tecnico
L'agente IA tecnico non sta in questo modulo: vive in `agenti_ia` (specifica 08) e usa solo le funzioni di `service.py`. Al preventivo passa sempre il prezzo di listino; il prezzo consigliato dall'agente è solo un suggerimento.
