"""Eventi del modulo Cantieri (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
Dati di ogni evento (specifica 06, sezione 7):
- CANTIERE_CREATO: {"can_can_id", "com_com_id"}
- CANTIERE_APERTO / CANTIERE_CHIUSO: {"can_can_id", "com_com_id", "ana_sog_id", "ana_ind_id", "codice", "nome",
  "indirizzo", "commessa_numero", "data" (aaaa-mm-gg, Europe/Rome), "data_ora" (ISO), "cor_ute_id",
  "cantiere_id", "soggetto_id"}. Gli ultimi due ripetono can_can_id e ana_sog_id con i nomi letti da Anagrafiche
  (cronologia del cliente, richiesta di Mattia del 26/12/2026).
- ORE_REGISTRATE: {"id_evento", "com_com_id", "can_can_id", "can_prs_id", "data", "ore", "cor_ute_id"}
  Parte alla conferma dell'ufficio. Una correzione successiva manda un nuovo evento con un nuovo
  id_evento e la DIFFERENZA di ore (anche negativa). Commesse salva id_evento in com_cos_id_esterno.
- SCONTRINO_REGISTRATO: {"id_evento", "can_sco_id", "com_com_id", "can_can_id", "data", "categoria",
  "descrizione", "fornitore", "fornitore_partita_iva", "fornitore_ana_sog_id", "imponibile", "cor_doc_id"}
  Parte quando lo scontrino è confermato (in automatico se la lettura è sicura, o dall'ufficio).
  Correzioni e scarti successivi: nuovo id_evento e la differenza di imponibile (negativa se scartato).
- SCONTRINO_CARICATO (interno): {"can_sco_id"} — avvia la lettura automatica in sottofondo.
- FOTO_SALVATA: {"id_evento", "documento_id", "tipo" ("foto"/"video"), "soggetto_id", "cantiere_id" (None senza
  cantiere), "codice", "com_com_id", "preventivo_id" (preventivo della commessa, o None), "fase" ("prima"/"durante"/
  "dopo"/None), "scattata_il", "cor_ute_id"}. Parte per ogni foto o video del diario e di "Foto e video". Anagrafiche
  e Preventivi collegano lo stesso file, senza copie. Il cliente non vede mai foto e video.
- PROBLEMA_SEGNALATO / FINE_LAVORI_SEGNALATA: {"can_dia_id", "can_can_id", "com_com_id", "cor_ute_id", "testo"}

Ore e importi viaggiano come testo con due decimali (es. "7.50", "-10.00"), per non perdere precisione.

In fondo al file il modulo si iscrive ai propri eventi interni (l'app importa events.py all'avvio).
"""

CANTIERE_CREATO = "cantieri.cantiere_creato"
CANTIERE_APERTO = "cantieri.cantiere_aperto"
CANTIERE_CHIUSO = "cantieri.cantiere_chiuso"
ORE_REGISTRATE = "cantieri.ore_registrate"
SCONTRINO_REGISTRATO = "cantieri.scontrino_registrato"
SCONTRINO_CARICATO = "cantieri.scontrino_caricato"
FOTO_SALVATA = "cantieri.foto_salvata"
PROBLEMA_SEGNALATO = "cantieri.problema_segnalato"
FINE_LAVORI_SEGNALATA = "cantieri.fine_lavori_segnalata"

from app.modules.cantieri import (  # noqa: E402
    ascoltatori,  # noqa: F401  (iscrizione agli eventi)
    lettura_scontrini,  # noqa: F401  (iscrizione agli eventi)
)
