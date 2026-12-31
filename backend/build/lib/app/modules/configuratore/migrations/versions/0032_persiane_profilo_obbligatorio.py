"""profilo obbligatorio sulle persiane vendute da sole

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-18

Specifica 03, Allegato AB (Mattia, 18/12/2026: "ok procedi" sulla proposta, profilo obbligatorio = sì).
Le persiane del gruppo Persiane (TOM_PERSIANE_NEW) valgono quasi tutte 0 €/m²: il prezzo sta nel "Profilo per
persiane", che nelle persiane vendute da sole non era obbligatorio. Come per i serramenti (Allegato P.11, migrazione
0029) si aggiunge una regola che blocca: il profilo va scelto. La tinta è già obbligatoria.
Solo inserimenti nella tabella regole, id deterministici (uuid5). Nessuna colonna.
"""

import uuid

import sqlalchemy as sa
from alembic import op

revision = '0032'
down_revision = '0031'
branch_labels = None
depends_on = None

S = 'configuratore'
SPAZIO = uuid.UUID('2f0c7a51-6c1e-4b2a-9d3f-70a1c5e00032')
PERSIANE = 'TOM_PERSIANE_NEW'
PROFILO = 'TOM_PROFILO_PERSIAN'


def upgrade() -> None:
    conn = op.get_bind()
    prodotti = conn.execute(sa.text(f"""
        SELECT p.cfg_prd_id FROM {S}.prodotti p
        JOIN {S}.categorie c ON c.cfg_cat_id = p.cfg_prd_cfg_cat_id
        WHERE c.cfg_cat_codice = :cat AND upper(p.cfg_prd_nome) LIKE '%PERSIAN%'
          AND EXISTS (SELECT 1 FROM {S}.opzioni o WHERE o.cfg_opz_cfg_prd_id = p.cfg_prd_id
                      AND o.cfg_opz_codice = :prof AND o.cfg_opz_stato <> 'archiviata')
        ORDER BY p.cfg_prd_id
    """), {'cat': PERSIANE, 'prof': PROFILO}).scalars().all()
    if not prodotti:
        return
    righe = [dict(
        cfg_reg_id=uuid.uuid5(SPAZIO, f'regola/{prd}/profilo'), cfg_reg_cfg_prd_id=prd, cfg_reg_tipo='obbligo',
        cfg_reg_condizione={}, cfg_reg_effetto={'obbligatorie': [PROFILO]},
        cfg_reg_gravita='blocca', cfg_reg_stato='attiva',
        cfg_reg_messaggio='Scegli il profilo della persiana',
    ) for prd in prodotti]
    colonne = list(righe[0])
    t = sa.table('regole', *(sa.column(c, sa.JSON) if c in ('cfg_reg_condizione', 'cfg_reg_effetto')
                             else sa.column(c) for c in colonne), schema=S)
    conn.execute(sa.insert(t), righe)


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
