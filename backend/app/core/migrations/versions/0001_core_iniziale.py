"""core iniziale

Revision ID: 0001
Revises: 
Create Date: 2026-12-03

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
    op.create_table('audit',
    sa.Column('cor_aud_id', sa.Uuid(), nullable=False),
    sa.Column('cor_aud_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('cor_aud_modulo', sa.Text(), nullable=False),
    sa.Column('cor_aud_tabella', sa.Text(), nullable=False),
    sa.Column('cor_aud_record_id', sa.Uuid(), nullable=False),
    sa.Column('cor_aud_azione', sa.Text(), nullable=False),
    sa.Column('cor_aud_prima', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('cor_aud_dopo', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('cor_aud_data_ora', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_aud_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_aud_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_aud_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cor_aud_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('cor_aud_id'),
    schema='core'
    )
    op.create_index(op.f('ix_core_audit_cor_aud_record_id'), 'audit', ['cor_aud_record_id'], unique=False, schema='core')
    op.create_table('documenti',
    sa.Column('cor_doc_id', sa.Uuid(), nullable=False),
    sa.Column('cor_doc_nome_originale', sa.Text(), nullable=False),
    sa.Column('cor_doc_estensione', sa.Text(), nullable=False),
    sa.Column('cor_doc_mime', sa.Text(), nullable=False),
    sa.Column('cor_doc_dimensione', sa.BigInteger(), nullable=False),
    sa.Column('cor_doc_sha256', sa.Text(), nullable=False),
    sa.Column('cor_doc_percorso', sa.Text(), nullable=False),
    sa.Column('cor_doc_modulo', sa.Text(), nullable=False),
    sa.Column('cor_doc_riferimento_id', sa.Uuid(), nullable=True),
    sa.Column('cor_doc_origine_cor_doc_id', sa.Uuid(), nullable=True),
    sa.Column('cor_doc_stato_conversione', sa.Text(), nullable=False),
    sa.Column('cor_doc_stato', sa.Text(), nullable=False),
    sa.Column('cor_doc_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_doc_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_doc_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cor_doc_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cor_doc_origine_cor_doc_id'], ['core.documenti.cor_doc_id'], ),
    sa.PrimaryKeyConstraint('cor_doc_id'),
    schema='core'
    )
    op.create_index(op.f('ix_core_documenti_cor_doc_origine_cor_doc_id'), 'documenti', ['cor_doc_origine_cor_doc_id'], unique=False, schema='core')
    op.create_index(op.f('ix_core_documenti_cor_doc_riferimento_id'), 'documenti', ['cor_doc_riferimento_id'], unique=False, schema='core')
    op.create_table('eventi',
    sa.Column('cor_eve_id', sa.Uuid(), nullable=False),
    sa.Column('cor_eve_nome', sa.Text(), nullable=False),
    sa.Column('cor_eve_dati', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cor_eve_data_ora', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_eve_stato', sa.Text(), nullable=False),
    sa.Column('cor_eve_tentativi', sa.Integer(), nullable=False),
    sa.Column('cor_eve_errore', sa.Text(), nullable=True),
    sa.Column('cor_eve_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_eve_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_eve_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cor_eve_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('cor_eve_id'),
    schema='core'
    )
    op.create_index(op.f('ix_core_eventi_cor_eve_nome'), 'eventi', ['cor_eve_nome'], unique=False, schema='core')
    op.create_index(op.f('ix_core_eventi_cor_eve_stato'), 'eventi', ['cor_eve_stato'], unique=False, schema='core')
    op.create_table('utenti',
    sa.Column('cor_ute_id', sa.Uuid(), nullable=False),
    sa.Column('cor_ute_email', sa.Text(), nullable=False),
    sa.Column('cor_ute_password_hash', sa.Text(), nullable=False),
    sa.Column('cor_ute_nome', sa.Text(), nullable=False),
    sa.Column('cor_ute_cognome', sa.Text(), nullable=False),
    sa.Column('cor_ute_ruolo', sa.Text(), nullable=False),
    sa.Column('cor_ute_telefono', sa.Text(), nullable=True),
    sa.Column('cor_ute_attivo', sa.Boolean(), nullable=False),
    sa.Column('cor_ute_ultimo_accesso', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cor_ute_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_ute_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_ute_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cor_ute_modificato_da', sa.Uuid(), nullable=True),
    sa.PrimaryKeyConstraint('cor_ute_id'),
    sa.UniqueConstraint('cor_ute_email'),
    schema='core'
    )
    op.create_table('calendario',
    sa.Column('cor_cal_id', sa.Uuid(), nullable=False),
    sa.Column('cor_cal_titolo', sa.Text(), nullable=False),
    sa.Column('cor_cal_inizio', sa.DateTime(timezone=True), nullable=False),
    sa.Column('cor_cal_fine', sa.DateTime(timezone=True), nullable=False),
    sa.Column('cor_cal_luogo', sa.Text(), nullable=True),
    sa.Column('cor_cal_descrizione', sa.Text(), nullable=True),
    sa.Column('cor_cal_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('cor_cal_partecipanti', sa.ARRAY(sa.Uuid()), nullable=False),
    sa.Column('cor_cal_modulo', sa.Text(), nullable=True),
    sa.Column('cor_cal_riferimento_id', sa.Uuid(), nullable=True),
    sa.Column('cor_cal_stato', sa.Text(), nullable=False),
    sa.Column('cor_cal_origine', sa.Text(), nullable=False),
    sa.Column('cor_cal_id_esterno', sa.Text(), nullable=True),
    sa.Column('cor_cal_sincronizzato_il', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cor_cal_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_cal_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('cor_cal_creato_da', sa.Uuid(), nullable=True),
    sa.Column('cor_cal_modificato_da', sa.Uuid(), nullable=True),
    sa.ForeignKeyConstraint(['cor_cal_cor_ute_id'], ['core.utenti.cor_ute_id'], ),
    sa.PrimaryKeyConstraint('cor_cal_id'),
    sa.UniqueConstraint('cor_cal_id_esterno'),
    schema='core'
    )
    op.create_index(op.f('ix_core_calendario_cor_cal_riferimento_id'), 'calendario', ['cor_cal_riferimento_id'], unique=False, schema='core')


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
