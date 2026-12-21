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
            Invio.int_inv_canale != "centralino",  # le richieste "chiama" le prende il ponte del centralino
            or_(Invio.int_inv_prossimo_tentativo_il.is_(None), Invio.int_inv_prossimo_tentativo_il <= adesso),
        )
        .order_by(Invio.int_inv_creato_il, Invio.int_inv_id)
        .limit(limite)
        .with_for_update(skip_locked=True)
    )
    return list(sessione.scalars(q))


def invio(sessione: Session, invio_id) -> Invio | None:
    return sessione.get(Invio, invio_id)


def invio_per_chiave(sessione: Session, chiave: str) -> Invio | None:
    return sessione.scalars(select(Invio).where(Invio.int_inv_chiave_idempotenza == chiave)).first()


def invio_per_id_esterno(sessione: Session, canale: str, id_esterno: str) -> Invio | None:
    q = select(Invio).where(Invio.int_inv_canale == canale, Invio.int_inv_id_esterno == id_esterno).with_for_update()
    return sessione.scalars(q).first()


# ---------- Centralino ----------

from app.modules.integrazioni.models import Interno  # noqa: E402


def ricezione(sessione: Session, canale: str, tipo: str, id_esterno: str, blocca: bool = False) -> Ricezione | None:
    q = select(Ricezione).where(
        Ricezione.int_ric_canale == canale, Ricezione.int_ric_tipo == tipo, Ricezione.int_ric_id_esterno == id_esterno
    )
    if blocca:
        q = q.with_for_update()
    return sessione.scalars(q).first()


def ricezione_per_id(sessione: Session, ricezione_id) -> Ricezione | None:
    return sessione.get(Ricezione, ricezione_id)


def ricezioni_dal(sessione: Session, canale: str, tipo: str, dal: datetime) -> list[Ricezione]:
    q = (
        select(Ricezione)
        .where(Ricezione.int_ric_canale == canale, Ricezione.int_ric_tipo == tipo, Ricezione.int_ric_modificato_il >= dal)
        .order_by(Ricezione.int_ric_ricevuto_il)
    )
    return list(sessione.scalars(q))


def trascrizioni_scadute(sessione: Session, prima_del: datetime) -> list[Ricezione]:
    q = select(Ricezione).where(
        Ricezione.int_ric_trascrizione.is_not(None), Ricezione.int_ric_ricevuto_il < prima_del
    ).with_for_update()
    return list(sessione.scalars(q))


def interni(sessione: Session) -> list[Interno]:
    return list(sessione.scalars(select(Interno).order_by(Interno.int_itr_numero)))


def interno(sessione: Session, interno_id) -> Interno | None:
    return sessione.get(Interno, interno_id)


def interno_per_numero(sessione: Session, numero: str) -> Interno | None:
    return sessione.scalars(select(Interno).where(Interno.int_itr_numero == numero)).first()


def interni_di(sessione: Session, utente_id) -> list[Interno]:
    q = select(Interno).where(Interno.int_itr_cor_ute_id == utente_id, Interno.int_itr_attivo.is_(True))
    return list(sessione.scalars(q))


def richieste_chiama(sessione: Session) -> list[Invio]:
    q = (
        select(Invio)
        .where(Invio.int_inv_canale == "centralino", Invio.int_inv_stato == "in_coda")
        .order_by(Invio.int_inv_creato_il)
        .with_for_update(skip_locked=True)
    )
    return list(sessione.scalars(q))
