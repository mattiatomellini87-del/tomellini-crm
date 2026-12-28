"""Accesso al database del Core (PRIVATO: gli altri moduli usano app.core.service)."""

import uuid

from sqlalchemy import any_, func, or_, select
from sqlalchemy.orm import Session

from app.core.models import Appuntamento, Audit, Documento, Evento, Lavoro, Utente

MAX_TENTATIVI_EVENTO = 5


# ---------- Utenti ----------


def utente_per_id(sessione: Session, utente_id: uuid.UUID) -> Utente | None:
    return sessione.get(Utente, utente_id)


def utente_per_email(sessione: Session, email: str) -> Utente | None:
    return sessione.scalar(
        select(Utente).where(func.lower(Utente.cor_ute_email) == email.strip().lower())
    )


def utente_per_token_calendario(sessione: Session, token: str) -> Utente | None:
    return sessione.scalar(select(Utente).where(Utente.cor_ute_calendario_token == token))


def elenco_utenti(sessione: Session) -> list[Utente]:
    return list(sessione.scalars(select(Utente).order_by(Utente.cor_ute_cognome, Utente.cor_ute_nome)))


# ---------- Documenti ----------


def documento_per_id(sessione: Session, documento_id: uuid.UUID) -> Documento | None:
    return sessione.get(Documento, documento_id)


def documenti_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID) -> list[Documento]:
    return list(
        sessione.scalars(
            select(Documento)
            .where(
                Documento.cor_doc_modulo == modulo,
                Documento.cor_doc_riferimento_id == riferimento_id,
                Documento.cor_doc_stato == "attivo",
            )
            .order_by(Documento.cor_doc_creato_il)
        )
    )


def documenti_creati_dal(sessione: Session, dal, limite: int) -> list[Documento]:
    return list(
        sessione.scalars(
            select(Documento)
            .where(Documento.cor_doc_creato_il >= dal)
            .order_by(Documento.cor_doc_creato_il, Documento.cor_doc_id)
            .limit(limite)
        )
    )


def pdf_convertito(sessione: Session, origine_id: uuid.UUID) -> Documento | None:
    return sessione.scalar(
        select(Documento)
        .where(Documento.cor_doc_origine_cor_doc_id == origine_id)
        .order_by(Documento.cor_doc_creato_il.desc())
        .limit(1)
    )


def documenti_da_convertire(sessione: Session, limite: int) -> list[Documento]:
    return list(
        sessione.scalars(
            select(Documento)
            .where(Documento.cor_doc_stato_conversione == "in_corso")
            .order_by(Documento.cor_doc_creato_il)
            .limit(limite)
            .with_for_update(skip_locked=True)
        )
    )


# ---------- Calendario ----------


def appuntamento_per_id(sessione: Session, appuntamento_id: uuid.UUID) -> Appuntamento | None:
    return sessione.get(Appuntamento, appuntamento_id)


def appuntamento_per_id_esterno(sessione: Session, id_esterno: str) -> Appuntamento | None:
    return sessione.scalar(select(Appuntamento).where(Appuntamento.cor_cal_id_esterno == id_esterno))


def appuntamenti_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID) -> list[Appuntamento]:
    return list(
        sessione.scalars(
            select(Appuntamento)
            .where(
                Appuntamento.cor_cal_modulo == modulo,
                Appuntamento.cor_cal_riferimento_id == riferimento_id,
            )
            .order_by(Appuntamento.cor_cal_inizio)
        )
    )


def appuntamenti_utente(
    sessione: Session, utente_id: uuid.UUID, dal, al, solo_modulo: str | None = None
) -> list[Appuntamento]:
    q = select(Appuntamento).where(
        or_(
            Appuntamento.cor_cal_cor_ute_id == utente_id,
            utente_id == any_(Appuntamento.cor_cal_partecipanti),
        ),
        Appuntamento.cor_cal_fine >= dal,
        Appuntamento.cor_cal_inizio <= al,
    )
    if solo_modulo is not None:
        q = q.where(Appuntamento.cor_cal_modulo == solo_modulo)
    return list(sessione.scalars(q.order_by(Appuntamento.cor_cal_inizio)))


# ---------- Audit ----------


def audit_di(sessione: Session, record_id: uuid.UUID) -> list[Audit]:
    return list(
        sessione.scalars(
            select(Audit).where(Audit.cor_aud_record_id == record_id).order_by(Audit.cor_aud_data_ora)
        )
    )


# ---------- Eventi ----------


def eventi_da_elaborare(sessione: Session, limite: int) -> list[Evento]:
    return list(
        sessione.scalars(
            select(Evento)
            .where(
                or_(
                    Evento.cor_eve_stato == "da_elaborare",
                    (Evento.cor_eve_stato == "errore")
                    & (Evento.cor_eve_tentativi < MAX_TENTATIVI_EVENTO),
                )
            )
            .order_by(Evento.cor_eve_data_ora, Evento.cor_eve_id)
            .limit(limite)
            .with_for_update(skip_locked=True)
        )
    )


# ---------- Lavori a orario ----------


def crea_lavoro_se_manca(sessione: Session, nome: str, orario: str) -> None:
    from sqlalchemy.dialects.postgresql import insert

    sessione.execute(
        insert(Lavoro)
        .values(cor_lav_id=uuid.uuid4(), cor_lav_nome=nome, cor_lav_orario=orario, cor_lav_tentativi=0)
        .on_conflict_do_nothing(index_elements=[Lavoro.cor_lav_nome])
    )


def lavoro_bloccato(sessione: Session, nome: str) -> Lavoro | None:
    """La riga del lavoro, bloccata; None se un'altra copia del server la sta già usando."""
    return sessione.scalar(
        select(Lavoro).where(Lavoro.cor_lav_nome == nome).with_for_update(skip_locked=True)
    )


def elenco_lavori(sessione: Session) -> list[Lavoro]:
    return list(sessione.scalars(select(Lavoro).order_by(Lavoro.cor_lav_nome)))
