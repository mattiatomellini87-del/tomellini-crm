"""Tabelle del modulo Integrazioni (PRIVATO: gli altri moduli non importano questo file).

Nomi delle colonne: <mod>_<tab>_<nome>, unici in tutto il database (CLAUDE.md, sezione 5-bis).
Ogni tabella ha le 4 colonne standard _creato_il, _modificato_il, _creato_da, _modificato_da.

Per ora c'è solo `richieste_ia` (specifica 07, §3): le altre tabelle (ricezioni, invii,
conversioni, firme) si aggiungono con i rispettivi collegamenti.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Integer, Numeric, Text, Uuid, func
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
