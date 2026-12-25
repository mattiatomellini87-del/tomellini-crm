# Tornate mensili delle stime (specifica 03, Allegati P.8 e P.13)

Un file per mese, `AAAA-MM.csv`, separatore `;`, colonne
`codice_articolo;importo;fonte;tipo_fonte;fonte_breve;ore_officina;ore_montaggio;composizione`.
Ogni file si applica con una migrazione di soli dati che chiama `migrations/stime.py` → `applica_tornata(conn, "AAAA-MM", data)`.
Il primo elenco di stime (16/12/2026) è in `../stime_consigliate.csv`. I file del 2026 hanno solo le prime tre colonne: fonte
breve e composizione stanno in `../fonti_composizioni.csv` (migrazione 0036).

Dal 2027 tutte le colonne sono obbligatorie: senza, la migrazione si ferma.
- `tipo_fonte`: `listino_fornitore` (listino o fattura caricati da Mattia), `internet` (prezzario o sito), `stima_ia` (nessuna fonte diretta);
- `fonte_breve`: poche parole che si leggono sotto il prezzo, per esempio "Listino AluK profili 06/2026", "Prezzario Piemonte 2026",
  "Internet: edilnet.it", "Confronto con vetri Leali". Il listino interno del CRM (LIS-…) non è un listino fornitore;
- `ore_officina`, `ore_montaggio`: ore a 30 € per l'unità del prezzo (m², metro o pezzo), 0 se non ce ne sono;
- `composizione`: `calcolata` se materiale e ore vengono dal calcolo scritto nella fonte, `stimata` se le ore sono stimate su un prezzo già finito.
Il costo del materiale lo calcola il programma: importo ÷ 1,32 − ore × 30 €.

Regola delle fonti (Allegato P.8 punto 7): prima i listini e le fatture caricati da Mattia (elenco in `configuratore/listini-fornitori.md`
nella cartella dei file del progetto), solo dopo prezzari e internet. Stima = (materiale scontato × 1,2 + officina + posa stimata) × 1,10 × 1,20,
con le ore a 30 €/h dal 23/12/2026 (Allegato P.14).
Nella fonte scrivere listino e sconto, cosa è STIMA e quanto vale la posa, per esempio:
"Listino AluK profili B 15/06/2026 serie 313 -38%, ..., POSA STIMA 4 h (138 €/m²), ×1,10 ×1,20; dicembre 2026".
