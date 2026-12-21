"""Tabelle del modulo Integrazioni (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.

Tabelle presenti: `richieste_ia` (migrazione 0001), `ricezioni` e `invii` (migrazione 0002),
`interni` e le colonne della trascrizione in `ricezioni` (migrazione 0003, centralino).
`conversioni` e `firme` (specifica 07, §3) si aggiungono con i rispettivi collegamenti.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Index, Integer, Numeric, Text, Uuid, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("integrazioni")


class RichiestaIA(Base):
    """Una chiamata al modello IA. Non si salvano il testo inviato né la risposta."""

    __tablename__ = "richieste_ia"
    __table_args__ = (
        Index("ix_integrazioni_richieste_ia_creato_il", "int_ria_creato_il"),
        Index("ix_integrazioni_richieste_ia_modulo", "int_ria_modulo_origine"),
    )

    int_ria_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    int_ria_modulo_origine: Mapped[str] = mapped_column(Text, nullable=False)
    int_ria_riferimento_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_ria_schema: Mapped[str | None] = mapped_column(Text)
    int_ria_tipo_dato: Mapped[str] = mapped_column(Text, nullable=False)  # testo / immagine / documenti
    int_ria_modello: Mapped[str | None] = mapped_column(Text)
    int_ria_token_entrata: Mapped[int | None] = mapped_column(Integer)
    int_ria_token_uscita: Mapped[int | None] = mapped_column(Integer)
    int_ria_costo_stimato: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))  # dollari
    int_ria_durata_ms: Mapped[int | None] = mapped_column(Integer)
    int_ria_stato: Mapped[str] = mapped_column(Text, nullable=False)  # completata / rifiutata / errore
    int_ria_tentativi: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    int_ria_errore: Mapped[str | None] = mapped_column(Text)
    int_ria_creato_il: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    int_ria_modificato_il: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    int_ria_creato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_ria_modificato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)


def _creato_il():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _modificato_il():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class Ricezione(Base):
    """Tutto ciò che arriva dall'esterno, così com'è arrivato, prima di passarlo ad Anagrafiche."""

    __tablename__ = "ricezioni"
    __table_args__ = (
        Index(
            "ux_integrazioni_ricezioni_id_esterno",
            "int_ric_canale", "int_ric_tipo", "int_ric_id_esterno",
            unique=True,
        ),
        Index("ix_integrazioni_ricezioni_coda", "int_ric_stato", "int_ric_prossimo_tentativo_il"),
    )

    int_ric_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    int_ric_canale: Mapped[str] = mapped_column(Text, nullable=False)  # telefono / whatsapp / email
    int_ric_tipo: Mapped[str] = mapped_column(Text, nullable=False)  # messaggio, eco, stato_messaggio, ...
    int_ric_id_esterno: Mapped[str] = mapped_column(Text, nullable=False)
    int_ric_ricevuto_il: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    int_ric_dati: Mapped[dict] = mapped_column(JSONB, nullable=False)
    int_ric_stato: Mapped[str] = mapped_column(Text, nullable=False, default="da_elaborare")
    int_ric_tentativi: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    int_ric_prossimo_tentativo_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    int_ric_errore: Mapped[str | None] = mapped_column(Text)
    int_ric_ana_con_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # Solo chiamate in entrata registrate: mai mostrato agli utenti, svuotato entro 3 giorni (spec 07 §4.2).
    int_ric_trascrizione: Mapped[str | None] = mapped_column(Text)
    int_ric_trascrizione_cancellata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    int_ric_creato_il: Mapped[datetime] = _creato_il()
    int_ric_modificato_il: Mapped[datetime] = _modificato_il()
    int_ric_creato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_ric_modificato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class Invio(Base):
    """Email e messaggi WhatsApp in uscita, chiesti dagli altri moduli tramite core.messaggi."""

    __tablename__ = "invii"
    __table_args__ = (
        Index("ux_integrazioni_invii_chiave_idempotenza", "int_inv_chiave_idempotenza", unique=True),
        Index("ix_integrazioni_invii_id_esterno", "int_inv_id_esterno"),
        Index("ix_integrazioni_invii_coda", "int_inv_stato", "int_inv_prossimo_tentativo_il"),
    )

    int_inv_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    int_inv_canale: Mapped[str] = mapped_column(Text, nullable=False)  # email / whatsapp
    int_inv_destinatario: Mapped[str] = mapped_column(Text, nullable=False)
    int_inv_oggetto: Mapped[str | None] = mapped_column(Text)
    int_inv_testo: Mapped[str | None] = mapped_column(Text)
    int_inv_modello: Mapped[str | None] = mapped_column(Text)
    int_inv_modello_parametri: Mapped[list | None] = mapped_column(JSONB)
    int_inv_allegati_cor_doc_id: Mapped[list[uuid.UUID] | None] = mapped_column(ARRAY(Uuid))
    int_inv_modulo_origine: Mapped[str] = mapped_column(Text, nullable=False)
    int_inv_riferimento_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_inv_chiave_idempotenza: Mapped[str] = mapped_column(Text, nullable=False)
    int_inv_stato: Mapped[str] = mapped_column(Text, nullable=False, default="in_coda")
    int_inv_tentativi: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    int_inv_prossimo_tentativo_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    int_inv_errore: Mapped[str | None] = mapped_column(Text)
    int_inv_id_esterno: Mapped[str | None] = mapped_column(Text)
    int_inv_inviato_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    int_inv_ana_con_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_inv_creato_il: Mapped[datetime] = _creato_il()
    int_inv_modificato_il: Mapped[datetime] = _modificato_il()
    int_inv_creato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_inv_modificato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class Interno(Base):
    """Interno del centralino abbinato a un utente del CRM (specifica 07, §3 e §4.2)."""

    __tablename__ = "interni"
    __table_args__ = (Index("ux_integrazioni_interni_numero", "int_itr_numero", unique=True),)

    int_itr_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    int_itr_numero: Mapped[str] = mapped_column(Text, nullable=False)
    int_itr_descrizione: Mapped[str | None] = mapped_column(Text)
    int_itr_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # foreign key verso core.utenti nella migrazione 0003
    int_itr_avvisi: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    int_itr_attivo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    int_itr_creato_il: Mapped[datetime] = _creato_il()
    int_itr_modificato_il: Mapped[datetime] = _modificato_il()
    int_itr_creato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    int_itr_modificato_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
