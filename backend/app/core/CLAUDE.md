# Modulo CORE — Regole

> Codice modulo: `cor` · Schema: `core` · Specifica: `docs/specifiche/00-core.md`
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Utenti, ruoli e login
- Documenti: salvataggio file sul volume Railway (`/data`), metadati, file derivati
- Calendario (appuntamenti)
- Audit di tutte le modifiche
- Sistema di eventi tra moduli
- Lavori a orario (es. controlli notturni), registrati dai moduli con `lavori.pianifica`
- Interfacce per servizi esterni implementate da Integrazioni: `core.messaggi`, `core.conversioni` (DEPRECATA: la conversione passa dalla coda di Integrazioni), `core.calendario_esterno` (non usata per ora), `core.modello_ia`, `core.dati_aziendali`, `core.anteprima_documenti`
- Utenti tecnici senza login (es. Agente IA)

## Di cosa NON si occupa
- Nessuna logica di business: niente clienti, preventivi, commesse, cantieri.
- Non chiama direttamente WhatsApp, posta, centralino: definisce solo le interfacce.

## Tabelle (prefissi dal registro)
| Tabella | Prefisso |
|---|---|
| core.utenti | `cor_ute_` |
| core.documenti | `cor_doc_` |
| core.calendario | `cor_cal_` |
| core.audit | `cor_aud_` |
| core.eventi | `cor_eve_` |
| core.lavori | `cor_lav_` |

## Dipendenze
Nessuna. Il core non importa nessun altro modulo.

## Regole specifiche
- Ogni modifica al core impatta tutti i moduli: elenca sempre quali moduli ne sono toccati prima di chiedere conferma.
- Solo il core scrive sul volume `/data`.
- Le interfacce pubbliche del core, una volta approvate, non cambiano firma: si aggiungono nuove funzioni. Si tolgono solo su decisione del titolare e quando nessun modulo le usa più (es. `core.firma`, 25/12/2026).
