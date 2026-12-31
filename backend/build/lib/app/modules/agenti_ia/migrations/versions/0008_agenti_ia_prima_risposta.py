"""agenti_ia: impostazioni e percorsi della Prima risposta ai clienti privati (specifica 08, §4.6)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-31

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def _standard(p: str) -> list:
    return [
        sa.Column(f'{p}_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column(f'{p}_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column(f'{p}_creato_da', sa.Uuid(), nullable=True),
        sa.Column(f'{p}_modificato_da', sa.Uuid(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        'impostazioni',
        sa.Column('aia_imp_id', sa.Uuid(), nullable=False),
        sa.Column('aia_imp_prima_risposta_attiva', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        *_standard('aia_imp'),
        sa.PrimaryKeyConstraint('aia_imp_id'),
        schema='agenti_ia',
    )
    op.create_table(
        'percorsi',
        sa.Column('aia_per_id', sa.Uuid(), nullable=False),
        sa.Column('aia_per_numero', sa.Text(), nullable=False),
        sa.Column('aia_per_ana_sog_id', sa.Uuid(), nullable=True),
        sa.Column('aia_per_passo', sa.Text(), nullable=False),
        sa.Column('aia_per_motivo', sa.Text(), nullable=True),
        sa.Column('aia_per_lavoro', sa.Text(), nullable=True),
        sa.Column('aia_per_riassunto', sa.Text(), nullable=True),
        sa.Column('aia_per_messaggi', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('aia_per_ultimo_ana_con_id', sa.Uuid(), nullable=True),
        sa.Column('aia_per_prossimo_controllo_il', sa.DateTime(timezone=True), nullable=True),
        sa.Column('aia_per_tentativi', sa.Integer(), nullable=False),
        sa.Column('aia_per_bozza_stato', sa.Text(), nullable=True),
        sa.Column('aia_per_bozza_errore', sa.Text(), nullable=True),
        sa.Column('aia_per_pre_pre_id', sa.Uuid(), nullable=True),
        *_standard('aia_per'),
        sa.PrimaryKeyConstraint('aia_per_id'),
        schema='agenti_ia',
    )
    op.create_index('uq_agenti_ia_percorsi_numero', 'percorsi', ['aia_per_numero'], unique=True, schema='agenti_ia')
    op.create_index(
        'ix_agenti_ia_percorsi_prossimo_controllo', 'percorsi', ['aia_per_prossimo_controllo_il'], unique=False,
        schema='agenti_ia',
    )


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
