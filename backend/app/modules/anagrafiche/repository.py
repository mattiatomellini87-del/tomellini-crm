"""Accesso al database del modulo Anagrafiche (PRIVATO)."""

import uuid
from collections.abc import Iterable

from sqlalchemy import Select, Text, and_, cast, func, or_, select
from sqlalchemy.orm import Session, aliased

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


def _filtra_soggetti(
    q: Select,
    *,
    testo: str | None,
    telefono: str | None,
    tipo: str | None,
    ruolo: str | None,
    stato: str | None,
    stato_validazione: str | None,
    agente_id: uuid.UUID | None,
) -> Select:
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
    return q


_PER_NOME = (
    Soggetto.ana_sog_ragione_sociale.nulls_last(),
    Soggetto.ana_sog_cognome.nulls_last(),
    Soggetto.ana_sog_nome.nulls_last(),
    Soggetto.ana_sog_id,
)


def cerca_soggetti(sessione: Session, *, limite: int, salta: int, **filtri) -> list[Soggetto]:
    q = _filtra_soggetti(select(Soggetto), **filtri).order_by(*_PER_NOME)
    return list(sessione.scalars(q.limit(limite).offset(salta)))


def _ultimi_contatti(canale: str | None = None, *, senza_note: bool = False):
    """L'ultimo contatto di ogni soggetto, uno per soggetto."""
    q = select(Contatto).where(Contatto.ana_con_ana_sog_id.is_not(None))
    if canale:
        q = q.where(Contatto.ana_con_canale == canale)
    if senza_note:
        q = q.where(Contatto.ana_con_canale != "nota")
    return (
        q.distinct(Contatto.ana_con_ana_sog_id)
        .order_by(Contatto.ana_con_ana_sog_id, Contatto.ana_con_data_ora.desc(), Contatto.ana_con_id)
        .subquery()
    )


def _aspetta_risposta(c):
    """Messaggio del cliente o sua chiamata persa; una telefonata con risposta non conta."""
    return and_(
        c.c.ana_con_direzione == "entrata",
        or_(c.c.ana_con_canale != "telefono", func.coalesce(c.c.ana_con_esito, "") == "persa"),
    )


def _visibile(c):
    """I soggetti attivi, più gli archiviati che hanno scritto o chiamato dopo l'ultima modifica della scheda."""
    return or_(
        Soggetto.ana_sog_stato == "attivo",
        and_(c.c.ana_con_direzione == "entrata", c.c.ana_con_data_ora > Soggetto.ana_sog_modificato_il),
    )


def conversazioni(
    sessione: Session,
    *,
    canale: str | None,
    da_rispondere: bool,
    tutti: bool,
    stato: str | None,
    limite: int,
    salta: int,
    **filtri,
) -> list[tuple[Soggetto, Contatto | None, bool]]:
    """(soggetto, ultimo contatto, da rispondere). Prima chi ha scritto o chiamato per ultimo; con `tutti` per nome."""
    ultimo = _ultimi_contatti(canale)
    vero = _ultimi_contatti(senza_note=True)
    contatto_ = aliased(Contatto, ultimo)
    aspetta = func.coalesce(_aspetta_risposta(vero), False)
    q = select(Soggetto, contatto_, aspetta)
    q = q.join(ultimo, ultimo.c.ana_con_ana_sog_id == Soggetto.ana_sog_id, isouter=tutti)
    q = q.outerjoin(vero, vero.c.ana_con_ana_sog_id == Soggetto.ana_sog_id)
    q = _filtra_soggetti(q, stato=stato, **filtri)
    if stato is None:
        q = q.where(_visibile(vero))
    if da_rispondere:
        q = q.where(aspetta)
    q = q.order_by(*_PER_NOME) if tutti else q.order_by(ultimo.c.ana_con_data_ora.desc(), Soggetto.ana_sog_id)
    return [(r[0], r[1], bool(r[2])) for r in sessione.execute(q.limit(limite).offset(salta))]


