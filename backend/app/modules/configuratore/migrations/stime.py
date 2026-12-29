"""Aggiornamento mensile dei prezzi consigliati (specifica 03, Allegato P.8).

Ogni mese una migrazione di soli dati chiama `applica_stime` con il file della tornata
(`migrations/dati/stime/AAAA-MM.csv`, separatore `;`, colonne in `dati/stime/LEGGIMI.md`). Dalla migrazione 0036
(Allegato P.13) ogni stima ha anche tipo di fonte, fonte breve e composizione.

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
from typing import NamedTuple

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from app.modules.configuratore.prezzi import componi

S = 'configuratore'
LISTINO = 'LIS-TOM-2026'
CARTELLA = Path(__file__).resolve().parent / 'dati' / 'stime'
COLONNE = (
    'cfg_prz_cfg_lis_id', 'cfg_prz_cfg_prd_id', 'cfg_prz_cfg_val_id', 'cfg_prz_tipo', 'cfg_prz_importo',
    'cfg_prz_larghezza_fino_mm', 'cfg_prz_altezza_fino_mm', 'cfg_prz_minimo_mq', 'cfg_prz_minimo_ml',
    'cfg_prz_larghezza_da_mm', 'cfg_prz_importo_consigliato', 'cfg_prz_fonte_consigliato',
    'cfg_prz_formula_quantita', 'cfg_prz_minimo_quantita', 'cfg_prz_valido_dal',
)
# Colonne aggiunte dalla migrazione 0036: le tornate precedenti girano quando non esistono ancora.
COLONNE_PROVENIENZA = (
    'cfg_prz_tipo_fonte_consigliato', 'cfg_prz_fonte_breve_consigliato', 'cfg_prz_costo_materiale_consigliato',
    'cfg_prz_ore_officina_consigliato', 'cfg_prz_ore_montaggio_consigliato', 'cfg_prz_composizione_consigliato',
)
TIPI_FONTE = ('listino_fornitore', 'internet', 'stima_ia')
# 'serramento_*' (Allegato P.17): profili dei serramenti, materiale al m² vero e ore di officina per il serramento intero.
COMPOSIZIONI = ('calcolata', 'stimata', 'serramento_calcolata', 'serramento_stimata')


class Stima(NamedTuple):
    importo: Decimal
    fonte: str
    tipo_fonte: str | None = None
    fonte_breve: str | None = None
    ore_officina: Decimal | None = None
    ore_montaggio: Decimal | None = None
    composizione: str | None = None

    def colonne(self) -> dict:
        """Valori di COLONNE_PROVENIENZA."""
        parti = componi(self.importo, self.ore_officina or Decimal(0), self.ore_montaggio or Decimal(0)) \
            if self.composizione else None
        return dict(zip(COLONNE_PROVENIENZA, (
            self.tipo_fonte, self.fonte_breve, parti['costo_materiale'] if parti else None,
            self.ore_officina if parti else None, self.ore_montaggio if parti else None,
            self.composizione if parti else None)))


@dataclass
class Esito:
    righe_aggiunte: int = 0
    invariati: list[str] = field(default_factory=list)
    non_trovati: list[str] = field(default_factory=list)


def _numero(testo: str | None) -> Decimal | None:
    testo = (testo or '').strip().replace(',', '.')
    return Decimal(testo).quantize(Decimal('0.01')) if testo else None


def _controlla(codice: str, s: Stima) -> None:
    """Dal 2027 ogni stima dichiara da dove viene e come è composta (Allegato P.13)."""
    if s.tipo_fonte not in TIPI_FONTE or not s.fonte_breve:
        raise ValueError(f"{codice}: servono tipo_fonte ({', '.join(TIPI_FONTE)}) e fonte_breve")
    if s.importo == 0:
        return
    if s.composizione not in COMPOSIZIONI or s.ore_officina is None or s.ore_montaggio is None:
        raise ValueError(f"{codice}: servono ore_officina, ore_montaggio e composizione ({', '.join(COMPOSIZIONI)})")
    if min(s.ore_officina, s.ore_montaggio) < 0 or componi(s.importo, s.ore_officina, s.ore_montaggio) is None:
        raise ValueError(f"{codice}: ore non valide o più care del prezzo")


def leggi_file(percorso: Path) -> dict[str, Stima]:
    """codice articolo → stima. Righe ripetute: vale l'ultima."""
    stime: dict[str, Stima] = {}
    with percorso.open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter=';'):
            codice = (r.get('codice_articolo') or '').strip()
            if not codice:
                continue
            importo = Decimal(r['importo'].strip().replace(',', '.'))
            fonte = (r.get('fonte') or '').strip()
            if importo < 0 or not fonte:
                raise ValueError(f"Stima non valida per {codice}: importo >= 0 e fonte obbligatoria")
            stime[codice] = Stima(
                importo.quantize(Decimal('0.01')), fonte, (r.get('tipo_fonte') or '').strip() or None,
                (r.get('fonte_breve') or '').strip() or None, _numero(r.get('ore_officina')),
                _numero(r.get('ore_montaggio')), (r.get('composizione') or '').strip() or None)
    return stime


