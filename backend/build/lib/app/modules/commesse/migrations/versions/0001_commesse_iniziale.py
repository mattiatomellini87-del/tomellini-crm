"""commesse iniziale: commesse, mancanze, costi, ricavi, documenti, impostazioni

Revision ID: 0001
Revises:
Create Date: 2026-12-05

Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import uuid

import sqlalchemy as sa
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

S = 'commesse'
IMPORTO = sa.Numeric(precision=12, scale=2)
PERCENTUALE = sa.Numeric(precision=5, scale=2)


def _standard(p: str) -> list:
    return [
        sa.Column(f'{p}_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column(f'{p}_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column(f'{p}_creato_da', sa.Uuid(), nullable=True),
        sa.Column(f'{p}_modificato_da', sa.Uuid(), nullable=True),
    ]


def _riferimento_commessa(p: str) -> sa.Column:
    return sa.Column(f'{p}_com_com_id', sa.Uuid(), sa.ForeignKey('commesse.commesse.com_com_id'), nullable=False)


def upgrade() -> None:
    op.create_table('commesse',
    sa.Column('com_com_id', sa.Uuid(), nullable=False),
    sa.Column('com_com_numero', sa.Text(), nullable=False),
    sa.Column('com_com_titolo', sa.Text(), nullable=False),
    sa.Column('com_com_ana_sog_id', sa.Uuid(), nullable=False),
    sa.Column('com_com_ana_ind_id', sa.Uuid(), nullable=True),
    sa.Column('com_com_pre_pre_id', sa.Uuid(), nullable=False),
    sa.Column('com_com_pre_ver_id', sa.Uuid(), nullable=True),
    sa.Column('com_com_metodo_accettazione', sa.Text(), nullable=True),
    sa.Column('com_com_responsabile_cor_ute_id', sa.Uuid(), nullable=True),
    sa.Column('com_com_stato', sa.Text(), nullable=False),
    sa.Column('com_com_data_accettazione', sa.Date(), nullable=False),
    sa.Column('com_com_data_chiusura', sa.Date(), nullable=True),
    sa.Column('com_com_importo_contratto', IMPORTO, nullable=False),
    sa.Column('com_com_tariffa_officina', IMPORTO, nullable=True),
    sa.Column('com_com_tariffa_cantiere', IMPORTO, nullable=True),
    sa.Column('com_com_perc_costi_generali', PERCENTUALE, nullable=True),
    sa.Column('com_com_perc_utile_target', PERCENTUALE, nullable=True),
    sa.Column('com_com_note', sa.Text(), nullable=True),
    *_standard('com_com'),
    sa.PrimaryKeyConstraint('com_com_id'),
    sa.UniqueConstraint('com_com_numero'),
    sa.UniqueConstraint('com_com_pre_pre_id'),
    schema=S
    )
    op.create_index('ix_commesse_commesse_com_com_ana_sog_id', 'commesse', ['com_com_ana_sog_id'], unique=False, schema=S)
    op.create_index('ix_commesse_commesse_com_com_stato', 'commesse', ['com_com_stato'], unique=False, schema=S)

    op.create_table('mancanze',
    sa.Column('com_man_id', sa.Uuid(), nullable=False),
    _riferimento_commessa('com_man'),
    sa.Column('com_man_descrizione', sa.Text(), nullable=False),
    sa.Column('com_man_ana_con_id', sa.Uuid(), nullable=True),
    sa.Column('com_man_stato', sa.Text(), nullable=False),
    sa.Column('com_man_fatta_il', sa.Date(), nullable=True),
    *_standard('com_man'),
    sa.PrimaryKeyConstraint('com_man_id'),
    schema=S
    )
    op.create_index('ix_commesse_mancanze_com_man_com_com_id', 'mancanze', ['com_man_com_com_id'], unique=False, schema=S)

    op.create_table('costi',
    sa.Column('com_cos_id', sa.Uuid(), nullable=False),
    _riferimento_commessa('com_cos'),
    sa.Column('com_cos_categoria', sa.Text(), nullable=False),
    sa.Column('com_cos_descrizione', sa.Text(), nullable=True),
    sa.Column('com_cos_data', sa.Date(), nullable=False),
    sa.Column('com_cos_quantita', sa.Numeric(precision=12, scale=3), nullable=True),
    sa.Column('com_cos_unita', sa.Text(), nullable=True),
    sa.Column('com_cos_prezzo_unitario', IMPORTO, nullable=True),
    sa.Column('com_cos_importo', IMPORTO, nullable=False),
    sa.Column('com_cos_fonte_prezzo', sa.Text(), nullable=False),
    sa.Column('com_cos_riferimento_prezzo', sa.Text(), nullable=True),
    sa.Column('com_cos_ana_con_id', sa.Uuid(), nullable=True),
    sa.Column('com_cos_fornitore_ana_sog_id', sa.Uuid(), nullable=True),
    sa.Column('com_cos_cor_doc_id', sa.Uuid(), nullable=True),
    sa.Column('com_cos_fonte', sa.Text(), nullable=False),
    sa.Column('com_cos_id_esterno', sa.Text(), nullable=True),
    sa.Column('com_cos_stato', sa.Text(), nullable=False),
    *_standard('com_cos'),
    sa.PrimaryKeyConstraint('com_cos_id'),
    schema=S
    )
    op.create_index('ix_commesse_costi_com_cos_com_com_id', 'costi', ['com_cos_com_com_id'], unique=False, schema=S)
    op.create_index('ux_commesse_costi_id_esterno', 'costi', ['com_cos_id_esterno'], unique=True, schema=S,
                    postgresql_where=sa.text('com_cos_id_esterno IS NOT NULL'))

    op.create_table('ricavi',
    sa.Column('com_ric_id', sa.Uuid(), nullable=False),
    _riferimento_commessa('com_ric'),
    sa.Column('com_ric_tipo', sa.Text(), nullable=False),
    sa.Column('com_ric_descrizione', sa.Text(), nullable=True),
    sa.Column('com_ric_data', sa.Date(), nullable=False),
    sa.Column('com_ric_importo', IMPORTO, nullable=False),
    sa.Column('com_ric_pre_pre_id', sa.Uuid(), nullable=True),
    sa.Column('com_ric_stato', sa.Text(), nullable=False),
    *_standard('com_ric'),
    sa.PrimaryKeyConstraint('com_ric_id'),
    sa.UniqueConstraint('com_ric_pre_pre_id'),
    schema=S
    )
    op.create_index('ix_commesse_ricavi_com_ric_com_com_id', 'ricavi', ['com_ric_com_com_id'], unique=False, schema=S)

    op.create_table('documenti',
    sa.Column('com_doc_id', sa.Uuid(), nullable=False),
    _riferimento_commessa('com_doc'),
    sa.Column('com_doc_cor_doc_id', sa.Uuid(), nullable=False),
    sa.Column('com_doc_categoria', sa.Text(), nullable=False),
    *_standard('com_doc'),
    sa.PrimaryKeyConstraint('com_doc_id'),
    schema=S
    )
    op.create_index('ix_commesse_documenti_com_doc_com_com_id', 'documenti', ['com_doc_com_com_id'], unique=False, schema=S)

    impostazioni = op.create_table('impostazioni',
    sa.Column('com_imp_id', sa.Uuid(), nullable=False),
    sa.Column('com_imp_tariffa_officina', IMPORTO, nullable=False),
    sa.Column('com_imp_tariffa_cantiere', IMPORTO, nullable=False),
    sa.Column('com_imp_perc_costi_generali', PERCENTUALE, nullable=False),
    sa.Column('com_imp_perc_utile_target', PERCENTUALE, nullable=False),
    *_standard('com_imp'),
    sa.PrimaryKeyConstraint('com_imp_id'),
    schema=S
    )
    # Valori iniziali decisi da Mattia il 04/12/2026 (specifica 05, sezione 9).
    op.bulk_insert(impostazioni, [{
        'com_imp_id': uuid.uuid4(),
        'com_imp_tariffa_officina': 35,
        'com_imp_tariffa_cantiere': 35,
        'com_imp_perc_costi_generali': 10,
        'com_imp_perc_utile_target': 20,
    }])


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
