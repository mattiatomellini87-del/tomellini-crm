"""Tabelle del modulo Cantieri (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
Commessa, cliente e fornitore si collegano solo con un UUID, senza foreign key.
Specifica: docs/specifiche/06-cantieri.md, sezione 3.
"""

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    ARRAY,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    Time,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("cantieri")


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


class Cantiere(Base):
    __tablename__ = "cantieri"
    __table_args__ = (
        # Una commessa ha un solo cantiere (decisione del 04/12/2026).
        Index("ux_cantieri_cantieri_commessa", "can_can_com_com_id", unique=True),
    )

    can_can_id: Mapped[uuid.UUID] = _id()
    can_can_codice: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    can_can_nome: Mapped[str] = mapped_column(Text, nullable=False)
    can_can_com_com_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_can_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_can_ana_ind_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_can_via: Mapped[str | None] = mapped_column(Text)
    can_can_cap: Mapped[str | None] = mapped_column(Text)
    can_can_comune: Mapped[str | None] = mapped_column(Text)
    can_can_provincia: Mapped[str | None] = mapped_column(Text)
    can_can_nazione: Mapped[str | None] = mapped_column(Text)
    can_can_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    can_can_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    can_can_raggio_m: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    can_can_stato: Mapped[str] = mapped_column(Text, nullable=False, default="pianificato", index=True)
    can_can_data_inizio_prevista: Mapped[date | None] = mapped_column(Date)
    can_can_data_fine_prevista: Mapped[date | None] = mapped_column(Date)
    can_can_aperto_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_chiuso_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_istruzioni_accesso: Mapped[str | None] = mapped_column(Text)
    can_can_note: Mapped[str | None] = mapped_column(Text)
    # Giorno di montaggio dopo "Lavoro pronto" (31/12/2026, spec 06 §4.1-quinquies).
    can_can_posa_pronta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_posa_giorni_proposti: Mapped[list | None] = mapped_column(JSONB)
    can_can_posa_chiesta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_posa_promemoria_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_posa_risposta: Mapped[str | None] = mapped_column(Text)
    can_can_posa_risposta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_posa_confermata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_can_posa_can_pia_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_can_creato_il: Mapped[datetime] = _creato_il()
    can_can_modificato_il: Mapped[datetime] = _modificato_il()
    can_can_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_can_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Squadra(Base):
    __tablename__ = "squadre"

    can_squ_id: Mapped[uuid.UUID] = _id()
    can_squ_nome: Mapped[str] = mapped_column(Text, nullable=False)
    can_squ_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # caposquadra
    can_squ_stato: Mapped[str] = mapped_column(Text, nullable=False, default="attiva")
    can_squ_note: Mapped[str | None] = mapped_column(Text)
    can_squ_creato_il: Mapped[datetime] = _creato_il()
    can_squ_modificato_il: Mapped[datetime] = _modificato_il()
    can_squ_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_squ_modificato_da: Mapped[uuid.UUID | None] = _utente()


