"""giorno di montaggio dopo "Lavoro pronto"

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-31

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    for nome, tipo in (
        ('can_can_posa_pronta_il', sa.DateTime(timezone=True)),
        ('can_can_posa_giorni_proposti', postgresql.JSONB(astext_type=sa.Text())),
        ('can_can_posa_chiesta_il', sa.DateTime(timezone=True)),
        ('can_can_posa_promemoria_il', sa.DateTime(timezone=True)),
        ('can_can_posa_risposta', sa.Text()),
        ('can_can_posa_risposta_il', sa.DateTime(timezone=True)),
        ('can_can_posa_confermata_il', sa.DateTime(timezone=True)),
        ('can_can_posa_can_pia_id', sa.Uuid()),
    ):
        op.add_column('cantieri', sa.Column(nome, tipo, nullable=True), schema='cantieri')
    op.create_index('ix_cantieri_cantieri_posa_pronta', 'cantieri', ['can_can_posa_pronta_il'], unique=False, schema='cantieri')


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni si possono solo aggiungere (CLAUDE.md, 5-bis)")
