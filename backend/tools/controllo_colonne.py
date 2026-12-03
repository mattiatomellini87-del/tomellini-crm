"""Controllo delle regole sulle colonne (CLAUDE.md, sezione 5-bis). Usato dalla CI.

Fallisce se:
- una tabella non è nel registro dei codici di CLAUDE.md;
- una colonna non rispetta il formato <mod>_<tab>_<nome> con il prefisso della sua tabella;
- un nome di colonna è ripetuto nel database (in qualsiasi schema);
- una migrazione contiene DROP COLUMN, RENAME COLUMN, ALTER COLUMN ... TYPE, o cancella/rinomina tabelle.

Escluse: le tabelle `alembic_version` di Alembic (una per schema), che non sono dati del CRM.

Uso (dalla cartella backend/): python tools/controllo_colonne.py
"""

import importlib
import re
import sys
from pathlib import Path

from sqlalchemy.orm import DeclarativeBase

CARTELLA_BACKEND = Path(__file__).resolve().parent.parent
RADICE = CARTELLA_BACKEND.parent
sys.path.insert(0, str(CARTELLA_BACKEND))

FORMATO_COLONNA = re.compile(r"^[a-z]{3}_[a-z]{3}_[a-z0-9]+(_[a-z0-9]+)*$")
RIGA_REGISTRO = re.compile(r"^\|\s*([a-z_]+\.[a-z_]+)\s*\|\s*`([a-z]{3})`\s*\|\s*`([a-z]{3}_[a-z]{3}_)`\s*\|")

OPERAZIONI_VIETATE = [
    (re.compile(r"\bop\.drop_column\b|\bbatch_op\.drop_column\b"), "drop_column"),
    (re.compile(r"\bop\.drop_table\b"), "drop_table"),
    (re.compile(r"\bop\.rename_table\b"), "rename_table"),
    (re.compile(r"\bnew_column_name\s*="), "rinomina di colonna (new_column_name)"),
    (re.compile(r"\btype_\s*="), "cambio di tipo (type_)"),
    (re.compile(r"DROP\s+COLUMN", re.I), "DROP COLUMN"),
    (re.compile(r"RENAME\s+COLUMN", re.I), "RENAME COLUMN"),
    (re.compile(r"ALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE", re.I), "ALTER COLUMN ... TYPE"),
    (re.compile(r"DROP\s+TABLE", re.I), "DROP TABLE"),
]


def leggi_registro() -> dict[str, str]:
    registro = {}
    for riga in (RADICE / "CLAUDE.md").read_text(encoding="utf-8").splitlines():
        trovato = RIGA_REGISTRO.match(riga.strip())
        if trovato:
            registro[trovato.group(1)] = trovato.group(3)
    if not registro:
        raise SystemExit("Registro dei codici delle tabelle non trovato in CLAUDE.md")
    return registro


def moduli_con_modelli() -> list[str]:
    nomi = []
    if (CARTELLA_BACKEND / "app" / "core" / "models.py").exists():
        nomi.append("app.core.models")
    for cartella in sorted((CARTELLA_BACKEND / "app" / "modules").iterdir()):
        if (cartella / "models.py").exists():
            nomi.append(f"app.modules.{cartella.name}.models")
    return nomi


def tabelle():
    trovate = {}
    for nome in moduli_con_modelli():
        modulo = importlib.import_module(nome)
        for valore in vars(modulo).values():
            if isinstance(valore, type) and issubclass(valore, DeclarativeBase) and valore is not DeclarativeBase:
                for tabella in valore.metadata.tables.values():
                    trovate[tabella.fullname] = tabella
    return trovate.values()


def cartelle_migrazioni() -> list[Path]:
    cartelle = [CARTELLA_BACKEND / "app" / "core" / "migrations" / "versions"]
    cartelle += sorted((CARTELLA_BACKEND / "app" / "modules").glob("*/migrations/versions"))
    return [c for c in cartelle if c.exists()]


def controlla() -> list[str]:
    errori = []
    registro = leggi_registro()
    visti: dict[str, str] = {}

    for tabella in tabelle():
        nome = tabella.fullname
        prefisso = registro.get(nome)
        if prefisso is None:
            errori.append(f"Tabella {nome} non presente nel registro di CLAUDE.md")
        for colonna in tabella.columns:
            if not FORMATO_COLONNA.match(colonna.name):
                errori.append(f"{nome}.{colonna.name}: formato non valido (<mod>_<tab>_<nome>)")
            elif prefisso and not colonna.name.startswith(prefisso):
                errori.append(f"{nome}.{colonna.name}: deve iniziare con {prefisso}")
            if colonna.name in visti:
                errori.append(f"Colonna {colonna.name} ripetuta in {visti[colonna.name]} e {nome}")
            else:
                visti[colonna.name] = nome

    for cartella in cartelle_migrazioni():
        for file in sorted(cartella.glob("*.py")):
            testo = file.read_text(encoding="utf-8")
            # Si controlla solo upgrade(): downgrade() non si usa mai.
            testo = testo.split("def downgrade", 1)[0]
            for schema, descrizione in OPERAZIONI_VIETATE:
                if schema.search(testo):
                    percorso = file.relative_to(RADICE)
                    errori.append(f"{percorso}: operazione vietata in una migrazione: {descrizione}")
    return errori


if __name__ == "__main__":
    errori = controlla()
    if errori:
        print("Controllo colonne NON superato:")
        for e in errori:
            print(f"  - {e}")
        sys.exit(1)
    print("Controllo colonne superato.")
