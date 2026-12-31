"""Tabelle del modulo Agenti IA (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
Le schede degli altri moduli si collegano solo con un UUID, senza foreign key (tranne verso core).

Tabelle del motore comune (esecuzioni, modifiche, duplicati) e tempi di riferimento (migrazione 0003).
`analisi_economiche` (specifica 08, §3) si aggiunge con l'agente di controllo economico.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("agenti_ia")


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


class Esecuzione(Base):
    """Un lavoro di un agente su una scheda."""

    __tablename__ = "esecuzioni"
    __table_args__ = (
        Index("ix_agenti_ia_esecuzioni_riferimento", "aia_ese_modulo", "aia_ese_riferimento_id"),
    )

    aia_ese_id: Mapped[uuid.UUID] = _id()
    aia_ese_agente: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    aia_ese_modulo: Mapped[str] = mapped_column(Text, nullable=False)
    aia_ese_riferimento_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    aia_ese_cor_eve_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # evento di origine (core.eventi)
    aia_ese_stato: Mapped[str] = mapped_column(Text, nullable=False, default="in_corso")
    aia_ese_esito: Mapped[str | None] = mapped_column(Text)
    aia_ese_ingresso: Mapped[dict | None] = mapped_column(JSONB)
    aia_ese_uscita: Mapped[dict | None] = mapped_column(JSONB)
    aia_ese_log: Mapped[str | None] = mapped_column(Text)
    aia_ese_modello: Mapped[str | None] = mapped_column(Text)
    aia_ese_costo: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    aia_ese_durata_ms: Mapped[int | None] = mapped_column(Integer)
    aia_ese_errore: Mapped[str | None] = mapped_column(Text)
    aia_ese_creato_il: Mapped[datetime] = _creato_il()
    aia_ese_modificato_il: Mapped[datetime] = _modificato_il()
    aia_ese_creato_da: Mapped[uuid.UUID | None] = _utente()
    aia_ese_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Modifica(Base):
    """Un campo che un agente ha cambiato o propone di cambiare."""

    __tablename__ = "modifiche"

    aia_mod_id: Mapped[uuid.UUID] = _id()
    aia_mod_aia_ese_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("agenti_ia.esecuzioni.aia_ese_id"), nullable=False, index=True
    )
    aia_mod_campo: Mapped[str] = mapped_column(Text, nullable=False)
    aia_mod_valore_prima: Mapped[str | None] = mapped_column(Text)
    aia_mod_valore_nuovo: Mapped[str | None] = mapped_column(Text)
    aia_mod_fonte: Mapped[str] = mapped_column(Text, nullable=False)
    aia_mod_certezza: Mapped[int | None] = mapped_column(Integer)
    aia_mod_stato: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    aia_mod_deciso_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # DEPRECATA (05/12/2026): non si scrive più
    aia_mod_decisore_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    aia_mod_deciso_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aia_mod_creato_il: Mapped[datetime] = _creato_il()
    aia_mod_modificato_il: Mapped[datetime] = _modificato_il()
    aia_mod_creato_da: Mapped[uuid.UUID | None] = _utente()
    aia_mod_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Duplicato(Base):
    """Un possibile doppione trovato da un agente."""

    __tablename__ = "duplicati"

    aia_dup_id: Mapped[uuid.UUID] = _id()
    aia_dup_aia_ese_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("agenti_ia.esecuzioni.aia_ese_id"), nullable=False, index=True
    )
    aia_dup_riferimento_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    aia_dup_simile_riferimento_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    aia_dup_motivo: Mapped[str | None] = mapped_column(Text)
    aia_dup_punteggio: Mapped[int] = mapped_column(Integer, nullable=False)
    aia_dup_certo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    aia_dup_stato: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    aia_dup_deciso_da: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # DEPRECATA (05/12/2026): non si scrive più
    aia_dup_decisore_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    aia_dup_creato_il: Mapped[datetime] = _creato_il()
    aia_dup_modificato_il: Mapped[datetime] = _modificato_il()
    aia_dup_creato_da: Mapped[uuid.UUID | None] = _utente()
    aia_dup_modificato_da: Mapped[uuid.UUID | None] = _utente()


class TempoRiferimento(Base):
    """Ore tipiche di officina e di cantiere per unità di prodotto (specifica 08, §3). Non si cancella: si archivia."""

    __tablename__ = "tempi_riferimento"
    __table_args__ = (Index("ix_agenti_ia_tempi_riferimento_categoria", "aia_tem_categoria", "aia_tem_stato"),)

    aia_tem_id: Mapped[uuid.UUID] = _id()
    aia_tem_categoria: Mapped[str] = mapped_column(Text, nullable=False)
    aia_tem_descrizione: Mapped[str] = mapped_column(Text, nullable=False)
    aia_tem_unita: Mapped[str] = mapped_column(Text, nullable=False)
    aia_tem_ore_officina: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    aia_tem_ore_cantiere: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    aia_tem_fonte: Mapped[str] = mapped_column(Text, nullable=False)
    aia_tem_riferimento: Mapped[str | None] = mapped_column(Text)
    aia_tem_campioni: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    aia_tem_stato: Mapped[str] = mapped_column(Text, nullable=False, default="attivo")
    aia_tem_creato_il: Mapped[datetime] = _creato_il()
    aia_tem_modificato_il: Mapped[datetime] = _modificato_il()
    aia_tem_creato_da: Mapped[uuid.UUID | None] = _utente()
    aia_tem_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Impostazione(Base):
    """Interruttori del modulo: una riga sola. Senza riga è tutto spento."""

    __tablename__ = "impostazioni"

    aia_imp_id: Mapped[uuid.UUID] = _id()
    aia_imp_prima_risposta_attiva: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    aia_imp_creato_il: Mapped[datetime] = _creato_il()
    aia_imp_modificato_il: Mapped[datetime] = _modificato_il()
    aia_imp_creato_da: Mapped[uuid.UUID | None] = _utente()
    aia_imp_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Percorso(Base):
    """La richiesta di un cliente nuovo, dal primo messaggio alla bozza di preventivo (specifica 08, §4.6)."""

    __tablename__ = "percorsi"
    __table_args__ = (
        Index("uq_agenti_ia_percorsi_numero", "aia_per_numero", unique=True),
        Index("ix_agenti_ia_percorsi_prossimo_controllo", "aia_per_prossimo_controllo_il"),
    )

    aia_per_id: Mapped[uuid.UUID] = _id()
    aia_per_numero: Mapped[str] = mapped_column(Text, nullable=False)
    aia_per_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    aia_per_passo: Mapped[str] = mapped_column(Text, nullable=False)
    aia_per_motivo: Mapped[str | None] = mapped_column(Text)
    aia_per_lavoro: Mapped[str | None] = mapped_column(Text)
    aia_per_riassunto: Mapped[str | None] = mapped_column(Text)
    aia_per_messaggi: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    aia_per_ultimo_ana_con_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    aia_per_prossimo_controllo_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aia_per_tentativi: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    aia_per_bozza_stato: Mapped[str | None] = mapped_column(Text)
    aia_per_bozza_errore: Mapped[str | None] = mapped_column(Text)
    aia_per_pre_pre_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    aia_per_risposta_testo: Mapped[str | None] = mapped_column(Text)
    aia_per_risposta_passo: Mapped[str | None] = mapped_column(Text)
    aia_per_risposta_canale: Mapped[str | None] = mapped_column(Text)
    aia_per_risposta_preparata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aia_per_creato_il: Mapped[datetime] = _creato_il()
    aia_per_modificato_il: Mapped[datetime] = _modificato_il()
    aia_per_creato_da: Mapped[uuid.UUID | None] = _utente()
    aia_per_modificato_da: Mapped[uuid.UUID | None] = _utente()
