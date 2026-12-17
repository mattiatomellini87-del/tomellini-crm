"""Aggiornamento mensile dei prezzi consigliati (specifica 03, Allegato P.8).

Ogni mese una migrazione di soli dati chiama `applica_stime` con il file della tornata
(`migrations/dati/stime/AAAA-MM.csv`, colonne `codice_articolo;importo;fonte`, separatore `;`).

Per ogni articolo del file si prendono le righe di prezzo in vigore nel listino Tomellini
(`LIS-TOM-2026`): quella della voce (articolo venduto da solo) e quelle dove l'articolo è una variante
di altri articoli. Se la stima o la fonte cambiano, si AGGIUNGE una riga uguale con la nuova stima e
`cfg_prz_valido_dal` = data della tornata. Il prezzo nostro (`cfg_prz_importo`) resta identico e la riga
vecchia resta nel database (Allegato R: un prezzo nuovo è una riga nuova).

Non si toccano le righe a tabella larghezza × altezza (la stima è al m² e non si applica a una griglia)
né le varianti senza riga di prezzo (comprese nel prezzo): restano "= listino".
"""

from __future__ import annotations

import csv
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.engine import Connection

S = 'configuratore'
LISTINO = 'LIS-TOM-2026'
CARTELLA = Path(__file__).resolve().parent / 'dati' / 'stime'
COLONNE = (
    'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
    'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml',
    'cfg_prz_larghezza_da_mm', 'cfg_prz_importo_consigliato', 'cfg_prz_fonte_consigliato',
    'cfg_prz_formula_quantita', 'cfg_prz_minimo_quantita', 'cfg_prz_valido_dal',
)


@dataclass
class Esito:
    righe_aggiunte: int = 0
    invariati: list[str] = field(default_factory=list)
    non_trovati: list[str] = field(default_factory=list)


def leggi_file(percorso: Path) -> dict[str, tuple[Decimal, str]]:
    """codice articolo → (stima, fonte). Righe ripetute: vale l'ultima."""
    stime: dict[str, tuple[Decimal, str]] = {}
    with percorso.open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter=';'):
            codice = (r.get('codice_articolo') or '').strip()
            if not codice:
                continue
            importo = Decimal(r['importo'].strip().replace(',', '.'))
            fonte = (r.get('fonte') or '').strip()
            if importo < 0 or not fonte:
                raise ValueError(f"Stima non valida per {codice}: importo >= 0 e fonte obbligatoria")
            stime[codice] = (importo.quantize(Decimal('0.01')), fonte)
    return stime


def _ordine(r) -> tuple:
    return (r.cfg_prz_valido_dal or date.min, r.cfg_prz_creato_il or datetime.min.replace(tzinfo=UTC))


def applica_stime(conn: Connection, stime: dict[str, tuple[Decimal, str]], valido_dal: date) -> Esito:
    """Aggiunge le righe con le nuove stime. Idempotente: una stima uguale non aggiunge nulla."""
    esito = Esito()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': LISTINO}).scalar()
    if listino is None or not stime:
        esito.non_trovati = sorted(stime)
        return esito
    codici = list(stime)
    # Righe del listino Tomellini che riguardano gli articoli del file, come voce o come variante.
    righe = conn.execute(sa.text(f"""
        SELECT z.*, p.cfg_prd_codice_esterno AS codice_voce, v.cfg_val_codice_esterno AS codice_variante
        FROM {S}.prezzi z
        JOIN {S}.prodotti p ON p.cfg_prd_id = z.cfg_prz_cfg_prd_id
        LEFT JOIN {S}.valori v ON v.cfg_val_id = z.cfg_prz_cfg_val_id
        WHERE z.cfg_prz_cfg_lis_id = :lis
          AND ((z.cfg_prz_cfg_val_id IS NULL AND p.cfg_prd_codice_esterno = ANY(:codici))
               OR v.cfg_val_codice_esterno = ANY(:codici))
    """), {'lis': listino, 'codici': codici}).all()
    # Per ogni chiave (articolo, variante, misure) vale la riga più recente fino alla data della tornata.
    in_vigore: dict[tuple, object] = {}
    for r in righe:
        if r.cfg_prz_valido_dal is not None and r.cfg_prz_valido_dal > valido_dal:
            continue
        k = (r.cfg_prz_cfg_prd_id, r.cfg_prz_cfg_val_id, r.cfg_prz_larghezza_fino_mm,
             r.cfg_prz_altezza_fino_mm, r.cfg_prz_larghezza_da_mm)
        if k not in in_vigore or _ordine(r) >= _ordine(in_vigore[k]):
            in_vigore[k] = r
    trovati: set[str] = set()
    cambiati: set[str] = set()
    t_prezzi = sa.table('prezzi', *(sa.column(c) for c in ('cfg_prz_id', 'cfg_prz_creato_il', 'cfg_prz_modificato_il',
                                                           *COLONNE)), schema=S)
    # Ora esplicita (non now() della transazione): a parità di data la stima vince sulle righe inserite prima.
    adesso = datetime.now(UTC)
    nuove = []
    for r in in_vigore.values():
        if r.cfg_prz_tipo == 'tabella':
            continue
        codice = r.codice_variante if r.cfg_prz_cfg_val_id is not None else r.codice_voce
        importo, fonte = stime[codice]
        trovati.add(codice)
        if r.cfg_prz_importo_consigliato == importo and r.cfg_prz_fonte_consigliato == fonte:
            continue
        cambiati.add(codice)
        riga = {c: getattr(r, c) for c in COLONNE}
        riga.update(cfg_prz_id=uuid.uuid4(), cfg_prz_creato_il=adesso, cfg_prz_modificato_il=adesso,
                    cfg_prz_importo_consigliato=importo,
                    cfg_prz_fonte_consigliato=fonte, cfg_prz_valido_dal=valido_dal)
        nuove.append(riga)
    if nuove:
        conn.execute(sa.insert(t_prezzi), nuove)
    esito.righe_aggiunte = len(nuove)
    esito.non_trovati = sorted(set(codici) - trovati)
    esito.invariati = sorted(trovati - cambiati)
    return esito


def applica_tornata(conn: Connection, mese: str, valido_dal: date) -> Esito:
    """Per le migrazioni mensili: applica il file `dati/stime/<mese>.csv` (es. "2027-01")."""
    return applica_stime(conn, leggi_file(CARTELLA / f'{mese}.csv'), valido_dal)
