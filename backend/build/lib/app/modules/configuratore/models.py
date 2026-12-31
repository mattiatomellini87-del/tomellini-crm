"""Tabelle del modulo Configuratore (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.
I riferimenti agli altri moduli (fornitori in Anagrafiche, esecuzioni degli Agenti IA) e ai
documenti e utenti di core sono solo UUID, senza foreign key.
Specifica: docs/specifiche/03-configuratore.md, sezione 3.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import crea_base

Base = crea_base("configuratore")

IMPORTO = Numeric(12, 2)
QUANTITA = Numeric(12, 3)


def _id():
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def _rif(colonna: str, obbligatorio: bool = True):
    """Riferimento a una tabella dello stesso schema (foreign key ammessa)."""
    return mapped_column(Uuid, ForeignKey(f"configuratore.{colonna}"), nullable=not obbligatorio, index=True)


def _creato_il():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _modificato_il():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


def _utente():
    return mapped_column(Uuid, nullable=True)


class Categoria(Base):
    __tablename__ = "categorie"

    cfg_cat_id: Mapped[uuid.UUID] = _id()
    cfg_cat_padre_cfg_cat_id: Mapped[uuid.UUID | None] = _rif("categorie.cfg_cat_id", obbligatorio=False)
    cfg_cat_codice: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    cfg_cat_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cat_ordine: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cfg_cat_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cat_creato_il: Mapped[datetime] = _creato_il()
    cfg_cat_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_cat_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_cat_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Prodotto(Base):
    __tablename__ = "prodotti"

    cfg_prd_id: Mapped[uuid.UUID] = _id()
    cfg_prd_cfg_cat_id: Mapped[uuid.UUID] = _rif("categorie.cfg_cat_id")
    cfg_prd_codice: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    cfg_prd_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_prd_descrizione: Mapped[str | None] = mapped_column(Text)
    cfg_prd_materiale: Mapped[str | None] = mapped_column(Text)
    cfg_prd_sistema: Mapped[str | None] = mapped_column(Text)
    cfg_prd_unita_misura: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_prd_larghezza_min_mm: Mapped[int | None] = mapped_column(Integer)
    cfg_prd_larghezza_max_mm: Mapped[int | None] = mapped_column(Integer)
    cfg_prd_altezza_min_mm: Mapped[int | None] = mapped_column(Integer)
    cfg_prd_altezza_max_mm: Mapped[int | None] = mapped_column(Integer)
    cfg_prd_peso_anta_max_kg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    cfg_prd_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_prd_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_prd_tipi: Mapped[list[str] | None] = mapped_column(ARRAY(Text))  # FINESTRA, PORTAFINESTRA, PORTA, FISSO
    # Codice dell'articolo nel programma preventivi di Tomellini (Allegato P), per ricaricare il listino.
    cfg_prd_codice_esterno: Mapped[str | None] = mapped_column(Text)
    # Sezione Articoli (Allegato R): descrizione per l'ufficio e bandierine proposte alla riga del preventivo.
    cfg_prd_descrizione_interna: Mapped[str | None] = mapped_column(Text)
    cfg_prd_nascondi_pdf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    cfg_prd_importo_compreso: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    cfg_prd_creato_il: Mapped[datetime] = _creato_il()
    cfg_prd_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_prd_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_prd_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Opzione(Base):
    __tablename__ = "opzioni"
    __table_args__ = (UniqueConstraint("cfg_opz_cfg_prd_id", "cfg_opz_codice"),)

    cfg_opz_id: Mapped[uuid.UUID] = _id()
    cfg_opz_cfg_prd_id: Mapped[uuid.UUID] = _rif("prodotti.cfg_prd_id")
    cfg_opz_codice: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_opz_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_opz_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_opz_obbligatoria: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Senza foreign key: l'opzione nasce prima dei suoi valori.
    cfg_opz_predefinito_cfg_val_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_opz_ordine: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cfg_opz_stato: Mapped[str] = mapped_column(Text, nullable=False)
    # Revisione 1 (Allegato C): passaggio del percorso guidato, aiuto, opzioni ricavate e non mostrate.
    cfg_opz_passo: Mapped[str | None] = mapped_column(Text)
    cfg_opz_aiuto: Mapped[str | None] = mapped_column(Text)
    cfg_opz_visibile: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    cfg_opz_creato_il: Mapped[datetime] = _creato_il()
    cfg_opz_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_opz_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_opz_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Valore(Base):
    __tablename__ = "valori"
    __table_args__ = (UniqueConstraint("cfg_val_cfg_opz_id", "cfg_val_codice"),)

    cfg_val_id: Mapped[uuid.UUID] = _id()
    cfg_val_cfg_opz_id: Mapped[uuid.UUID] = _rif("opzioni.cfg_opz_id")
    cfg_val_codice: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_val_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_val_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_val_ordine: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cfg_val_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_val_colore_hex: Mapped[str | None] = mapped_column(Text)
    cfg_val_descrizione: Mapped[str | None] = mapped_column(Text)
    cfg_val_codice_esterno: Mapped[str | None] = mapped_column(Text)  # Allegato P
    # Allegato AA (trasmittanza Uw): nodi del profilo (Uf, larghezza, ψ) e Ug del vetro.
    cfg_val_trasmittanza: Mapped[dict | None] = mapped_column(JSONB)
    cfg_val_ug: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    cfg_val_creato_il: Mapped[datetime] = _creato_il()
    cfg_val_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_val_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_val_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Regola(Base):
    __tablename__ = "regole"

    cfg_reg_id: Mapped[uuid.UUID] = _id()
    cfg_reg_cfg_prd_id: Mapped[uuid.UUID] = _rif("prodotti.cfg_prd_id")
    cfg_reg_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_reg_condizione: Mapped[dict] = mapped_column(JSONB, nullable=False)
    cfg_reg_effetto: Mapped[dict] = mapped_column(JSONB, nullable=False)
    cfg_reg_gravita: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_reg_messaggio: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_reg_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_reg_creato_il: Mapped[datetime] = _creato_il()
    cfg_reg_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_reg_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_reg_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Materiale(Base):
    __tablename__ = "materiali"

    cfg_mat_id: Mapped[uuid.UUID] = _id()
    cfg_mat_codice: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    cfg_mat_descrizione: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_mat_unita_misura: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_mat_fornitore_ana_sog_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_mat_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_mat_creato_il: Mapped[datetime] = _creato_il()
    cfg_mat_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_mat_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_mat_modificato_da: Mapped[uuid.UUID | None] = _utente()


class PrezzoMateriale(Base):
    __tablename__ = "prezzi_materiali"

    cfg_pma_id: Mapped[uuid.UUID] = _id()
    cfg_pma_cfg_mat_id: Mapped[uuid.UUID] = _rif("materiali.cfg_mat_id")
    cfg_pma_prezzo_unitario: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    cfg_pma_valido_dal: Mapped[date] = mapped_column(Date, nullable=False)
    cfg_pma_valido_al: Mapped[date | None] = mapped_column(Date)
    cfg_pma_creato_il: Mapped[datetime] = _creato_il()
    cfg_pma_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_pma_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_pma_modificato_da: Mapped[uuid.UUID | None] = _utente()


class RigaDistinta(Base):
    __tablename__ = "distinte"

    cfg_dst_id: Mapped[uuid.UUID] = _id()
    cfg_dst_cfg_prd_id: Mapped[uuid.UUID] = _rif("prodotti.cfg_prd_id")
    cfg_dst_cfg_mat_id: Mapped[uuid.UUID] = _rif("materiali.cfg_mat_id")
    cfg_dst_formula_quantita: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_dst_condizione: Mapped[dict | None] = mapped_column(JSONB)
    cfg_dst_ordine: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cfg_dst_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_dst_creato_il: Mapped[datetime] = _creato_il()
    cfg_dst_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_dst_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_dst_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Listino(Base):
    __tablename__ = "listini"

    cfg_lis_id: Mapped[uuid.UUID] = _id()
    cfg_lis_codice: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    cfg_lis_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_lis_valido_dal: Mapped[date] = mapped_column(Date, nullable=False)
    cfg_lis_valido_al: Mapped[date | None] = mapped_column(Date)
    cfg_lis_stato: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_lis_creato_il: Mapped[datetime] = _creato_il()
    cfg_lis_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_lis_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_lis_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Prezzo(Base):
    __tablename__ = "prezzi"

    cfg_prz_id: Mapped[uuid.UUID] = _id()
    cfg_prz_cfg_lis_id: Mapped[uuid.UUID] = _rif("listini.cfg_lis_id")
    cfg_prz_cfg_prd_id: Mapped[uuid.UUID] = _rif("prodotti.cfg_prd_id")
    cfg_prz_cfg_val_id: Mapped[uuid.UUID | None] = _rif("valori.cfg_val_id", obbligatorio=False)
    cfg_prz_tipo: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_prz_importo: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    cfg_prz_larghezza_fino_mm: Mapped[int | None] = mapped_column(Integer)
    cfg_prz_altezza_fino_mm: Mapped[int | None] = mapped_column(Integer)
    cfg_prz_minimo_mq: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    cfg_prz_minimo_ml: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    cfg_prz_larghezza_da_mm: Mapped[int | None] = mapped_column(Integer)
    # Allegato P: prezzo consigliato (stima da prezzari e web) con la fonte; quantità da formula (L, H in mm).
    cfg_prz_importo_consigliato: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_prz_fonte_consigliato: Mapped[str | None] = mapped_column(Text)
    # Allegato P.13: da dove viene il consigliato e come è composto (per unità di prezzo). Vuote = non registrate.
    cfg_prz_tipo_fonte_consigliato: Mapped[str | None] = mapped_column(Text)  # listino_fornitore, internet, stima_ia
    cfg_prz_fonte_breve_consigliato: Mapped[str | None] = mapped_column(Text)
    cfg_prz_costo_materiale_consigliato: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_prz_ore_officina_consigliato: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    cfg_prz_ore_montaggio_consigliato: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    cfg_prz_composizione_consigliato: Mapped[str | None] = mapped_column(Text)  # calcolata, stimata
    cfg_prz_formula_quantita: Mapped[str | None] = mapped_column(Text)
    cfg_prz_minimo_quantita: Mapped[Decimal | None] = mapped_column(QUANTITA)
    # Allegato R: data da cui vale la riga (vuota = da inizio listino). Un prezzo nuovo è una riga nuova.
    cfg_prz_valido_dal: Mapped[date | None] = mapped_column(Date)
    cfg_prz_creato_il: Mapped[datetime] = _creato_il()
    cfg_prz_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_prz_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_prz_modificato_da: Mapped[uuid.UUID | None] = _utente()


class Configurazione(Base):
    __tablename__ = "configurazioni"
    __table_args__ = (UniqueConstraint("cfg_cnf_codice", "cfg_cnf_versione"),)

    cfg_cnf_id: Mapped[uuid.UUID] = _id()
    cfg_cnf_codice: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    cfg_cnf_versione: Mapped[int] = mapped_column(Integer, nullable=False)
    cfg_cnf_precedente_cfg_cnf_id: Mapped[uuid.UUID | None] = _rif("configurazioni.cfg_cnf_id", obbligatorio=False)
    cfg_cnf_cfg_prd_id: Mapped[uuid.UUID] = _rif("prodotti.cfg_prd_id")
    cfg_cnf_cfg_lis_id: Mapped[uuid.UUID | None] = _rif("listini.cfg_lis_id", obbligatorio=False)
    cfg_cnf_quantita: Mapped[Decimal] = mapped_column(QUANTITA, nullable=False)
    cfg_cnf_larghezza_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    cfg_cnf_altezza_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    cfg_cnf_descrizione: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cnf_unita_misura: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cnf_prezzo_unitario_listino: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_cnf_prezzo_totale_listino: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_cnf_costo_materia_prima: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_cnf_ore_officina: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    cfg_cnf_ore_cantiere: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    cfg_cnf_costo_industriale: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_cnf_prezzo_consigliato: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_cnf_esito_tecnico: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cnf_validata_da_cor_ute_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_cnf_validata_il: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cfg_cnf_nota_validazione: Mapped[str | None] = mapped_column(Text)
    cfg_cnf_alert: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    cfg_cnf_aia_ese_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_cnf_cor_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    cfg_cnf_stato: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    cfg_cnf_in_uso_dal: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Revisione 1: ante con larghezza, apertura e lato cerniere; altezza del sopraluce o sottoluce.
    cfg_cnf_ante: Mapped[list | None] = mapped_column(JSONB)
    cfg_cnf_altezza_sopraluce_mm: Mapped[int | None] = mapped_column(Integer)
    # Allegato U: scelte di disegno delle varianti (es. inferriata nel serramento).
    cfg_cnf_varianti_disegno: Mapped[dict | None] = mapped_column(JSONB)
    cfg_cnf_uw: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))  # Allegato AA, W/m²K
    cfg_cnf_creato_il: Mapped[datetime] = _creato_il()
    cfg_cnf_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_cnf_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_cnf_modificato_da: Mapped[uuid.UUID | None] = _utente()


class RigaConfigurazione(Base):
    __tablename__ = "configurazioni_righe"

    cfg_cri_id: Mapped[uuid.UUID] = _id()
    cfg_cri_cfg_cnf_id: Mapped[uuid.UUID] = _rif("configurazioni.cfg_cnf_id")
    cfg_cri_cfg_opz_id: Mapped[uuid.UUID] = _rif("opzioni.cfg_opz_id")
    cfg_cri_cfg_val_id: Mapped[uuid.UUID | None] = _rif("valori.cfg_val_id", obbligatorio=False)
    cfg_cri_valore_libero: Mapped[str | None] = mapped_column(Text)
    cfg_cri_opzione_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cri_valore_nome: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cri_prezzo: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False, default=Decimal(0))
    cfg_cri_creato_il: Mapped[datetime] = _creato_il()
    cfg_cri_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_cri_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_cri_modificato_da: Mapped[uuid.UUID | None] = _utente()


class RigaDistintaConfigurazione(Base):
    __tablename__ = "configurazioni_distinte"

    cfg_cdi_id: Mapped[uuid.UUID] = _id()
    cfg_cdi_cfg_cnf_id: Mapped[uuid.UUID] = _rif("configurazioni.cfg_cnf_id")
    cfg_cdi_cfg_mat_id: Mapped[uuid.UUID | None] = _rif("materiali.cfg_mat_id", obbligatorio=False)
    cfg_cdi_codice: Mapped[str | None] = mapped_column(Text)
    cfg_cdi_descrizione: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cdi_quantita: Mapped[Decimal] = mapped_column(QUANTITA, nullable=False)
    cfg_cdi_unita_misura: Mapped[str | None] = mapped_column(Text)
    cfg_cdi_prezzo_unitario: Mapped[Decimal | None] = mapped_column(IMPORTO)
    cfg_cdi_totale: Mapped[Decimal] = mapped_column(IMPORTO, nullable=False)
    cfg_cdi_origine: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_cdi_creato_il: Mapped[datetime] = _creato_il()
    cfg_cdi_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_cdi_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_cdi_modificato_da: Mapped[uuid.UUID | None] = _utente()


class SchedaTecnica(Base):
    """PDF di una scheda tecnica (Allegato AF). I PDF sostituiti restano in core.documenti, riferiti alla scheda."""

    __tablename__ = "schede_tecniche"

    cfg_sch_id: Mapped[uuid.UUID] = _id()
    cfg_sch_titolo: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_sch_cor_doc_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    cfg_sch_pagine: Mapped[int] = mapped_column(Integer, nullable=False)
    cfg_sch_stato: Mapped[str] = mapped_column(Text, nullable=False)  # attivo, archiviato
    cfg_sch_creato_il: Mapped[datetime] = _creato_il()
    cfg_sch_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_sch_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_sch_modificato_da: Mapped[uuid.UUID | None] = _utente()


class VoceSchedaTecnica(Base):
    """Voce del listino (gruppo e codice) a cui vale una scheda. Senza scheda = "Non serve"."""

    __tablename__ = "schede_tecniche_voci"
    __table_args__ = (
        Index("ix_schede_tecniche_voci_attiva", "cfg_svo_gruppo", "cfg_svo_codice_esterno", unique=True,
              postgresql_where=text("cfg_svo_stato = 'attivo'")),
    )

    cfg_svo_id: Mapped[uuid.UUID] = _id()
    cfg_svo_cfg_sch_id: Mapped[uuid.UUID | None] = _rif("schede_tecniche.cfg_sch_id", obbligatorio=False)
    cfg_svo_gruppo: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_svo_codice_esterno: Mapped[str] = mapped_column(Text, nullable=False)
    cfg_svo_stato: Mapped[str] = mapped_column(Text, nullable=False)  # attivo, archiviato
    cfg_svo_creato_il: Mapped[datetime] = _creato_il()
    cfg_svo_modificato_il: Mapped[datetime] = _modificato_il()
    cfg_svo_creato_da: Mapped[uuid.UUID | None] = _utente()
    cfg_svo_modificato_da: Mapped[uuid.UUID | None] = _utente()
