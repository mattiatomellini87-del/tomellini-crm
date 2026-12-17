"""Legge il listino del programma preventivi di Tomellini (file .LST) e scrive i dati per la migrazione.

Specifica 03, Allegato P. Il file .LST è un archivio ZIP con dentro file XML (Articoli, GruppiArticolo,
LnkListiniGruppi, Articoli_Prezzi, Articoli_Formule, Articoli_Incomp…). Lo strumento non modifica il file:
produce `app/modules/configuratore/migrations/dati/listino_tomellini_2026.json`, che la migrazione 0020 carica.
I prezzi consigliati (stime) vengono da `migrations/dati/stime_consigliate.csv` (codice articolo; importo; fonte).

Uso (dalla cartella backend/):
    python tools/importa_listino_lst.py <percorso del file .LST>
"""

import csv
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

CARTELLA_DATI = Path(__file__).resolve().parent.parent / "app/modules/configuratore/migrations/dati"
USCITA = CARTELLA_DATI / "listino_tomellini_2026.json"
STIME = CARTELLA_DATI / "stime_consigliate.csv"
LISTINO_TOMELLINI = "20"  # "TOMELLINI NEW", l'unico listino nel file

# Gruppi che sono solo parti di un altro articolo (profili e finiture): non diventano prodotti da soli.
SOLO_VARIANTI = {"PROFILI NEW", "PROFILI PVC NEW", "PROFI LEGNO NEW", "PROFILI ACCIAIO", "PROFILO REI",
                 "PROFILO PERSIAN", "TINTA NEW", "TINTA SCURI NEW"}

# Variante proposta all'apertura nei gruppi obbligatori (gli articoli standard del programma).
PREFERITI = {
    "PROFILI NEW": "C77K TEST", "PROFILI PVC NEW": "VEKA SOFTLINE 76 MD", "PROFI LEGNO NEW": "LAMELL ABETE",
    "PROFILI ACCIAIO": "SECCO EBE 85", "PROFILO PERSIAN": "T34 TEST", "VETRI": "VETRO 33 NOR CC TEST",
    "TINTA NEW": "RAL BIANCO",
}

# Gruppi delle varianti → passaggio della schermata (Allegato O).
PASSO_GRUPPO = {
    "PROFILI NEW": "prodotto", "PROFILI PVC NEW": "prodotto", "PROFI LEGNO NEW": "prodotto",
    "PROFILI ACCIAIO": "prodotto", "PROFILO REI": "prodotto", "PROFILO PERSIAN": "prodotto",
    "TINTA NEW": "colori", "TINTA SCURI NEW": "colori",
}


def _righe(archivio: zipfile.ZipFile, nome: str) -> list[dict[str, str]]:
    percorso = next((n for n in archivio.namelist() if n.split("/")[-1] == nome), None)
    if percorso is None:
        return []
    radice = ET.fromstring(archivio.read(percorso))
    return [{c.tag: (c.text or "").strip() for c in r} for r in radice]


def codice(testo: str) -> str:
    """'C77K TEST' → 'C77K_TEST': codice in maiuscolo con solo lettere, cifre e trattini bassi."""
    t = re.sub(r"[^A-Z0-9]+", "_", testo.upper().replace("É", "E").replace("È", "E")).strip("_")
    return t or "X"


def numero(testo: str | None) -> float | None:
    if testo in (None, "", "-1"):
        return None
    return float(testo)


def formula(testo: str | None) -> str | None:
    """Formula del programma ([VAR1] = larghezza, [VAR2] = altezza) nella forma del CRM (L, H)."""
    if not testo:
        return None
    f = testo.replace("[VAR1 + 100]", "(L + 100)").replace("[VAR1]", "L").replace("[VAR2]", "H")
    if not re.fullmatch(r"[LH0-9+\-*/(). ]+", f):
        raise ValueError(f"Formula non riconosciuta: {testo}")
    return re.sub(r"\s+", " ", f).strip()


# Articoli con l'unità ancora da decidere: restano con la formula del programma (scala monotrave, Mattia 17/12/2026).
UNITA_IN_SOSPESO = {"SCALA MONOTRAVE"}


