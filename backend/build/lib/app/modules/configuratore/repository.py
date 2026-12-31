"""Accesso al database del modulo Configuratore (PRIVATO: gli altri moduli non importano questo file)."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.modules.configuratore.models import (
    Categoria,
    Configurazione,
    Listino,
    Materiale,
    Opzione,
    Prezzo,
    PrezzoMateriale,
    Prodotto,
    Regola,
    RigaConfigurazione,
    RigaDistinta,
    RigaDistintaConfigurazione,
    SchedaTecnica,
    Valore,
    VoceSchedaTecnica,
)


def categorie_attive(sessione: Session) -> list[Categoria]:
    q = select(Categoria).where(Categoria.cfg_cat_stato == "attiva")
    return list(sessione.scalars(q.order_by(Categoria.cfg_cat_ordine, Categoria.cfg_cat_nome)))


def codici_categorie(sessione: Session) -> dict[uuid.UUID, str]:
    """Codice di ogni categoria, anche archiviata (per sapere se un prodotto ha il disegno della finestra)."""
    return {i: c for i, c in sessione.execute(select(Categoria.cfg_cat_id, Categoria.cfg_cat_codice))}


def prodotti(sessione: Session, categoria_id: uuid.UUID | None) -> list[Prodotto]:
    q = select(Prodotto).where(Prodotto.cfg_prd_stato == "attivo")
    if categoria_id:
        q = q.where(Prodotto.cfg_prd_cfg_cat_id == categoria_id)
    return list(sessione.scalars(q.order_by(Prodotto.cfg_prd_nome)))


def prodotto(sessione: Session, prodotto_id: uuid.UUID) -> Prodotto | None:
    return sessione.get(Prodotto, prodotto_id)


def opzioni_attive(sessione: Session, prodotto_id: uuid.UUID) -> list[Opzione]:
    q = select(Opzione).where(Opzione.cfg_opz_cfg_prd_id == prodotto_id, Opzione.cfg_opz_stato == "attiva")
    return list(sessione.scalars(q.order_by(Opzione.cfg_opz_ordine, Opzione.cfg_opz_codice)))


def valori_attivi(sessione: Session, opzioni_id: list[uuid.UUID]) -> list[Valore]:
    if not opzioni_id:
        return []
    q = select(Valore).where(Valore.cfg_val_cfg_opz_id.in_(opzioni_id), Valore.cfg_val_stato == "attivo")
    return list(sessione.scalars(q.order_by(Valore.cfg_val_ordine)))


def regole_attive(sessione: Session, prodotto_id: uuid.UUID) -> list[Regola]:
    q = select(Regola).where(Regola.cfg_reg_cfg_prd_id == prodotto_id, Regola.cfg_reg_stato == "attiva")
    return list(sessione.scalars(q))


def listini(sessione: Session) -> list[Listino]:
    return list(sessione.scalars(select(Listino).order_by(Listino.cfg_lis_valido_dal.desc())))


def listino(sessione: Session, listino_id: uuid.UUID) -> Listino | None:
    return sessione.get(Listino, listino_id)


def listino_in_vigore(sessione: Session, prodotto_id: uuid.UUID, giorno: date) -> Listino | None:
    """Il listino pubblicato più recente valido nel giorno indicato che ha prezzi per il prodotto."""
    con_prezzi = select(Prezzo.cfg_prz_cfg_lis_id).where(Prezzo.cfg_prz_cfg_prd_id == prodotto_id)
    q = (
        select(Listino)
        .where(
            Listino.cfg_lis_stato == "pubblicato",
            Listino.cfg_lis_valido_dal <= giorno,
            or_(Listino.cfg_lis_valido_al.is_(None), Listino.cfg_lis_valido_al >= giorno),
            Listino.cfg_lis_id.in_(con_prezzi),
        )
        .order_by(Listino.cfg_lis_valido_dal.desc(), Listino.cfg_lis_codice.desc())
    )
    return sessione.scalars(q).first()


def chiave_prezzo(r: Prezzo) -> tuple:
    """Cosa identifica un prezzo: la voce o la variante e, per le tabelle e i rinforzi, le misure."""
    return (r.cfg_prz_cfg_val_id, r.cfg_prz_larghezza_fino_mm, r.cfg_prz_altezza_fino_mm, r.cfg_prz_larghezza_da_mm)


def prezzi(sessione: Session, listino_id: uuid.UUID, prodotto_id: uuid.UUID, giorno: date | None = None,
           solo_varianti: bool = False, valori: list[uuid.UUID] | None = None) -> list[Prezzo]:
    """Righe di prezzo in vigore nel giorno (Allegato R): per ogni chiave vale la riga più recente.

    Una riga senza data vale da inizio listino; a parità di data vince l'ultima inserita.
    solo_varianti: solo le righe delle varianti senza misure (Allegato AC: più veloce, salta le tabelle).
    valori: solo il prezzo base e quello di questi valori.
    """
    q = select(Prezzo).where(Prezzo.cfg_prz_cfg_lis_id == listino_id, Prezzo.cfg_prz_cfg_prd_id == prodotto_id)
    if solo_varianti:
        q = q.where(Prezzo.cfg_prz_cfg_val_id.is_not(None), Prezzo.cfg_prz_larghezza_fino_mm.is_(None),
                    Prezzo.cfg_prz_altezza_fino_mm.is_(None), Prezzo.cfg_prz_larghezza_da_mm.is_(None))
    if valori is not None:
        q = q.where(or_(Prezzo.cfg_prz_cfg_val_id.is_(None), Prezzo.cfg_prz_cfg_val_id.in_(valori)))
    righe = list(sessione.scalars(q))
    if not any(r.cfg_prz_valido_dal is not None for r in righe):
        return righe
    scelte: dict[tuple, Prezzo] = {}
    for r in righe:
        if giorno is not None and r.cfg_prz_valido_dal is not None and r.cfg_prz_valido_dal > giorno:
            continue
        k = chiave_prezzo(r)
        if k not in scelte or _ordine_prezzo(r) >= _ordine_prezzo(scelte[k]):
            scelte[k] = r
    return list(scelte.values())


def _ordine_prezzo(r: Prezzo) -> tuple:
    return (r.cfg_prz_valido_dal or date.min, r.cfg_prz_creato_il or datetime.min.replace(tzinfo=UTC))


def ultimo_listino_pubblicato(sessione: Session, giorno: date) -> Listino | None:
    q = (
        select(Listino)
        .where(
            Listino.cfg_lis_stato == "pubblicato",
            Listino.cfg_lis_valido_dal <= giorno,
            or_(Listino.cfg_lis_valido_al.is_(None), Listino.cfg_lis_valido_al >= giorno),
        )
        .order_by(Listino.cfg_lis_valido_dal.desc(), Listino.cfg_lis_codice.desc())
    )
    return sessione.scalars(q).first()


def tutti_i_prezzi(sessione: Session, prodotto_id: uuid.UUID) -> list[Prezzo]:
    return list(sessione.scalars(select(Prezzo).where(Prezzo.cfg_prz_cfg_prd_id == prodotto_id)))


def cerca_articoli(sessione: Session, categoria_id: uuid.UUID | None, testo: str | None, stato: str | None) -> list[Prodotto]:
    q = select(Prodotto)
    if categoria_id:
        q = q.where(Prodotto.cfg_prd_cfg_cat_id == categoria_id)
    if stato:
        q = q.where(Prodotto.cfg_prd_stato == stato)
    if testo:
        like = f"%{testo}%"
        q = q.where(or_(Prodotto.cfg_prd_codice.ilike(like), Prodotto.cfg_prd_nome.ilike(like),
                        Prodotto.cfg_prd_descrizione.ilike(like), Prodotto.cfg_prd_codice_esterno.ilike(like)))
    return list(sessione.scalars(q.order_by(Prodotto.cfg_prd_nome)))


def prodotto_per_codice(sessione: Session, codice: str) -> Prodotto | None:
    return sessione.scalars(select(Prodotto).where(Prodotto.cfg_prd_codice == codice)).first()


def tutte_le_opzioni(sessione: Session, prodotto_id: uuid.UUID) -> list[Opzione]:
    return list(sessione.scalars(select(Opzione).where(Opzione.cfg_opz_cfg_prd_id == prodotto_id)))


def tutti_i_valori(sessione: Session, opzioni_id: list[uuid.UUID]) -> list[Valore]:
    if not opzioni_id:
        return []
    return list(sessione.scalars(select(Valore).where(Valore.cfg_val_cfg_opz_id.in_(opzioni_id))))


def tutte_le_regole(sessione: Session, prodotto_id: uuid.UUID) -> list[Regola]:
    return list(sessione.scalars(select(Regola).where(Regola.cfg_reg_cfg_prd_id == prodotto_id)))


def materiali(sessione: Session, testo: str | None) -> list[Materiale]:
    q = select(Materiale).where(Materiale.cfg_mat_stato == "attivo")
    if testo:
        like = f"%{testo.strip()}%"
        q = q.where(or_(Materiale.cfg_mat_codice.ilike(like), Materiale.cfg_mat_descrizione.ilike(like)))
    return list(sessione.scalars(q.order_by(Materiale.cfg_mat_codice)))


def materiale(sessione: Session, materiale_id: uuid.UUID) -> Materiale | None:
    return sessione.get(Materiale, materiale_id)


def prezzo_materiale(sessione: Session, materiale_id: uuid.UUID, giorno: date) -> PrezzoMateriale | None:
    q = (
        select(PrezzoMateriale)
        .where(
            PrezzoMateriale.cfg_pma_cfg_mat_id == materiale_id,
            PrezzoMateriale.cfg_pma_valido_dal <= giorno,
            or_(PrezzoMateriale.cfg_pma_valido_al.is_(None), PrezzoMateriale.cfg_pma_valido_al >= giorno),
        )
        .order_by(PrezzoMateriale.cfg_pma_valido_dal.desc())
    )
    return sessione.scalars(q).first()


def distinta_prodotto(sessione: Session, prodotto_id: uuid.UUID) -> list[RigaDistinta]:
    q = select(RigaDistinta).where(RigaDistinta.cfg_dst_cfg_prd_id == prodotto_id, RigaDistinta.cfg_dst_stato == "attiva")
    return list(sessione.scalars(q.order_by(RigaDistinta.cfg_dst_ordine)))


def configurazione(sessione: Session, configurazione_id: uuid.UUID, blocca: bool = False) -> Configurazione | None:
    q = select(Configurazione).where(Configurazione.cfg_cnf_id == configurazione_id)
    if blocca:
        q = q.with_for_update()
    return sessione.scalars(q).first()


def cerca_configurazioni(
    sessione: Session, testo: str | None, prodotto_id: uuid.UUID | None, stato: str | None, limite: int, salta: int
) -> list[Configurazione]:
    q = select(Configurazione)
    if testo:
        like = f"%{testo.strip()}%"
        q = q.where(or_(Configurazione.cfg_cnf_codice.ilike(like), Configurazione.cfg_cnf_descrizione.ilike(like)))
    if prodotto_id:
        q = q.where(Configurazione.cfg_cnf_cfg_prd_id == prodotto_id)
    if stato:
        q = q.where(Configurazione.cfg_cnf_stato == stato)
    q = q.order_by(Configurazione.cfg_cnf_modificato_il.desc())
    return list(sessione.scalars(q.limit(limite).offset(salta)))


def ultimo_numero(sessione: Session, prefisso: str) -> int:
    """Numero più alto dei codici che iniziano con il prefisso (es. CFG-2026-)."""
    codici = sessione.scalars(
        select(func.max(Configurazione.cfg_cnf_codice)).where(Configurazione.cfg_cnf_codice.like(f"{prefisso}%"))
    ).first()
    return int(codici[len(prefisso):]) if codici else 0


def ultima_versione(sessione: Session, codice: str) -> int:
    return sessione.scalars(
        select(func.max(Configurazione.cfg_cnf_versione)).where(Configurazione.cfg_cnf_codice == codice)
    ).first() or 0


def righe_configurazione(sessione: Session, configurazione_id: uuid.UUID) -> list[RigaConfigurazione]:
    q = select(RigaConfigurazione).where(RigaConfigurazione.cfg_cri_cfg_cnf_id == configurazione_id)
    return list(sessione.scalars(q.order_by(RigaConfigurazione.cfg_cri_creato_il, RigaConfigurazione.cfg_cri_id)))


def distinta_configurazione(sessione: Session, configurazione_id: uuid.UUID) -> list[RigaDistintaConfigurazione]:
    q = select(RigaDistintaConfigurazione).where(RigaDistintaConfigurazione.cfg_cdi_cfg_cnf_id == configurazione_id)
    return list(sessione.scalars(q.order_by(RigaDistintaConfigurazione.cfg_cdi_creato_il)))


def togli_righe_bozza(sessione: Session, configurazione_id: uuid.UUID) -> None:
    """Righe calcolate di una configurazione in bozza, rifatte a ogni salvataggio (mai di una configurazione in uso)."""
    sessione.execute(delete(RigaConfigurazione).where(RigaConfigurazione.cfg_cri_cfg_cnf_id == configurazione_id))


def togli_distinta_bozza(sessione: Session, configurazione_id: uuid.UUID) -> None:
    sessione.execute(
        delete(RigaDistintaConfigurazione).where(RigaDistintaConfigurazione.cfg_cdi_cfg_cnf_id == configurazione_id)
    )


def scelte_archiviate(sessione: Session, prodotto_id: uuid.UUID) -> tuple[set[str], set[tuple[str, str]]]:
    """Codici delle opzioni archiviate del prodotto e coppie (opzione, valore) dei valori archiviati."""
    opzioni = list(sessione.scalars(select(Opzione).where(Opzione.cfg_opz_cfg_prd_id == prodotto_id)))
    archiviate = {o.cfg_opz_codice for o in opzioni if o.cfg_opz_stato != "attiva"}
    attive = {o.cfg_opz_id: o.cfg_opz_codice for o in opzioni if o.cfg_opz_stato == "attiva"}
    valori = sessione.scalars(
        select(Valore).where(Valore.cfg_val_cfg_opz_id.in_(list(attive)), Valore.cfg_val_stato != "attivo")
    ) if attive else []
    return archiviate, {(attive[v.cfg_val_cfg_opz_id], v.cfg_val_codice) for v in valori}


def opzioni_per_id(sessione: Session, ids) -> list[Opzione]:
    """Opzioni in qualsiasi stato (anche archiviate), per leggere le configurazioni salvate."""
    ids = list(ids)
    return list(sessione.scalars(select(Opzione).where(Opzione.cfg_opz_id.in_(ids)))) if ids else []


def valori_per_id(sessione: Session, ids) -> list[Valore]:
    ids = list(ids)
    return list(sessione.scalars(select(Valore).where(Valore.cfg_val_id.in_(ids)))) if ids else []


def varianti_di_gruppi(sessione: Session, codici_opzione: list[str],
                       stati: tuple[str, ...] = ("attivo",)) -> list[tuple[Opzione, Valore, Prodotto]]:
    """Varianti dei gruppi indicati negli articoli attivi, con l'articolo che le usa (Allegato AC).
    stati: stati dei valori da leggere (di base solo gli attivi; AC.5 legge anche gli archiviati)."""
    q = (
        select(Opzione, Valore, Prodotto)
        .join(Valore, Valore.cfg_val_cfg_opz_id == Opzione.cfg_opz_id)
        .join(Prodotto, Prodotto.cfg_prd_id == Opzione.cfg_opz_cfg_prd_id)
        .where(Opzione.cfg_opz_codice.in_(codici_opzione), Opzione.cfg_opz_stato == "attiva",
               Valore.cfg_val_stato.in_(stati), Prodotto.cfg_prd_stato == "attivo")
        .order_by(Valore.cfg_val_nome, Prodotto.cfg_prd_nome)
    )
    return [tuple(r) for r in sessione.execute(q)]


def opzioni_di_gruppo(sessione: Session, codice_opzione: str) -> list[tuple[Opzione, Prodotto]]:
    """Opzioni attive con il codice del gruppo negli articoli attivi: dove si aggiunge una variante nuova (AC.5)."""
    q = (
        select(Opzione, Prodotto)
        .join(Prodotto, Prodotto.cfg_prd_id == Opzione.cfg_opz_cfg_prd_id)
        .where(Opzione.cfg_opz_codice == codice_opzione, Opzione.cfg_opz_stato == "attiva", Prodotto.cfg_prd_stato == "attivo")
        .order_by(Prodotto.cfg_prd_nome)
    )
    return [tuple(r) for r in sessione.execute(q)]


def ordine_massimo_valori(sessione: Session, opzione_id: uuid.UUID) -> int:
    return sessione.scalar(select(func.max(Valore.cfg_val_ordine)).where(Valore.cfg_val_cfg_opz_id == opzione_id)) or 0


def prezzi_varianti_in_vigore(sessione: Session, prodotti_id: list[uuid.UUID], giorno: date) -> dict[uuid.UUID, dict[uuid.UUID, Prezzo]]:
    """Per ogni articolo, il prezzo in vigore nel giorno di ogni variante (righe senza misure), dal listino
    in vigore dell'articolo come listino_in_vigore. Poche query per tanti articoli (Allegato AC, AC.6)."""
    if not prodotti_id:
        return {}
    listini = {
        l.cfg_lis_id: l for l in sessione.scalars(select(Listino).where(
            Listino.cfg_lis_stato == "pubblicato", Listino.cfg_lis_valido_dal <= giorno,
            or_(Listino.cfg_lis_valido_al.is_(None), Listino.cfg_lis_valido_al >= giorno)))
    }
    if not listini:
        return {}
    coppie = sessione.execute(
        select(Prezzo.cfg_prz_cfg_prd_id, Prezzo.cfg_prz_cfg_lis_id).distinct()
        .where(Prezzo.cfg_prz_cfg_prd_id.in_(prodotti_id), Prezzo.cfg_prz_cfg_lis_id.in_(list(listini)))
    )
    scelto: dict[uuid.UUID, uuid.UUID] = {}
    for prd, lis in coppie:
        l = listini[lis]
        if prd not in scelto or (l.cfg_lis_valido_dal, l.cfg_lis_codice) > (
                listini[scelto[prd]].cfg_lis_valido_dal, listini[scelto[prd]].cfg_lis_codice):
            scelto[prd] = lis
    righe = sessione.scalars(select(Prezzo).where(
        Prezzo.cfg_prz_cfg_prd_id.in_(list(scelto)), Prezzo.cfg_prz_cfg_lis_id.in_(set(scelto.values())),
        Prezzo.cfg_prz_cfg_val_id.is_not(None), Prezzo.cfg_prz_larghezza_fino_mm.is_(None),
        Prezzo.cfg_prz_altezza_fino_mm.is_(None), Prezzo.cfg_prz_larghezza_da_mm.is_(None)))
    esito: dict[uuid.UUID, dict[uuid.UUID, Prezzo]] = {}
    for r in righe:
        if scelto.get(r.cfg_prz_cfg_prd_id) != r.cfg_prz_cfg_lis_id:
            continue
        if r.cfg_prz_valido_dal is not None and r.cfg_prz_valido_dal > giorno:
            continue
        per_valore = esito.setdefault(r.cfg_prz_cfg_prd_id, {})
        attuale = per_valore.get(r.cfg_prz_cfg_val_id)
        if attuale is None or _ordine_prezzo(r) >= _ordine_prezzo(attuale):
            per_valore[r.cfg_prz_cfg_val_id] = r
    return esito


