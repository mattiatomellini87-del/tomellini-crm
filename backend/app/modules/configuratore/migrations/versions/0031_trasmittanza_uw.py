"""trasmittanza termica Uw: nodi dei profili, Ug dei vetri, Uw della configurazione

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-18

Specifica 03, Allegato AA (approvato da Mattia il 18/12/2026: "Ok"). Solo aggiunte:
- valori.cfg_val_trasmittanza (JSONB): nodi della variante profilo (Uf e larghezza in mm di telaio, centrale,
  fisso e traverso), ψ della canalina per vetro doppio e triplo, fonte dei dati;
- valori.cfg_val_ug (Numeric 4,2): Ug del vetro in W/m²K;
- configurazioni.cfg_cnf_uw (Numeric 4,2): Uw calcolata al salvataggio.
Dati:
- profili C77K: catalogo tecnico AluK C77K v2.B, pagine 1.37-1.43 (Uf secondo EN ISO 10077-2, ψ della pagina 1.37);
- altri profili: tabella Articoli_Trasmittanza del programma preventivi (listino TOMELLINI NEW), stessa larghezza
  e Uf per tutti i nodi; il programma non ha la ψ, quindi si usa il valore predefinito della UNI EN ISO 10077-1
  per distanziatore metallico e vetro basso emissivo (telaio metallico a taglio termico 0,11; PVC 0,08);
- vetri: Ug del listino TOMELLINI NEW (campo trasmittanza del vetro).
Solo le varianti con lo stesso codice del programma (cfg_val_codice_esterno) nei gruppi profili e vetri.
"""

import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0031'
down_revision = '0030'
branch_labels = None
depends_on = None

S = 'configuratore'
GRUPPI_PROFILI = ('TOM_PROFILI_NEW', 'TOM_PROFILI_PVC_NEW', 'TOM_PROFILI_ACCIAIO')
GRUPPO_VETRI = 'TOM_VETRI'

ALUK_C77K = {
    'telaio': {'uf': 1.38, 'mm': 95},     # U28002 - U28120
    'centrale': {'uf': 1.38, 'mm': 152},  # U28120 - U28502 - U28120
    'fisso': {'uf': 1.29, 'mm': 53},      # U28002
    'traverso': {'uf': 1.37, 'mm': 82},   # U28601
    'psi_doppio': 0.035, 'psi_triplo': 0.031,
    'fonte': 'AluK C77K catalogo tecnico v2.B, pag. 1.37-1.43 (EN ISO 10077-2)',
}
PSI_METALLO = 0.11
PSI_PVC = 0.08
FONTE_LST = 'Programma preventivi Tomellini (Articoli_Trasmittanza); ψ predefinita UNI EN ISO 10077-1'

# codice nel programma: (larghezza nodo mm, Uf, ψ)
PROFILI_LST = {
    'C77K CS TEST': (79, 1.3, PSI_METALLO),
    'C77K CS VOLTO': (79, 1.3, PSI_METALLO),
    'C77K-CS FISSO': (79, 1.4, PSI_METALLO),
    'D77 TEST': (143, 1.3, PSI_METALLO),
    'D77 CURVO': (143, 1.3, PSI_METALLO),
    'C67K INFINEO FISS': (77, 1.7, PSI_METALLO),
    'C67K INFINE POR FINE': (77, 1.7, PSI_METALLO),
    'SC140': (117, 1.7, PSI_METALLO),
    'SL50 TEST FACCIATE': (50, 1.4, PSI_METALLO),
    'SG50': (50, 1.4, PSI_METALLO),
    'IKONA RC3': (73, 1.5, PSI_METALLO),
    'IKONA RC3 FIS': (73, 1.5, PSI_METALLO),
    'IKONA RC3 PORTE': (220, 1.7, PSI_METALLO),
    'SECCO OS2 65 ZINCATO': (47, 1.4, PSI_METALLO),
    'SECCO OS2 65 ZIN FIS': (47, 1.4, PSI_METALLO),
    'SECCO OS2 65 ZIN VOL': (47, 1.4, PSI_METALLO),
    'SECCO SA FREDDO FIN': (47, 1.4, PSI_METALLO),
    'VEKA MOTION 82': (92, 1.3, PSI_PVC),
}
PROFILI_ALUK = ('C77K TEST', 'C77K VOLTO PORTE E F', 'C77K FISSO TEST', 'C77K  FISSI VOLTO')

