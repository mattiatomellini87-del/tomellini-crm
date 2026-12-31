"""Eventi del modulo Configuratore (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
Dati di ogni evento (gli id arrivano come testo):
- CONFIGURAZIONE_SALVATA: {"cfg_cnf_id", "codice", "versione", "prodotto_id"} — a ogni salvataggio di una
  bozza; l'agente tecnico (modulo agenti_ia) lo ascolta e fa il controllo
- ESITO_TECNICO_REGISTRATO: {"cfg_cnf_id", "esito"}
- LISTINO_PUBBLICATO: {"cfg_lis_id", "valido_dal"}

Il modulo non ascolta eventi di altri moduli (specifica 03, §7).
"""

CONFIGURAZIONE_SALVATA = "configuratore.configurazione_salvata"
ESITO_TECNICO_REGISTRATO = "configuratore.esito_tecnico_registrato"
LISTINO_PUBBLICATO = "configuratore.listino_pubblicato"
