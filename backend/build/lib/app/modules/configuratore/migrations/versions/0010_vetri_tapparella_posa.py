"""vetri, tapparella e posa più semplici

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-14

Specifica 03 (Mattia, 14/12/2026). Solo aggiornamenti di stato e di valore predefinito, nessuna colonna toccata:
- l'opzione "Spessore vetro (mm)" (SPESSORE_VETRO) passa ad "archiviata" su tutti i prodotti, insieme alle
  regole che la usano (R5 limiti dello spessore, R9 triplo vetro sottile);
- il valore "Predisposizione avvolgibile" (AVVOLGIBILE) degli Accessori passa ad "archiviato", insieme alla
  regola R27 che lo chiedeva con la tapparella;
- il valore "Kit peso aggiuntivo" (KIT_PESO) degli Accessori passa ad "archiviato", insieme alla regola R3 che lo
  chiedeva sopra i 130 kg: il kit si considera compreso, il limite resta 180 kg (R4, fuori standard) e 150 kg con
  cerniere a scomparsa (R3B); dal messaggio di R4 si toglie "anche con il kit";
- l'opzione "Profilo estetico" (ESTETICA) passa ad "archiviata" su tutti i prodotti (senza prezzi né regole);
- la posa predefinita diventa "Fornitura, posa e rimozione" (POSA_RIMOZIONE); le altre scelte restano.
Le configurazioni già salvate restano come sono.
"""

import sqlalchemy as sa
from alembic import op

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None

S = 'configuratore'


def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text(
        f"UPDATE {S}.opzioni SET cfg_opz_stato = 'archiviata', cfg_opz_modificato_il = now() "
        f"WHERE cfg_opz_codice IN ('SPESSORE_VETRO', 'ESTETICA') AND cfg_opz_stato = 'attiva'"))
    conn.execute(sa.text(
        f"UPDATE {S}.valori SET cfg_val_stato = 'archiviato', cfg_val_modificato_il = now() "
        f"WHERE cfg_val_codice IN ('AVVOLGIBILE', 'KIT_PESO') AND cfg_val_stato = 'attivo' AND cfg_val_cfg_opz_id IN "
        f"(SELECT cfg_opz_id FROM {S}.opzioni WHERE cfg_opz_codice = 'ACCESSORI')"))
    conn.execute(sa.text(
        f"UPDATE {S}.regole SET cfg_reg_stato = 'archiviata', cfg_reg_modificato_il = now() "
        f"WHERE cfg_reg_stato = 'attiva' AND (jsonb_exists(cfg_reg_condizione, 'SPESSORE_VETRO') "
        f"OR cfg_reg_condizione::text LIKE '%AVVOLGIBILE%' OR cfg_reg_condizione::text LIKE '%KIT_PESO%')"))
    conn.execute(sa.text(
        f"UPDATE {S}.regole SET cfg_reg_messaggio = replace(cfg_reg_messaggio, ' anche con il kit', ''), "
        f"cfg_reg_modificato_il = now() WHERE cfg_reg_messaggio LIKE '%anche con il kit%'"))
    conn.execute(sa.text(
        f"UPDATE {S}.opzioni o SET cfg_opz_predefinito_cfg_val_id = v.cfg_val_id, cfg_opz_modificato_il = now() "
        f"FROM {S}.valori v WHERE o.cfg_opz_codice = 'POSA' AND v.cfg_val_cfg_opz_id = o.cfg_opz_id "
        f"AND v.cfg_val_codice = 'POSA_RIMOZIONE'"))


def downgrade() -> None:
    # Niente downgrade: le migrazioni non si annullano (CLAUDE.md).
    raise NotImplementedError("Le migrazioni non si annullano")