def prezzo(articolo: dict, formule: dict, tabelle: dict, stime: dict) -> dict:
    """Come si calcola il prezzo di un articolo: tipo di riga del listino, importo, formula, minimo."""
    um = (articolo.get("TARUM") or "pz").lower()
    f = formula(formule.get(articolo["TARCOD"], {}).get("TCMFORMULAQTATOT"))
    importo = numero(articolo.get("TARLISTINO1")) or 0.0
    # Con "minimo dall'articolo" la variante usa il minimo del prodotto, non il suo.
    minimo = None if articolo.get("TARFLMINDAART") == "1" else numero(articolo.get("TARQTAMIN"))
    riga: dict = {"importo": importo, "minimo": minimo}
    # Decide l'unità di misura (TARUM), non la formula del programma (Allegato P.10, Mattia 17/12/2026:
    # "hai importato i prezzi delle porte interne al mq, invece sono cadauno").
    if tabelle.get(articolo["TARCOD"]):
        riga.update(tipo="tabella", tabella=tabelle[articolo["TARCOD"]])
    elif articolo["TARCOD"] in UNITA_IN_SOSPESO:
        riga.update(tipo="formula", formula=f) if f not in (None, "1") else riga.update(tipo="pezzo")
    elif um == "pz" and f in (None, "1", "(L * H) / 1000000", "L"):
        riga.update(tipo="pezzo")
    elif um == "ml" and f in (None, "1"):
        riga.update(tipo="formula", formula="L / 1000")  # al metro di larghezza
    elif um == "mq" and f in (None, "1", "(L * H) / 1000000"):
        riga.update(tipo="mq")
    elif f is None or f == "1":
        riga.update(tipo="pezzo")
    else:
        riga.update(tipo="formula", formula=f)  # es. imbotte al metro di perimetro, tapparelle con H + 150
    if articolo["TARCOD"] in stime:
        riga["consigliato"], riga["fonte"] = stime[articolo["TARCOD"]]
    riga["unita"] = um
    return riga


