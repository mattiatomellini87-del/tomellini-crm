"""anagrafiche iniziale

Revision ID: 0001
Revises: 
Create Date: 2026-12-03

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

from alembic import op
import sqlalchemy as sa


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('soggetti',
    sa.Column('ana_sog_id', sa.Uuid(), nullable=False),
    sa.Column('ana_sog_tipo', sa.Text(), nullable=False),
    sa.Column('ana_sog_ruoli', sa.ARRAY(sa.Text()), nullable=False),
    sa.Column('ana_sog_ragione_sociale', sa.Text(), nullable=True),
    sa.Column('ana_sog_nome', sa.Text(), nullable=True),
    sa.Column('ana_sog_cognome', sa.Text(), nullable=True),
    sa.Column('ana_sog_partita_iva', sa.Text(), nullable=True),
    sa.Column('ana_sog_codice_fiscale', sa.Text(), nullable=True),
    sa.Column('ana_sog_codice_sdi', sa.Text(), nullable=True),
    sa.Column('ana_sog_pec', sa.Text(), nullable=True),
    sa.Column('ana_sog_age_age_id', sa.Uuid(), nullable=True),
    sa.Column('ana_sog_stato', sa.Text(), nullable=False),
    sa.Column('ana_sog_note', sa.Text(), nullable=True),
    sa.Column('ana_sog_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_sog_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_sog_creato_da', sa.Uuid(), nullable=True),
    sa.Column('ana_sog_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('ana_sog_id'),
    schema='anagrafiche'
    )
    op.create_index(op.f('ix_anagrafiche_soggetti_ana_sog_age_age_id'), 'soggetti', ['ana_sog_age_age_id'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_soggetti_ana_sog_codice_fiscale'), 'soggetti', ['ana_sog_codice_fiscale'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_soggetti_ana_sog_partita_iva'), 'soggetti', ['ana_sog_partita_iva'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_soggetti_ana_sog_pec'), 'soggetti', ['ana_sog_pec'], unique=False, schema='anagrafiche')
    op.create_table('indirizzi',
    sa.Column('ana_ind_id', sa.Uuid(), nullable=False),
    sa.Column('ana_ind_ana_sog_id', sa.Uuid(), nullable=False),
    sa.Column('ana_ind_tipo', sa.Text(), nullable=False),
    sa.Column('ana_ind_via', sa.Text(), nullable=True),
    sa.Column('ana_ind_cap', sa.Text(), nullable=True),
    sa.Column('ana_ind_comune', sa.Text(), nullable=True),
    sa.Column('ana_ind_provincia', sa.Text(), nullable=True),
    sa.Column('ana_ind_nazione', sa.Text(), nullable=True),
    sa.Column('ana_ind_lat', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('ana_ind_lng', sa.Numeric(precision=9, scale=6), nullable=True),
    sa.Column('ana_ind_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_ind_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_ind_creato_da', sa.Uuid(), nullable=True),
    sa.Column('ana_ind_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['ana_ind_ana_sog_id'], ['anagrafiche.soggetti.ana_sog_id'], ),
    sa.PrimaryKeyConstraint('ana_ind_id'),
    schema='anagrafiche'
    )
    op.create_index(op.f('ix_anagrafiche_indirizzi_ana_ind_ana_sog_id'), 'indirizzi', ['ana_ind_ana_sog_id'], unique=False, schema='anagrafiche')
    op.create_table('referenti',
    sa.Column('ana_ref_id', sa.Uuid(), nullable=False),
    sa.Column('ana_ref_ana_sog_id', sa.Uuid(), nullable=False),
    sa.Column('ana_ref_nome', sa.Text(), nullable=True),
    sa.Column('ana_ref_cognome', sa.Text(), nullable=True),
    sa.Column('ana_ref_ruolo', sa.Text(), nullable=True),
    sa.Column('ana_ref_note', sa.Text(), nullable=True),
    sa.Column('ana_ref_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_ref_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_ref_creato_da', sa.Uuid(), nullable=True),
    sa.Column('ana_ref_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['ana_ref_ana_sog_id'], ['anagrafiche.soggetti.ana_sog_id'], ),
    sa.PrimaryKeyConstraint('ana_ref_id'),
    schema='anagrafiche'
    )
    op.create_index(op.f('ix_anagrafiche_referenti_ana_ref_ana_sog_id'), 'referenti', ['ana_ref_ana_sog_id'], unique=False, schema='anagrafiche')
    op.create_table('contatti',
    sa.Column('ana_con_id', sa.Uuid(), nullable=False),
    sa.Column('ana_con_ana_sog_id', sa.Uuid(), nullable=True),
    sa.Column('ana_con_ana_ref_id', sa.Uuid(), nullable=True),
    sa.Column('ana_con_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('ana_con_canale', sa.Text(), nullable=False),
    sa.Column('ana_con_direzione', sa.Text(), nullable=True),
    sa.Column('ana_con_data_ora', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ana_con_oggetto', sa.Text(), nullable=True),
    sa.Column('ana_con_testo', sa.Text(), nullable=True),
    sa.Column('ana_con_durata_sec', sa.Integer(), nullable=True),
    sa.Column('ana_con_esito', sa.Text(), nullable=True),
    sa.Column('ana_con_id_esterno', sa.Text(), nullable=True),
    sa.Column('ana_con_mittente', sa.Text(), nullable=True),
    sa.Column('ana_con_cor_cal_id', sa.Uuid(), nullable=True),
    sa.Column('ana_con_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_con_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_con_creato_da', sa.Uuid(), nullable=True),
    sa.Column('ana_con_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['ana_con_ana_ref_id'], ['anagrafiche.referenti.ana_ref_id'], ),
    sa.ForeignKeyConstraint(['ana_con_ana_sog_id'], ['anagrafiche.soggetti.ana_sog_id'], ),
    sa.PrimaryKeyConstraint('ana_con_id'),
    schema='anagrafiche'
    )
    op.create_index(op.f('ix_anagrafiche_contatti_ana_con_cor_ute_id'), 'contatti', ['ana_con_cor_ute_id'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_contatti_ana_con_data_ora'), 'contatti', ['ana_con_data_ora'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_contatti_ana_con_mittente'), 'contatti', ['ana_con_mittente'], unique=False, schema='anagrafiche')
    op.create_index('ix_anagrafiche_contatti_soggetto_data_ora', 'contatti', ['ana_con_ana_sog_id', 'ana_con_data_ora'], unique=False, schema='anagrafiche')
    op.create_index('uq_anagrafiche_contatti_canale_id_esterno', 'contatti', ['ana_con_canale', 'ana_con_id_esterno'], unique=True, schema='anagrafiche')
    op.create_table('recapiti',
    sa.Column('ana_rec_id', sa.Uuid(), nullable=False),
    sa.Column('ana_rec_ana_sog_id', sa.Uuid(), nullable=False),
    sa.Column('ana_rec_ana_ref_id', sa.Uuid(), nullable=True),
    sa.Column('ana_rec_tipo', sa.Text(), nullable=False),
    sa.Column('ana_rec_valore', sa.Text(), nullable=False),
    sa.Column('ana_rec_whatsapp', sa.Boolean(), nullable=False),
    sa.Column('ana_rec_principale', sa.Boolean(), nullable=False),
    sa.Column('ana_rec_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_rec_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_rec_creato_da', sa.Uuid(), nullable=True),
    sa.Column('ana_rec_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['ana_rec_ana_ref_id'], ['anagrafiche.referenti.ana_ref_id'], ),
    sa.ForeignKeyConstraint(['ana_rec_ana_sog_id'], ['anagrafiche.soggetti.ana_sog_id'], ),
    sa.PrimaryKeyConstraint('ana_rec_id'),
    schema='anagrafiche'
    )
    op.create_index(op.f('ix_anagrafiche_recapiti_ana_rec_ana_ref_id'), 'recapiti', ['ana_rec_ana_ref_id'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_recapiti_ana_rec_ana_sog_id'), 'recapiti', ['ana_rec_ana_sog_id'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_recapiti_ana_rec_valore'), 'recapiti', ['ana_rec_valore'], unique=False, schema='anagrafiche')
    op.create_table('contatti_documenti',
    sa.Column('ana_cdo_id', sa.Uuid(), nullable=False),
    sa.Column('ana_cdo_ana_con_id', sa.Uuid(), nullable=False),
    sa.Column('ana_cdo_cor_doc_id', sa.Uuid(), nullable=False),
    sa.Column('ana_cdo_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_cdo_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ana_cdo_creato_da', sa.Uuid(), nullable=True),
    sa.Column('ana_cdo_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['ana_cdo_ana_con_id'], ['anagrafiche.contatti.ana_con_id'], ),
    sa.PrimaryKeyConstraint('ana_cdo_id'),
    schema='anagrafiche'
    )
    op.create_index(op.f('ix_anagrafiche_contatti_documenti_ana_cdo_ana_con_id'), 'contatti_documenti', ['ana_cdo_ana_con_id'], unique=False, schema='anagrafiche')
    op.create_index(op.f('ix_anagrafiche_contatti_documenti_ana_cdo_cor_doc_id'), 'contatti_documenti', ['ana_cdo_cor_doc_id'], unique=False, schema='anagrafiche')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
