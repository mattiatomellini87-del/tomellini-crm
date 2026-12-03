# Modulo PREVENTIVI — Regole

> Codice modulo: `pre` · Schema: `preventivi` · Specifica: `docs/specifiche/04-preventivi.md` (APPROVATA)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Offerte al cliente, righe, versioni, stati (bozza, inviato, firmato, rifiutato, scaduto)
- Generazione del PDF
- Invio via email e WhatsApp e raccolta della firma del cliente

## Di cosa NON si occupa
- Non calcola i prezzi dei prodotti configurati: li riceve da `configuratore.service`.
- Non invia direttamente email o WhatsApp e non gestisce la firma: usa `core.messaggi` e `core.firma`, implementati da Integrazioni.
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
- Un preventivo inviato non si modifica: si crea una nuova versione.
- Il PDF firmato è un documento definitivo e non si sostituisce mai.
- Il cliente accetta in tre modi, tutti validi: codice via WhatsApp, email scritta dal cliente, PDF firmato dal cliente. Email e PDF li registra l'ufficio.
- Le righe conservano una copia (snapshot) della configurazione e dei prezzi ricevuti dal Configuratore: un preventivo inviato non cambia se cambia il listino.
- Importi sempre in `numeric(12,2)`, mai in virgola mobile.
- Sconto massimo 20% rispetto al prezzo del Configuratore (riga e totale); oltre, solo l'Amministratore, con traccia in audit.
- IVA: 22%, 10% e mista 10/22 per i beni significativi.
- I testi modello si copiano nella versione: cambiare un modello non tocca i preventivi già fatti.

## Funzioni pubbliche ed eventi
Dettagli nella specifica, sezioni 6 e 7.
- Funzioni: `get_preventivo`, `get_versione`, `cerca_preventivi`, `elenca_preventivi_soggetto`, `get_versione_firmata`
- Eventi: `preventivi.preventivo_creato`, `preventivo_inviato`, `preventivo_firmato`, `preventivo_rifiutato`, `preventivo_scaduto`
