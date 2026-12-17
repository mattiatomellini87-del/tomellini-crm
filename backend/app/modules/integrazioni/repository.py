"""Accesso al database del modulo Integrazioni (PRIVATO)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.integrazioni.models import RichiestaIA


def aggiungi_richiesta_ia(sessione: Session, richiesta: RichiestaIA) -> RichiestaIA:
    sessione.add(richiesta)
    sessione.flush()
    return richiesta


def richieste_ia(sessione: Session, limite: int = 100) -> list[RichiestaIA]:
    q = select(RichiestaIA).order_by(RichiestaIA.int_ria_creato_il.desc(), RichiestaIA.int_ria_id).limit(limite)
    return list(sessione.scalars(q))
