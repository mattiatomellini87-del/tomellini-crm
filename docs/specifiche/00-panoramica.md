# CRM Tomellini Corp — Panoramica

> Stato: BOZZA

Ogni richiesta è assegnata a un solo modulo. Le parti tecniche condivise (invio, firma, conversioni) stanno in `integrazioni` o `core`.

| # | Modulo | Sottosezioni principali | Requisiti già indicati |
|---|---|---|---|
| 01 | Anagrafiche | soggetti, referenti, indirizzi, storico contatti, documenti del soggetto | timeline cronologica di telefonate, WhatsApp, email; appuntamenti nel calendario; DWG/DXF convertiti in PDF |
| 02 | Agenti | agenti, zone, clienti assegnati, provvigioni | — |
| 03 | Configuratore | catalogo prodotti, opzioni, regole e prezzi, listini | configuratore per preparare l'offerta al cliente |
| 04 | Preventivi | offerte, versioni, PDF, invio, firma, stato | conferma del preventivo in PDF con firma via email o WhatsApp |
| 05 | Commesse | commessa da preventivo firmato, fasi, costi, documenti | — |
| 06 | Cantieri | cantieri, squadre, presenze, app ragazzi | app ragazzi cantiere; cantiere riconosciuto per vicinanza tra i cantieri aperti |
| 07 | Integrazioni | WhatsApp, email, centralino, firma elettronica, conversione file | adattatori verso i servizi esterni |
| 08 | Agenti IA | agente Data Quality per le anagrafiche; controllo economico delle commesse; distinta tecnica del configuratore | l'IA propone e non scrive; proposte solo con certezza oltre l'80% |
| — | Core | utenti e ruoli, documenti, calendario, audit, eventi | documenti su Railway Volume; dati su PostgreSQL |

## Ordine di lavoro proposto

1. Core minimo (utenti, documenti, calendario) — solo ciò che serve alle Anagrafiche
2. Anagrafiche
3. Integrazioni: email, WhatsApp, centralino (alimentano lo storico contatti)
4. Agenti
5. Configuratore
6. Preventivi (con firma)
7. Commesse
8. Cantieri e app ragazzi
