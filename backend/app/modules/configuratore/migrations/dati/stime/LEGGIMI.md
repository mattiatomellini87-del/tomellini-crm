# Tornate mensili delle stime (specifica 03, Allegati P.8, P.13 e P.17)

Un file per mese, `AAAA-MM.csv`, separatore `;`, colonne
`codice_articolo;importo;fonte;tipo_fonte;fonte_breve;ore_officina;ore_montaggio;composizione`.
Ogni file si applica con una migrazione di soli dati che chiama `migrations/stime.py` → `applica_tornata(conn, "AAAA-MM", data)`.
Il primo elenco di stime (16/12/2026) è in `../stime_consigliate.csv`. I file del 2026 hanno solo le prime tre colonne: fonte
breve e composizione stanno in `../fonti_composizioni.csv` (migrazione 0036).

Dal 2027 tutte le colonne sono obbligatorie: senza, la migrazione si ferma.
- `tipo_fonte`: `listino_fornitore` (listino o fattura caricati da Mattia), `internet` (prezzario o sito), `stima_ia` (nessuna fonte diretta);
- `fonte_breve`: poche parole che si leggono sotto il prezzo, per esempio "Listino AluK profili 06/2026", "Prezzario Piemonte 2026",
  "Internet: edilnet.it", "Confronto con vetri Leali". Il listino interno del CRM (LIS-…) non è un listino fornitore;
- `ore_officina`, `ore_montaggio`: ore a 30 € per l'unità del prezzo (m², metro o pezzo), 0 se non ce ne sono. Le ore di cantiere
  di serramenti, persiane, porte, tapparelle… (tabella dell'Allegato P.17) NON si mettono qui: le calcola il programma.
  `ore_montaggio` resta solo per gli accessori fuori tabella (motori, automazioni, maniglioni);
- `composizione`: `calcolata` se materiale e ore vengono dal calcolo scritto nella fonte, `stimata` se le ore sono stimate su un prezzo già finito;
  per i profili dei serramenti `serramento_calcolata` o `serramento_stimata`: `ore_officina` = ore del serramento di riferimento
  (`consigliato.py`: 1 anta su 1,17 m², fisso 1,4, porta 2,2, scorrevole e libro 5,28) ÷ i suoi m². Il programma usa il materiale
  al m² e le ore a serramento intero.
Il costo del materiale lo calcola il programma: importo ÷ 1,32 − ore × 30 €.

Regola delle fonti (Allegato P.8 punto 7): prima i listini e le fatture caricati da Mattia (elenco in `configuratore/listini-fornitori.md`
nella cartella dei file del progetto), solo dopo prezzari e internet. Dal 29/12/2026 (Allegato P.17)
stima = (materiale scontato + officina) × 1,10 × 1,20, con le ore a 30 €/h, senza il +20% sul materiale e senza la posa in cantiere.
Nella fonte scrivere listino e sconto, e cosa è STIMA, per esempio:
"Listino AluK profili B 15/06/2026 serie 313 -38%, ..., officina 5 h a serramento, ×1,10 ×1,20; gennaio 2027".