# ---------- Schede tecniche (Allegato AF) ----------


def scheda_tecnica(sessione: Session, cfg_sch_id: uuid.UUID, blocca: bool = False) -> SchedaTecnica | None:
    q = select(SchedaTecnica).where(SchedaTecnica.cfg_sch_id == cfg_sch_id)
    return sessione.scalar(q.with_for_update() if blocca else q)


def schede_tecniche(sessione: Session, stato: str) -> list[SchedaTecnica]:
    return list(sessione.scalars(
        select(SchedaTecnica).where(SchedaTecnica.cfg_sch_stato == stato).order_by(SchedaTecnica.cfg_sch_titolo)))


def voci_schede(sessione: Session) -> list[tuple[VoceSchedaTecnica, SchedaTecnica | None]]:
    """Collegamenti attivi con la loro scheda, anche se archiviata; scheda None = "Non serve"."""
    q = (
        select(VoceSchedaTecnica, SchedaTecnica)
        .outerjoin(SchedaTecnica, SchedaTecnica.cfg_sch_id == VoceSchedaTecnica.cfg_svo_cfg_sch_id)
        .where(VoceSchedaTecnica.cfg_svo_stato == "attivo")
    )
    return [tuple(r) for r in sessione.execute(q)]


def voci_listino(sessione: Session) -> list[tuple[str, str, str, str]]:
    """(gruppo, nome del gruppo, codice, nome) di articoli e varianti attivi del listino Tomellini, senza doppioni."""
    varianti = (
        select(Opzione.cfg_opz_codice, Opzione.cfg_opz_nome, Valore.cfg_val_codice_esterno, Valore.cfg_val_nome)
        .join(Valore, Valore.cfg_val_cfg_opz_id == Opzione.cfg_opz_id)
        .join(Prodotto, Prodotto.cfg_prd_id == Opzione.cfg_opz_cfg_prd_id)
        .where(Opzione.cfg_opz_stato == "attiva", Valore.cfg_val_stato == "attivo", Prodotto.cfg_prd_stato == "attivo",
               Valore.cfg_val_codice_esterno.is_not(None))
        .distinct()
    )
    articoli = (
        select(Categoria.cfg_cat_codice, Categoria.cfg_cat_nome, Prodotto.cfg_prd_codice_esterno, Prodotto.cfg_prd_nome)
        .join(Categoria, Categoria.cfg_cat_id == Prodotto.cfg_prd_cfg_cat_id)
        .where(Prodotto.cfg_prd_stato == "attivo", Prodotto.cfg_prd_codice_esterno.is_not(None))
    )
    voci = {(r[0], r[2]): tuple(r) for r in sessione.execute(varianti)}
    voci.update({(r[0], r[2]): tuple(r) for r in sessione.execute(articoli)})
    return sorted(voci.values(), key=lambda v: (v[1].lower(), v[3].lower()))


