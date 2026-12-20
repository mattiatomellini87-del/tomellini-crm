"""voci Bandalux "NON USARE" archiviate

Revision ID: 0035
Revises: 0034
Create Date: 2026-12-20

Specifica 03, Allegato P.1 (Mattia, 20/12/2026: "Ok archivia"). Le voci BANDALUX 0 % e BANDALUX 10 % del listino
TOMELLINI NEW sono segnate "NON USARE" e non hanno prezzo. Solo dati: si ARCHIVIANO come articoli e come varianti
del gruppo Tende. Nulla si cancella: articoli, valori e prezzi restano nel database e le configurazioni salvate
si aprono come prima.
"""

import sqlalchemy as sa
from alembic import op

revision = '0035'
down_revision = '0034'
branch_labels = None
depends_on = None

CODICI = ['BANDALUX 0 %', 'BANDALUX 10 %']


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE configuratore.prodotti SET cfg_prd_stato = 'archiviato', cfg_prd_modificato_il = now()
        WHERE cfg_prd_stato <> 'archiviato' AND cfg_prd_codice_esterno = ANY(:codici)
    """), {'codici': CODICI})
    conn.execute(sa.text("""
        UPDATE configuratore.valori SET cfg_val_stato = 'archiviato', cfg_val_modificato_il = now()
        WHERE cfg_val_stato <> 'archiviato' AND cfg_val_codice_esterno = ANY(:codici)
    """), {'codici': CODICI})


def downgrade() -> None:
    raise NotImplementedError("Le migrazioni non si annullano")
