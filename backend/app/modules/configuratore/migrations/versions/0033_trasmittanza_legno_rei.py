"""trasmittanza Uw: dati dei profili in legno lamellare e REI

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-19

Specifica 03, Allegato AA, punto "Dati aggiunti il 19/12/2026" (Mattia: "Dati ufficiali e di norma", poi "Ok procedi").
Solo dati: scrive valori.cfg_val_trasmittanza sulle varianti profilo che non hanno ancora dati, così i valori
inseriti a mano dall'Amministratore (Allegato AC.4) non si toccano.
- Legno lamellare 68x90: Uf dai valori tabellari della UNI EN ISO 10077-1 per telai in legno (tenero 1,9 a 60 mm e
  1,8 a 70 mm; duro 2,2 e 2,1), interpolati a 68 mm; larghezza 90 mm dalla sezione 68x90 del listino TOMELLINI NEW;
  ψ 0,08 (UNI EN ISO 10077-1, prospetto E.1: legno, vetro basso emissivo, distanziatore metallico).
- REI in alluminio a taglio termico: Uf 2,2 e ψ 0,05 dal manuale tecnico del produttore dei profili (prestazioni EN
  14351-1); larghezza 125 mm misurata in scala sul disegno di sezione dello stesso manuale.
"""

import json

import sqlalchemy as sa
from alembic import op

revision = '0033'
down_revision = '0032'
branch_labels = None
depends_on = None

S = 'configuratore'
GRUPPO_LEGNO = 'TOM_PROFI_LEGNO_NEW'
GRUPPO_REI = 'TOM_PROFILO_REI'

FONTE_LEGNO = ('UNI EN ISO 10077-1, valori tabellari telaio in legno {tipo} (68 mm, interpolato tra 60 e 70 mm); '
               'larghezza dalla sezione 68x90 del listino; ψ prospetto E.1')
FONTE_REI = ('Manuale tecnico del produttore dei profili REI (12/2026): Uf 2,2 e ψ 0,05; larghezza 125 mm misurata '
             'sul disegno di sezione')

LEGNO_TENERO = (
    'LAMELL ABETE', 'LA ABETE FISS', 'LA ABETE PORTE', 'LAM ABE CURVO', 'LAM ABET FIS CURVO', 'LAM ABET SCORR',
    'LAMELLARE  HEMLOCK', 'LAMELL HEM FISSO', 'LAMELL HEM PORTA ING', 'LAM HEM SCORREVOLI', 'LAM HEML CURVO',
)
LEGNO_DURO = ('LAMELL ROVERE',)
REI = ('EI 60 ALU', 'EI 60 PORT', 'EI 60 ALU - R4', 'EI 90 ALU - R3', 'EI 90 ALU FIS', 'EI 120 ALU -R2', 'EI 120 FIS')


def _dati(uf: float, mm: int, psi: float, fonte: str) -> dict:
    nodo = {'uf': uf, 'mm': mm}
    return {'telaio': nodo, 'centrale': nodo, 'fisso': nodo, 'traverso': nodo,
            'psi_doppio': psi, 'psi_triplo': psi, 'fonte': fonte}


def dati_profili() -> list[tuple[str, str, dict]]:
    """(gruppo, codice nel programma, dati dei nodi) di ogni profilo."""
    tenero = _dati(1.82, 90, 0.08, FONTE_LEGNO.format(tipo='tenero (abete, hemlock)'))
    duro = _dati(2.12, 90, 0.08, FONTE_LEGNO.format(tipo='duro (rovere)'))
    rei = _dati(2.2, 125, 0.05, FONTE_REI)
    return ([(GRUPPO_LEGNO, c, tenero) for c in LEGNO_TENERO] + [(GRUPPO_LEGNO, c, duro) for c in LEGNO_DURO]
            + [(GRUPPO_REI, c, rei) for c in REI])


def upgrade() -> None:
    conn = op.get_bind()
    aggiorna = sa.text(f"""
        UPDATE {S}.valori v SET cfg_val_trasmittanza = CAST(:dati AS jsonb)
        FROM {S}.opzioni o
        WHERE v.cfg_val_cfg_opz_id = o.cfg_opz_id AND o.cfg_opz_codice = :gruppo
          AND trim(v.cfg_val_codice_esterno) = trim(:codice)
          AND v.cfg_val_trasmittanza IS NULL
    """)
    for gruppo, codice, dati in dati_profili():
        conn.execute(aggiorna, {'dati': json.dumps(dati, ensure_ascii=False), 'gruppo': gruppo, 'codice': codice})


def downgrade() -> None:
    # Niente downgrade: le migrazioni non si annullano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