def conta_conversazioni(sessione: Session) -> tuple[int, int, dict[str, int]]:
    """(conversazioni, da rispondere, conversazioni per canale)."""
    vero = _ultimi_contatti(senza_note=True)
    per_canale = (
        select(Contatto.ana_con_ana_sog_id.label("sog"), Contatto.ana_con_canale.label("canale")).distinct().subquery()
    )
    visibili = (
        select(Soggetto.ana_sog_id.label("sog"), func.coalesce(_aspetta_risposta(vero), False).label("aspetta"))
        .outerjoin(vero, vero.c.ana_con_ana_sog_id == Soggetto.ana_sog_id)
        .where(_visibile(vero))
        .subquery()
    )
    canali = {
        r[0]: r[1]
        for r in sessione.execute(
            select(per_canale.c.canale, func.count())
            .join(visibili, visibili.c.sog == per_canale.c.sog)
            .group_by(per_canale.c.canale)
        )
    }
    tot = sessione.execute(
        select(func.count(), func.count().filter(visibili.c.aspetta)).where(
            visibili.c.sog.in_(select(per_canale.c.sog))
        )
    ).one()
    return tot[0], tot[1], canali


def conta_da_abbinare(sessione: Session) -> int:
    mittente = func.coalesce(Contatto.ana_con_mittente, cast(Contatto.ana_con_id, Text))
    q = select(func.count(func.distinct(mittente))).where(Contatto.ana_con_ana_sog_id.is_(None))
    return sessione.scalar(q) or 0


def conta_soggetti(sessione: Session) -> tuple[int, int, dict[str, int]]:
    """(attivi, archiviati, attivi per ruolo)."""
    attivo = Soggetto.ana_sog_stato == "attivo"
    attivi, archiviati = sessione.execute(
        select(func.count().filter(attivo), func.count().filter(~attivo)).select_from(Soggetto)
    ).one()
    ruolo = func.unnest(Soggetto.ana_sog_ruoli).label("ruolo")
    righe = select(Soggetto.ana_sog_id, ruolo).where(attivo).subquery()
    ruoli = {
        r[0]: r[1]
        for r in sessione.execute(
            select(righe.c.ruolo, func.count(func.distinct(righe.c.ana_sog_id))).group_by(righe.c.ruolo)
        )
    }
    return attivi, archiviati, ruoli


def recapiti_di_molti(sessione: Session, soggetti_id: Iterable[uuid.UUID]) -> list[Recapito]:
    q = (
        select(Recapito)
        .where(Recapito.ana_rec_ana_sog_id.in_(list(soggetti_id)))
        .order_by(Recapito.ana_rec_principale.desc(), Recapito.ana_rec_creato_il)
    )
    return list(sessione.scalars(q))


def indirizzi_di_molti(sessione: Session, soggetti_id: Iterable[uuid.UUID]) -> list[Indirizzo]:
    q = (
        select(Indirizzo)
        .where(Indirizzo.ana_ind_ana_sog_id.in_(list(soggetti_id)))
        .order_by(Indirizzo.ana_ind_creato_il)
    )
    return list(sessione.scalars(q))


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
    mittente: str | None = None,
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
    if mittente:
        q = q.where(Contatto.ana_con_mittente == mittente)
    if piu_recenti_prima:
        q = q.order_by(Contatto.ana_con_data_ora.desc(), Contatto.ana_con_id)
    else:
        q = q.order_by(Contatto.ana_con_data_ora.asc(), Contatto.ana_con_id)
    return list(sessione.scalars(q.limit(limite).offset(salta)))


def whatsapp_dal_piu_recente(
    sessione: Session, soggetto_id: uuid.UUID | None, numero: str | None = None, limite: int = 1000
) -> list[Contatto]:
    """WhatsApp di un soggetto (o della coda "da abbinare"), solo con un numero valido come mittente."""
    q = select(Contatto).where(
        Contatto.ana_con_canale == "whatsapp",
        Contatto.ana_con_mittente.like("+%"),
        Contatto.ana_con_ana_sog_id.is_(None) if soggetto_id is None else Contatto.ana_con_ana_sog_id == soggetto_id,
    )
    if numero:
        q = q.where(Contatto.ana_con_mittente == numero)
    q = q.order_by(Contatto.ana_con_data_ora.desc(), Contatto.ana_con_creato_il.desc())
    return list(sessione.scalars(q.limit(limite)))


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


def contatti_di(sessione: Session, soggetto_id: uuid.UUID) -> list[Contatto]:
    return list(sessione.scalars(select(Contatto).where(Contatto.ana_con_ana_sog_id == soggetto_id)))


