# Modulo CANTIERI — Regole

> Codice modulo: `can` · Schema: `cantieri` · Specifica: `docs/specifiche/06-cantieri.md` (APPROVATA 04/12/2026, scontrini 05/12/2026)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Cantieri collegati alle commesse, con posizione (lat/lng) e stato (aperto/chiuso)
- Squadre, presenze (ore per persona, cantiere e giorno), foto e note dal cantiere
- Scontrini da foto, letti in automatico dal modello IA e mandati a Commesse come costi
- App ragazzi cantiere (cartella `/app-cantiere`): riconoscimento del cantiere per vicinanza tra quelli aperti

## Di cosa NON si occupa
- Non gestisce costi e ricavi della commessa: li manda a Commesse tramite eventi.
- Non gestisce i dati del cliente: li legge da `anagrafiche.service`.

## Tabelle (prefissi dal registro)
| Tabella | Prefisso |
|---|---|
| cantieri.cantieri | `can_can_` |
| cantieri.squadre | `can_squ_` |
| cantieri.squadre_membri | `can_sme_` |
| cantieri.pianificazioni | `can_pia_` |
| cantieri.presenze | `can_prs_` |
| cantieri.diario | `can_dia_` |
| cantieri.diario_documenti | `can_ddo_` |
| cantieri.scontrini | `can_sco_` |
| cantieri.lavori_manuali | `can_lma_` |
| cantieri.foto_da_collegare | `can_fdc_` |

Ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core`, `anagrafiche`, `commesse`

## Regole specifiche
- La posizione del telefono si usa solo per proporre il cantiere più vicino: non si traccia il dipendente in continuo (privacy e Statuto dei lavoratori).
- L'app deve funzionare anche senza connessione e sincronizzare dopo.
- L'app usa solo gli endpoint di questo modulo.
- Il calcolo della distanza dal cantiere si fa sul telefono: le coordinate del telefono non vengono inviate al server.
- Il ruolo "cantiere" vede tutti i cantieri (decisione del 03/12/2026).
- Presenze, voci del diario e scontrini hanno l'id generato dall'app, così l'invio ripetuto dopo un periodo senza rete non crea doppioni.

## Funzioni pubbliche (service.py)
- `get_cantiere(id)`, `cerca_cantieri(filtri)`
- `cantiere_di_commessa(com_com_id)`
- `crea_cantiere_da_commessa(com_com_id, dati)`
- `ore_confermate(com_com_id, dal, al)`
- `scontrini_di_commessa(com_com_id)`

## Eventi
- Pubblicati: `cantieri.cantiere_creato`, `cantieri.cantiere_aperto`, `cantieri.cantiere_chiuso`, `cantieri.ore_registrate`, `cantieri.scontrino_registrato`, `cantieri.scontrino_caricato` (interno), `cantieri.problema_segnalato`, `cantieri.fine_lavori_segnalata`
- Ascoltati: `commesse.commessa_creata`, `commesse.commessa_chiusa`
- Usa: `commesse.service.elenco_commesse_aperte()`, `core.modello_ia` (lettura scontrini)
- Lo scontrino si conferma da solo solo se la lettura è sicura (spec 06, punto 4.4); in commessa va l'imponibile.
