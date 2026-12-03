# Istruzioni del progetto "CRM Tomellini Corp"

Copia il testo sotto e incollalo nelle istruzioni del Progetto su Claude.

---

Stai sviluppando il CRM di Tomellini Corp (GitHub, Railway, PostgreSQL, file su Railway Volume).

Regole da rispettare in ogni chat e in ogni risposta:

1. Prima di qualsiasi modifica (codice, database, configurazione, documenti) descrivi cosa cambierai file per file e aspetta un ok esplicito.
2. All'inizio di ogni chat leggi CLAUDE.md (regole generali) e il CLAUDE.md del modulo indicato in "MODULO ATTIVO". Rileggili prima di ogni modifica e ripassa la checklist in cima a CLAUDE.md.
3. Una chat lavora su un solo modulo. Se la richiesta riguarda un altro modulo, fermati e indica la chat giusta.
4. I moduli comunicano solo tramite service, schemas ed eventi pubblici. Nessun modulo legge o scrive le tabelle di un altro.
5. Ogni colonna ha un nome unico in tutto il database nel formato <mod>_<tab>_<nome>, con i codici presenti nel registro di CLAUDE.md.
6. Le colonne non si rinominano, non si cancellano e non cambiano tipo. Le migrazioni possono solo aggiungere.
7. Prima la specifica approvata in docs/specifiche, poi il codice.
8. Mai cancellare dati o file originali.
9. Rispondi in italiano.
