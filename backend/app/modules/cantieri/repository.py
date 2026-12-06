"""Accesso al database del modulo Cantieri (PRIVATO: gli altri moduli non importano questo file)."""

import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.cantieri.models import (
    Cantiere,
    DiarioDocumento,
    Pianificazione,
    Presenza,
    Scontrino,
    Squadra,
    SquadraMembro,
    VoceDiario,
)


# ---------- Cantieri ----------


def cantiere(sessione: Session, cantiere_id: uuid.UUID) -> Cantiere | None:
    return sessione.get(Cantiere, cantiere_id)


def cantiere_di_commessa(sessione: Session, commessa_id: uuid.UUID) -> Cantiere | None:
    return sessione.scalar(select(Cantiere).where(Cantiere.can_can_com_com_id == commessa_id))


def commesse_con_cantiere(sessione: Session) -> set[uuid.UUID]:
    return set(sessione.scalars(select(Cantiere.can_can_com_com_id)))


def ultimo_codice(sessione: Session, prefisso: str) -> str | None:
    return sessione.scalar(
        select(func.max(Cantiere.can_can_codice)).where(Cantiere.can_can_codice.like(f"{prefisso}%"))
    )


def cerca_cantieri(
    sessione: Session,
    testo: str | None,
    stato: str | None,
    comune: str | None,
    limite: int,
    salta: int,
) -> list[Cantiere]:
    q = select(Cantiere)
    if testo:
        t = f"%{testo}%"
        q = q.where(
            or_(
                Cantiere.can_can_nome.ilike(t),
                Cantiere.can_can_codice.ilike(t),
                Cantiere.can_can_via.ilike(t),
                Cantiere.can_can_comune.ilike(t),
            )
        )
    if stato:
        q = q.where(Cantiere.can_can_stato == stato)
    if comune:
        q = q.where(Cantiere.can_can_comune.ilike(comune))
    q = q.order_by(Cantiere.can_can_codice.desc()).limit(limite).offset(salta)
    return list(sessione.scalars(q))


def cantieri_aperti(sessione: Session) -> list[Cantiere]:
    return list(
        sessione.scalars(
            select(Cantiere).where(Cantiere.can_can_stato == "aperto").order_by(Cantiere.can_can_nome)
        )
    )


# ---------- Squadre ----------


def squadra(sessione: Session, squadra_id: uuid.UUID) -> Squadra | None:
    return sessione.get(Squadra, squadra_id)


def squadre(sessione: Session) -> list[Squadra]:
    return list(sessione.scalars(select(Squadra).where(Squadra.can_squ_stato == "attiva").order_by(Squadra.can_squ_nome)))


def membri_attivi(sessione: Session, squadra_id: uuid.UUID, il_giorno: date) -> list[SquadraMembro]:
    return list(
        sessione.scalars(
            select(SquadraMembro).where(
                SquadraMembro.can_sme_can_squ_id == squadra_id,
                SquadraMembro.can_sme_dal <= il_giorno,
                or_(SquadraMembro.can_sme_al.is_(None), SquadraMembro.can_sme_al >= il_giorno),
            )
        )
    )


def squadre_di_utente(sessione: Session, utente_id: uuid.UUID, il_giorno: date) -> list[uuid.UUID]:
    return list(
        sessione.scalars(
            select(SquadraMembro.can_sme_can_squ_id).where(
                SquadraMembro.can_sme_cor_ute_id == utente_id,
                SquadraMembro.can_sme_dal <= il_giorno,
                or_(SquadraMembro.can_sme_al.is_(None), SquadraMembro.can_sme_al >= il_giorno),
            )
        )
    )


def squadre_guidate_da(sessione: Session, utente_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        sessione.scalars(
            select(Squadra.can_squ_id).where(Squadra.can_squ_cor_ute_id == utente_id, Squadra.can_squ_stato == "attiva")
        )
    )


def pianificazioni(sessione: Session, cantiere_id: uuid.UUID | None, dal: date | None, al: date | None) -> list[Pianificazione]:
    q = select(Pianificazione)
    if cantiere_id:
        q = q.where(Pianificazione.can_pia_can_can_id == cantiere_id)
    if dal:
        q = q.where(Pianificazione.can_pia_al >= dal)
    if al:
        q = q.where(Pianificazione.can_pia_dal <= al)
    return list(sessione.scalars(q.order_by(Pianificazione.can_pia_dal)))


def cantieri_pianificati_per(sessione: Session, utente_id: uuid.UUID, squadre_id: list[uuid.UUID], il_giorno: date) -> set[uuid.UUID]:
    condizione = Pianificazione.can_pia_cor_ute_id == utente_id
    if squadre_id:
        condizione = or_(condizione, Pianificazione.can_pia_can_squ_id.in_(squadre_id))
    return set(
        sessione.scalars(
            select(Pianificazione.can_pia_can_can_id).where(
                condizione, Pianificazione.can_pia_dal <= il_giorno, Pianificazione.can_pia_al >= il_giorno
            )
        )
    )


