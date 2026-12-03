"""Accesso al database del modulo Anagrafiche (PRIVATO)."""

import uuid
from collections.abc import Iterable

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.anagrafiche.models import Contatto, ContattoDocumento, Indirizzo, Recapito, Referente, Soggetto


def soggetto(sessione: Session, soggetto_id: uuid.UUID) -> Soggetto | None:
    return sessione.get(Soggetto, soggetto_id)


def referente(sessione: Session, referente_id: uuid.UUID) -> Referente | None:
    return sessione.get(Referente, referente_id)


def indirizzo(sessione: Session, indirizzo_id: uuid.UUID) -> Indirizzo | None:
    return sessione.get(Indirizzo, indirizzo_id)


def recapito(sessione: Session, recapito_id: uuid.UUID) -> Recapito | None:
    return sessione.get(Recapito, recapito_id)


def contatto(sessione: Session, contatto_id: uuid.UUID) -> Contatto | None:
    return sessione.get(Contatto, contatto_id)


def referenti_di(sessione: Session, soggetto_id: uuid.UUID) -> list[Referente]:
    q = select(Referente).where(Referente.ana_ref_ana_sog_id == soggetto_id).order_by(
        Referente.ana_ref_cognome, Referente.ana_ref_nome
    )
    return list(sessione.scalars(q))


def indirizzi_di(sessione: Session, soggetto_id: uuid.UUID) -> list[Indirizzo]:
    q = select(Indirizzo).where(Indirizzo.ana_ind_ana_sog_id == soggetto_id).order_by(Indirizzo.ana_ind_creato_il)
    return list(sessione.scalars(q))


def recapiti_di(sessione: Session, soggetto_id: uuid.UUID) -> list[Recapito]:
    q = (
        select(Recapito)
        .where(Recapito.ana_rec_ana_sog_id == soggetto_id)
        .order_by(Recapito.ana_rec_principale.desc(), Recapito.ana_rec_creato_il)
    )
    return list(sessione.scalars(q))


def recapiti_con_valore(sessione: Session, valori: Iterable[str]) -> list[Recapito]:
    """Recapiti con uno dei valori dati, prima quelli di soggetti attivi e principali."""
    valori = list(valori)
    if not valori:
        return []
    q = (
        select(Recapito)
        .join(Soggetto, Soggetto.ana_sog_id == Recapito.ana_rec_ana_sog_id)
        .where(Recapito.ana_rec_valore.in_(valori))
        .order_by(
            (Soggetto.ana_sog_stato == "attivo").desc(),
            Recapito.ana_rec_principale.desc(),
            Recapito.ana_rec_creato_il,
        )
    )
    return list(sessione.scalars(q))


def soggetti_con_pec(sessione: Session, pec: str) -> list[Soggetto]:
    q = select(Soggetto).where(Soggetto.ana_sog_pec == pec).order_by(
        (Soggetto.ana_sog_stato == "attivo").desc(), Soggetto.ana_sog_creato_il
    )
    return list(sessione.scalars(q))


def soggetti_con_codice(sessione: Session, partita_iva: str | None, codice_fiscale: str | None) -> list[Soggetto]:
    condizioni = []
    if partita_iva:
        condizioni.append(Soggetto.ana_sog_partita_iva == partita_iva)
    if codice_fiscale:
        condizioni.append(Soggetto.ana_sog_codice_fiscale == codice_fiscale)
    if not condizioni:
        return []
    return list(sessione.scalars(select(Soggetto).where(or_(*condizioni))))