class SquadraMembro(Base):
    __tablename__ = "squadre_membri"

    can_sme_id: Mapped[uuid.UUID] = _id()
    can_sme_can_squ_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cantieri.squadre.can_squ_id"), nullable=False, index=True
    )
    can_sme_cor_ute_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    can_sme_dal: Mapped[date] = mapped_column(Date, nullable=False)
    can_sme_al: Mapped[date | None] = mapped_column(Date)
    can_sme_creato_il: Mapped[datetime] = _creato_il()
    can_sme_modificato_il: Mapped[datetime] = _modificato_il()
    can_sme_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_sme_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Pianificazione(Base):
    __tablename__ = "pianificazioni"

    can_pia_id: Mapped[uuid.UUID] = _id()
    can_pia_can_can_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cantieri.cantieri.can_can_id"), nullable=False, index=True
    )
    can_pia_can_squ_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("cantieri.squadre.can_squ_id"))
    can_pia_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_pia_dal: Mapped[date] = mapped_column(Date, nullable=False)
    can_pia_al: Mapped[date] = mapped_column(Date, nullable=False)
    can_pia_note: Mapped[str | None] = mapped_column(Text)  # DEPRECATA dal 26/12/2026: resta solo la nota in evidenza
    can_pia_tecnici_cor_ute_id: Mapped[list[uuid.UUID] | None] = mapped_column(ARRAY(Uuid))
    can_pia_nota_evidenza: Mapped[str | None] = mapped_column(Text)
    can_pia_ora_inizio: Mapped[time | None] = mapped_column(Time)
    can_pia_ora_fine: Mapped[time | None] = mapped_column(Time)
    can_pia_cor_cal_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_pia_annullata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_pia_creato_il: Mapped[datetime] = _creato_il()
    can_pia_modificato_il: Mapped[datetime] = _modificato_il()
    can_pia_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_pia_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Presenza(Base):
    """Ore lavorate da una persona su un cantiere in un giorno. L'id lo genera l'app."""

    __tablename__ = "presenze"
    __table_args__ = (
        Index(
            "ux_cantieri_presenze_persona_cantiere_giorno",
            "can_prs_cor_ute_id",
            "can_prs_can_can_id",
            "can_prs_data",
            unique=True,
        ),
    )

    can_prs_id: Mapped[uuid.UUID] = _id()
    can_prs_can_can_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cantieri.cantieri.can_can_id"), nullable=False, index=True
    )
    can_prs_cor_ute_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_prs_registrata_da_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_prs_data: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    can_prs_arrivo_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_prs_ore: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    can_prs_modo: Mapped[str] = mapped_column(Text, nullable=False)
    can_prs_distanza_m: Mapped[int | None] = mapped_column(Integer)
    can_prs_stato: Mapped[str] = mapped_column(Text, nullable=False, default="da_confermare", index=True)
    can_prs_note: Mapped[str | None] = mapped_column(Text)
    can_prs_sincronizzata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_prs_nota_fatta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_prs_nota_fatta_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_prs_cor_cal_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_prs_com_man_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_prs_non_lavorato: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    can_prs_motivo_non_lavorato: Mapped[str | None] = mapped_column(Text)
    can_prs_creato_il: Mapped[datetime] = _creato_il()
    can_prs_modificato_il: Mapped[datetime] = _modificato_il()
    can_prs_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_prs_modificato_da: Mapped[uuid.UUID | None] = _utente()


class VoceDiario(Base):
    __tablename__ = "diario"

    can_dia_id: Mapped[uuid.UUID] = _id()
    can_dia_can_can_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cantieri.cantieri.can_can_id"), nullable=False, index=True
    )
    can_dia_cor_ute_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_dia_data_ora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    can_dia_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    can_dia_fase: Mapped[str | None] = mapped_column(Text)
    can_dia_testo: Mapped[str | None] = mapped_column(Text)
    can_dia_sincronizzata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_dia_creato_il: Mapped[datetime] = _creato_il()
    can_dia_modificato_il: Mapped[datetime] = _modificato_il()
    can_dia_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_dia_modificato_da: Mapped[uuid.UUID | None] = _utente()


