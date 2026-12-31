"""Tabelle del Core (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    Uuid,
    func,
)
from sqlalchemy import false as sa_false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("core")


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


class Utente(Base):
    __tablename__ = "utenti"

    cor_ute_id: Mapped[uuid.UUID] = _id()
    cor_ute_email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    cor_ute_password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    cor_ute_nome: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cor_ute_cognome: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cor_ute_ruolo: Mapped[str] = mapped_column(Text, nullable=False)
    cor_ute_telefono: Mapped[str | None] = mapped_column(Text)
    cor_ute_attivo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cor_ute_tecnico: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa_false()
    )
    cor_ute_ultimo_accesso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cor_ute_calendario_token: Mapped[str | None] = mapped_column(Text, unique=True)
    cor_ute_creato_il: Mapped[datetime] = _creato_il()
    cor_ute_modificato_il: Mapped[datetime] = _modificato_il()
    cor_ute_creato_da: Mapped[uuid.UUID | None] = _utente()
    cor_ute_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Documento(Base):
    __tablename__ = "documenti"

    cor_doc_id: Mapped[uuid.UUID] = _id()
    cor_doc_nome_originale: Mapped[str] = mapped_column(Text, nullable=False)
    cor_doc_estensione: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cor_doc_mime: Mapped[str] = mapped_column(Text, nullable=False)
    cor_doc_dimensione: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cor_doc_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    cor_doc_percorso: Mapped[str] = mapped_column(Text, nullable=False)
    cor_doc_modulo: Mapped[str] = mapped_column(Text, nullable=False)
    cor_doc_riferimento_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    cor_doc_origine_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("core.documenti.cor_doc_id"), index=True
    )
    cor_doc_stato_conversione: Mapped[str] = mapped_column(Text, nullable=False, default="nessuna")
    cor_doc_stato: Mapped[str] = mapped_column(Text, nullable=False, default="attivo")
    cor_doc_creato_il: Mapped[datetime] = _creato_il()
    cor_doc_modificato_il: Mapped[datetime] = _modificato_il()
    cor_doc_creato_da: Mapped[uuid.UUID | None] = _utente()
    cor_doc_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Appuntamento(Base):
    __tablename__ = "calendario"

    cor_cal_id: Mapped[uuid.UUID] = _id()
    cor_cal_titolo: Mapped[str] = mapped_column(Text, nullable=False)
    cor_cal_inizio: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cor_cal_fine: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cor_cal_luogo: Mapped[str | None] = mapped_column(Text)
    cor_cal_descrizione: Mapped[str | None] = mapped_column(Text)
    cor_cal_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("core.utenti.cor_ute_id")
    )
    cor_cal_partecipanti: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(Uuid), nullable=False, default=list
    )
    cor_cal_modulo: Mapped[str | None] = mapped_column(Text)
    cor_cal_riferimento_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    cor_cal_stato: Mapped[str] = mapped_column(Text, nullable=False, default="confermato")
    cor_cal_origine: Mapped[str] = mapped_column(Text, nullable=False, default="crm")
    cor_cal_id_esterno: Mapped[str | None] = mapped_column(Text, unique=True)
    cor_cal_sincronizzato_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cor_cal_creato_il: Mapped[datetime] = _creato_il()
    cor_cal_modificato_il: Mapped[datetime] = _modificato_il()
    cor_cal_creato_da: Mapped[uuid.UUID | None] = _utente()
    cor_cal_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Audit(Base):
    """Sola aggiunta: nessuna riga si modifica o si cancella."""

    __tablename__ = "audit"

    cor_aud_id: Mapped[uuid.UUID] = _id()
    cor_aud_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cor_aud_modulo: Mapped[str] = mapped_column(Text, nullable=False)
    cor_aud_tabella: Mapped[str] = mapped_column(Text, nullable=False)
    cor_aud_record_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    cor_aud_azione: Mapped[str] = mapped_column(Text, nullable=False)
    cor_aud_prima: Mapped[dict | None] = mapped_column(JSONB)
    cor_aud_dopo: Mapped[dict | None] = mapped_column(JSONB)
    cor_aud_data_ora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    cor_aud_creato_il: Mapped[datetime] = _creato_il()
    cor_aud_modificato_il: Mapped[datetime] = _modificato_il()
    cor_aud_creato_da: Mapped[uuid.UUID | None] = _utente()
    cor_aud_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Evento(Base):
    __tablename__ = "eventi"

    cor_eve_id: Mapped[uuid.UUID] = _id()
    cor_eve_nome: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    cor_eve_dati: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    cor_eve_data_ora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    cor_eve_stato: Mapped[str] = mapped_column(
        Text, nullable=False, default="da_elaborare", index=True
    )
    cor_eve_tentativi: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cor_eve_errore: Mapped[str | None] = mapped_column(Text)
    cor_eve_creato_il: Mapped[datetime] = _creato_il()
    cor_eve_modificato_il: Mapped[datetime] = _modificato_il()
    cor_eve_creato_da: Mapped[uuid.UUID | None] = _utente()
    cor_eve_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Lavoro(Base):
    """Lavoro a orario (es. controllo notturno). Una riga per lavoro."""

    __tablename__ = "lavori"

    cor_lav_id: Mapped[uuid.UUID] = _id()
    cor_lav_nome: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    cor_lav_orario: Mapped[str] = mapped_column(Text, nullable=False)
    cor_lav_giorno: Mapped[date | None] = mapped_column(Date)
    cor_lav_ultima_esecuzione_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cor_lav_esito: Mapped[str | None] = mapped_column(Text)
    cor_lav_errore: Mapped[str | None] = mapped_column(Text)
    cor_lav_tentativi: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cor_lav_creato_il: Mapped[datetime] = _creato_il()
    cor_lav_modificato_il: Mapped[datetime] = _modificato_il()
    cor_lav_creato_da: Mapped[uuid.UUID | None] = _utente()
    cor_lav_modificato_da: Mapped[uuid.UUID | None] = _utente()
