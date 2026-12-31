"""Accesso al database del modulo Cantieri (PRIVATO: gli altri moduli non importano questo file)."""

import uuid
from datetime import date

from sqlalchemy import any_, func, or_, select
from sqlalchemy.orm import Session

from app.modules.cantieri.models import (
    Cantiere,
    DiarioDocumento,
    FotoDaCollegare,
    LavoroManuale,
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


def squadre(sessione: Session) -> list[Squadra]:  # solo le attive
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


def pianificazione(sessione: Session, pianificazione_id: uuid.UUID) -> Pianificazione | None:
    return sessione.get(Pianificazione, pianificazione_id)


def pianificazioni(sessione: Session, cantiere_id: uuid.UUID | None, dal: date | None, al: date | None) -> list[Pianificazione]:
    q = select(Pianificazione).where(Pianificazione.can_pia_annullata_il.is_(None))
    if cantiere_id:
        q = q.where(Pianificazione.can_pia_can_can_id == cantiere_id)
    if dal:
        q = q.where(Pianificazione.can_pia_al >= dal)
    if al:
        q = q.where(Pianificazione.can_pia_dal <= al)
    return list(sessione.scalars(q.order_by(Pianificazione.can_pia_dal)))


def cantieri_pianificati_per(sessione: Session, utente_id: uuid.UUID, squadre_id: list[uuid.UUID], il_giorno: date) -> set[uuid.UUID]:
    return {p.can_pia_can_can_id for p in pianificazioni_di_persona(sessione, utente_id, squadre_id, il_giorno, il_giorno)}


def pianificazioni_di_persona(
    sessione: Session, utente_id: uuid.UUID, squadre_id: list[uuid.UUID], dal: date, al: date
) -> list[Pianificazione]:
    condizione = or_(
        Pianificazione.can_pia_cor_ute_id == utente_id,
        utente_id == any_(Pianificazione.can_pia_tecnici_cor_ute_id),
    )
    if squadre_id:
        condizione = or_(condizione, Pianificazione.can_pia_can_squ_id.in_(squadre_id))
    return list(
        sessione.scalars(
            select(Pianificazione)
            .where(
                condizione,
                Pianificazione.can_pia_annullata_il.is_(None),
                Pianificazione.can_pia_dal <= al,
                Pianificazione.can_pia_al >= dal,
            )
            .order_by(Pianificazione.can_pia_dal)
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


def presenze_di_persona(sessione: Session, utente_id: uuid.UUID, dal: date, al: date) -> list[Presenza]:
    return list(
        sessione.scalars(
            select(Presenza).where(
                Presenza.can_prs_cor_ute_id == utente_id, Presenza.can_prs_data >= dal, Presenza.can_prs_data <= al
            )
        )
    )


def presenze_nel_periodo(sessione: Session, dal: date, al: date) -> list[Presenza]:
    return list(sessione.scalars(select(Presenza).where(Presenza.can_prs_data >= dal, Presenza.can_prs_data <= al)))


def note_presenze_da_fare(sessione: Session) -> list[Presenza]:
    return list(
        sessione.scalars(
            select(Presenza)
            .where(Presenza.can_prs_note.is_not(None), Presenza.can_prs_note != "", Presenza.can_prs_nota_fatta_il.is_(None))
            .order_by(Presenza.can_prs_data.desc())
        )
    )


# ---------- Lavori non in elenco ----------


def lavoro_manuale(sessione: Session, lavoro_id: uuid.UUID) -> LavoroManuale | None:
    return sessione.get(LavoroManuale, lavoro_id)


def lavori_manuali(
    sessione: Session,
    utente_id: uuid.UUID | None = None,
    stati: list[str] | None = None,
    dal: date | None = None,
    al: date | None = None,
) -> list[LavoroManuale]:
    q = select(LavoroManuale)
    if utente_id:
        q = q.where(LavoroManuale.can_lma_cor_ute_id == utente_id)
    if stati:
        q = q.where(LavoroManuale.can_lma_stato.in_(stati))
    if dal:
        q = q.where(LavoroManuale.can_lma_data >= dal)
    if al:
        q = q.where(LavoroManuale.can_lma_data <= al)
    return list(sessione.scalars(q.order_by(LavoroManuale.can_lma_data.desc(), LavoroManuale.can_lma_creato_il.desc())))


def note_lavori_da_fare(sessione: Session) -> list[LavoroManuale]:
    return list(
        sessione.scalars(
            select(LavoroManuale)
            .where(
                or_(
                    func.coalesce(LavoroManuale.can_lma_note, "") != "",
                    func.coalesce(LavoroManuale.can_lma_descrizione, "") != "",
                ),
                LavoroManuale.can_lma_nota_fatta_il.is_(None),
                LavoroManuale.can_lma_stato != "scartato",
            )
            .order_by(LavoroManuale.can_lma_data.desc())
        )
    )


# ---------- Ricerca ----------


def cerca_presenze_testo(sessione: Session, testo: str, cantiere_id: uuid.UUID | None, limite: int) -> list[Presenza]:
    q = select(Presenza).where(
        or_(Presenza.can_prs_note.ilike(f"%{testo}%"), Presenza.can_prs_motivo_non_lavorato.ilike(f"%{testo}%"))
    )
    if cantiere_id:
        q = q.where(Presenza.can_prs_can_can_id == cantiere_id)
    return list(sessione.scalars(q.order_by(Presenza.can_prs_data.desc()).limit(limite)))


def cerca_presenze_di(sessione: Session, utenti: list[uuid.UUID], cantiere_id: uuid.UUID | None, limite: int) -> list[Presenza]:
    if not utenti:
        return []
    q = select(Presenza).where(Presenza.can_prs_cor_ute_id.in_(utenti))
    if cantiere_id:
        q = q.where(Presenza.can_prs_can_can_id == cantiere_id)
    return list(sessione.scalars(q.order_by(Presenza.can_prs_data.desc()).limit(limite)))


def cerca_lavori_testo(sessione: Session, testo: str, limite: int) -> list[LavoroManuale]:
    t = f"%{testo}%"
    return list(
        sessione.scalars(
            select(LavoroManuale)
            .where(
                or_(
                    LavoroManuale.can_lma_cliente.ilike(t),
                    LavoroManuale.can_lma_luogo.ilike(t),
                    LavoroManuale.can_lma_descrizione.ilike(t),
                    LavoroManuale.can_lma_note.ilike(t),
                )
            )
            .order_by(LavoroManuale.can_lma_data.desc())
            .limit(limite)
        )
    )


def cerca_pianificazioni_testo(sessione: Session, testo: str, cantiere_id: uuid.UUID | None, limite: int) -> list[Pianificazione]:
    q = select(Pianificazione).where(
        Pianificazione.can_pia_annullata_il.is_(None), Pianificazione.can_pia_nota_evidenza.ilike(f"%{testo}%")
    )
    if cantiere_id:
        q = q.where(Pianificazione.can_pia_can_can_id == cantiere_id)
    return list(sessione.scalars(q.order_by(Pianificazione.can_pia_dal.desc()).limit(limite)))


def cerca_scontrini_testo(sessione: Session, testo: str, cantiere_id: uuid.UUID | None, limite: int) -> list[Scontrino]:
    t = f"%{testo}%"
    q = select(Scontrino).where(
        or_(Scontrino.can_sco_fornitore.ilike(t), Scontrino.can_sco_descrizione.ilike(t), Scontrino.can_sco_numero.ilike(t))
    )
    if cantiere_id:
        q = q.where(Scontrino.can_sco_can_can_id == cantiere_id)
    return list(sessione.scalars(q.order_by(Scontrino.can_sco_caricato_il.desc()).limit(limite)))


def foto_da_collegare(sessione: Session) -> list[FotoDaCollegare]:
    return list(
        sessione.scalars(
            select(FotoDaCollegare)
            .where(FotoDaCollegare.can_fdc_stato == "da_collegare")
            .order_by(FotoDaCollegare.can_fdc_scattata_il.desc())
        )
    )


def cantieri_con_posa_aperta(sessione: Session, soggetto_id: uuid.UUID | None = None) -> list[Cantiere]:
    """Lavori pronti con il giorno di montaggio non ancora confermato (spec 06 §4.1-quinquies)."""
    q = select(Cantiere).where(Cantiere.can_can_posa_pronta_il.is_not(None), Cantiere.can_can_posa_confermata_il.is_(None))
    if soggetto_id:
        q = q.where(Cantiere.can_can_ana_sog_id == soggetto_id)
    return list(sessione.scalars(q.order_by(Cantiere.can_can_posa_pronta_il)))
