"""Crea il primo amministratore (da usare una volta sola, dopo le migrazioni).

Uso (dalla cartella backend/):
    CRM_ADMIN_PASSWORD='...' python -m app.core.crea_amministratore email@azienda.it Nome Cognome

La password si passa con una variabile d'ambiente, così non resta nella cronologia dei comandi.
"""

import os
import sys

from app.core.db import nuova_sessione
from app.core.schemas import NuovoUtente, Ruolo
from app.core.service import crea_utente


def main() -> None:
    if len(sys.argv) < 2 or not os.environ.get("CRM_ADMIN_PASSWORD"):
        print(__doc__)
        sys.exit(1)
    email = sys.argv[1]
    nome = sys.argv[2] if len(sys.argv) > 2 else ""
    cognome = sys.argv[3] if len(sys.argv) > 3 else ""
    sessione = nuova_sessione()
    try:
        utente = crea_utente(
            sessione,
            NuovoUtente(
                email=email,
                password=os.environ["CRM_ADMIN_PASSWORD"],
                nome=nome,
                cognome=cognome,
                ruolo=Ruolo.AMMINISTRATORE,
            ),
        )
        sessione.commit()
        print(f"Amministratore creato: {utente.email}")
    finally:
        sessione.close()


if __name__ == "__main__":
    main()
