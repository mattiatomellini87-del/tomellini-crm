"""Tabelle del modulo Commesse (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
Le schede degli altri moduli (clienti, preventivi, contatti) si collegano solo con un UUID,
senza foreign key; anche utenti e documenti di core si collegano con il solo UUID, come negli altri moduli.
Specifica: docs/specifiche/05-commesse.md, sezione 3.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("commesse")

IMPORTO = Numeric(12, 2)
PERCENTUALE = Numeric(5, 2)
QUANTITA = Numeric(12, 3)


def _id():
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def _creato_il():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _modificato_il():
    return mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


def _utente():
    return mapped_column(Uuid, nullable=True)


class Commessa(Base):
    __tablename__ = "commesse"

    com_com_id: Mapped[uuid.UUID] = _id()
    com_com_numero: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    com_com_titolo: Mapped[str] = mapped_column(Text, nullable=False)
    com_com_ana_sog_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    com_com_ana_ind_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_com_pre_pre_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, unique=True)
    com_com_pre_ver_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_com_metodo_accettazione: Mapped[str | None] = mapped_column(Text)
    com_com_responsabile_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_com_stato: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    com_com_data_accettazione: Mapped[date] = mapped_column(Date, nullable=False)
    com_com_data_chiusura: Mapped[date | None] = mapped_column(Date)
    com_com_importo_contratto: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    # Eccezioni per questa commessa: vuote = valori delle impostazioni generali.
    com_com_tariffa_officina: Mapped[Decimal | None] = mapped_column(IMPORTO)
    com_com_tariffa_cantiere: Mapped[Decimal | None] = mapped_column(IMPORTO)
    com_com_perc_costi_generali: Mapped[Decimal | None] = mapped_column(PERCENTUALE)
    com_com_perc_utile_target: Mapped[Decimal | None] = mapped_column(PERCENTUALE)
    com_com_note: Mapped[str | None] = mapped_column(Text)
    com_com_pronta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    com_com_pronta_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_com_creato_il: Mapped[datetime] = _creato_il()
    com_com_modificato_il: Mapped[datetime] = _modificato_il()
    com_com_creato_da: Mapped[uuid.UUID | None] = _utente()
    com_com_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Mancanza(Base):
    """Una cosa che manca per finire il lavoro, di solito segnalata dal cliente."""

    __tablename__ = "mancanze"

    com_man_id: Mapped[uuid.UUID] = _id()
    com_man_com_com_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("commesse.commesse.com_com_id"), nullable=False, index=True
    )
    com_man_descrizione: Mapped[str] = mapped_column(Text, nullable=False)
    com_man_ana_con_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_man_stato: Mapped[str] = mapped_column(Text, nullable=False)
    com_man_fatta_il: Mapped[date | None] = mapped_column(Date)
    com_man_creato_il: Mapped[datetime] = _creato_il()
    com_man_modificato_il: Mapped[datetime] = _modificato_il()
    com_man_creato_da: Mapped[uuid.UUID | None] = _utente()
    com_man_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Costo(Base):
    __tablename__ = "costi"
    __table_args__ = (
        # Un evento dei cantieri si registra una sola volta.
        Index(
            "ux_commesse_costi_id_esterno",
            "com_cos_id_esterno",
            unique=True,
            postgresql_where=text("com_cos_id_esterno IS NOT NULL"),
        ),
    )

    com_cos_id: Mapped[uuid.UUID] = _id()
    com_cos_com_com_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("commesse.commesse.com_com_id"), nullable=False, index=True
    )
    com_cos_categoria: Mapped[str] = mapped_column(Text, nullable=False)
    com_cos_descrizione: Mapped[str | None] = mapped_column(Text)
    com_cos_data: Mapped[date] = mapped_column(Date, nullable=False)
    com_cos_quantita: Mapped[Decimal | None] = mapped_column(QUANTITA)
    com_cos_unita: Mapped[str | None] = mapped_column(Text)
    com_cos_prezzo_unitario: Mapped[Decimal | None] = mapped_column(IMPORTO)
    com_cos_importo: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    com_cos_fonte_prezzo: Mapped[str] = mapped_column(Text, nullable=False)
    com_cos_riferimento_prezzo: Mapped[str | None] = mapped_column(Text)
    com_cos_ana_con_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_cos_fornitore_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_cos_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    com_cos_fonte: Mapped[str] = mapped_column(Text, nullable=False)
    com_cos_id_esterno: Mapped[str | None] = mapped_column(Text)
    com_cos_stato: Mapped[str] = mapped_column(Text, nullable=False)
    com_cos_creato_il: Mapped[datetime] = _creato_il()
    com_cos_modificato_il: Mapped[datetime] = _modificato_il()
    com_cos_creato_da: Mapped[uuid.UUID | None] = _utente()
    com_cos_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Ricavo(Base):
    __tablename__ = "ricavi"

    com_ric_id: Mapped[uuid.UUID] = _id()
    com_ric_com_com_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("commesse.commesse.com_com_id"), nullable=False, index=True
    )
    com_ric_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    com_ric_descrizione: Mapped[str | None] = mapped_column(Text)
    com_ric_data: Mapped[date] = mapped_column(Date, nullable=False)
    com_ric_importo: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    # Un preventivo firmato dà al massimo una riga di ricavo.
    com_ric_pre_pre_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, unique=True)
    com_ric_stato: Mapped[str] = mapped_column(Text, nullable=False)
    com_ric_creato_il: Mapped[datetime] = _creato_il()
    com_ric_modificato_il: Mapped[datetime] = _modificato_il()
    com_ric_creato_da: Mapped[uuid.UUID | None] = _utente()
    com_ric_modificato_da: Mapped[uuid.UUID | None] = _utente()


class DocumentoCommessa(Base):
    __tablename__ = "documenti"

    com_doc_id: Mapped[uuid.UUID] = _id()
    com_doc_com_com_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("commesse.commesse.com_com_id"), nullable=False, index=True
    )
    com_doc_cor_doc_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    com_doc_categoria: Mapped[str] = mapped_column(Text, nullable=False)
    com_doc_visibile_tecnici: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    com_doc_creato_il: Mapped[datetime] = _creato_il()
    com_doc_modificato_il: Mapped[datetime] = _modificato_il()
    com_doc_creato_da: Mapped[uuid.UUID | None] = _utente()
    com_doc_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Impostazioni(Base):
    """Una sola riga con i parametri economici generali (specifica 05, sezione 3)."""

    __tablename__ = "impostazioni"

    com_imp_id: Mapped[uuid.UUID] = _id()
    com_imp_tariffa_officina: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    com_imp_tariffa_cantiere: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    com_imp_perc_costi_generali: Mapped[Decimal] = mapped_column(PERCENTUALE, nullable=False)
    com_imp_perc_utile_target: Mapped[Decimal] = mapped_column(PERCENTUALE, nullable=False)
    com_imp_creato_il: Mapped[datetime] = _creato_il()
    com_imp_modificato_il: Mapped[datetime] = _modificato_il()
    com_imp_creato_da: Mapped[uuid.UUID | None] = _utente()
    com_imp_modificato_da: Mapped[uuid.UUID | None] = _utente()
