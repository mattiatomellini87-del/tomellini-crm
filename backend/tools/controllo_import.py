"""Controllo dei confini tra moduli con import-linter (CLAUDE.md, sezione 4). Usato dalla CI.

Le regole sono scritte qui sotto; il file di configurazione di import-linter viene generato
solo per i moduli che esistono già (import-linter non accetta moduli inesistenti).

Fallisce se:
- il Core importa un modulo di business;
- un modulo importa un modulo che non è tra le sue dipendenze ammesse;
- un modulo importa da un altro modulo qualcosa che non sia service, schemas o events;
- un modulo importa le parti private del Core (models, repository, autenticazione).

Uso (dalla cartella backend/): python tools/controllo_import.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

CARTELLA_BACKEND = Path(__file__).resolve().parent.parent
CARTELLA_MODULI = CARTELLA_BACKEND / "app" / "modules"

# Dipendenze ammesse (CLAUDE.md, sezione 4.5). Il core è sempre ammesso.
DIPENDENZE = {
    "anagrafiche": set(),
    "agenti": {"anagrafiche"},
    "configuratore": {"anagrafiche"},
    "preventivi": {"anagrafiche", "configuratore", "agenti"},
    "commesse": {"anagrafiche", "preventivi"},
    "cantieri": {"anagrafiche", "commesse"},
    "integrazioni": {"anagrafiche", "agenti", "configuratore", "preventivi", "commesse", "cantieri"},
    # Agenti IA: come Integrazioni, usa le parti pubbliche di tutti; nessuno lo importa.
    "agenti_ia": {
        "anagrafiche", "agenti", "configuratore", "preventivi", "commesse", "cantieri", "integrazioni",
    },
}
PUBBLICI = {"service", "schemas", "events"}
PRIVATI_CORE = ["models", "repository", "autenticazione"]


def moduli_presenti() -> list[str]:
    return sorted(
        c.name for c in CARTELLA_MODULI.iterdir() if (c / "__init__.py").exists()
    )


def sottomoduli(percorso: Path) -> list[str]:
    nomi = []
    for figlio in percorso.iterdir():
        if figlio.suffix == ".py" and figlio.stem != "__init__":
            nomi.append(figlio.stem)
        elif figlio.is_dir() and (figlio / "__init__.py").exists():
            nomi.append(figlio.name)
    return sorted(nomi)


def configurazione() -> str:
    righe = ["[importlinter]", "root_package = app", ""]
    contratti = []

    def contratto(nome: str, sorgente: str, vietati: list[str], indiretti: bool = False) -> None:
        # indiretti=True: si controllano solo gli import scritti nel modulo stesso. Serve perché
        # app.core.service (pubblico) importa a sua volta le parti private del Core.
        if not vietati:
            return
        contratti.append(
            "\n".join(
                [
                    f"[importlinter:contract:{len(contratti) + 1}]",
                    f"name = {nome}",
                    "type = forbidden",
                    f"source_modules = {sorgente}",
                    "forbidden_modules =",
                    *[f"    {v}" for v in vietati],
                    *(["allow_indirect_imports = True"] if indiretti else []),
                    "",
                ]
            )
        )

    contratto("Il core non importa i moduli di business", "app.core", ["app.modules"])

    presenti = moduli_presenti()
    privati_core = [
        f"app.core.{p}" for p in PRIVATI_CORE if p in sottomoduli(CARTELLA_BACKEND / "app" / "core")
    ]
    for modulo in presenti:
        vietati = list(privati_core)
        for altro in presenti:
            if altro == modulo:
                continue
            if altro in DIPENDENZE.get(modulo, set()) or (modulo == "integrazioni" and altro != "agenti_ia"):
                vietati += [
                    f"app.modules.{altro}.{s}"
                    for s in sottomoduli(CARTELLA_MODULI / altro)
                    if s not in PUBBLICI
                ]
            else:
                vietati.append(f"app.modules.{altro}")
        contratto(f"Confini del modulo {modulo}", f"app.modules.{modulo}", vietati, indiretti=True)

    return "\n".join(righe + contratti)


if __name__ == "__main__":
    testo = configurazione()
    with tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False) as f:
        f.write(testo)
    esito = subprocess.run(
        ["lint-imports", f.name, "--no-cache"], cwd=CARTELLA_BACKEND
    )
    Path(f.name).unlink()
    sys.exit(esito.returncode)
