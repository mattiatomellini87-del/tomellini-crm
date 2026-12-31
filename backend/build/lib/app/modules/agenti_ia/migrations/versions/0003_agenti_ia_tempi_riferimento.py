"""agenti_ia: tabella tempi_riferimento e tempi iniziali della finestra AluK C77K

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-06

Tempi approvati da Mattia il 06/12/2026 (specifica 03, Allegato B §3; specifica 08, decisione 17).
Ore-uomo per unità. Le correzioni sono righe a sé, con la loro unità.
Regola: le migrazioni possono solo AGGIUNGERE colonne, tabelle e indici.
"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

CATEGORIA = "Finestra AluK C77K"
F5 = "Guido Alberti 2025 (7 h officina per 2 ante, 4-5 h in officina organizzata)"
F6 = "Vanzo Serramenti 2026 (posa 4-6 h, rimozione 1-2 h)"
STIMA = "STIMA in proporzione"

# (descrizione, unità, ore officina, ore cantiere, riferimento)
TEMPI_C77K = [
    ("Fisso", "pz", 2.0, 2.0, STIMA),
    ("1 anta o vasistas", "pz", 3.5, 3.0, f"{F5}; {F6}; in proporzione"),
    ("2 ante", "pz", 5.0, 4.0, f"{F5}; {F6}"),
    ("3 ante", "pz", 6.5, 5.0, STIMA),
    ("4 ante", "pz", 8.0, 6.0, STIMA),
    ("Correzione: portafinestra", "pz", 0.5, 1.0, STIMA),
    ("Correzione: ogni m² oltre 2,5 m²", "m² oltre 2,5", 0.5, 0.0, STIMA),
    ("Correzione: rimozione del vecchio serramento", "pz", 0.0, 1.5, F6),
    ("Correzione: anta-ribalta", "anta", 0.5, 0.0, STIMA),
]


def upgrade() -> None:
    tabella = op.create_table(
        'tempi_riferimento',
        sa.Column('aia_tem_id', sa.Uuid(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('aia_tem_categoria', sa.Text(), nullable=False),
        sa.Column('aia_tem_descrizione', sa.Text(), nullable=False),
        sa.Column('aia_tem_unita', sa.Text(), nullable=False),
        sa.Column('aia_tem_ore_officina', sa.Numeric(10, 2), nullable=False),
        sa.Column('aia_tem_ore_cantiere', sa.Numeric(10, 2), nullable=False),
        sa.Column('aia_tem_fonte', sa.Text(), nullable=False),
        sa.Column('aia_tem_riferimento', sa.Text(), nullable=True),
        sa.Column('aia_tem_campioni', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('aia_tem_stato', sa.Text(), nullable=False, server_default='attivo'),
        sa.Column('aia_tem_creato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('aia_tem_modificato_il', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('aia_tem_creato_da', sa.Uuid(), nullable=True),
        sa.Column('aia_tem_modificato_da', sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint('aia_tem_id'),
        schema='agenti_ia',
    )
    op.create_index('ix_agenti_ia_tempi_riferimento_categoria', 'tempi_riferimento',
                    ['aia_tem_categoria', 'aia_tem_stato'], schema='agenti_ia')
    op.bulk_insert(tabella, [
        {
            'aia_tem_categoria': CATEGORIA,
            'aia_tem_descrizione': descrizione,
            'aia_tem_unita': unita,
            'aia_tem_ore_officina': officina,
            'aia_tem_ore_cantiere': cantiere,
            'aia_tem_fonte': 'ricerca_iniziale',
            'aia_tem_riferimento': f"Specifica 03, Allegato B §3 — {riferimento}",
            'aia_tem_campioni': 0,
            'aia_tem_stato': 'attivo',
        }
        for descrizione, unita, officina, cantiere, riferimento in TEMPI_C77K
    ])


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano: si aggiunge solo.")