def _ordine(r) -> tuple:
    return (r.cfg_prz_valido_dal or date.min, r.cfg_prz_creato_il or datetime.min.replace(tzinfo=UTC))


def _ha_provenienza(conn: Connection) -> bool:
    return conn.execute(sa.text(
        "SELECT 1 FROM information_schema.columns WHERE table_schema = :s AND table_name = 'prezzi' "
        "AND column_name = :c"), {'s': S, 'c': COLONNE_PROVENIENZA[0]}).scalar() is not None


def applica_stime(conn: Connection, stime: dict[str, Stima | tuple[Decimal, str]], valido_dal: date) -> Esito:
    """Aggiunge le righe con le nuove stime. Idempotente: una stima uguale non aggiunge nulla."""
    esito = Esito()
    listino = conn.execute(sa.text(f"SELECT cfg_lis_id FROM {S}.listini WHERE cfg_lis_codice = :c"),
                           {'c': LISTINO}).scalar()
    if listino is None or not stime:
        esito.non_trovati = sorted(stime)
        return esito
    codici = list(stime)
    con_provenienza = _ha_provenienza(conn)
    colonne = COLONNE + (COLONNE_PROVENIENZA if con_provenienza else ())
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
                                                           *colonne)), schema=S)
    # Ora esplicita (non now() della transazione): a parità di data la stima vince sulle righe inserite prima.
    adesso = datetime.now(UTC)
    nuove = []
    for r in in_vigore.values():
        if r.cfg_prz_tipo == 'tabella':
            continue
        codice = r.codice_variante if r.cfg_prz_cfg_val_id is not None else r.codice_voce
        s = Stima(*stime[codice])
        nuovi = {'cfg_prz_importo_consigliato': s.importo, 'cfg_prz_fonte_consigliato': s.fonte}
        if con_provenienza:
            nuovi |= s.colonne()
        trovati.add(codice)
        if all(getattr(r, c) == v for c, v in nuovi.items()):
            continue
        cambiati.add(codice)
        riga = {c: getattr(r, c) for c in colonne}
        riga.update(cfg_prz_id=uuid.uuid4(), cfg_prz_creato_il=adesso, cfg_prz_modificato_il=adesso,
                    cfg_prz_valido_dal=valido_dal, **nuovi)
        nuove.append(riga)
    if nuove:
        conn.execute(sa.insert(t_prezzi), nuove)
    esito.righe_aggiunte = len(nuove)
    esito.non_trovati = sorted(set(codici) - trovati)
    esito.invariati = sorted(trovati - cambiati)
    return esito


def applica_tornata(conn: Connection, mese: str, valido_dal: date) -> Esito:
    """Per le migrazioni mensili: applica il file `dati/stime/<mese>.csv` (es. "2027-01")."""
    stime = leggi_file(CARTELLA / f'{mese}.csv')
    if _ha_provenienza(conn):
        for codice, s in stime.items():
            _controlla(codice, s)
    return applica_stime(conn, stime, valido_dal)