def voci_configurazioni(sessione: Session, ids: list[uuid.UUID]) -> list[tuple[uuid.UUID, str, str, str, str]]:
    """(configurazione, gruppo, nome del gruppo, codice, nome) dell'articolo e delle varianti scelte."""
    articoli = (
        select(Configurazione.cfg_cnf_id, Categoria.cfg_cat_codice, Categoria.cfg_cat_nome,
               Prodotto.cfg_prd_codice_esterno, Prodotto.cfg_prd_nome)
        .join(Prodotto, Prodotto.cfg_prd_id == Configurazione.cfg_cnf_cfg_prd_id)
        .join(Categoria, Categoria.cfg_cat_id == Prodotto.cfg_prd_cfg_cat_id)
        .where(Configurazione.cfg_cnf_id.in_(ids), Prodotto.cfg_prd_codice_esterno.is_not(None))
    )
    varianti = (
        select(RigaConfigurazione.cfg_cri_cfg_cnf_id, Opzione.cfg_opz_codice, Opzione.cfg_opz_nome,
               Valore.cfg_val_codice_esterno, Valore.cfg_val_nome)
        .join(Valore, Valore.cfg_val_id == RigaConfigurazione.cfg_cri_cfg_val_id)
        .join(Opzione, Opzione.cfg_opz_id == Valore.cfg_val_cfg_opz_id)
        .where(RigaConfigurazione.cfg_cri_cfg_cnf_id.in_(ids), Valore.cfg_val_codice_esterno.is_not(None))
        .order_by(Opzione.cfg_opz_ordine, Valore.cfg_val_ordine)
    )
    return [tuple(r) for q in (articoli, varianti) for r in sessione.execute(q)]
