"""configuratore iniziale: catalogo, regole, materiali, distinte, listini e configurazioni

Revision ID: 0001
Revises:
Create Date: 2026-12-07 09:48:43.174343

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('categorie',
    sa.Column('cfg_cat_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cat_padre_cfg_cat_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cat_codice', sa.Text(), nullable=False),
    sa.Column('cfg_cat_nome', sa.Text(), nullable=False),
    sa.Column('cfg_cat_ordine', sa.Integer(), nullable=False),
    sa.Column('cfg_cat_stato', sa.Text(), nullable=False),
    sa.Column('cfg_cat_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cat_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cat_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_cat_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_cat_padre_cfg_cat_id'], ['configuratore.categorie.cfg_cat_id'], ),
    sa.PrimaryKeyConstraint('cfg_cat_id'),
    sa.UniqueConstraint('cfg_cat_codice'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_categorie_cfg_cat_padre_cfg_cat_id'), 'categorie', ['cfg_cat_padre_cfg_cat_id'], unique=False, schema='configuratore')
    op.create_table('listini',
    sa.Column('cfg_lis_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_lis_codice', sa.Text(), nullable=False),
    sa.Column('cfg_lis_nome', sa.Text(), nullable=False),
    sa.Column('cfg_lis_valido_dal', sa.Date(), nullable=False),
    sa.Column('cfg_lis_valido_al', sa.Date(), nullable=True),
    sa.Column('cfg_lis_stato', sa.Text(), nullable=False),
    sa.Column('cfg_lis_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_lis_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_lis_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_lis_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('cfg_lis_id'),
    sa.UniqueConstraint('cfg_lis_codice'),
    schema='configuratore'
    )
    op.create_table('materiali',
    sa.Column('cfg_mat_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_mat_codice', sa.Text(), nullable=False),
    sa.Column('cfg_mat_descrizione', sa.Text(), nullable=False),
    sa.Column('cfg_mat_unita_misura', sa.Text(), nullable=False),
    sa.Column('cfg_mat_fornitore_ana_sog_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_mat_stato', sa.Text(), nullable=False),
    sa.Column('cfg_mat_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_mat_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_mat_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_mat_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('cfg_mat_id'),
    sa.UniqueConstraint('cfg_mat_codice'),
    schema='configuratore'
    )
    op.create_table('prezzi_materiali',
    sa.Column('cfg_pma_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_pma_cfg_mat_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_pma_prezzo_unitario', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('cfg_pma_valido_dal', sa.Date(), nullable=False),
    sa.Column('cfg_pma_valido_al', sa.Date(), nullable=True),
    sa.Column('cfg_pma_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_pma_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_pma_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_pma_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_pma_cfg_mat_id'], ['configuratore.materiali.cfg_mat_id'], ),
    sa.PrimaryKeyConstraint('cfg_pma_id'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_prezzi_materiali_cfg_pma_cfg_mat_id'), 'prezzi_materiali', ['cfg_pma_cfg_mat_id'], unique=False, schema='configuratore')
    op.create_table('prodotti',
    sa.Column('cfg_prd_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_prd_cfg_cat_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_prd_codice', sa.Text(), nullable=False),
    sa.Column('cfg_prd_nome', sa.Text(), nullable=False),
    sa.Column('cfg_prd_descrizione', sa.Text(), nullable=True),
    sa.Column('cfg_prd_materiale', sa.Text(), nullable=True),
    sa.Column('cfg_prd_sistema', sa.Text(), nullable=True),
    sa.Column('cfg_prd_unita_misura', sa.Text(), nullable=False),
    sa.Column('cfg_prd_larghezza_min_mm', sa.Integer(), nullable=True),
    sa.Column('cfg_prd_larghezza_max_mm', sa.Integer(), nullable=True),
    sa.Column('cfg_prd_altezza_min_mm', sa.Integer(), nullable=True),
    sa.Column('cfg_prd_altezza_max_mm', sa.Integer(), nullable=True),
    sa.Column('cfg_prd_peso_anta_max_kg', sa.Numeric(precision=8, scale=2), nullable=True),
    sa.Column('cfg_prd_cor_doc_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_prd_stato', sa.Text(), nullable=False),
    sa.Column('cfg_prd_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_prd_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_prd_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_prd_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_prd_cfg_cat_id'], ['configuratore.categorie.cfg_cat_id'], ),
    sa.PrimaryKeyConstraint('cfg_prd_id'),
    sa.UniqueConstraint('cfg_prd_codice'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_prodotti_cfg_prd_cfg_cat_id'), 'prodotti', ['cfg_prd_cfg_cat_id'], unique=False, schema='configuratore')
    op.create_table('configurazioni',
    sa.Column('cfg_cnf_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cnf_codice', sa.Text(), nullable=False),
    sa.Column('cfg_cnf_versione', sa.Integer(), nullable=False),
    sa.Column('cfg_cnf_precedente_cfg_cnf_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cnf_cfg_prd_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cnf_cfg_lis_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cnf_quantita', sa.Numeric(precision=12, scale=3), nullable=False),
    sa.Column('cfg_cnf_larghezza_mm', sa.Integer(), nullable=False),
    sa.Column('cfg_cnf_altezza_mm', sa.Integer(), nullable=False),
    sa.Column('cfg_cnf_descrizione', sa.Text(), nullable=False),
    sa.Column('cfg_cnf_unita_misura', sa.Text(), nullable=False),
    sa.Column('cfg_cnf_prezzo_unitario_listino', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cfg_cnf_prezzo_totale_listino', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cfg_cnf_costo_materia_prima', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cfg_cnf_ore_officina', sa.Numeric(precision=8, scale=2), nullable=True),
    sa.Column('cfg_cnf_ore_cantiere', sa.Numeric(precision=8, scale=2), nullable=True),
    sa.Column('cfg_cnf_costo_industriale', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cfg_cnf_prezzo_consigliato', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cfg_cnf_esito_tecnico', sa.Text(), nullable=False),
    sa.Column('cfg_cnf_validata_da_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cnf_validata_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cfg_cnf_nota_validazione', sa.Text(), nullable=True),
    sa.Column('cfg_cnf_alert', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cfg_cnf_aia_ese_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cnf_cor_doc_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cnf_stato', sa.Text(), nullable=False),
    sa.Column('cfg_cnf_in_uso_dal', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cfg_cnf_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cnf_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cnf_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_cnf_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_cnf_cfg_lis_id'], ['configuratore.listini.cfg_lis_id'], ),
    sa.ForeignKeyConstraint(['cfg_cnf_cfg_prd_id'], ['configuratore.prodotti.cfg_prd_id'], ),
    sa.ForeignKeyConstraint(['cfg_cnf_precedente_cfg_cnf_id'], ['configuratore.configurazioni.cfg_cnf_id'], ),
    sa.PrimaryKeyConstraint('cfg_cnf_id'),
    sa.UniqueConstraint('cfg_cnf_codice', 'cfg_cnf_versione'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_configurazioni_cfg_cnf_cfg_lis_id'), 'configurazioni', ['cfg_cnf_cfg_lis_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_cfg_cnf_cfg_prd_id'), 'configurazioni', ['cfg_cnf_cfg_prd_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_cfg_cnf_codice'), 'configurazioni', ['cfg_cnf_codice'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_cfg_cnf_precedente_cfg_cnf_id'), 'configurazioni', ['cfg_cnf_precedente_cfg_cnf_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_cfg_cnf_stato'), 'configurazioni', ['cfg_cnf_stato'], unique=False, schema='configuratore')
    op.create_table('distinte',
    sa.Column('cfg_dst_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_dst_cfg_prd_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_dst_cfg_mat_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_dst_formula_quantita', sa.Text(), nullable=False),
    sa.Column('cfg_dst_condizione', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('cfg_dst_ordine', sa.Integer(), nullable=False),
    sa.Column('cfg_dst_stato', sa.Text(), nullable=False),
    sa.Column('cfg_dst_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_dst_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_dst_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_dst_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_dst_cfg_mat_id'], ['configuratore.materiali.cfg_mat_id'], ),
    sa.ForeignKeyConstraint(['cfg_dst_cfg_prd_id'], ['configuratore.prodotti.cfg_prd_id'], ),
    sa.PrimaryKeyConstraint('cfg_dst_id'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_distinte_cfg_dst_cfg_mat_id'), 'distinte', ['cfg_dst_cfg_mat_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_distinte_cfg_dst_cfg_prd_id'), 'distinte', ['cfg_dst_cfg_prd_id'], unique=False, schema='configuratore')
    op.create_table('opzioni',
    sa.Column('cfg_opz_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_opz_cfg_prd_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_opz_codice', sa.Text(), nullable=False),
    sa.Column('cfg_opz_nome', sa.Text(), nullable=False),
    sa.Column('cfg_opz_tipo', sa.Text(), nullable=False),
    sa.Column('cfg_opz_obbligatoria', sa.Boolean(), nullable=False),
    sa.Column('cfg_opz_predefinito_cfg_val_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_opz_ordine', sa.Integer(), nullable=False),
    sa.Column('cfg_opz_stato', sa.Text(), nullable=False),
    sa.Column('cfg_opz_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_opz_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_opz_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_opz_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_opz_cfg_prd_id'], ['configuratore.prodotti.cfg_prd_id'], ),
    sa.PrimaryKeyConstraint('cfg_opz_id'),
    sa.UniqueConstraint('cfg_opz_cfg_prd_id', 'cfg_opz_codice'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_opzioni_cfg_opz_cfg_prd_id'), 'opzioni', ['cfg_opz_cfg_prd_id'], unique=False, schema='configuratore')
    op.create_table('regole',
    sa.Column('cfg_reg_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_reg_cfg_prd_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_reg_tipo', sa.Text(), nullable=False),
    sa.Column('cfg_reg_condizione', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cfg_reg_effetto', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cfg_reg_gravita', sa.Text(), nullable=False),
    sa.Column('cfg_reg_messaggio', sa.Text(), nullable=False),
    sa.Column('cfg_reg_stato', sa.Text(), nullable=False),
    sa.Column('cfg_reg_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_reg_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_reg_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_reg_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_reg_cfg_prd_id'], ['configuratore.prodotti.cfg_prd_id'], ),
    sa.PrimaryKeyConstraint('cfg_reg_id'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_regole_cfg_reg_cfg_prd_id'), 'regole', ['cfg_reg_cfg_prd_id'], unique=False, schema='configuratore')
    op.create_table('configurazioni_distinte',
    sa.Column('cfg_cdi_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cdi_cfg_cnf_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cdi_cfg_mat_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cdi_codice', sa.Text(), nullable=True),
    sa.Column('cfg_cdi_descrizione', sa.Text(), nullable=False),
    sa.Column('cfg_cdi_quantita', sa.Numeric(precision=12, scale=3), nullable=False),
    sa.Column('cfg_cdi_unita_misura', sa.Text(), nullable=True),
    sa.Column('cfg_cdi_prezzo_unitario', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cfg_cdi_totale', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('cfg_cdi_origine', sa.Text(), nullable=False),
    sa.Column('cfg_cdi_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cdi_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cdi_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_cdi_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_cdi_cfg_cnf_id'], ['configuratore.configurazioni.cfg_cnf_id'], ),
    sa.ForeignKeyConstraint(['cfg_cdi_cfg_mat_id'], ['configuratore.materiali.cfg_mat_id'], ),
    sa.PrimaryKeyConstraint('cfg_cdi_id'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_configurazioni_distinte_cfg_cdi_cfg_cnf_id'), 'configurazioni_distinte', ['cfg_cdi_cfg_cnf_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_distinte_cfg_cdi_cfg_mat_id'), 'configurazioni_distinte', ['cfg_cdi_cfg_mat_id'], unique=False, schema='configuratore')
    op.create_table('valori',
    sa.Column('cfg_val_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_val_cfg_opz_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_val_codice', sa.Text(), nullable=False),
    sa.Column('cfg_val_nome', sa.Text(), nullable=False),
    sa.Column('cfg_val_cor_doc_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_val_ordine', sa.Integer(), nullable=False),
    sa.Column('cfg_val_stato', sa.Text(), nullable=False),
    sa.Column('cfg_val_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_val_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_val_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_val_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_val_cfg_opz_id'], ['configuratore.opzioni.cfg_opz_id'], ),
    sa.PrimaryKeyConstraint('cfg_val_id'),
    sa.UniqueConstraint('cfg_val_cfg_opz_id', 'cfg_val_codice'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_valori_cfg_val_cfg_opz_id'), 'valori', ['cfg_val_cfg_opz_id'], unique=False, schema='configuratore')
    op.create_table('configurazioni_righe',
    sa.Column('cfg_cri_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cri_cfg_cnf_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cri_cfg_opz_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_cri_cfg_val_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_cri_valore_libero', sa.Text(), nullable=True),
    sa.Column('cfg_cri_opzione_nome', sa.Text(), nullable=False),
    sa.Column('cfg_cri_valore_nome', sa.Text(), nullable=False),
    sa.Column('cfg_cri_prezzo', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('cfg_cri_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cri_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_cri_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_cri_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_cri_cfg_cnf_id'], ['configuratore.configurazioni.cfg_cnf_id'], ),
    sa.ForeignKeyConstraint(['cfg_cri_cfg_opz_id'], ['configuratore.opzioni.cfg_opz_id'], ),
    sa.ForeignKeyConstraint(['cfg_cri_cfg_val_id'], ['configuratore.valori.cfg_val_id'], ),
    sa.PrimaryKeyConstraint('cfg_cri_id'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_configurazioni_righe_cfg_cri_cfg_cnf_id'), 'configurazioni_righe', ['cfg_cri_cfg_cnf_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_righe_cfg_cri_cfg_opz_id'), 'configurazioni_righe', ['cfg_cri_cfg_opz_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_configurazioni_righe_cfg_cri_cfg_val_id'), 'configurazioni_righe', ['cfg_cri_cfg_val_id'], unique=False, schema='configuratore')
    op.create_table('prezzi',
    sa.Column('cfg_prz_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_prz_cfg_lis_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_prz_cfg_prd_id', sa.Uuid(), nullable=False),
    sa.Column('cfg_prz_cfg_val_id', sa.Uuid(), nullable=True),
    sa.Column('cfg_prz_tipo', sa.Text(), nullable=False),
    sa.Column('cfg_prz_importo', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('cfg_prz_larghezza_fino_mm', sa.Integer(), nullable=True),
    sa.Column('cfg_prz_altezza_fino_mm', sa.Integer(), nullable=True),
    sa.Column('cfg_prz_minimo_mq', sa.Numeric(precision=8, scale=3), nullable=True),
    sa.Column('cfg_prz_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_prz_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cfg_prz_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cfg_prz_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cfg_prz_cfg_lis_id'], ['configuratore.listini.cfg_lis_id'], ),
    sa.ForeignKeyConstraint(['cfg_prz_cfg_prd_id'], ['configuratore.prodotti.cfg_prd_id'], ),
    sa.ForeignKeyConstraint(['cfg_prz_cfg_val_id'], ['configuratore.valori.cfg_val_id'], ),
    sa.PrimaryKeyConstraint('cfg_prz_id'),
    schema='configuratore'
    )
    op.create_index(op.f('ix_configuratore_prezzi_cfg_prz_cfg_lis_id'), 'prezzi', ['cfg_prz_cfg_lis_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_prezzi_cfg_prz_cfg_prd_id'), 'prezzi', ['cfg_prz_cfg_prd_id'], unique=False, schema='configuratore')
    op.create_index(op.f('ix_configuratore_prezzi_cfg_prz_cfg_val_id'), 'prezzi', ['cfg_prz_cfg_val_id'], unique=False, schema='configuratore')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
