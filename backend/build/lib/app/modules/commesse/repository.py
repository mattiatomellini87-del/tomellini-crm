"""Accesso al database del modulo Commesse (PRIVATO: gli altri moduli non importano questo file)."""

import uuid
from datetime import date

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.modules.commesse.models import Commessa, Costo, DocumentoCommessa, Impostazioni, Mancanza, Ricavo


def commessa(sessione: Session, commessa_id: uuid.UUID, blocca: bool = False) -> Commessa | None:
    q = select(Commessa).where(Commessa.com_com_id == commessa_id)
    if blocca:
        q = q.with_for_update()
    return sessione.scalars(q).first()


def commessa_di_preventivo(sessione: Session, preventivo_id: uuid.UUID) -> Commessa | None:
    return sessione.scalars(select(Commessa).where(Commessa.com_com_pre_pre_id == preventivo_id)).first()


def commessa_con_ricavo_di(sessione: Session, preventivo_id: uuid.UUID) -> Commessa | None:
    """Commessa che ha una riga di ricavo nata da quel preventivo (contratto o variante)."""
    q = (
        select(Commessa)
        .join(Ricavo, Ricavo.com_ric_com_com_id == Commessa.com_com_id)
        .where(Ricavo.com_ric_pre_pre_id == preventivo_id)
    )
    return sessione.scalars(q).first()


def cerca_commesse(
    sessione: Session,
    testo: str | None,
    stati: list[str] | None,
    cliente_id: uuid.UUID | None,
    responsabile_id: uuid.UUID | None,
    dal: date | None,
    al: date | None,
    limite: int,
    salta: int,
) -> list[Commessa]:
    q = select(Commessa)
    if testo:
        like = f"%{testo.strip()}%"
        q = q.where(or_(Commessa.com_com_numero.ilike(like), Commessa.com_com_titolo.ilike(like)))
    if stati:
        q = q.where(Commessa.com_com_stato.in_(stati))
    if cliente_id:
        q = q.where(Commessa.com_com_ana_sog_id == cliente_id)
    if responsabile_id:
        q = q.where(Commessa.com_com_responsabile_cor_ute_id == responsabile_id)
    if dal:
        q = q.where(Commessa.com_com_data_accettazione >= dal)
    if al:
        q = q.where(Commessa.com_com_data_accettazione <= al)
    q = q.order_by(Commessa.com_com_data_accettazione.desc(), Commessa.com_com_numero.desc())
    return list(sessione.scalars(q.limit(limite).offset(salta)))


def commesse_chiuse(
    sessione: Session, cliente_id: uuid.UUID | None, dal: date | None, al: date | None, limite: int
) -> list[Commessa]:
    q = select(Commessa).where(Commessa.com_com_stato == "chiusa")
    if cliente_id:
        q = q.where(Commessa.com_com_ana_sog_id == cliente_id)
    if dal:
        q = q.where(Commessa.com_com_data_chiusura >= dal)
    if al:
        q = q.where(Commessa.com_com_data_chiusura <= al)
    return list(sessione.scalars(q.order_by(Commessa.com_com_data_chiusura.desc()).limit(limite)))


def prossimo_numero(sessione: Session, anno: int) -> str:
    """Numero `anno/progressivo` (es. 2026/001), che riparte ogni anno.

    Il lucchetto di transazione evita che due commesse create insieme prendano lo stesso numero.
    """
    sessione.execute(text("SELECT pg_advisory_xact_lock(hashtext('commesse.numero'), :anno)"), {"anno": anno})
    prefisso = f"{anno}/"
    numeri = sessione.scalars(select(Commessa.com_com_numero).where(Commessa.com_com_numero.like(f"{prefisso}%")))
    ultimo = max((int(n[len(prefisso):]) for n in numeri if n[len(prefisso):].isdigit()), default=0)
    return f"{prefisso}{ultimo + 1:03d}"


def mancanza(sessione: Session, mancanza_id: uuid.UUID) -> Mancanza | None:
    return sessione.get(Mancanza, mancanza_id)


def mancanze_di(sessione: Session, commessa_id: uuid.UUID) -> list[Mancanza]:
    q = select(Mancanza).where(Mancanza.com_man_com_com_id == commessa_id).order_by(Mancanza.com_man_creato_il)
    return list(sessione.scalars(q))


def costo(sessione: Session, costo_id: uuid.UUID) -> Costo | None:
    return sessione.get(Costo, costo_id)


def costo_da_id_esterno(sessione: Session, id_esterno: str) -> Costo | None:
    return sessione.scalars(select(Costo).where(Costo.com_cos_id_esterno == id_esterno)).first()


def costi_di(sessione: Session, commessa_id: uuid.UUID) -> list[Costo]:
    q = (
        select(Costo)
        .where(Costo.com_cos_com_com_id == commessa_id)
        .order_by(Costo.com_cos_data, Costo.com_cos_creato_il)
    )
    return list(sessione.scalars(q))


def ricavo(sessione: Session, ricavo_id: uuid.UUID) -> Ricavo | None:
    return sessione.get(Ricavo, ricavo_id)


def ricavi_di(sessione: Session, commessa_id: uuid.UUID) -> list[Ricavo]:
    q = select(Ricavo).where(Ricavo.com_ric_com_com_id == commessa_id).order_by(Ricavo.com_ric_data, Ricavo.com_ric_creato_il)
    return list(sessione.scalars(q))


def documenti_di(sessione: Session, commessa_id: uuid.UUID) -> list[DocumentoCommessa]:
    q = (
        select(DocumentoCommessa)
        .where(DocumentoCommessa.com_doc_com_com_id == commessa_id)
        .order_by(DocumentoCommessa.com_doc_creato_il)
    )
    return list(sessione.scalars(q))


def documento(sessione: Session, documento_commessa_id: uuid.UUID) -> DocumentoCommessa | None:
    return sessione.get(DocumentoCommessa, documento_commessa_id)


def documento_collegato(sessione: Session, commessa_id: uuid.UUID, documento_id: uuid.UUID) -> DocumentoCommessa | None:
    q = select(DocumentoCommessa).where(
        DocumentoCommessa.com_doc_com_com_id == commessa_id, DocumentoCommessa.com_doc_cor_doc_id == documento_id
    )
    return sessione.scalars(q).first()


def impostazioni(sessione: Session, blocca: bool = False) -> Impostazioni:
    q = select(Impostazioni).order_by(Impostazioni.com_imp_creato_il)
    if blocca:
        q = q.with_for_update()
    riga = sessione.scalars(q).first()
    if riga is None:  # la migrazione crea la riga: qui si arriva solo se qualcuno l'ha tolta a mano
        raise RuntimeError("Impostazioni di Commesse mancanti")
    return riga