def cerca_soggetti(
    sessione: Session,
    *,
    testo: str | None,
    telefono: str | None,
    tipo: str | None,
    ruolo: str | None,
    stato: str | None,
    stato_validazione: str | None,
    agente_id: uuid.UUID | None,
    limite: int,
    salta: int,
) -> list[Soggetto]:
    q = select(Soggetto)
    condizioni = []
    if telefono:
        condizioni.append(
            Soggetto.ana_sog_id.in_(select(Recapito.ana_rec_ana_sog_id).where(Recapito.ana_rec_valore == telefono))
        )
    if testo:
        modello = f"%{testo.strip()}%"
        sottoquery_recapiti = select(Recapito.ana_rec_ana_sog_id).where(Recapito.ana_rec_valore.ilike(modello))
        condizioni.append(
            or_(
                Soggetto.ana_sog_ragione_sociale.ilike(modello),
                Soggetto.ana_sog_nome.ilike(modello),
                Soggetto.ana_sog_cognome.ilike(modello),
                (Soggetto.ana_sog_nome + " " + Soggetto.ana_sog_cognome).ilike(modello),
                (Soggetto.ana_sog_cognome + " " + Soggetto.ana_sog_nome).ilike(modello),
                Soggetto.ana_sog_partita_iva.ilike(modello),
                Soggetto.ana_sog_codice_fiscale.ilike(modello),
                Soggetto.ana_sog_pec.ilike(modello),
                Soggetto.ana_sog_id.in_(sottoquery_recapiti),
            )
        )
    if condizioni:
        q = q.where(or_(*condizioni))
    if tipo:
        q = q.where(Soggetto.ana_sog_tipo == tipo)
    if ruolo:
        q = q.where(Soggetto.ana_sog_ruoli.any(ruolo))
    if stato:
        q = q.where(Soggetto.ana_sog_stato == stato)
    if stato_validazione:
        q = q.where(Soggetto.ana_sog_stato_validazione == stato_validazione)
    if agente_id:
        q = q.where(Soggetto.ana_sog_age_age_id == agente_id)
    q = q.order_by(
        Soggetto.ana_sog_ragione_sociale.nulls_last(),
        Soggetto.ana_sog_cognome.nulls_last(),
        Soggetto.ana_sog_nome.nulls_last(),
        Soggetto.ana_sog_id,
    )
    return list(sessione.scalars(q.limit(limite).offset(salta)))


def contatto_per_id_esterno(sessione: Session, canale: str, id_esterno: str) -> Contatto | None:
    q = select(Contatto).where(Contatto.ana_con_canale == canale, Contatto.ana_con_id_esterno == id_esterno)
    return sessione.scalars(q).first()


def timeline(
    sessione: Session,
    soggetto_id: uuid.UUID | None,
    *,
    canale: str | None = None,
    direzione: str | None = None,
    dal=None,
    al=None,
    operatore_id: uuid.UUID | None = None,
    piu_recenti_prima: bool = True,
    limite: int = 100,
    salta: int = 0,
) -> list[Contatto]:
    """Contatti di un soggetto (o della coda "da abbinare" se soggetto_id è None), ordinati su data_ora."""
    if soggetto_id is None:
        q = select(Contatto).where(Contatto.ana_con_ana_sog_id.is_(None))
    else:
        q = select(Contatto).where(Contatto.ana_con_ana_sog_id == soggetto_id)
    if canale:
        q = q.where(Contatto.ana_con_canale == canale)
    if direzione:
        q = q.where(Contatto.ana_con_direzione == direzione)
    if dal:
        q = q.where(Contatto.ana_con_data_ora >= dal)
    if al:
        q = q.where(Contatto.ana_con_data_ora <= al)
    if operatore_id:
        q = q.where(Contatto.ana_con_cor_ute_id == operatore_id)
    if piu_recenti_prima:
        q = q.order_by(Contatto.ana_con_data_ora.desc(), Contatto.ana_con_id)
    else:
        q = q.order_by(Contatto.ana_con_data_ora.asc(), Contatto.ana_con_id)
    return list(sessione.scalars(q.limit(limite).offset(salta)))


def allegati_di(sessione: Session, contatti_id: Iterable[uuid.UUID]) -> list[ContattoDocumento]:
    contatti_id = list(contatti_id)
    if not contatti_id:
        return []
    q = (
        select(ContattoDocumento)
        .where(ContattoDocumento.ana_cdo_ana_con_id.in_(contatti_id))
        .order_by(ContattoDocumento.ana_cdo_creato_il)
    )
    return list(sessione.scalars(q))


def contatti_id_di(sessione: Session, soggetto_id: uuid.UUID) -> list[uuid.UUID]:
    return list(sessione.scalars(select(Contatto.ana_con_id).where(Contatto.ana_con_ana_sog_id == soggetto_id)))


def soggetti_con_dominio_email(sessione: Session, domini: Iterable[str]) -> list[tuple[uuid.UUID, str]]:
    """(soggetto_id, email) dei recapiti email con uno dei domini dati."""
    condizioni = [Recapito.ana_rec_valore.ilike(f"%@{d}") for d in domini]
    if not condizioni:
        return []
    q = select(Recapito.ana_rec_ana_sog_id, Recapito.ana_rec_valore).where(
        Recapito.ana_rec_tipo == "email", or_(*condizioni)
    )
    return [(r[0], r[1]) for r in sessione.execute(q)]


def nomi_soggetti(sessione: Session) -> list[tuple[uuid.UUID, str | None, str | None, str | None]]:
    """(id, ragione sociale, nome, cognome) di tutti i soggetti, per il confronto dei nomi."""
    q = select(Soggetto.ana_sog_id, Soggetto.ana_sog_ragione_sociale, Soggetto.ana_sog_nome, Soggetto.ana_sog_cognome)
    return [tuple(r) for r in sessione.execute(q)]
