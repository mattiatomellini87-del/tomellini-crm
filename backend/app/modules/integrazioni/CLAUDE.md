# Modulo INTEGRAZIONI — Regole

> Codice modulo: `int` · Schema: `integrazioni` · Specifica: `docs/specifiche/07-integrazioni.md`
> Prima leggi il CLAUDE.md generale nella radice del repository.

## Di cosa si occupa
- Collegamenti con servizi esterni: WhatsApp Business Platform, posta, centralino VoIP, futura contabilità/fatturazione
- Conversione DWG/DXF → PDF
- Implementa le interfacce `core.messaggi`, `core.conversioni`, `core.calendario_esterno`, `core.modello_ia` (Claude di Anthropic), `core.dati_aziendali` (VIES) e `core.mappe` (Geoapify)
- Riceve messaggi, chiamate ed email e li passa a `anagrafiche.service.registra_contatto`

## Di cosa NON si occupa
- Nessuna logica di business: non decide nulla su clienti, preventivi o commesse, si limita a ricevere, trasformare e passare i dati.
- Non scrive nelle tabelle degli altri moduli.

## Tabelle
| Tabella | Prefisso | Contenuto |
|---|---|---|
| integrazioni.ricezioni | `int_ric_` | telefonate, messaggi ed email ricevuti, prima di passarli ad Anagrafiche |
| integrazioni.invii | `int_inv_` | email e messaggi WhatsApp in uscita |
| integrazioni.conversioni | `int_cnv_` | conversioni DWG/DXF → PDF |
| integrazioni.richieste_ia | `int_ria_` | chiamate al modello IA: costo, durata, esito (senza testo inviato né risposta) |
| integrazioni.interni | `int_itr_` | interni del centralino abbinati agli utenti del CRM |

Ogni nuova tabella va aggiunta al registro in CLAUDE.md generale, previa approvazione.

## Dipendenze ammesse
- `core` e i `service` pubblici di tutti gli altri moduli.
- Nessun altro modulo importa Integrazioni.

## Regole specifiche
- Credenziali e token solo nelle variabili d'ambiente di Railway.
- Ogni messaggio ricevuto ha un id esterno: mai registrarlo due volte.
- Mappe: a Geoapify vanno solo via, CAP, comune, provincia e nazione. Indirizzi e chiave mai nei log né negli errori.
- Se un servizio esterno non risponde, si riprova: nessun messaggio va perso.
- Centralino: il CRM non si collega mai alla rete dell'ufficio. Parla con il centralino solo il **ponte** sul PC dell'ufficio, che manda eventi al CRM e prende le richieste "chiama" in HTTPS con `INT_YEASTAR_TOKEN_PONTE`. Si registrano **solo le chiamate in entrata** (con avviso): l'audio si trascrive sul server dell'ufficio, non arriva mai al CRM e si cancella dopo 3 giorni; il testo (`int_ric_trascrizione`) non si mostra a nessun utente e si svuota a proposte concluse o dopo 3 giorni.
