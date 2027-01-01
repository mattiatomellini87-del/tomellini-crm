# Modulo PREVENTIVI — Regole

> Codice modulo: `pre` · Schema: `preventivi` · Specifica: `docs/specifiche/04-preventivi.md` (APPROVATA)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Offerte al cliente, righe, versioni, stati (bozza, inviato, firmato, rifiutato, scaduto)
- Generazione del PDF
- Invio via email e WhatsApp e registrazione dell'accettazione del cliente

## Di cosa NON si occupa
- Non calcola i prezzi dei prodotti configurati: li riceve da `configuratore.service`.
- Non invia direttamente email o WhatsApp: usa `core.messaggi`, implementato da Integrazioni.
- Non crea la commessa: pubblica l'evento `preventivi.preventivo_firmato`, che Commesse ascolta.

## Tabelle (prefissi dal registro)
| Tabella | Prefisso |
|---|---|
| preventivi.preventivi | `pre_pre_` |
| preventivi.versioni | `pre_ver_` |
| preventivi.righe | `pre_rig_` |
| preventivi.invii | `pre_inv_` |
| preventivi.firme | `pre_fir_` |
| preventivi.testi_modello | `pre_tmo_` |

Ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`, `configuratore`, `agenti`

## Regole specifiche
- Un preventivo inviato non si modifica: si crea una nuova versione. Unica eccezione la data, in un reinvio: nasce un PDF nuovo con gli stessi prezzi e quello di prima resta (Mattia, 01/01/2027).
- Il PDF firmato è un documento definitivo e non si sostituisce mai.
- Il cliente accetta in due modi, tutti e due validi: email scritta dal cliente o PDF firmato dal cliente. Li registra l'ufficio. La firma con codice WhatsApp non esiste più (Mattia, 23 e 25/12/2026); il preventivo si può sempre inviare via WhatsApp.
- Le righe conservano una copia (snapshot) della configurazione e dei prezzi ricevuti dal Configuratore: un preventivo inviato non cambia se cambia il listino.
- Importi sempre in `numeric(12,2)`, mai in virgola mobile.
- Sconto massimo 20% rispetto al prezzo scelto per la posizione, listino o consigliato (riga e totale; specifica §4.2-terdecies); oltre, solo l'Amministratore, con traccia in audit.
- IVA: 22%, 10% e mista 10/22 per i beni significativi.
- I testi modello si copiano nella versione: cambiare un modello non tocca i preventivi già fatti.

## Funzioni pubbliche ed eventi
Dettagli nella specifica, sezioni 6 e 7.
- Funzioni: `get_preventivo`, `get_versione`, `cerca_preventivi`, `elenca_preventivi_soggetto`, `get_versione_firmata`
- Eventi: `preventivi.preventivo_creato`, `preventivo_inviato`, `preventivo_firmato`, `preventivo_rifiutato`, `preventivo_scaduto`
