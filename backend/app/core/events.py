"""Eventi pubblicati dal Core (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
"""

# {documento_id, modulo, riferimento_id, estensione, da_convertire}
DOCUMENTO_SALVATO = "core.documento_salvato"
# {documento_id, pdf_id, esito: riuscita/non_riuscita}
CONVERSIONE_COMPLETATA = "core.conversione_completata"
APPUNTAMENTO_CREATO = "core.appuntamento_creato"
APPUNTAMENTO_MODIFICATO = "core.appuntamento_modificato"
APPUNTAMENTO_ANNULLATO = "core.appuntamento_annullato"

# Pubblicati da Integrazioni per conto del Core (vedi docs/specifiche/00-core.md, sezione 7).
# {invio_id, id_esterno, canale, stato: inviato/consegnato/letto/errore, data_ora, errore, modulo_origine, riferimento_id}
MESSAGGIO_AGGIORNATO = "core.messaggio_aggiornato"
# {firma_id, cor_doc_id_firmato, data_ora, modulo_origine, riferimento_id}
FIRMA_COMPLETATA = "core.firma_completata"
# {firma_id, motivo, data_ora, modulo_origine, riferimento_id}
FIRMA_RIFIUTATA = "core.firma_rifiutata"
