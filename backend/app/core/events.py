"""Eventi pubblicati dal Core (PUBBLICO).

Gli altri moduli si iscrivono con `app.core.service.eventi.ascolta(NOME, funzione)`.
"""

DOCUMENTO_SALVATO = "core.documento_salvato"
CONVERSIONE_COMPLETATA = "core.conversione_completata"
APPUNTAMENTO_CREATO = "core.appuntamento_creato"
APPUNTAMENTO_MODIFICATO = "core.appuntamento_modificato"
APPUNTAMENTO_ANNULLATO = "core.appuntamento_annullato"
