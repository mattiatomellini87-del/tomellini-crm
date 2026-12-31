"""tapparelle: nome commerciale "Seraplastic"

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-09

Specifica 03, Allegato H (Mattia, 09/12/2026). Aggiorna solo nomi e testi dei valori della tapparella e il
testo di aiuto dell'opzione TAPPARELLA; i codici (SERA_ALLUMINIO, SERA_PVC) non cambiano.
Le configurazioni già salvate tengono il testo con cui sono state salvate.
"""

import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None

S = 'configuratore'

NOMI = {
    'SERA_ALLUMINIO': 'Seraplastic alluminio coibentato',
    'SERA_PVC': 'Seraplastic PVC',
}
AIUTO = "Tapparella Seraplastic con guide e rullo, colore come l'esterno della finestra."


def upgrade() -> None:
    conn = op.get_bind()
    opzioni = f"SELECT cfg_opz_id FROM {S}.opzioni WHERE cfg_opz_codice = 'TAPPARELLA'"
    for codice, nome in NOMI.items():
        conn.execute(
            sa.text(f"UPDATE {S}.valori SET cfg_val_nome = :nome WHERE cfg_val_codice = :codice "
                    f"AND cfg_val_cfg_opz_id IN ({opzioni})"),
            {'nome': nome, 'codice': codice},
        )
    conn.execute(sa.text(f"UPDATE {S}.opzioni SET cfg_opz_aiuto = :aiuto WHERE cfg_opz_codice = 'TAPPARELLA'"),
                 {'aiuto': AIUTO})


def downgrade() -> None:
    # Niente downgrade: le migrazioni non si annullano (CLAUDE.md).
    raise NotImplementedError("Le migrazioni non si annullano")
