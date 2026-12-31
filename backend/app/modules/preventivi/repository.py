"""Accesso al database del modulo Preventivi (PRIVATO)."""

import uuid
from datetime import date

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.modules.preventivi.models import Firma, Invio, Preventivo, Riga, TestoModello, Versione

# Chiave del blocco che rende unica la numerazione anche con più richieste insieme.
CHIAVE_NUMERAZIONE = 4_040_404


def preventivo(sessione: Session, preventivo_id: uuid.UUID, per_modifica: bool = False) -> Preventivo | None:
    if per_modifica:
        return sessione.scalar(
            select(Preventivo).where(Preventivo.pre_pre_id == preventivo_id).with_for_update()
        )
    return sessione.get(Preventivo, preventivo_id)


def versione(sessione: Session, versione_id: uuid.UUID) -> Versione | None:
    return sessione.get(Versione, versione_id)


def prossimo_progressivo(sessione: Session, anno: int) -> int:
    sessione.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": CHIAVE_NUMERAZIONE})
    ultimo = sessione.scalar(select(func.max(Preventivo.pre_pre_progressivo)).where(Preventivo.pre_pre_anno == anno))
    return (ultimo or 0) + 1


def cerca(
    sessione: Session,
    testo: str | None,
    stato: str | None,
    archiviati: bool | None,
    soggetto_id: uuid.UUID | None,
    agente_id: uuid.UUID | None,
    dal: date | None,
    al: date | None,
    limite: int,
    salta: int,
) -> list[Preventivo]:
    q = select(Preventivo)
    if testo:
        modello = f"%{testo.strip()}%"
        q = q.where(or_(Preventivo.pre_pre_numero.ilike(modello), Preventivo.pre_pre_oggetto.ilike(modello)))
    if stato:
        q = q.where(Preventivo.pre_pre_stato == stato)
    else:  # i preventivi eliminati (archiviati) si vedono solo chiedendoli col filtro
        q = q.where(Preventivo.pre_pre_stato != "archiviato")
    if archiviati is True:
        q = q.where(Preventivo.pre_pre_archiviato_il.is_not(None))
    elif archiviati is False:
        q = q.where(Preventivo.pre_pre_archiviato_il.is_(None))
    if soggetto_id:
        q = q.where(Preventivo.pre_pre_ana_sog_id == soggetto_id)
    if agente_id:
        q = q.where(Preventivo.pre_pre_age_age_id == agente_id)
    if dal:
        q = q.where(func.date(Preventivo.pre_pre_creato_il) >= dal)
    if al:
        q = q.where(func.date(Preventivo.pre_pre_creato_il) <= al)
    q = q.order_by(Preventivo.pre_pre_anno.desc(), Preventivo.pre_pre_progressivo.desc()).limit(limite).offset(salta)
    return list(sessione.scalars(q))


def del_soggetto(sessione: Session, soggetto_id: uuid.UUID) -> list[Preventivo]:
    """Tutti i preventivi del cliente non eliminati, compresi quelli in archivio."""
    q = select(Preventivo).where(
        Preventivo.pre_pre_ana_sog_id == soggetto_id, Preventivo.pre_pre_stato != "archiviato"
    )
    return list(sessione.scalars(q))


def numero_usato(sessione: Session, numero: str, escluso: uuid.UUID | None = None) -> bool:
    q = select(Preventivo.pre_pre_id).where(func.lower(Preventivo.pre_pre_numero) == numero.lower())
    if escluso is not None:
        q = q.where(Preventivo.pre_pre_id != escluso)
    return sessione.scalar(q.limit(1)) is not None


def varianti_di(sessione: Session, preventivo_id: uuid.UUID) -> list[Preventivo]:
    q = (
        select(Preventivo)
        .where(Preventivo.pre_pre_variante_di_pre_pre_id == preventivo_id)
        .order_by(Preventivo.pre_pre_creato_il)
    )
    return list(sessione.scalars(q))


def versioni_di(sessione: Session, preventivo_id: uuid.UUID) -> list[Versione]:
    q = select(Versione).where(Versione.pre_ver_pre_pre_id == preventivo_id).order_by(Versione.pre_ver_numero)
    return list(sessione.scalars(q))


def righe_di(sessione: Session, versione_id: uuid.UUID) -> list[Riga]:
    q = select(Riga).where(Riga.pre_rig_pre_ver_id == versione_id).order_by(Riga.pre_rig_ordine)
    return list(sessione.scalars(q))