UG_VETRI = {
    '44STOPSO-CAM-33': 1.0, 'VETRO 33 C 33 ANTIRU': 1.0, 'VETRO 33 C 33 CURVO': 1.0, 'VETRO 33 C 33 EXCHIA': 1.0,
    'VETRO 33 C 33 FUME': 1.0, 'VETRO 33 C 33 SELETT': 1.0, 'VETRO 33 NOR CC TEST': 1.0, 'VETRO 33 NORM ACIDAT': 1.0,
    'VETRO 33 VEN MAN 33': 1.0, 'VETRO 33 VEN MOT 33': 1.0, 'VETRO 33-C-4-C-33': 0.6, 'VETRO 33C4C33 VOLTO': 0.6,
    'VETRO 44 4 33 SEL': 0.6, 'VETRO 44 C 16 44': 1.0, 'VETRO 44 C 33 SELETT': 1.0, 'VETRO 44 C 33 TEST': 1.0,
    'VETRO 44 C 55 SEL': 1.0, 'VETRO 44-C-4-C-44': 0.7, 'VETRO 55-C-33': 1.0, 'VETRO 55-C-44 ST ACU': 1.0,
    'VETRO 55-C-55': 1.0, 'VETRO 64 C 16 55 SEL': 1.0, 'VETRO 64 C 44 SILENC': 1.0, 'VETRO 66 C 6 C 66': 0.6,
    'VETRO 66 C16 66': 1.0, 'VETRO 88 C16 64 EXTR': 1.0, 'VETRO 88-C-44': 1.0, 'VETRO88-C-44 CAL': 1.0,
}


def _dati_lst(mm: int, uf: float, psi: float) -> dict:
    nodo = {'uf': uf, 'mm': mm}
    return {'telaio': nodo, 'centrale': nodo, 'fisso': nodo, 'traverso': nodo,
            'psi_doppio': psi, 'psi_triplo': psi, 'fonte': FONTE_LST}


def upgrade() -> None:
    op.add_column('valori', sa.Column('cfg_val_trasmittanza', JSONB()), schema=S)
    op.add_column('valori', sa.Column('cfg_val_ug', sa.Numeric(4, 2)), schema=S)
    op.add_column('configurazioni', sa.Column('cfg_cnf_uw', sa.Numeric(4, 2)), schema=S)

    conn = op.get_bind()
    profili = {codice: ALUK_C77K for codice in PROFILI_ALUK}
    profili |= {codice: _dati_lst(*v) for codice, v in PROFILI_LST.items()}
    aggiorna_profilo = sa.text(f"""
        UPDATE {S}.valori v SET cfg_val_trasmittanza = CAST(:dati AS jsonb)
        FROM {S}.opzioni o
        WHERE v.cfg_val_cfg_opz_id = o.cfg_opz_id AND o.cfg_opz_codice IN :gruppi
          AND trim(v.cfg_val_codice_esterno) = :codice
    """).bindparams(sa.bindparam('gruppi', expanding=True))
    for codice, dati in profili.items():
        conn.execute(aggiorna_profilo, {'dati': json.dumps(dati), 'gruppi': list(GRUPPI_PROFILI), 'codice': codice})

    aggiorna_vetro = sa.text(f"""
        UPDATE {S}.valori v SET cfg_val_ug = :ug
        FROM {S}.opzioni o
        WHERE v.cfg_val_cfg_opz_id = o.cfg_opz_id AND o.cfg_opz_codice = :gruppo
          AND trim(v.cfg_val_codice_esterno) = :codice
    """)
    for codice, ug in UG_VETRI.items():
        conn.execute(aggiorna_vetro, {'ug': ug, 'gruppo': GRUPPO_VETRI, 'codice': codice})


def downgrade() -> None:
    # Niente downgrade: le colonne non si cancellano (CLAUDE.md, sezione 5-bis).
    raise NotImplementedError("Le migrazioni non si annullano")
