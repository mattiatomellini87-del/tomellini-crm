"""Tabelle del modulo Preventivi (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
I riferimenti ad anagrafiche, agenti, configuratore e ai documenti del Core sono solo UUID,
senza foreign key (i modelli del Core sono privati), come negli altri moduli.
Importi sempre numeric(12,2), mai in virgola mobile.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("preventivi")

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


def _importo():
    return mapped_column(Numeric(12, 2))


class Preventivo(Base):
    __tablename__ = "preventivi"
    __table_args__ = (UniqueConstraint("pre_pre_anno", "pre_pre_progressivo"),)

    pre_pre_id: Mapped[uuid.UUID] = _id()
    pre_pre_numero: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    pre_pre_anno: Mapped[int] = mapped_column(Integer, nullable=False)
    pre_pre_progressivo: Mapped[int] = mapped_column(Integer, nullable=False)
    pre_pre_ana_sog_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    pre_pre_ana_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_pre_ana_ind_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_pre_age_age_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    pre_pre_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_pre_oggetto: Mapped[str | None] = mapped_column(Text)
    pre_pre_stato: Mapped[str] = mapped_column(Text, nullable=False, default="bozza", index=True)
    pre_pre_corrente_pre_ver_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_pre_note_interne: Mapped[str | None] = mapped_column(Text)
    pre_pre_variante_di_pre_pre_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("preventivi.preventivi.pre_pre_id"), index=True
    )
    # Archivio (10/12/2026): diverso da "Elimina" (stato archiviato); il preventivo tiene il suo stato e si ripristina.
    pre_pre_archiviato_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Foto e video del lavoro (§4.2-nonies, 26/12/2026), solo interni: [{cor_doc_id, spuntata, provenienza}].
    pre_pre_foto: Mapped[list | None] = mapped_column(JSONB)
    # Referenti scelti (§4.2-duodecies), id di Anagrafiche in ordine; vuota = solo pre_pre_ana_ref_id, che è il primo.
    pre_pre_referenti: Mapped[list | None] = mapped_column(JSONB)
    # Messaggi automatici fermati dall'ufficio e preventivo rifiutato (§4.10, 31/12/2026).
    pre_pre_messaggi_fermati_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pre_pre_rifiuto_motivo: Mapped[str | None] = mapped_column(Text)
    pre_pre_rifiuto_nota: Mapped[str | None] = mapped_column(Text)
    # Bozza creata dal CRM dalle indicazioni del cliente (§4.11, 31/12/2026).
    pre_pre_da_richiesta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pre_pre_creato_il: Mapped[datetime] = _creato_il()
    pre_pre_modificato_il: Mapped[datetime] = _modificato_il()
    pre_pre_creato_da: Mapped[uuid.UUID | None] = _utente()
    pre_pre_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Versione(Base):
    __tablename__ = "versioni"
    __table_args__ = (UniqueConstraint("pre_ver_pre_pre_id", "pre_ver_numero"),)

    pre_ver_id: Mapped[uuid.UUID] = _id()
    pre_ver_pre_pre_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("preventivi.preventivi.pre_pre_id"), nullable=False, index=True
    )
    pre_ver_numero: Mapped[int] = mapped_column(Integer, nullable=False)
    pre_ver_stato: Mapped[str] = mapped_column(Text, nullable=False, default="bozza", index=True)
    pre_ver_data_emissione: Mapped[date | None] = mapped_column(Date)
    pre_ver_valida_fino: Mapped[date | None] = mapped_column(Date, index=True)
    pre_ver_cliente_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    pre_ver_testo_introduttivo: Mapped[str | None] = mapped_column(Text)
    pre_ver_condizioni: Mapped[str | None] = mapped_column(Text)
    pre_ver_pagamento: Mapped[str | None] = mapped_column(Text)
    pre_ver_sconto_percentuale: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    pre_ver_totale_imponibile: Mapped[Decimal | None] = _importo()
    pre_ver_totale_iva: Mapped[Decimal | None] = _importo()
    pre_ver_riepilogo_iva: Mapped[list | None] = mapped_column(JSONB)
    pre_ver_totale: Mapped[Decimal | None] = _importo()
    pre_ver_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_ver_bloccata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pre_ver_promemoria_inviato_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Casella "Mostra IVA nel PDF" (14/12/2026): no = solo imponibile con la nota "IVA esclusa".
    pre_ver_mostra_iva: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    # Casella "Mostra trasmittanza Uw nel PDF" (18/12/2026), spenta di base: Uw dal Configuratore (spec 03 All. X).
    pre_ver_mostra_uw: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    # Layout del PDF e dei messaggi (23/12/2026): privato / casa (§4.12) / azienda; vuoto = dal tipo di cliente in Anagrafiche.
    pre_ver_layout: Mapped[str | None] = mapped_column(Text)
    pre_ver_schema_iva_agevolata: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    pre_ver_quota_manodopera: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("20"), server_default="20"
    )
    # Ore di cantiere corrette a mano (§4.2-decies, 29/12/2026): {gruppo: {operatori, ore}}; vuota = stima.
    pre_ver_ore_cantiere: Mapped[dict | None] = mapped_column(JSONB)
    # Prezzo delle posizioni nuove (§4.2-terdecies, 29/12/2026): listino / consigliato; vuota = listino.
    pre_ver_base_prezzi: Mapped[str | None] = mapped_column(Text)
    # Detrazione da mostrare nel layout "casa" (§4.12, 31/12/2026): 50, 36 o vuota.
    pre_ver_detrazione_percentuale: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    pre_ver_creato_il: Mapped[datetime] = _creato_il()
    pre_ver_modificato_il: Mapped[datetime] = _modificato_il()
    pre_ver_creato_da: Mapped[uuid.UUID | None] = _utente()
    pre_ver_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Riga(Base):
    __tablename__ = "righe"

    pre_rig_id: Mapped[uuid.UUID] = _id()
    pre_rig_pre_ver_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("preventivi.versioni.pre_ver_id"), nullable=False, index=True
    )
    pre_rig_ordine: Mapped[int] = mapped_column(Integer, nullable=False)
    pre_rig_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    pre_rig_cfg_cnf_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    pre_rig_configurazione_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    pre_rig_codice: Mapped[str | None] = mapped_column(Text)
    pre_rig_descrizione: Mapped[str | None] = mapped_column(Text)
    pre_rig_unita_misura: Mapped[str | None] = mapped_column(Text)
    pre_rig_quantita: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    pre_rig_prezzo_listino: Mapped[Decimal | None] = _importo()
    pre_rig_prezzo_unitario: Mapped[Decimal | None] = _importo()
    pre_rig_sconto_percentuale: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    pre_rig_regime_iva: Mapped[str | None] = mapped_column(Text)
    pre_rig_aliquota_iva: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    pre_rig_bene_significativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pre_rig_valore_bene_significativo: Mapped[Decimal | None] = _importo()
    pre_rig_totale: Mapped[Decimal | None] = _importo()
    # Voci separate, costo materiale e ore per unità (specifica 04, §4.2-quater, 10/12/2026).
    pre_rig_voce: Mapped[str | None] = mapped_column(Text)
    pre_rig_costo_materiale: Mapped[Decimal | None] = _importo()
    pre_rig_locale: Mapped[str | None] = mapped_column(Text)  # locale della posizione (Riepilogo, 16/12/2026)
    # Articoli del Configuratore (spec 03 Allegato R.5, 17/12/2026): riga non stampata nel PDF; riga il cui importo
    # è compreso in un'altra riga della stessa versione (nel PDF senza prezzo, "compreso").
    pre_rig_nascondi_pdf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    pre_rig_compresa_in_pre_rig_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # Preventivo da allegati (§4.8, 17/12/2026): disegno ritagliato dall'allegato (core.documenti), usato quando
    # il Configuratore non sa disegnare la posizione.
    pre_rig_disegno_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_rig_ore_officina: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    pre_rig_ore_montaggio: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    pre_rig_costi_stimati: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    # Prezzo scelto per la posizione (§4.2-terdecies): listino / consigliato, vuota = listino. Il consigliato è per
    # unità, con la quota di montaggio; se il prezzo unitario è diverso, è stato scritto a mano.
    pre_rig_base_prezzo: Mapped[str | None] = mapped_column(Text)
    pre_rig_prezzo_consigliato: Mapped[Decimal | None] = _importo()
    # Posizione contata nella detrazione (§4.12), sulla sua prima riga; vuota = proposta del CRM.
    pre_rig_detraibile: Mapped[bool | None] = mapped_column(Boolean)
    pre_rig_creato_il: Mapped[datetime] = _creato_il()
    pre_rig_modificato_il: Mapped[datetime] = _modificato_il()
    pre_rig_creato_da: Mapped[uuid.UUID | None] = _utente()
    pre_rig_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Invio(Base):
    __tablename__ = "invii"

    pre_inv_id: Mapped[uuid.UUID] = _id()
    pre_inv_pre_ver_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("preventivi.versioni.pre_ver_id"), nullable=False, index=True
    )
    pre_inv_tipo: Mapped[str] = mapped_column(Text, nullable=False, default="preventivo")
    pre_inv_canale: Mapped[str] = mapped_column(Text, nullable=False)
    pre_inv_destinatario: Mapped[str | None] = mapped_column(Text)
    pre_inv_ana_rec_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_inv_messaggio: Mapped[str | None] = mapped_column(Text)
    pre_inv_stato: Mapped[str] = mapped_column(Text, nullable=False, default="in_coda")
    pre_inv_data_ora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pre_inv_id_esterno: Mapped[str | None] = mapped_column(Text, index=True)
    pre_inv_errore: Mapped[str | None] = mapped_column(Text)
    pre_inv_creato_il: Mapped[datetime] = _creato_il()
    pre_inv_modificato_il: Mapped[datetime] = _modificato_il()
    pre_inv_creato_da: Mapped[uuid.UUID | None] = _utente()
    pre_inv_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Firma(Base):
    __tablename__ = "firme"

    pre_fir_id: Mapped[uuid.UUID] = _id()
    pre_fir_pre_ver_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("preventivi.versioni.pre_ver_id"), nullable=False, index=True
    )
    pre_fir_metodo: Mapped[str] = mapped_column(Text, nullable=False)
    pre_fir_stato: Mapped[str] = mapped_column(Text, nullable=False)
    pre_fir_richiesta_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pre_fir_esito_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pre_fir_firmatario_nome: Mapped[str | None] = mapped_column(Text)
    pre_fir_firmatario_cognome: Mapped[str | None] = mapped_column(Text)
    pre_fir_firmatario_recapito: Mapped[str | None] = mapped_column(Text)
    pre_fir_motivo_rifiuto: Mapped[str | None] = mapped_column(Text)
    pre_fir_id_esterno: Mapped[str | None] = mapped_column(Text, index=True)
    pre_fir_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_fir_prova_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_fir_ana_con_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    pre_fir_creato_il: Mapped[datetime] = _creato_il()
    pre_fir_modificato_il: Mapped[datetime] = _modificato_il()
    pre_fir_creato_da: Mapped[uuid.UUID | None] = _utente()
    pre_fir_modificato_da: Mapped[uuid.UUID | None] = _utente()


class TestoModello(Base):
    __tablename__ = "testi_modello"

    pre_tmo_id: Mapped[uuid.UUID] = _id()
    pre_tmo_nome: Mapped[str] = mapped_column(Text, nullable=False)
    pre_tmo_tipo: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    pre_tmo_testo: Mapped[str] = mapped_column(Text, nullable=False)
    pre_tmo_predefinito: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pre_tmo_stato: Mapped[str] = mapped_column(Text, nullable=False, default="attivo")
    pre_tmo_creato_il: Mapped[datetime] = _creato_il()
    pre_tmo_modificato_il: Mapped[datetime] = _modificato_il()
    pre_tmo_creato_da: Mapped[uuid.UUID | None] = _utente()
    pre_tmo_modificato_da: Mapped[uuid.UUID | None] = _utente()
