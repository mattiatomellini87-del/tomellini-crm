"""Accesso al database del modulo Agenti IA (PRIVATO)."""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.agenti_ia.models import (
    Duplicato,
    Esecuzione,
    Impostazione,
    Modifica,
    Percorso,
    TempoRiferimento,
)


def esecuzione(sessione: Session, esecuzione_id: uuid.UUID) -> Esecuzione | None:
    return sessione.get(Esecuzione, esecuzione_id)


def modifica(sessione: Session, modifica_id: uuid.UUID) -> Modifica | None:
    return sessione.get(Modifica, modifica_id)


def duplicato(sessione: Session, duplicato_id: uuid.UUID) -> Duplicato | None:
    return sessione.get(Duplicato, duplicato_id)


def esecuzioni_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID, limite: int = 50) -> list[Esecuzione]:
    q = (
        select(Esecuzione)
        .where(Esecuzione.aia_ese_modulo == modulo, Esecuzione.aia_ese_riferimento_id == riferimento_id)
        .order_by(Esecuzione.aia_ese_creato_il.desc(), Esecuzione.aia_ese_id)
        .limit(limite)
    )
    return list(sessione.scalars(q))


def ultima_esecuzione(sessione: Session, agente: str, modulo: str, riferimento_id: uuid.UUID) -> Esecuzione | None:
    q = (
        select(Esecuzione)
        .where(
            Esecuzione.aia_ese_agente == agente,
            Esecuzione.aia_ese_modulo == modulo,
            Esecuzione.aia_ese_riferimento_id == riferimento_id,
        )
        .order_by(Esecuzione.aia_ese_creato_il.desc())
        .limit(1)
    )
    return sessione.scalars(q).first()


def ultima_esecuzione_completata(
    sessione: Session, agente: str, modulo: str, riferimento_id: uuid.UUID
) -> Esecuzione | None:
    q = (
        select(Esecuzione)
        .where(
            Esecuzione.aia_ese_agente == agente,
            Esecuzione.aia_ese_modulo == modulo,
            Esecuzione.aia_ese_riferimento_id == riferimento_id,
            Esecuzione.aia_ese_stato == "completata",
        )
        .order_by(Esecuzione.aia_ese_creato_il.desc())
        .limit(1)
    )
    return sessione.scalars(q).first()


def ultima_lettura(sessione: Session, agente: str, riferimenti: list[uuid.UUID]) -> Esecuzione | None:
    q = (
        select(Esecuzione)
        .where(
            Esecuzione.aia_ese_agente == agente,
            Esecuzione.aia_ese_riferimento_id.in_(riferimenti),
            Esecuzione.aia_ese_stato == "completata",
        )
        .order_by(Esecuzione.aia_ese_creato_il.desc())
        .limit(1)
    )
    return sessione.scalars(q).first()


def riferimenti_catalogati(sessione: Session, agente: str) -> set[uuid.UUID]:
    """Schede e contatti per cui l'agente ha già scelto (o non trovato) il ruolo."""
    q = select(Esecuzione.aia_ese_riferimento_id).where(
        Esecuzione.aia_ese_agente == agente,
        Esecuzione.aia_ese_stato == "completata",
        Esecuzione.aia_ese_uscita.has_key("ruolo"),
    )
    return set(sessione.scalars(q))


def modifiche_di(sessione: Session, esecuzione_id: uuid.UUID) -> list[Modifica]:
    return list(sessione.scalars(select(Modifica).where(Modifica.aia_mod_aia_ese_id == esecuzione_id)))


def modifiche_con_esecuzione(sessione: Session, stato: str, limite: int = 200) -> list[tuple[Modifica, Esecuzione]]:
    q = (
        select(Modifica, Esecuzione)
        .join(Esecuzione, Esecuzione.aia_ese_id == Modifica.aia_mod_aia_ese_id)
        .where(Modifica.aia_mod_stato == stato)
        .order_by(Modifica.aia_mod_creato_il)
        .limit(limite)
    )
    return [(m, e) for m, e in sessione.execute(q)]


def duplicati_per_stato(sessione: Session, stato: str, limite: int = 200) -> list[Duplicato]:
    q = select(Duplicato).where(Duplicato.aia_dup_stato == stato).order_by(Duplicato.aia_dup_creato_il).limit(limite)
    return list(sessione.scalars(q))


def duplicati_aperti_di(sessione: Session, riferimento_id: uuid.UUID) -> list[Duplicato]:
    q = select(Duplicato).where(
        Duplicato.aia_dup_riferimento_id == riferimento_id, Duplicato.aia_dup_stato == "da_valutare"
    )
    return list(sessione.scalars(q))


def modifiche_aperte_di(sessione: Session, modulo: str, riferimento_id: uuid.UUID) -> list[Modifica]:
    q = (
        select(Modifica)
        .join(Esecuzione, Esecuzione.aia_ese_id == Modifica.aia_mod_aia_ese_id)
        .where(
            Esecuzione.aia_ese_modulo == modulo,
            Esecuzione.aia_ese_riferimento_id == riferimento_id,
            Modifica.aia_mod_stato == "da_confermare",
        )
    )
    return list(sessione.scalars(q))


def tempi_riferimento(sessione: Session, categoria: str | None = None, solo_attivi: bool = True) -> list[TempoRiferimento]:
    q = select(TempoRiferimento)
    if categoria is not None:
        q = q.where(TempoRiferimento.aia_tem_categoria == categoria)
    if solo_attivi:
        q = q.where(TempoRiferimento.aia_tem_stato == "attivo")
    q = q.order_by(TempoRiferimento.aia_tem_categoria, TempoRiferimento.aia_tem_creato_il, TempoRiferimento.aia_tem_descrizione)
    return list(sessione.scalars(q))


def impostazioni(sessione: Session) -> Impostazione | None:
    return sessione.scalars(select(Impostazione).order_by(Impostazione.aia_imp_creato_il).limit(1)).first()


def percorso(sessione: Session, percorso_id: uuid.UUID, blocca: bool = False) -> Percorso | None:
    q = select(Percorso).where(Percorso.aia_per_id == percorso_id)
    return sessione.scalars(q.with_for_update().execution_options(populate_existing=True) if blocca else q).first()


def percorso_per_numero(sessione: Session, numero: str, blocca: bool = False) -> Percorso | None:
    q = select(Percorso).where(Percorso.aia_per_numero == numero)
    return sessione.scalars(q.with_for_update().execution_options(populate_existing=True) if blocca else q).first()


def percorsi(sessione: Session, limite: int = 50) -> list[Percorso]:
    return list(sessione.scalars(select(Percorso).order_by(Percorso.aia_per_creato_il.desc()).limit(limite)))


def percorsi_da_inviare(sessione: Session) -> list[Percorso]:
    q = select(Percorso).where(Percorso.aia_per_risposta_testo.is_not(None))
    return list(sessione.scalars(q.order_by(Percorso.aia_per_risposta_preparata_il)))


def percorsi_da_controllare(sessione: Session, adesso: datetime) -> list[uuid.UUID]:
    return list(sessione.scalars(select(Percorso.aia_per_id).where(Percorso.aia_per_prossimo_controllo_il <= adesso)))
