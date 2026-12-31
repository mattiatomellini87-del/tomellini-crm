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


# ---------- Ricezioni e invii (coda) ----------

from datetime import datetime  # noqa: E402

from sqlalchemy import or_  # noqa: E402
from sqlalchemy.dialects.postgresql import insert  # noqa: E402

from app.modules.integrazioni.models import Invio, Ricezione  # noqa: E402


def aggiungi_ricezione(sessione: Session, canale: str, tipo: str, id_esterno: str, dati: dict) -> bool:
    """Salva ciò che è arrivato. Se c'è già (stesso canale, tipo e id esterno) non fa nulla: restituisce False."""
    q = (
        insert(Ricezione)
        .values(
            int_ric_canale=canale, int_ric_tipo=tipo, int_ric_id_esterno=id_esterno, int_ric_dati=dati,
            int_ric_stato="da_elaborare", int_ric_tentativi=0,
        )
        .on_conflict_do_nothing(index_elements=["int_ric_canale", "int_ric_tipo", "int_ric_id_esterno"])
        .returning(Ricezione.int_ric_id)
    )
    return sessione.execute(q).first() is not None


def ricezioni_da_elaborare(sessione: Session, adesso: datetime, limite: int = 50) -> list[Ricezione]:
    q = (
        select(Ricezione)
        .where(
            Ricezione.int_ric_stato == "da_elaborare",
            or_(Ricezione.int_ric_prossimo_tentativo_il.is_(None), Ricezione.int_ric_prossimo_tentativo_il <= adesso),
        )
        .order_by(Ricezione.int_ric_ricevuto_il, Ricezione.int_ric_id)
        .limit(limite)
        .with_for_update(skip_locked=True)
    )
    return list(sessione.scalars(q))


def invii_da_elaborare(sessione: Session, adesso: datetime, limite: int = 50) -> list[Invio]:
    q = (
        select(Invio)
        .where(
            Invio.int_inv_stato == "in_coda",
            or_(Invio.int_inv_prossimo_tentativo_il.is_(None), Invio.int_inv_prossimo_tentativo_il <= adesso),
        )
        .order_by(Invio.int_inv_creato_il, Invio.int_inv_id)
        .limit(limite)
        .with_for_update(skip_locked=True)
    )
    return list(sessione.scalars(q))


def invio(sessione: Session, invio_id, blocca: bool = False) -> Invio | None:
    return sessione.get(Invio, invio_id, with_for_update=True if blocca else None)


def risposte_whatsapp(sessione: Session, numero: str, dal: datetime, limite: int = 20) -> list[Invio]:
    """Risposte scritte dal CRM (modulo Anagrafiche) a un numero, dalla più recente."""
    q = (
        select(Invio)
        .where(
            Invio.int_inv_canale == "whatsapp",
            Invio.int_inv_modulo_origine == "anagrafiche",
            Invio.int_inv_destinatario == numero,
            Invio.int_inv_creato_il >= dal,
        )
        .order_by(Invio.int_inv_creato_il.desc(), Invio.int_inv_id)
        .limit(limite)
    )
    return list(sessione.scalars(q))


def invio_per_chiave(sessione: Session, chiave: str) -> Invio | None:
    return sessione.scalars(select(Invio).where(Invio.int_inv_chiave_idempotenza == chiave)).first()


def invio_per_id_esterno(sessione: Session, canale: str, id_esterno: str) -> Invio | None:
    q = select(Invio).where(Invio.int_inv_canale == canale, Invio.int_inv_id_esterno == id_esterno).with_for_update()
    return sessione.scalars(q).first()


def ricezioni_esistenti(sessione: Session, canale: str, tipo: str, id_esterni: list[str]) -> set[str]:
    """Quali di questi id esterni sono già stati salvati (per non scaricare due volte la stessa email)."""
    if not id_esterni:
        return set()
    q = select(Ricezione.int_ric_id_esterno).where(
        Ricezione.int_ric_canale == canale, Ricezione.int_ric_tipo == tipo, Ricezione.int_ric_id_esterno.in_(id_esterni)
    )
    return set(sessione.scalars(q))


def nuova_ricezione(sessione: Session, canale: str, tipo: str, id_esterno: str, dati: dict):
    """Come `aggiungi_ricezione`, ma restituisce la ricezione creata (None se c'era già)."""
    q = (
        insert(Ricezione)
        .values(
            int_ric_canale=canale, int_ric_tipo=tipo, int_ric_id_esterno=id_esterno, int_ric_dati=dati,
            int_ric_stato="da_elaborare", int_ric_tentativi=0,
        )
        .on_conflict_do_nothing(index_elements=["int_ric_canale", "int_ric_tipo", "int_ric_id_esterno"])
        .returning(Ricezione.int_ric_id)
    )
    riga = sessione.execute(q).first()
    return sessione.get(Ricezione, riga[0]) if riga else None
