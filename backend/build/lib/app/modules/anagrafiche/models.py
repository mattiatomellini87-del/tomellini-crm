"""Tabelle del modulo Anagrafiche (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
I riferimenti a core e agenti sono solo UUID, senza foreign key.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ARRAY, Boolean, DateTime, ForeignKey, Index, Integer, Numeric, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("anagrafiche")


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


class Soggetto(Base):
    __tablename__ = "soggetti"

    ana_sog_id: Mapped[uuid.UUID] = _id()
    ana_sog_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    ana_sog_ruoli: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    ana_sog_ragione_sociale: Mapped[str | None] = mapped_column(Text)
    ana_sog_nome: Mapped[str | None] = mapped_column(Text)
    ana_sog_cognome: Mapped[str | None] = mapped_column(Text)
    ana_sog_partita_iva: Mapped[str | None] = mapped_column(Text, index=True)
    ana_sog_codice_fiscale: Mapped[str | None] = mapped_column(Text, index=True)
    ana_sog_codice_sdi: Mapped[str | None] = mapped_column(Text)
    ana_sog_pec: Mapped[str | None] = mapped_column(Text, index=True)
    ana_sog_age_age_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    ana_sog_stato: Mapped[str] = mapped_column(Text, nullable=False, default="attivo")
    ana_sog_note: Mapped[str | None] = mapped_column(Text)
    # Validazione dei dati (specifica 01, sezione 11-bis)
    ana_sog_stato_validazione: Mapped[str] = mapped_column(
        Text, nullable=False, default="da_verificare", server_default=text("'da_verificare'"), index=True
    )
    ana_sog_validazione_nota: Mapped[str | None] = mapped_column(Text)
    ana_sog_validato_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ana_sog_duplicato_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("anagrafiche.soggetti.ana_sog_id")
    )
    # Messaggi automatici ai privati (specifica 01, sezione 5.9)
    ana_sog_messaggi_consenso_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ana_sog_messaggi_stop_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ana_sog_creato_il: Mapped[datetime] = _creato_il()
    ana_sog_modificato_il: Mapped[datetime] = _modificato_il()
    ana_sog_creato_da: Mapped[uuid.UUID | None] = _utente()
    ana_sog_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Referente(Base):
    __tablename__ = "referenti"

    ana_ref_id: Mapped[uuid.UUID] = _id()
    ana_ref_ana_sog_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("anagrafiche.soggetti.ana_sog_id"), nullable=False, index=True
    )
    ana_ref_nome: Mapped[str | None] = mapped_column(Text)
    ana_ref_cognome: Mapped[str | None] = mapped_column(Text)
    ana_ref_ruolo: Mapped[str | None] = mapped_column(Text)
    ana_ref_note: Mapped[str | None] = mapped_column(Text)
    ana_ref_creato_il: Mapped[datetime] = _creato_il()
    ana_ref_modificato_il: Mapped[datetime] = _modificato_il()
    ana_ref_creato_da: Mapped[uuid.UUID | None] = _utente()
    ana_ref_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Indirizzo(Base):
    __tablename__ = "indirizzi"

    ana_ind_id: Mapped[uuid.UUID] = _id()
    ana_ind_ana_sog_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("anagrafiche.soggetti.ana_sog_id"), nullable=False, index=True
    )
    ana_ind_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    ana_ind_via: Mapped[str | None] = mapped_column(Text)
    ana_ind_cap: Mapped[str | None] = mapped_column(Text)
    ana_ind_comune: Mapped[str | None] = mapped_column(Text)
    ana_ind_provincia: Mapped[str | None] = mapped_column(Text)
    ana_ind_nazione: Mapped[str | None] = mapped_column(Text)
    ana_ind_lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    ana_ind_lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    # "automatica" (trovata da core.mappe) o "manuale"; un punto manuale non si sostituisce mai.
    ana_ind_posizione_origine: Mapped[str | None] = mapped_column(Text)
    # Ultima ricerca automatica, riuscita o no: evita di ripetere ogni notte le ricerche fallite.
    ana_ind_posizione_cercata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ana_ind_creato_il: Mapped[datetime] = _creato_il()
    ana_ind_modificato_il: Mapped[datetime] = _modificato_il()
    ana_ind_creato_da: Mapped[uuid.UUID | None] = _utente()
    ana_ind_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Recapito(Base):
    __tablename__ = "recapiti"

    ana_rec_id: Mapped[uuid.UUID] = _id()
    ana_rec_ana_sog_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("anagrafiche.soggetti.ana_sog_id"), nullable=False, index=True
    )
    ana_rec_ana_ref_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("anagrafiche.referenti.ana_ref_id"), index=True
    )
    ana_rec_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    ana_rec_valore: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    ana_rec_whatsapp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ana_rec_principale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ana_rec_creato_il: Mapped[datetime] = _creato_il()
    ana_rec_modificato_il: Mapped[datetime] = _modificato_il()
    ana_rec_creato_da: Mapped[uuid.UUID | None] = _utente()
    ana_rec_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Contatto(Base):
    """La timeline: telefonate, WhatsApp, email, note."""

    __tablename__ = "contatti"
    __table_args__ = (
        # Lo stesso messaggio o la stessa chiamata non si registra due volte.
        Index(
            "uq_anagrafiche_contatti_canale_id_esterno",
            "ana_con_canale",
            "ana_con_id_esterno",
            unique=True,
        ),
        Index("ix_anagrafiche_contatti_soggetto_data_ora", "ana_con_ana_sog_id", "ana_con_data_ora"),
    )

    ana_con_id: Mapped[uuid.UUID] = _id()
    ana_con_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("anagrafiche.soggetti.ana_sog_id")
    )
    ana_con_ana_ref_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("anagrafiche.referenti.ana_ref_id")
    )
    ana_con_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    ana_con_canale: Mapped[str] = mapped_column(Text, nullable=False)
    ana_con_direzione: Mapped[str | None] = mapped_column(Text)
    ana_con_data_ora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ana_con_oggetto: Mapped[str | None] = mapped_column(Text)
    ana_con_testo: Mapped[str | None] = mapped_column(Text)
    ana_con_durata_sec: Mapped[int | None] = mapped_column(Integer)
    ana_con_esito: Mapped[str | None] = mapped_column(Text)
    ana_con_id_esterno: Mapped[str | None] = mapped_column(Text)
    ana_con_mittente: Mapped[str | None] = mapped_column(Text, index=True)
    ana_con_cor_cal_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # Contatti automatici (specifica 01, sezione 5.8)
    ana_con_nome_mittente: Mapped[str | None] = mapped_column(Text)
    ana_con_suggerito_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("anagrafiche.soggetti.ana_sog_id")
    )
    ana_con_creato_il: Mapped[datetime] = _creato_il()
    ana_con_modificato_il: Mapped[datetime] = _modificato_il()
    ana_con_creato_da: Mapped[uuid.UUID | None] = _utente()
    ana_con_modificato_da: Mapped[uuid.UUID | None] = _utente()


class ContattoDocumento(Base):
    """Collega un contatto ai suoi allegati (documenti in core)."""

    __tablename__ = "contatti_documenti"

    ana_cdo_id: Mapped[uuid.UUID] = _id()
    ana_cdo_ana_con_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("anagrafiche.contatti.ana_con_id"), nullable=False, index=True
    )
    ana_cdo_cor_doc_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    # Da dove arriva il file, per le foto collegate da altri moduli (es. "Cantiere C-2026/004 · prima").
    ana_cdo_provenienza: Mapped[str | None] = mapped_column(Text)
    ana_cdo_creato_il: Mapped[datetime] = _creato_il()
    ana_cdo_modificato_il: Mapped[datetime] = _modificato_il()
    ana_cdo_creato_da: Mapped[uuid.UUID | None] = _utente()
    ana_cdo_modificato_da: Mapped[uuid.UUID | None] = _utente()