# ---------- Presenze ----------


def presenza(sessione: Session, presenza_id: uuid.UUID) -> Presenza | None:
    return sessione.get(Presenza, presenza_id)


def presenza_del_giorno(sessione: Session, utente_id: uuid.UUID, cantiere_id: uuid.UUID, il_giorno: date) -> Presenza | None:
    return sessione.scalar(
        select(Presenza).where(
            Presenza.can_prs_cor_ute_id == utente_id,
            Presenza.can_prs_can_can_id == cantiere_id,
            Presenza.can_prs_data == il_giorno,
        )
    )


def ore_del_giorno(sessione: Session, utente_id: uuid.UUID, il_giorno: date, escludi_id: uuid.UUID | None) -> float:
    q = select(func.coalesce(func.sum(Presenza.can_prs_ore), 0)).where(
        Presenza.can_prs_cor_ute_id == utente_id, Presenza.can_prs_data == il_giorno
    )
    if escludi_id:
        q = q.where(Presenza.can_prs_id != escludi_id)
    return sessione.scalar(q)


def cerca_presenze(
    sessione: Session,
    cantiere_id: uuid.UUID | None,
    utente_id: uuid.UUID | None,
    stati: list[str] | None,
    dal: date | None,
    al: date | None,
    limite: int,
    salta: int,
) -> list[Presenza]:
    q = select(Presenza)
    if cantiere_id:
        q = q.where(Presenza.can_prs_can_can_id == cantiere_id)
    if utente_id:
        q = q.where(Presenza.can_prs_cor_ute_id == utente_id)
    if stati:
        q = q.where(Presenza.can_prs_stato.in_(stati))
    if dal:
        q = q.where(Presenza.can_prs_data >= dal)
    if al:
        q = q.where(Presenza.can_prs_data <= al)
    q = q.order_by(Presenza.can_prs_data.desc(), Presenza.can_prs_creato_il.desc()).limit(limite).offset(salta)
    return list(sessione.scalars(q))


# ---------- Diario ----------


def voce_diario(sessione: Session, voce_id: uuid.UUID) -> VoceDiario | None:
    return sessione.get(VoceDiario, voce_id)


def diario(sessione: Session, cantiere_id: uuid.UUID) -> list[VoceDiario]:
    return list(
        sessione.scalars(
            select(VoceDiario).where(VoceDiario.can_dia_can_can_id == cantiere_id).order_by(VoceDiario.can_dia_data_ora.desc())
        )
    )


def documenti_voce(sessione: Session, voce_id: uuid.UUID) -> list[DiarioDocumento]:
    return list(sessione.scalars(select(DiarioDocumento).where(DiarioDocumento.can_ddo_can_dia_id == voce_id)))


def collegamento_diario(sessione: Session, collegamento_id: uuid.UUID) -> DiarioDocumento | None:
    return sessione.get(DiarioDocumento, collegamento_id)


# ---------- Scontrini ----------


def scontrino(sessione: Session, scontrino_id: uuid.UUID) -> Scontrino | None:
    return sessione.get(Scontrino, scontrino_id)


def scontrino_per_aggiornare(sessione: Session, scontrino_id: uuid.UUID) -> Scontrino | None:
    return sessione.scalar(select(Scontrino).where(Scontrino.can_sco_id == scontrino_id).with_for_update())


def scontrini_uguali(
    sessione: Session, scontrino_id: uuid.UUID, partita_iva: str, numero: str, il_giorno: date
) -> list[Scontrino]:
    return list(
        sessione.scalars(
            select(Scontrino).where(
                Scontrino.can_sco_id != scontrino_id,
                Scontrino.can_sco_stato != "scartato",
                Scontrino.can_sco_fornitore_partita_iva == partita_iva,
                Scontrino.can_sco_numero == numero,
                Scontrino.can_sco_data == il_giorno,
            )
        )
    )


def cerca_scontrini(
    sessione: Session,
    cantiere_id: uuid.UUID | None,
    commessa_id: uuid.UUID | None,
    stato: str | None,
    limite: int,
    salta: int,
) -> list[Scontrino]:
    q = select(Scontrino)
    if cantiere_id:
        q = q.where(Scontrino.can_sco_can_can_id == cantiere_id)
    if commessa_id:
        q = q.where(Scontrino.can_sco_com_com_id == commessa_id)
    if stato:
        q = q.where(Scontrino.can_sco_stato == stato)
    q = q.order_by(Scontrino.can_sco_caricato_il.desc()).limit(limite).offset(salta)
    return list(sessione.scalars(q))
