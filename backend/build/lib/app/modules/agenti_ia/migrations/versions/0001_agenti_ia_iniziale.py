"""agenti_ia iniziale: esecuzioni, modifiche, duplicati

Revision ID: 0001
Revises:
Create Date: 2026-12-04

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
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
    op.create_table('esecuzioni',
    sa.Column('aia_ese_id', sa.Uuid(), nullable=False),
    sa.Column('aia_ese_agente', sa.Text(), nullable=False),
    sa.Column('aia_ese_modulo', sa.Text(), nullable=False),
    sa.Column('aia_ese_riferimento_id', sa.Uuid(), nullable=False),
    sa.Column('aia_ese_cor_eve_id', sa.Uuid(), nullable=True),
    sa.Column('aia_ese_stato', sa.Text(), nullable=False),
    sa.Column('aia_ese_esito', sa.Text(), nullable=True),
    sa.Column('aia_ese_ingresso', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('aia_ese_uscita', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('aia_ese_log', sa.Text(), nullable=True),
    sa.Column('aia_ese_modello', sa.Text(), nullable=True),
    sa.Column('aia_ese_costo', sa.Numeric(precision=10, scale=4), nullable=True),
    sa.Column('aia_ese_durata_ms', sa.Integer(), nullable=True),
    sa.Column('aia_ese_errore', sa.Text(), nullable=True),
    *_standard('aia_ese'),
    sa.PrimaryKeyConstraint('aia_ese_id'),
    schema='agenti_ia'
    )
    op.create_index('ix_agenti_ia_esecuzioni_aia_ese_agente', 'esecuzioni', ['aia_ese_agente'], unique=False, schema='agenti_ia')
    op.create_index('ix_agenti_ia_esecuzioni_riferimento', 'esecuzioni', ['aia_ese_modulo', 'aia_ese_riferimento_id'], unique=False, schema='agenti_ia')

    op.create_table('modifiche',
    sa.Column('aia_mod_id', sa.Uuid(), nullable=False),
    sa.Column('aia_mod_aia_ese_id', sa.Uuid(), nullable=False),
    sa.Column('aia_mod_campo', sa.Text(), nullable=False),
    sa.Column('aia_mod_valore_prima', sa.Text(), nullable=True),
    sa.Column('aia_mod_valore_nuovo', sa.Text(), nullable=True),
    sa.Column('aia_mod_fonte', sa.Text(), nullable=False),
    sa.Column('aia_mod_certezza', sa.Integer(), nullable=True),
    sa.Column('aia_mod_stato', sa.Text(), nullable=False),
    sa.Column('aia_mod_deciso_da', sa.Uuid(), nullable=True),
    sa.Column('aia_mod_deciso_il', sa.DateTime(timezone=True), nullable=True),
    *_standard('aia_mod'),
    sa.ForeignKeyConstraint(['aia_mod_aia_ese_id'], ['agenti_ia.esecuzioni.aia_ese_id']),
    sa.PrimaryKeyConstraint('aia_mod_id'),
    schema='agenti_ia'
    )
    op.create_index('ix_agenti_ia_modifiche_aia_mod_aia_ese_id', 'modifiche', ['aia_mod_aia_ese_id'], unique=False, schema='agenti_ia')
    op.create_index('ix_agenti_ia_modifiche_aia_mod_stato', 'modifiche', ['aia_mod_stato'], unique=False, schema='agenti_ia')

    op.create_table('duplicati',
    sa.Column('aia_dup_id', sa.Uuid(), nullable=False),
    sa.Column('aia_dup_aia_ese_id', sa.Uuid(), nullable=False),
    sa.Column('aia_dup_riferimento_id', sa.Uuid(), nullable=False),
    sa.Column('aia_dup_simile_riferimento_id', sa.Uuid(), nullable=False),
    sa.Column('aia_dup_motivo', sa.Text(), nullable=True),
    sa.Column('aia_dup_punteggio', sa.Integer(), nullable=False),
    sa.Column('aia_dup_certo', sa.Boolean(), nullable=False),
    sa.Column('aia_dup_stato', sa.Text(), nullable=False),
    sa.Column('aia_dup_deciso_da', sa.Uuid(), nullable=True),
    *_standard('aia_dup'),
    sa.ForeignKeyConstraint(['aia_dup_aia_ese_id'], ['agenti_ia.esecuzioni.aia_ese_id']),
    sa.PrimaryKeyConstraint('aia_dup_id'),
    schema='agenti_ia'
    )
    op.create_index('ix_agenti_ia_duplicati_aia_dup_aia_ese_id', 'duplicati', ['aia_dup_aia_ese_id'], unique=False, schema='agenti_ia')
    op.create_index('ix_agenti_ia_duplicati_aia_dup_riferimento_id', 'duplicati', ['aia_dup_riferimento_id'], unique=False, schema='agenti_ia')
    op.create_index('ix_agenti_ia_duplicati_aia_dup_stato', 'duplicati', ['aia_dup_stato'], unique=False, schema='agenti_ia')


def downgrade() -> None:
    # Niente downgrade: tabelle e colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
