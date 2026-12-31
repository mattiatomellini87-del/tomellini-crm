# Modulo COMMESSE — Regole

> Codice modulo: `com` · Schema: `commesse` · Specifica: `docs/specifiche/05-commesse.md` (APPROVATA 04/12/2026)
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Commessa creata solo da un preventivo firmato (evento `preventivi.preventivo_firmato`)
- Stati aperta / da finire / chiusa / archiviata, con l'elenco delle cose da finire segnalate dal cliente
- Costi (ore officina e cantiere, materiali, altro) e ricavi (contratto e varianti), margine reale
- Parametri economici (tariffe e percentuali) usati dall'agente IA di controllo economico
- Documenti di commessa

## Di cosa NON si occupa
- Non modifica il preventivo: lo legge da `preventivi.service`.
- Non gestisce la squadra e il lavoro sul posto: lo fa Cantieri, che manda ore confermate e scontrini tramite eventi.
- Non calcola stime e margini previsti: lo fa l'agente IA di controllo economico (modulo `agenti_ia`).
- Non gestisce fatture, acconti e incassi.

## Tabelle
| Tabella | Codice | Prefisso |
|---|---|---|
| commesse.commesse | `com` | `com_com_` |
| commesse.mancanze | `man` | `com_man_` |
| commesse.costi | `cos` | `com_cos_` |
| commesse.ricavi | `ric` | `com_ric_` |
| commesse.documenti | `doc` | `com_doc_` |
| commesse.impostazioni | `imp` | `com_imp_` |

Colonne: vedi la specifica, sezione 3.

## Dipendenze ammesse
- `core`, `anagrafiche`, `preventivi`

## Regole specifiche
- Una sola commessa per preventivo: la creazione è idempotente.
- Righe di costo e ricavo mai cancellate: si segnano `annullato`.
- Ogni riga di costo salva il proprio prezzo unitario: se cambiano le tariffe, i costi passati non cambiano.
- Tariffe e percentuali (generali o della singola commessa) le cambia solo l'Amministratore.
- Il ruolo Cantiere non accede al modulo.

## Funzioni pubbliche (service.py)
- `get_commessa(id)`, `cerca_commesse(filtri)`, `elenco_commesse_aperte()`
- `crea_da_preventivo(pre_pre_id)`, `registra_costo(dati)`
- `riepilogo_economico(com_com_id)`, `parametri_economici(com_com_id=None)`, `storico_commesse_chiuse(filtri)`

## Eventi
- Pubblicati: `commesse.commessa_creata`, `commesse.commessa_stato_cambiato`, `commesse.commessa_chiusa`, `commesse.commessa_pronta`
- Ascoltati: `preventivi.preventivo_firmato`, `cantieri.ore_registrate`, `cantieri.scontrino_registrato` (in `ascoltatori.py`)