def indirizzi_senza_posizione(sessione: Session, cercati_prima_del, quanti: int) -> list[Indirizzo]:
    """Indirizzi di soggetti attivi senza punto, con via e comune, mai cercati o cercati prima della data."""
    q = (
        select(Indirizzo)
        .join(Soggetto, Soggetto.ana_sog_id == Indirizzo.ana_ind_ana_sog_id)
        .where(
            Soggetto.ana_sog_stato == "attivo",
            Indirizzo.ana_ind_lat.is_(None),
            Indirizzo.ana_ind_via.is_not(None),
            Indirizzo.ana_ind_comune.is_not(None),
            or_(Indirizzo.ana_ind_posizione_origine.is_(None), Indirizzo.ana_ind_posizione_origine != "manuale"),
            or_(Indirizzo.ana_ind_posizione_cercata_il.is_(None), Indirizzo.ana_ind_posizione_cercata_il < cercati_prima_del),
        )
        .order_by(Indirizzo.ana_ind_posizione_cercata_il.asc().nulls_first(), Indirizzo.ana_ind_creato_il)
        .limit(quanti)
    )
    return list(sessione.scalars(q))


def indirizzi_con_coordinate(sessione: Session) -> list[tuple[Indirizzo, Soggetto]]:
    """Indirizzi con latitudine e longitudine, dei soli soggetti attivi."""
    q = (
        select(Indirizzo, Soggetto)
        .join(Soggetto, Soggetto.ana_sog_id == Indirizzo.ana_ind_ana_sog_id)
        .where(
            Soggetto.ana_sog_stato == "attivo",
            Indirizzo.ana_ind_lat.is_not(None),
            Indirizzo.ana_ind_lng.is_not(None),
        )
        .order_by(Soggetto.ana_sog_ragione_sociale, Soggetto.ana_sog_cognome, Indirizzo.ana_ind_creato_il)
    )
    return [(i, s) for i, s in sessione.execute(q)]


def documento_di_un_soggetto(sessione: Session, documento_id: uuid.UUID) -> bool:
    """Vero se il documento è allegato a un contatto che ha un soggetto (non nella coda "da abbinare")."""
    q = (
        select(ContattoDocumento.ana_cdo_id)
        .join(Contatto, Contatto.ana_con_id == ContattoDocumento.ana_cdo_ana_con_id)
        .where(ContattoDocumento.ana_cdo_cor_doc_id == documento_id, Contatto.ana_con_ana_sog_id.is_not(None))
        .limit(1)
    )
    return sessione.scalars(q).first() is not None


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


def nomi_referenti(sessione: Session) -> list[tuple[uuid.UUID, str | None, str | None]]:
    """(soggetto_id, nome, cognome) di tutti i referenti, per il confronto dei nomi."""
    q = select(Referente.ana_ref_ana_sog_id, Referente.ana_ref_nome, Referente.ana_ref_cognome)
    return [tuple(r) for r in sessione.execute(q)]


def blocca_mittente(sessione: Session, mittente: str) -> None:
    """Fino al commit, un solo inserimento automatico alla volta per lo stesso mittente."""
    sessione.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"anagrafiche:{mittente}"))))


def nomi_soggetti(sessione: Session) -> list[tuple[uuid.UUID, str | None, str | None, str | None]]:
    """(id, ragione sociale, nome, cognome) di tutti i soggetti, per il confronto dei nomi."""
    q = select(Soggetto.ana_sog_id, Soggetto.ana_sog_ragione_sociale, Soggetto.ana_sog_nome, Soggetto.ana_sog_cognome)
    return [tuple(r) for r in sessione.execute(q)]


def soggetti_senza_ruolo(sessione: Session, canali: list[str]) -> list[uuid.UUID]:
    """Soggetti attivi senza nessun ruolo che hanno scritto almeno una volta su uno dei canali."""
    ha_scritto = (
        select(Contatto.ana_con_id)
        .where(
            Contatto.ana_con_ana_sog_id == Soggetto.ana_sog_id,
            Contatto.ana_con_direzione == "entrata",
            Contatto.ana_con_canale.in_(canali),
        )
        .exists()
    )
    q = (
        select(Soggetto.ana_sog_id)
        .where(Soggetto.ana_sog_stato == "attivo", func.cardinality(Soggetto.ana_sog_ruoli) == 0, ha_scritto)
        .order_by(Soggetto.ana_sog_creato_il, Soggetto.ana_sog_id)
    )
    return list(sessione.scalars(q))


def ha_scritto_dal(sessione: Session, soggetto_id: uuid.UUID, dal, canali: list[str]) -> bool:
    return (
        sessione.scalar(
            select(Contatto.ana_con_id)
            .where(
                Contatto.ana_con_ana_sog_id == soggetto_id,
                Contatto.ana_con_direzione == "entrata",
                Contatto.ana_con_canale.in_(canali),
                Contatto.ana_con_data_ora >= dal,
            )
            .limit(1)
        )
        is not None
    )