def configurazioni_in_altri_preventivi(
    sessione: Session, configurazioni: set[uuid.UUID], preventivo_id: uuid.UUID
) -> set[uuid.UUID]:
    """Quali di queste configurazioni stanno anche in un altro preventivo, in qualsiasi stato."""
    if not configurazioni:
        return set()
    q = (
        select(Riga.pre_rig_cfg_cnf_id).distinct()
        .join(Versione, Versione.pre_ver_id == Riga.pre_rig_pre_ver_id)
        .where(Riga.pre_rig_cfg_cnf_id.in_(configurazioni), Versione.pre_ver_pre_pre_id != preventivo_id)
    )
    return set(sessione.scalars(q))


def righe_in_altre_bozze(sessione: Session, configurazione_id: uuid.UUID, preventivo_id: uuid.UUID) -> list[Riga]:
    """Righe con questa configurazione nelle bozze degli altri preventivi."""
    q = (
        select(Riga)
        .join(Versione, Versione.pre_ver_id == Riga.pre_rig_pre_ver_id)
        .where(
            Riga.pre_rig_cfg_cnf_id == configurazione_id,
            Versione.pre_ver_pre_pre_id != preventivo_id,
            Versione.pre_ver_stato == "bozza",
        )
        .order_by(Riga.pre_rig_pre_ver_id, Riga.pre_rig_ordine)
    )
    return list(sessione.scalars(q.with_for_update(of=Riga)))


def invii_di(sessione: Session, versione_id: uuid.UUID) -> list[Invio]:
    q = select(Invio).where(Invio.pre_inv_pre_ver_id == versione_id).order_by(Invio.pre_inv_data_ora)
    return list(sessione.scalars(q))


def invio(sessione: Session, invio_id: uuid.UUID) -> Invio | None:
    return sessione.get(Invio, invio_id)


def firme_di(sessione: Session, versione_id: uuid.UUID) -> list[Firma]:
    q = select(Firma).where(Firma.pre_fir_pre_ver_id == versione_id).order_by(Firma.pre_fir_creato_il)
    return list(sessione.scalars(q))


def versioni_da_far_scadere(sessione: Session, oggi: date) -> list[Versione]:
    q = select(Versione).where(Versione.pre_ver_stato == "inviata", Versione.pre_ver_valida_fino < oggi)
    return list(sessione.scalars(q.with_for_update()))


def versioni_da_ricordare(sessione: Session, oggi: date, entro: date) -> list[Versione]:
    q = select(Versione).where(
        Versione.pre_ver_stato == "inviata",
        Versione.pre_ver_promemoria_inviato_il.is_(None),
        Versione.pre_ver_valida_fino >= oggi,
        Versione.pre_ver_valida_fino <= entro,
    )
    return list(sessione.scalars(q.with_for_update()))


def versioni_in_attesa(sessione: Session, dal: date, al: date, oggi: date) -> list[Versione]:
    """Versioni inviate e ancora valide, emesse tra `dal` e `al` compresi, dalla più vecchia."""
    q = select(Versione).where(
        Versione.pre_ver_stato == "inviata",
        Versione.pre_ver_data_emissione >= dal,
        Versione.pre_ver_data_emissione <= al,
        Versione.pre_ver_valida_fino >= oggi,
    )
    return list(sessione.scalars(q.order_by(Versione.pre_ver_data_emissione, Versione.pre_ver_id).with_for_update()))


def testi_modello(sessione: Session, tipo: str | None = None, solo_attivi: bool = True) -> list[TestoModello]:
    q = select(TestoModello)
    if tipo:
        q = q.where(TestoModello.pre_tmo_tipo == tipo)
    if solo_attivi:
        q = q.where(TestoModello.pre_tmo_stato == "attivo")
    return list(sessione.scalars(q.order_by(TestoModello.pre_tmo_tipo, TestoModello.pre_tmo_nome)))


def testo_modello(sessione: Session, testo_id: uuid.UUID) -> TestoModello | None:
    return sessione.get(TestoModello, testo_id)


def testo_predefinito(sessione: Session, tipo: str) -> TestoModello | None:
    return sessione.scalar(
        select(TestoModello).where(
            TestoModello.pre_tmo_tipo == tipo,
            TestoModello.pre_tmo_predefinito.is_(True),
            TestoModello.pre_tmo_stato == "attivo",
        )
    )
