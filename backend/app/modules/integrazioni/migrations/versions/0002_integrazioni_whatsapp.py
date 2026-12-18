"""integrazioni: ricezioni e invii (WhatsApp)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-18

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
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
    op.create_table('ricezioni',
    sa.Column('int_ric_id', sa.Uuid(), nullable=False),
    sa.Column('int_ric_canale', sa.Text(), nullable=False),
    sa.Column('int_ric_tipo', sa.Text(), nullable=False),
    sa.Column('int_ric_id_esterno', sa.Text(), nullable=False),
    sa.Column('int_ric_ricevuto_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('int_ric_dati', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('int_ric_stato', sa.Text(), nullable=False),
    sa.Column('int_ric_tentativi', sa.Integer(), nullable=False),
    sa.Column('int_ric_prossimo_tentativo_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('int_ric_errore', sa.Text(), nullable=True),
    sa.Column('int_ric_ana_con_id', sa.Uuid(), nullable=True),
    *_standard('int_ric'),
    sa.PrimaryKeyConstraint('int_ric_id'),
    schema='integrazioni'
    )
    op.create_index('ux_integrazioni_ricezioni_id_esterno', 'ricezioni', ['int_ric_canale', 'int_ric_tipo', 'int_ric_id_esterno'], unique=True, schema='integrazioni')
    op.create_index('ix_integrazioni_ricezioni_coda', 'ricezioni', ['int_ric_stato', 'int_ric_prossimo_tentativo_il'], unique=False, schema='integrazioni')

    op.create_table('invii',
    sa.Column('int_inv_id', sa.Uuid(), nullable=False),
    sa.Column('int_inv_canale', sa.Text(), nullable=False),
    sa.Column('int_inv_destinatario', sa.Text(), nullable=False),
    sa.Column('int_inv_oggetto', sa.Text(), nullable=True),
    sa.Column('int_inv_testo', sa.Text(), nullable=True),
    sa.Column('int_inv_modello', sa.Text(), nullable=True),
    sa.Column('int_inv_modello_parametri', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('int_inv_allegati_cor_doc_id', postgresql.ARRAY(sa.Uuid()), nullable=True),
    sa.Column('int_inv_modulo_origine', sa.Text(), nullable=False),
    sa.Column('int_inv_riferimento_id', sa.Uuid(), nullable=True),
    sa.Column('int_inv_chiave_idempotenza', sa.Text(), nullable=False),
    sa.Column('int_inv_stato', sa.Text(), nullable=False),
    sa.Column('int_inv_tentativi', sa.Integer(), nullable=False),
    sa.Column('int_inv_prossimo_tentativo_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('int_inv_errore', sa.Text(), nullable=True),
    sa.Column('int_inv_id_esterno', sa.Text(), nullable=True),
    sa.Column('int_inv_inviato_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('int_inv_ana_con_id', sa.Uuid(), nullable=True),
    *_standard('int_inv'),
    sa.PrimaryKeyConstraint('int_inv_id'),
    schema='integrazioni'
    )
    op.create_index('ux_integrazioni_invii_chiave_idempotenza', 'invii', ['int_inv_chiave_idempotenza'], unique=True, schema='integrazioni')
    op.create_index('ix_integrazioni_invii_id_esterno', 'invii', ['int_inv_id_esterno'], unique=False, schema='integrazioni')
    op.create_index('ix_integrazioni_invii_coda', 'invii', ['int_inv_stato', 'int_inv_prossimo_tentativo_il'], unique=False, schema='integrazioni')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
