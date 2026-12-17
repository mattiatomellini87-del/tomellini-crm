"""Eventi del modulo Integrazioni (PUBBLICO).

Integrazioni non pubblica eventi propri: quelli che manda sono del Core (specifica 07, §7).
All'avvio (l'app importa events.py) registra nel Core le proprie implementazioni:
- core.anteprima_documenti: pagine di PDF come immagini (sempre, non serve nessuna chiave);
- core.modello_ia: Claude di Anthropic, solo se su Railway c'è la variabile INT_IA_CHIAVE.
"""

import os

from app.core import service as core
from app.modules.integrazioni.pdf import AnteprimaPdf

core.registra_anteprima_documenti(AnteprimaPdf())

if os.environ.get("INT_IA_CHIAVE"):
    from app.modules.integrazioni.modello_ia import ModelloClaude

    core.registra_modello_ia(ModelloClaude.da_ambiente())