def leggi(percorso: Path) -> dict:
    with zipfile.ZipFile(percorso) as archivio:
        articoli = _righe(archivio, "Articoli.xml")
        gruppi = {g["TGACOD"]: g for g in _righe(archivio, "GruppiArticolo.xml")}
        legami = _righe(archivio, "LnkListiniGruppi.xml")
        formule = {f["TCMMATERIALE"]: f for f in _righe(archivio, "Articoli_Formule.xml")}
        prezzi_misura = _righe(archivio, "Articoli_Prezzi.xml")
        incompatibili = _righe(archivio, "Articoli_Incomp.xml")

    stime: dict[str, tuple[float, str]] = {}
    with STIME.open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            stime[r["codice_articolo"]] = (float(r["importo"]), r["fonte"])

    # Prezzi a tabella larghezza × altezza (misure "fino a"). Quelli legati a una specifica si saltano.
    tabelle: dict[str, list] = defaultdict(list)
    for p in prezzi_misura:
        if p.get("TAP_IDVALSPEC1") or p["TAP_L"] == "-1" or p["TAP_H"] == "-1":
            continue
        tabelle[p["TAP_ARTICOLO"]].append([int(p["TAP_L"]), int(p["TAP_H"]), float(p["TAP_IMPORTO"])])

    articoli = [a for a in articoli if a.get("TARSERIELISTINO") == LISTINO_TOMELLINI]
    articoli.sort(key=lambda a: (int(a.get("TARORDINE") or 0), a["TARCOD"]))
    per_gruppo: dict[str, list[dict]] = defaultdict(list)
    for a in articoli:
        per_gruppo[a["TARTIPO"]].append(a)

    def nome_gruppo(cod: str) -> str:
        nome = gruppi.get(cod, {}).get("TGADESCR") or cod.title()
        return re.sub(r"\s+new\s*$", "", nome, flags=re.I).strip()

    # Varianti di ogni gruppo principale (solo listino Tomellini e gruppi presenti nel file).
    varianti: dict[str, list[dict]] = defaultdict(list)
    for legame in legami:
        if legame["TLG_IDLISTINOPRINC"] != LISTINO_TOMELLINI or legame["TLG_IDLISTINOCOMP"] != LISTINO_TOMELLINI:
            continue
        comp = legame["TLG_IDGRUPPOCOMP"]
        if comp not in per_gruppo or any(v["gruppo"] == comp for v in varianti[legame["TLG_IDGRUPPOPRINC"]]):
            continue
        varianti[legame["TLG_IDGRUPPOPRINC"]].append({"gruppo": comp, "obbligatoria": legame.get("TLG_OBBLIGATORIO") == "1"})

    elenco_gruppi = {}
    for cod, elenco in per_gruppo.items():
        valori, usati = [], set()
        for a in elenco:
            c = codice(a["TARCOD"])
            while c in usati:
                c += "_B"
            usati.add(c)
            valori.append({
                "codice_esterno": a["TARCOD"],
                "codice": c,
                "nome": a["TARDESCR"] or a["TARCOD"],
                "descrizione": (a.get("TARDESCRCOMPLETA") or "").strip() or None,
                "prezzo": prezzo(a, formule, tabelle, stime),
            })
        g = gruppi.get(cod, {})
        elenco_gruppi[cod] = {
            "codice": "TOM_" + codice(cod),
            "nome": nome_gruppo(cod),
            "ordine": int(g.get("TGAORDINE") or 0),
            "multipla": g.get("TGASELMULTIPLA") == "1",
            "passo": PASSO_GRUPPO.get(cod, "vetri_accessori"),
            "preferito": PREFERITI.get(cod),
            "valori": valori,
        }

    prodotti, codici_prodotto = [], set()
    for a in articoli:
        flag = int(a.get("TARFLACCESSORIO") or 0)
        if not flag & 1 or a["TARTIPO"] in SOLO_VARIANTI:
            continue  # articolo che si vende solo come variante di un altro
        c = "TOM-" + codice(a["TARCOD"]).replace("_", "-")
        while c in codici_prodotto:
            c += "-B"
        codici_prodotto.add(c)

        def mm(campo: str) -> int | None:
            v = numero(a.get(campo))
            return int(v) if v and v > 0 else None

        prodotti.append({
            "codice_esterno": a["TARCOD"],
            "codice": c,
            "nome": a["TARDESCR"] or a["TARCOD"],
            "descrizione": (a.get("TARDESCRCOMPLETA") or "").strip() or None,
            "gruppo": a["TARTIPO"],
            "unita": (a.get("TARUM") or "pz").lower(),
            "larghezza_min_mm": mm("TARLMIN"), "larghezza_max_mm": mm("TARLMAX"),
            "altezza_min_mm": mm("TARHMIN"), "altezza_max_mm": mm("TARHMAX"),
            "prezzo": prezzo(a, formule, tabelle, stime),
            "varianti": varianti.get(a["TARTIPO"], []),
        })

    coppie = sorted({tuple(sorted((i["TAI_IDARTICOLO"], i["TAI_IDARTICOLOINCOMP"]))) for i in incompatibili})
    categorie = sorted({p["gruppo"] for p in prodotti}, key=lambda c: (elenco_gruppi[c]["ordine"], c))
    return {
        "origine": percorso.name,
        "listino": {"codice": "LIS-TOM-2026", "nome": "Listino Tomellini (programma preventivi, TOMELLINI NEW)",
                    "valido_dal": "2026-12-16"},
        "categorie": [{"gruppo": c, "codice": "TOM_" + codice(c), "nome": elenco_gruppi[c]["nome"],
                       "ordine": elenco_gruppi[c]["ordine"]} for c in categorie],
        "gruppi": elenco_gruppi,
        "prodotti": prodotti,
        "incompatibili": [list(c) for c in coppie],
    }


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dati = leggi(Path(sys.argv[1]))
    USCITA.write_text(json.dumps(dati, ensure_ascii=False, indent=0, sort_keys=False) + "\n", encoding="utf-8")
    valori = sum(len(g["valori"]) for g in dati["gruppi"].values())
    stimati = sum(1 for g in dati["gruppi"].values() for v in g["valori"] if "consigliato" in v["prezzo"])
    print(f"Scritto {USCITA.name}: {len(dati['categorie'])} categorie, {len(dati['prodotti'])} prodotti, "
          f"{len(dati['gruppi'])} gruppi, {valori} articoli-variante ({stimati} con prezzo consigliato), "
          f"{len(dati['incompatibili'])} incompatibilità")


if __name__ == "__main__":
    main()
