"""Eventi pubblicati dal Core (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
"""

DOCUMENTO_SALVATO = "core.documento_salvato"
CONVERSIONE_COMPLETATA = "core.conversione_completata"
APPUNTAMENTO_CREATO = "core.appuntamento_creato"
APPUNTAMENTO_MODIFICATO = "core.appuntamento_modificato"
APPUNTAMENTO_ANNULLATO = "core.appuntamento_annullato"

# Pubblicati da Integrazioni per conto del Core (vedi docs/specifiche/00-core.md, sezione 7).
# {id_esterno, canale, stato: inviato/consegnato/letto/errore, data_ora, errore, modulo_origine, riferimento_id}
MESSAGGIO_AGGIORNATO = "core.messaggio_aggiornato"
# {firma_id, cor_doc_id_firmato, data_ora, modulo_origine, riferimento_id}
FIRMA_COMPLETATA = "core.firma_completata"
# {firma_id, motivo, data_ora, modulo_origine, riferimento_id}
FIRMA_RIFIUTATA = "core.firma_rifiutata"