class DiarioDocumento(Base):
    __tablename__ = "diario_documenti"

    can_ddo_id: Mapped[uuid.UUID] = _id()
    can_ddo_can_dia_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cantieri.diario.can_dia_id"), nullable=False, index=True
    )
    can_ddo_cor_doc_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_ddo_creato_il: Mapped[datetime] = _creato_il()
    can_ddo_modificato_il: Mapped[datetime] = _modificato_il()
    can_ddo_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_ddo_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Scontrino(Base):
    """Scontrino da foto, letto in automatico (specifica 06, punto 4.4). L'id lo genera l'app."""

    __tablename__ = "scontrini"
    __table_args__ = (
        Index("ix_cantieri_scontrini_doppione", "can_sco_fornitore_partita_iva", "can_sco_numero", "can_sco_data"),
    )

    can_sco_id: Mapped[uuid.UUID] = _id()
    can_sco_can_can_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cantieri.cantieri.can_can_id"), nullable=False, index=True
    )
    can_sco_com_com_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    can_sco_cor_ute_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_sco_cor_doc_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_sco_caricato_il: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    can_sco_stato: Mapped[str] = mapped_column(Text, nullable=False, default="da_leggere", index=True)
    can_sco_data: Mapped[date | None] = mapped_column(Date)
    can_sco_fornitore: Mapped[str | None] = mapped_column(Text)
    can_sco_fornitore_partita_iva: Mapped[str | None] = mapped_column(Text)
    can_sco_fornitore_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_sco_numero: Mapped[str | None] = mapped_column(Text)
    can_sco_totale: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    can_sco_imponibile: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    can_sco_iva: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    can_sco_pagamento: Mapped[str | None] = mapped_column(Text)
    can_sco_descrizione: Mapped[str | None] = mapped_column(Text)
    can_sco_categoria: Mapped[str | None] = mapped_column(Text)
    can_sco_lettura: Mapped[dict | None] = mapped_column(JSONB)
    can_sco_lettura_affidabilita: Mapped[str | None] = mapped_column(Text)
    can_sco_letto_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_sco_esito_lettura: Mapped[str | None] = mapped_column(Text)
    can_sco_motivi_controllo: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    can_sco_confermato_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_sco_confermato_da_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_sco_note: Mapped[str | None] = mapped_column(Text)
    can_sco_creato_il: Mapped[datetime] = _creato_il()
    can_sco_modificato_il: Mapped[datetime] = _modificato_il()
    can_sco_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_sco_modificato_da: Mapped[uuid.UUID | None] = _utente()



class LavoroManuale(Base):
    """Lavoro non in elenco cantieri, scritto dal tecnico. L'id lo genera il telefono."""

    __tablename__ = "lavori_manuali"

    can_lma_id: Mapped[uuid.UUID] = _id()
    can_lma_cor_ute_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    can_lma_data: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    can_lma_ore: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    can_lma_cliente: Mapped[str | None] = mapped_column(Text)
    can_lma_luogo: Mapped[str | None] = mapped_column(Text)
    can_lma_descrizione: Mapped[str | None] = mapped_column(Text)
    can_lma_note: Mapped[str | None] = mapped_column(Text)
    can_lma_stato: Mapped[str] = mapped_column(Text, nullable=False, default="da_collegare", index=True)
    can_lma_motivo_scarto: Mapped[str | None] = mapped_column(Text)
    can_lma_can_prs_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("cantieri.presenze.can_prs_id"))
    can_lma_nota_fatta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_lma_nota_fatta_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_lma_cor_cal_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_lma_com_man_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_lma_creato_il: Mapped[datetime] = _creato_il()
    can_lma_modificato_il: Mapped[datetime] = _modificato_il()
    can_lma_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_lma_modificato_da: Mapped[uuid.UUID | None] = _utente()


class FotoDaCollegare(Base):
    """Foto o video salvati con "Più tardi": senza cantiere e senza cliente, finché l'ufficio non li collega.
    Il luogo si salva solo qui e solo per ufficio e amministratore (proposta foto del 26/12/2026)."""

    __tablename__ = "foto_da_collegare"

    can_fdc_id: Mapped[uuid.UUID] = _id()
    can_fdc_cor_doc_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_fdc_cor_ute_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    can_fdc_scattata_il: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    can_fdc_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    can_fdc_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    can_fdc_tipo: Mapped[str] = mapped_column(Text, nullable=False, default="foto")
    can_fdc_stato: Mapped[str] = mapped_column(Text, nullable=False, default="da_collegare", index=True)
    can_fdc_can_can_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("cantieri.cantieri.can_can_id"))
    can_fdc_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    can_fdc_collegata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    can_fdc_creato_il: Mapped[datetime] = _creato_il()
    can_fdc_modificato_il: Mapped[datetime] = _modificato_il()
    can_fdc_creato_da: Mapped[uuid.UUID | None] = _utente()
    can_fdc_modificato_da: Mapped[uuid.UUID | None] = _utente()
