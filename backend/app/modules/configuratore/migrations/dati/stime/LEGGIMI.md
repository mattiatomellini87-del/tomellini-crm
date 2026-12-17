# Tornate mensili delle stime (specifica 03, Allegato P.7)

Un file per mese, `AAAA-MM.csv`, separatore `;`, colonne `codice_articolo;importo;fonte`.
Ogni file si applica con una migrazione di soli dati che chiama `migrations/stime.py` → `applica_tornata(conn, "AAAA-MM", data)`.
Il primo elenco di stime (16/12/2026) è in `../stime_consigliate.csv`.
