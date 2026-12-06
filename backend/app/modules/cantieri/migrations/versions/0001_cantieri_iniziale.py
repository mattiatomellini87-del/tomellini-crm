"""cantieri iniziale

Revision ID: 0001
Revises: 
Create Date: 2026-12-05 21:50:17.927026

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('cantieri',
    sa.Column('can_can_id', sa.Uuid(), nullable=False),
    sa.Column('can_can_codice', sa.Text(), nullable=False),
    sa.Column('can_can_nome', sa.Text(), nullable=False),
    sa.Column('can_can_com_com_id', sa.Uuid(), nullable=False),
    sa.Column('can_can_ana_sog_id', sa.Uuid(), nullable=True),
    sa.Column('can_can_ana_ind_id', sa.Uuid(), nullable=True),
    sa.Column('can_can_via', sa.Text(), nullable=True),
    sa.Column('can_can_cap', sa.Text(), nullable=True),
    sa.Column('can_can_comune', sa.Text(), nullable=True),
    sa.Column('can_can_provincia', sa.Text(), nullable=True),
    sa.Column('can_can_nazione', sa.Text(), nullable=True),
    sa.Column('can_can_lat', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('can_can_lng', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('can_can_raggio_m', sa.Integer(), nullable=False),
    sa.Column('can_can_stato', sa.Text(), nullable=False),
    sa.Column('can_can_data_inizio_prevista', sa.Date(), nullable=True),
    sa.Column('can_can_data_fine_prevista', sa.Date(), nullable=True),
    sa.Column('can_can_aperto_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_can_chiuso_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_can_istruzioni_accesso', sa.Text(), nullable=True),
    sa.Column('can_can_note', sa.Text(), nullable=True),
    sa.Column('can_can_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_can_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_can_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_can_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('can_can_id'),
    sa.UniqueConstraint('can_can_codice'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_cantieri_can_can_stato'), 'cantieri', ['can_can_stato'], unique=False, schema='cantieri')
    op.create_index('ux_cantieri_cantieri_commessa', 'cantieri', ['can_can_com_com_id'], unique=True, schema='cantieri')
    op.create_table('squadre',
    sa.Column('can_squ_id', sa.Uuid(), nullable=False),
    sa.Column('can_squ_nome', sa.Text(), nullable=False),
    sa.Column('can_squ_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('can_squ_stato', sa.Text(), nullable=False),
    sa.Column('can_squ_note', sa.Text(), nullable=True),
    sa.Column('can_squ_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_squ_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_squ_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_squ_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('can_squ_id'),
    schema='cantieri'
    )
    op.create_table('diario',
    sa.Column('can_dia_id', sa.Uuid(), nullable=False),
    sa.Column('can_dia_can_can_id', sa.Uuid(), nullable=False),
    sa.Column('can_dia_cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('can_dia_data_ora', sa.DateTime(timezone=True), nullable=False),
    sa.Column('can_dia_tipo', sa.Text(), nullable=False),
    sa.Column('can_dia_fase', sa.Text(), nullable=True),
    sa.Column('can_dia_testo', sa.Text(), nullable=True),
    sa.Column('can_dia_sincronizzata_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_dia_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_dia_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_dia_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_dia_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_dia_can_can_id'], ['cantieri.cantieri.can_can_id'], ),
    sa.PrimaryKeyConstraint('can_dia_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_diario_can_dia_can_can_id'), 'diario', ['can_dia_can_can_id'], unique=False, schema='cantieri')
    op.create_table('pianificazioni',
    sa.Column('can_pia_id', sa.Uuid(), nullable=False),
    sa.Column('can_pia_can_can_id', sa.Uuid(), nullable=False),
    sa.Column('can_pia_can_squ_id', sa.Uuid(), nullable=True),
    sa.Column('can_pia_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('can_pia_dal', sa.Date(), nullable=False),
    sa.Column('can_pia_al', sa.Date(), nullable=False),
    sa.Column('can_pia_note', sa.Text(), nullable=True),
    sa.Column('can_pia_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_pia_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_pia_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_pia_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_pia_can_can_id'], ['cantieri.cantieri.can_can_id'], ),
    sa.ForeignKeyConstraint(['can_pia_can_squ_id'], ['cantieri.squadre.can_squ_id'], ),
    sa.PrimaryKeyConstraint('can_pia_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_pianificazioni_can_pia_can_can_id'), 'pianificazioni', ['can_pia_can_can_id'], unique=False, schema='cantieri')
    op.create_table('presenze',
    sa.Column('can_prs_id', sa.Uuid(), nullable=False),
    sa.Column('can_prs_can_can_id', sa.Uuid(), nullable=False),
    sa.Column('can_prs_cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('can_prs_registrata_da_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('can_prs_data', sa.Date(), nullable=False),
    sa.Column('can_prs_arrivo_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_prs_ore', sa.Numeric(precision=5, scale=2), nullable=True),
    sa.Column('can_prs_modo', sa.Text(), nullable=False),
    sa.Column('can_prs_distanza_m', sa.Integer(), nullable=True),
    sa.Column('can_prs_stato', sa.Text(), nullable=False),
    sa.Column('can_prs_note', sa.Text(), nullable=True),
    sa.Column('can_prs_sincronizzata_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_prs_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_prs_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_prs_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_prs_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_prs_can_can_id'], ['cantieri.cantieri.can_can_id'], ),
    sa.PrimaryKeyConstraint('can_prs_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_presenze_can_prs_can_can_id'), 'presenze', ['can_prs_can_can_id'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_presenze_can_prs_data'), 'presenze', ['can_prs_data'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_presenze_can_prs_stato'), 'presenze', ['can_prs_stato'], unique=False, schema='cantieri')
    op.create_index('ux_cantieri_presenze_persona_cantiere_giorno', 'presenze', ['can_prs_cor_ute_id', 'can_prs_can_can_id', 'can_prs_data'], unique=True, schema='cantieri')
    op.create_table('scontrini',
    sa.Column('can_sco_id', sa.Uuid(), nullable=False),
    sa.Column('can_sco_can_can_id', sa.Uuid(), nullable=False),
    sa.Column('can_sco_com_com_id', sa.Uuid(), nullable=False),
    sa.Column('can_sco_cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('can_sco_cor_doc_id', sa.Uuid(), nullable=False),
    sa.Column('can_sco_caricato_il', sa.DateTime(timezone=True), nullable=False),
    sa.Column('can_sco_stato', sa.Text(), nullable=False),
    sa.Column('can_sco_data', sa.Date(), nullable=True),
    sa.Column('can_sco_fornitore', sa.Text(), nullable=True),
    sa.Column('can_sco_fornitore_partita_iva', sa.Text(), nullable=True),
    sa.Column('can_sco_fornitore_ana_sog_id', sa.Uuid(), nullable=True),
    sa.Column('can_sco_numero', sa.Text(), nullable=True),
    sa.Column('can_sco_totale', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('can_sco_imponibile', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('can_sco_iva', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('can_sco_pagamento', sa.Text(), nullable=True),
    sa.Column('can_sco_descrizione', sa.Text(), nullable=True),
    sa.Column('can_sco_categoria', sa.Text(), nullable=True),
    sa.Column('can_sco_lettura', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('can_sco_lettura_affidabilita', sa.Text(), nullable=True),
    sa.Column('can_sco_letto_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_sco_esito_lettura', sa.Text(), nullable=True),
    sa.Column('can_sco_motivi_controllo', sa.ARRAY(sa.Text()), nullable=True),
    sa.Column('can_sco_confermato_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('can_sco_confermato_da_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('can_sco_note', sa.Text(), nullable=True),
    sa.Column('can_sco_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_sco_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_sco_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_sco_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_sco_can_can_id'], ['cantieri.cantieri.can_can_id'], ),
    sa.PrimaryKeyConstraint('can_sco_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_scontrini_can_sco_can_can_id'), 'scontrini', ['can_sco_can_can_id'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_scontrini_can_sco_com_com_id'), 'scontrini', ['can_sco_com_com_id'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_scontrini_can_sco_stato'), 'scontrini', ['can_sco_stato'], unique=False, schema='cantieri')
    op.create_index('ix_cantieri_scontrini_doppione', 'scontrini', ['can_sco_fornitore_partita_iva', 'can_sco_numero', 'can_sco_data'], unique=False, schema='cantieri')
    op.create_table('squadre_membri',
    sa.Column('can_sme_id', sa.Uuid(), nullable=False),
    sa.Column('can_sme_can_squ_id', sa.Uuid(), nullable=False),
    sa.Column('can_sme_cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('can_sme_dal', sa.Date(), nullable=False),
    sa.Column('can_sme_al', sa.Date(), nullable=True),
    sa.Column('can_sme_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_sme_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_sme_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_sme_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_sme_can_squ_id'], ['cantieri.squadre.can_squ_id'], ),
    sa.PrimaryKeyConstraint('can_sme_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_squadre_membri_can_sme_can_squ_id'), 'squadre_membri', ['can_sme_can_squ_id'], unique=False, schema='cantieri')
    op.create_index(op.f('ix_cantieri_squadre_membri_can_sme_cor_ute_id'), 'squadre_membri', ['can_sme_cor_ute_id'], unique=False, schema='cantieri')
    op.create_table('diario_documenti',
    sa.Column('can_ddo_id', sa.Uuid(), nullable=False),
    sa.Column('can_ddo_can_dia_id', sa.Uuid(), nullable=False),
    sa.Column('can_ddo_cor_doc_id', sa.Uuid(), nullable=False),
    sa.Column('can_ddo_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_ddo_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('can_ddo_creato_da', sa.Uuid(), nullable=True),
    sa.Column('can_ddo_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['can_ddo_can_dia_id'], ['cantieri.diario.can_dia_id'], ),
    sa.PrimaryKeyConstraint('can_ddo_id'),
    schema='cantieri'
    )
    op.create_index(op.f('ix_cantieri_diario_documenti_can_ddo_can_dia_id'), 'diario_documenti', ['can_ddo_can_dia_id'], unique=False, schema='cantieri')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
