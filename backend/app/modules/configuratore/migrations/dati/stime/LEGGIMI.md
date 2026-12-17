# Tornate mensili delle stime (specifica 03, Allegato P.8)

Un file per mese, `AAAA-MM.csv`, separatore `;`, colonne `codice_articolo;importo;fonte`.
Ogni file si applica con una migrazione di soli dati che chiama `migrations/stime.py` → `applica_tornata(conn, "AAAA-MM", data)`.
Il primo elenco di stime (16/12/2026) è in `../stime_consigliate.csv`.

Regola delle fonti (Allegato P.8 punto 7): prima i listini e le fatture caricati da Mattia (elenco in `configuratore/listini-fornitori.md`
nella cartella dei file del progetto), solo dopo prezzari e internet. Stima = (materiale scontato × 1,2 + officina + posa stimata) × 1,10 × 1,20.
Nella fonte scrivere listino e sconto, cosa è STIMA e quanto vale la posa, per esempio:
"Listino AluK profili B 15/06/2026 serie 313 -38%, ..., POSA STIMA 4 h (138 €/m²), ×1,10 ×1,20; dicembre 2026".
