"""schede tecniche dei materiali (PDF) e voci del listino a cui valgono

Revision ID: 0040
Revises: 0039
Create Date: 2026-12-31

Specifica 03, Allegato AF (approvato da Mattia il 31/12/2026). Due tabelle nuove, nessuna colonna esistente toccata.
"""

import sqlalchemy as sa
from alembic import op

revision = '0040'
down_revision = '0039'
branch_labels = None
depends_on = None

S = 'configuratore'


def _standard(prefisso: str) -> list[sa.Column]:
    return [
        sa.Column(f'{prefisso}_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column(f'{prefisso}_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column(f'{prefisso}_creato_da', sa.Uuid(), nullable=True),
        sa.Column(f'{prefisso}_modificato_da', sa.Uuid(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        'schede_tecniche',
        sa.Column('cfg_sch_id', sa.Uuid(), nullable=False),
        sa.Column('cfg_sch_titolo', sa.Text(), nullable=False),
        sa.Column('cfg_sch_cor_doc_id', sa.Uuid(), nullable=False),
        sa.Column('cfg_sch_pagine', sa.Integer(), nullable=False),
        sa.Column('cfg_sch_stato', sa.Text(), nullable=False),
        *_standard('cfg_sch'),
        sa.PrimaryKeyConstraint('cfg_sch_id'),
        schema=S,
    )
    op.create_table(
        'schede_tecniche_voci',
        sa.Column('cfg_svo_id', sa.Uuid(), nullable=False),
        sa.Column('cfg_svo_cfg_sch_id', sa.Uuid(), nullable=True),
        sa.Column('cfg_svo_gruppo', sa.Text(), nullable=False),
        sa.Column('cfg_svo_codice_esterno', sa.Text(), nullable=False),
        sa.Column('cfg_svo_stato', sa.Text(), nullable=False),
        *_standard('cfg_svo'),
        sa.ForeignKeyConstraint(['cfg_svo_cfg_sch_id'], [f'{S}.schede_tecniche.cfg_sch_id']),
        sa.PrimaryKeyConstraint('cfg_svo_id'),
        schema=S,
    )
    op.create_index(op.f('ix_configuratore_schede_tecniche_voci_cfg_svo_cfg_sch_id'), 'schede_tecniche_voci',
                    ['cfg_svo_cfg_sch_id'], unique=False, schema=S)
    op.create_index('ix_schede_tecniche_voci_attiva', 'schede_tecniche_voci', ['cfg_svo_gruppo', 'cfg_svo_codice_esterno'],
                    unique=True, schema=S, postgresql_where=sa.text("cfg_svo_stato = 'attivo'"))


def downgrade() -> None:
    # Niente downgrade: le tabelle non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
