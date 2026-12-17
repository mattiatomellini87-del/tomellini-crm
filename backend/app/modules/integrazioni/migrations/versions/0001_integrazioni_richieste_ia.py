"""integrazioni iniziale: richieste_ia

Revision ID: 0001
Revises:
Create Date: 2026-12-17

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('richieste_ia',
    sa.Column('int_ria_id', sa.Uuid(), nullable=False),
    sa.Column('int_ria_modulo_origine', sa.Text(), nullable=False),
    sa.Column('int_ria_riferimento_id', sa.Uuid(), nullable=True),
    sa.Column('int_ria_schema', sa.Text(), nullable=True),
    sa.Column('int_ria_tipo_dato', sa.Text(), nullable=False),
    sa.Column('int_ria_modello', sa.Text(), nullable=True),
    sa.Column('int_ria_token_entrata', sa.Integer(), nullable=True),
    sa.Column('int_ria_token_uscita', sa.Integer(), nullable=True),
    sa.Column('int_ria_costo_stimato', sa.Numeric(precision=10, scale=6), nullable=True),
    sa.Column('int_ria_durata_ms', sa.Integer(), nullable=True),
    sa.Column('int_ria_stato', sa.Text(), nullable=False),
    sa.Column('int_ria_tentativi', sa.Integer(), nullable=False),
    sa.Column('int_ria_errore', sa.Text(), nullable=True),
    sa.Column('int_ria_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('int_ria_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('int_ria_creato_da', sa.Uuid(), nullable=True),
    sa.Column('int_ria_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('int_ria_id'),
    schema='integrazioni'
    )
    op.create_index('ix_integrazioni_richieste_ia_creato_il', 'richieste_ia', ['int_ria_creato_il'], unique=False, schema='integrazioni')
    op.create_index('ix_integrazioni_richieste_ia_modulo', 'richieste_ia', ['int_ria_modulo_origine'], unique=False, schema='integrazioni')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
