"""Preventivo da allegati (specifica 04, §4.8, 17/12/2026).

L'ufficio carica uno o più allegati (PDF anche scansionati, foto, Excel, CSV, testo). L'IA (core.modello_ia) legge
gli allegati e propone le posizioni: articolo del Configuratore, misure, quantità, locale e varianti. I prezzi li
calcola sempre il Configuratore (configuratore.calcola_prezzo), mai l'IA. L'IA fa domande (al massimo
DOMANDE_MAX, facoltative) solo se non riconosce l'articolo o mancano le misure; per il resto si usano le scelte
di base dell'articolo, mostrate come ipotesi da correggere (Mattia, 22/12/2026). La proposta non si salva: si salvano
solo gli allegati (core.documenti, legati alla versione) e, con "Inserisci nel preventivo", le configurazioni
e le righe.

Se il Configuratore non sa disegnare una posizione, la riga usa il disegno ritagliato dall'allegato (Mattia).

Costo contenuto (decisione del 19/12/2026): le istruzioni fisse (regole + catalogo + allegati di testo) e i
documenti restano in memoria presso il fornitore, mentre note e risposte dell'ufficio vanno in fondo, così
un nuovo giro di domande non rilegge tutto a prezzo pieno; le varianti usano il livello leggero del modello.
Il costo stimato di ogni lettura torna nella proposta (non si salva).
"""

import base64
import csv
import io
import logging
import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import service as core
from app.core.schemas import DocumentoIA, ErroreModelloIA, LivelloIA, UsoIA
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import (
    DatiConfigurazione,
    FiltriArticoli,
    Gravita,
    Scelta,
    TipoOpzione,
)
from app.modules.preventivi import service
from app.modules.preventivi.schemas import (
    FORMATI_ALLEGATI,
    SICUREZZA_MINIMA,
    AllegatoCaricato,
    DatiRiga,
    DisegnoAllegato,
    PosizioneProposta,
    PropostaAllegati,
    RichiestaInserimento,
    RichiestaProposta,
    RiquadroDisegno,
    TipoRiga,
    VarianteProposta,
    VersioneInfo,
)

log = logging.getLogger("crm.preventivi.allegati")

MODULO = service.MODULO
FORMATI_VISIVI = {"application/pdf", "image/jpeg", "image/png", "image/webp"}
MISURA_A_PEZZO_MM = 1000  # articoli a pezzo senza misure: il prezzo non dipende dalle misure
UNITA_A_MISURA = {"mq", "ml"}
RIGHE_MAX_TABELLA = 2000
DPI_DISEGNO = 150
DOMANDE_MAX = 5
PROFILO_PERSIANA = "TOM_PROFILO_PERSIAN"

ErrorePreventivi = service.ErrorePreventivi


# ---------- Caricamento ----------


def _estensione(nome: str) -> str:
    return nome.rsplit(".", 1)[-1].lower() if "." in nome else ""


def carica_allegato(
    sessione: Session, versione_id: uuid.UUID, contenuto: bytes, nome: str, utente_id: uuid.UUID | None = None
) -> AllegatoCaricato:
    """Salva l'allegato in core.documenti, legato alla versione. L'originale resta sempre (regola 8)."""
    v, p = service._versione_e_preventivo(sessione, versione_id)
    service._controlla_modificabile(p)
    service._controlla_bozza(v)
    mime = FORMATI_ALLEGATI.get(_estensione(nome))
    if mime is None:
        raise ErrorePreventivi(f"{nome}: formato non letto. Si possono caricare PDF, foto, Excel, CSV e testo")
    documento_id = core.documenti.salva(
        sessione, contenuto, MODULO, nome, riferimento_id=v.pre_ver_id, utente_id=utente_id, mime=mime
    )
    return AllegatoCaricato(documento_id=documento_id, nome=nome, tipo_mime=mime, dimensione=len(contenuto))


def _allegati(sessione: Session, versione_id: uuid.UUID, documenti: list[uuid.UUID]) -> list[tuple[str, str, bytes]]:
    """(nome, tipo, contenuto) degli allegati, nell'ordine dato; solo quelli caricati per questa versione."""
    risultato = []
    for documento_id in documenti:
        info = core.documenti.get(sessione, documento_id)
        if info is None or info.modulo != MODULO or info.riferimento_id != versione_id:
            raise ErrorePreventivi("Allegato non trovato in questo preventivo: caricalo di nuovo")
        mime = FORMATI_ALLEGATI.get(info.estensione.lower().lstrip("."), info.mime)
        risultato.append((info.nome_originale, mime, core.documenti.leggi(sessione, documento_id)))
    return risultato


# ---------- Lettura dei file di testo ----------


def _testo_excel(contenuto: bytes) -> str:
    from openpyxl import load_workbook

    try:
        libro = load_workbook(io.BytesIO(contenuto), read_only=True, data_only=True)
    except Exception as e:
        raise ErrorePreventivi("Il file Excel non si legge") from e
    parti, contate = [], 0
    for foglio in libro.worksheets:
        parti.append(f"[Foglio {foglio.title}]")
        for riga in foglio.iter_rows(values_only=True):
            if contate >= RIGHE_MAX_TABELLA:
                parti.append("[... altre righe non lette]")
                return "\n".join(parti)
            celle = ["" if c is None else str(c) for c in riga]
            if any(celle):
                parti.append(" | ".join(celle))
                contate += 1
    return "\n".join(parti)


def _testo_semplice(contenuto: bytes) -> str:
    for codifica in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return contenuto.decode(codifica)
        except UnicodeDecodeError:
            continue
    return contenuto.decode("utf-8", errors="replace")


def _testo_csv(contenuto: bytes) -> str:
    testo = _testo_semplice(contenuto)
    try:
        dialetto = csv.Sniffer().sniff(testo[:4096], delimiters=";,\t")
        righe = list(csv.reader(io.StringIO(testo), dialetto))
    except csv.Error:
        return testo
    return "\n".join(" | ".join(r) for r in righe[:RIGHE_MAX_TABELLA] if any(r))


def testo_allegato(nome: str, mime: str, contenuto: bytes) -> str | None:
    """Contenuto dei file che si leggono come testo; None per PDF e foto (li legge l'IA)."""
    if mime in FORMATI_VISIVI:
        return None
    if mime == FORMATI_ALLEGATI["xlsx"]:
        return _testo_excel(contenuto)
    if mime == FORMATI_ALLEGATI["csv"]:
        return _testo_csv(contenuto)
    return _testo_semplice(contenuto)


# ---------- Richieste all'IA ----------

_NULLABILE_STRINGA = {"type": ["string", "null"]}
_NULLABILE_INTERO = {"type": ["integer", "null"]}

SCHEMA_POSIZIONI = {
    "type": "object",
    "additionalProperties": False,
    "required": ["posizioni", "domande", "note"],
    "properties": {
        "posizioni": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "descrizione", "articolo_codice", "larghezza_mm", "altezza_mm", "quantita", "locale",
                    "varianti", "sicurezza", "ipotesi", "disegno",
                ],
                "properties": {
                    "descrizione": {"type": "string"},
                    "articolo_codice": _NULLABILE_STRINGA,
                    "larghezza_mm": _NULLABILE_INTERO,
                    "altezza_mm": _NULLABILE_INTERO,
                    "quantita": {"type": "number"},
                    "locale": _NULLABILE_STRINGA,
                    "varianti": {"type": "array", "items": {"type": "string"}},
                    "sicurezza": {"type": "integer"},
                    "ipotesi": {"type": "array", "items": {"type": "string"}},
                    "disegno": {
                        "anyOf": [
                            {"type": "null"},
                            {
                                "type": "object",
                                "additionalProperties": False,
                                "required": ["allegato", "pagina", "x0", "y0", "x1", "y1"],
                                "properties": {
                                    "allegato": {"type": "integer"},
                                    "pagina": {"type": "integer"},
                                    "x0": {"type": "number"},
                                    "y0": {"type": "number"},
                                    "x1": {"type": "number"},
                                    "y1": {"type": "number"},
                                },
                            },
                        ]
                    },
                },
            },
        },
        "domande": {"type": "array", "items": {"type": "string"}},
        "note": _NULLABILE_STRINGA,
    },
}

SCHEMA_VARIANTI = {
    "type": "object",
    "additionalProperties": False,
    "required": ["posizioni"],
    "properties": {
        "posizioni": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["numero", "scelte", "ipotesi", "non_trovate"],
                "properties": {
                    "numero": {"type": "integer"},
                    "scelte": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["opzione", "valore", "testo"],
                            "properties": {
                                "opzione": {"type": "string"},
                                "valore": _NULLABILE_STRINGA,
                                "testo": _NULLABILE_STRINGA,
                            },
                        },
                    },
                    "ipotesi": {"type": "array", "items": {"type": "string"}},
                    "non_trovate": {"type": "array", "items": {"type": "string"}},
                },
            },
        }
    },
}

ISTRUZIONI_POSIZIONI = f"""Sei l'assistente dell'ufficio preventivi di un'azienda di serramenti e infissi.
Leggi gli allegati (richieste del cliente, computi, abachi, disegni, foto) e proponi le posizioni del preventivo.

Regole:
- Una posizione per ogni elemento diverso; elementi uguali in una sola posizione con la quantità.
- articolo_codice: il codice ESATTO di un articolo del catalogo qui sotto, oppure null se nessuno va bene.
  Non inventare codici.
- Misure in millimetri: larghezza e altezza come scritte negli allegati; null se mancano.
- Non indicare prezzi: li calcola il listino dell'azienda.
- locale: dove va la posizione (es. "Cucina", "Piano terra"), se si legge; altrimenti null.
- varianti: brevi descrizioni di ciò che il cliente chiede oltre all'articolo (colore, vetro, maniglia,
  apertura, tapparella, zanzariera, posa...).
- sicurezza: da 0 a 100, quanto sei sicuro di articolo, misure e quantità (sotto {SICUREZZA_MINIMA} l'ufficio
  controlla la posizione).
- Se un dato non è scritto o è dubbio, NON fare una domanda: scegli la soluzione più probabile e scrivila in
  "ipotesi" della posizione, in una frase breve (es. "Quantità non indicata: messo 1 pezzo"). Se più articoli vanno
  bene, usa il più comune e scrivi l'ipotesi. Non scrivere ipotesi su colore, vetro, profilo, maniglia, apertura,
  trasporto o posa non indicati: il programma mette le scelte di base e lo segnala da solo.
- disegno: se un allegato mostra il disegno o il prospetto di quella posizione, indica il numero dell'allegato,
  la pagina (da 1) e il riquadro con coordinate da 0 a 1 rispetto alla pagina (x0, y0 in alto a sinistra;
  x1, y1 in basso a destra). Altrimenti null.
- domande: SOLO se senza la risposta non si può fare il prezzo, cioè non si capisce quale articolo serve, oppure
  mancano le misure di un articolo al mq o al ml. Al massimo {DOMANDE_MAX} in tutto; lo stesso dubbio su più posizioni
  è una domanda sola, con i nomi delle posizioni. Se si può fare il prezzo di tutto, lascia l'elenco vuoto.
- note: poche parole su ciò che l'ufficio deve sapere, altrimenti null.
Rispondi in italiano."""

ISTRUZIONI_VARIANTI = """Traduci le varianti richieste per ogni posizione nelle scelte delle opzioni del suo
articolo. Usa solo i codici di opzione e di valore elencati. Per le opzioni di tipo testo o numero metti il dato
in "testo" e lascia "valore" a null. Includi solo le opzioni che corrispondono a qualcosa di richiesto.
Se una variante è ambigua scegli il valore più vicino e scrivilo in "ipotesi" in una frase breve. Se nelle opzioni non
c'è nulla di simile, non sceglierla e riportala in "non_trovate" con le parole del cliente. Non fare domande.
Rispondi in italiano."""


def _modello():
    try:
        return core.modello_ia()
    except core.ServizioNonDisponibile as e:
        raise ErrorePreventivi("La lettura degli allegati con l'IA non è ancora attiva (modulo Integrazioni)") from e


def _chiedi(funzione, *args, **kwargs) -> dict:
    try:
        return funzione(*args, **kwargs)
    except ErroreModelloIA as e:
        raise ErrorePreventivi(f"L'IA non è riuscita a leggere gli allegati: {e}") from e


def _articoli(sessione: Session) -> list:
    """Articoli del catalogo che si possono proporre: quelli del listino aziendale (con codice esterno)."""
    return [a for a in configuratore.elenca_articoli(sessione, FiltriArticoli()) if a.codice_esterno]


def _catalogo_testo(articoli: list) -> str:
    righe = ["codice | nome | gruppo | unità di misura"]
    righe += [f"{a.codice} | {a.nome} | {a.categoria_nome or ''} | {a.unita_misura}" for a in articoli]
    return "\n".join(righe)


def _istruzioni_posizioni(articoli: list, testi: list[str]) -> str:
    """Parte fissa della richiesta: resta uguale tra un giro di domande e l'altro (e resta in memoria)."""
    parti = [ISTRUZIONI_POSIZIONI, "", "CATALOGO DEGLI ARTICOLI", _catalogo_testo(articoli)]
    if testi:
        parti += ["", "CONTENUTO DEGLI ALLEGATI DI TESTO", *testi]
    return "\n".join(parti)


def _parte_variabile(richiesta: RichiestaProposta) -> str | None:
    """Note e risposte dell'ufficio: cambiano a ogni giro, quindi vanno dopo la parte fissa e i documenti."""
    parti: list[str] = []
    if richiesta.note:
        parti += ["INDICAZIONI DELL'UFFICIO", richiesta.note]
    if richiesta.risposte:
        parti += (["", ""] if parti else []) + ["RISPOSTE DELL'UFFICIO ALLE TUE DOMANDE (tienine conto)"]
        parti += [f"- {r.domanda} → {r.risposta}" for r in richiesta.risposte]
    return "\n".join(parti) or None


def _leggi_posizioni(
    sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaProposta, articoli: list, uso: list[UsoIA]
) -> dict:
    allegati = _allegati(sessione, versione_id, richiesta.documenti)
    testi, documenti = [], []
    for numero, (nome, mime, contenuto) in enumerate(allegati, start=1):
        testo = testo_allegato(nome, mime, contenuto)
        if testo is None:
            documenti.append(DocumentoIA(contenuto=contenuto, tipo_mime=mime, nome=f"Allegato {numero} - {nome}"))
        else:
            testi.append(f"[Allegato {numero} - {nome}]\n{testo}")
    istruzioni = _istruzioni_posizioni(articoli, testi)
    variabile = _parte_variabile(richiesta)
    modello = _modello()
    if documenti:
        return _chiedi(modello.genera_json_da_documenti, istruzioni, documenti, SCHEMA_POSIZIONI,
                       testo=variabile, uso=uso)
    testo = "Leggi gli allegati di testo qui sopra." + (f"\n\n{variabile}" if variabile else "")
    return _chiedi(modello.genera_json, istruzioni, testo, SCHEMA_POSIZIONI, uso=uso)


def _costo(uso: list[UsoIA]) -> Decimal | None:
    """Somma dei costi stimati delle chiamate; None se nessuna ha un costo noto."""
    costi = [u.costo_stimato for u in uso if u.costo_stimato is not None]
    return sum(costi, Decimal(0)) if costi else None


def _opzioni_testo(numero: int, prodotto, varianti: list[str]) -> str:
    righe = [f"POSIZIONE {numero}: {prodotto.nome} ({prodotto.codice})", "Varianti richieste: " + "; ".join(varianti)]
    for o in prodotto.opzioni:
        if not o.visibile:
            continue
        if o.tipo in (TipoOpzione.TESTO, TipoOpzione.NUMERO):
            righe.append(f"- opzione {o.codice} ({o.nome}), tipo {o.tipo.value}")
        else:
            valori = ", ".join(f"{v.codice} = {v.nome}" for v in o.valori)
            righe.append(f"- opzione {o.codice} ({o.nome}): {valori}")
    return "\n".join(righe)


# ---------- Proposta ----------


def _riquadro(dati: dict | None, allegati: int) -> RiquadroDisegno | None:
    if not dati:
        return None
    try:
        r = RiquadroDisegno(
            allegato=dati["allegato"], pagina=max(1, dati.get("pagina") or 1),
            x0=min(dati["x0"], dati["x1"]), y0=min(dati["y0"], dati["y1"]),
            x1=max(dati["x0"], dati["x1"]), y1=max(dati["y0"], dati["y1"]),
        )
    except (KeyError, TypeError, ValueError):
        return None
    if r.allegato > allegati or r.x1 - r.x0 < 0.02 or r.y1 - r.y0 < 0.02:
        return None
    return r


def _varianti_proposte(prodotto, scelte: list[dict]) -> tuple[list[VarianteProposta], list[str]]:
    """Solo opzioni e valori che esistono nell'articolo; i valori inventati si segnalano come ipotesi da controllare."""
    opzioni = {o.codice: o for o in prodotto.opzioni if o.visibile}
    varianti, ipotesi = [], []
    for s in scelte:
        o = opzioni.get(s.get("opzione") or "")
        if o is None:
            continue
        if o.tipo in (TipoOpzione.TESTO, TipoOpzione.NUMERO):
            if s.get("testo"):
                varianti.append(VarianteProposta(opzione=o.codice, opzione_nome=o.nome, testo=str(s["testo"])))
            continue
        valore = next((v for v in o.valori if v.codice == s.get("valore")), None)
        if valore is None:
            ipotesi.append(f"{o.nome}: scelta non riconosciuta, da controllare")
            continue
        varianti.append(VarianteProposta(opzione=o.codice, opzione_nome=o.nome, valore=valore.codice,
                                         valore_nome=valore.nome))
    return varianti, ipotesi


def _scelte(varianti: list[VarianteProposta]) -> dict[str, Scelta]:
    scelte: dict[str, Scelta] = {}
    for v in varianti:
        scelta = scelte.setdefault(v.opzione, Scelta(opzione=v.opzione))
        if v.valore:
            scelta.valori.append(v.valore)
        else:
            scelta.testo = v.testo
    return scelte


def _con_scelte_di_base(prodotto, pos: PosizioneProposta) -> tuple[PosizioneProposta, list]:
    """Toglie le varianti che l'articolo non ha e aggiunge quelle di base (di_base=True): le obbligatorie con il
    valore predefinito e, la prima volta, quelle già spuntate nel Configuratore (trasporto, serratura delle porte).
    Restituisce anche le opzioni obbligatorie senza valore di base, da scegliere a mano."""
    ammessi = {o.codice: {v.codice for v in o.valori} for o in prodotto.opzioni}
    varianti = [v for v in pos.varianti if v.opzione in ammessi and (not v.valore or v.valore in ammessi[v.opzione])]
    aggiunte, mancanti = service.scelte_di_base(prodotto, _scelte(varianti), proposte=not pos.scelte_di_base)
    varianti += [
        VarianteProposta(opzione=o.codice, opzione_nome=o.nome, valore=v.codice, valore_nome=v.nome, di_base=True)
        for o, v in aggiunte
    ]
    return pos.model_copy(update={"varianti": varianti, "scelte_di_base": True}), mancanti


def _dati_configurazione(prodotto, pos: PosizioneProposta) -> tuple[DatiConfigurazione | None, list[str]]:
    """Dati per il Configuratore, oppure i problemi che impediscono di fare il prezzo."""
    larghezza, altezza = pos.larghezza_mm, pos.altezza_mm
    if not larghezza or not altezza:
        if (prodotto.unita_misura or "").lower() in UNITA_A_MISURA:
            return None, ["Mancano le misure"]
        larghezza, altezza = larghezza or MISURA_A_PEZZO_MM, altezza or MISURA_A_PEZZO_MM
    return DatiConfigurazione(
        prodotto_id=prodotto.id, quantita=pos.quantita, larghezza_mm=larghezza, altezza_mm=altezza,
        scelte=list(_scelte(pos.varianti).values()), ante=service.ante_di_base(prodotto),
    ), []


def prezza_posizione(sessione: Session, pos: PosizioneProposta) -> PosizioneProposta:
    """Prezzo dal listino del Configuratore e controlli delle regole. L'IA non tocca mai i prezzi."""
    aggiorna: dict = {"prezzo_unitario": None, "prezzo_totale": None, "problemi": [], "avvisi": [], "da_scegliere": []}
    prodotto = configuratore.get_prodotto(sessione, pos.articolo_id) if pos.articolo_id else None
    if prodotto is None:
        aggiorna["problemi"] = ["Scegli l'articolo"]
        return pos.model_copy(update=aggiorna)
    aggiorna |= {"articolo_codice": prodotto.codice, "articolo_nome": prodotto.nome,
                 "unita_misura": prodotto.unita_misura}
    pos, mancanti = _con_scelte_di_base(prodotto, pos)
    aggiorna["problemi"] = [f"Manca la scelta obbligatoria: {o.nome}" for o in mancanti]
    aggiorna["da_scegliere"] = [o.codice for o in mancanti]
    dati, problemi = _dati_configurazione(prodotto, pos)
    aggiorna["problemi"] += problemi
    if dati is None or mancanti:
        return pos.model_copy(update=aggiorna)
    try:
        esito = configuratore.valida_configurazione(sessione, dati)
        prezzo = configuratore.calcola_prezzo(sessione, dati)
    except configuratore.ErroreConfiguratore as e:
        aggiorna["problemi"] = [str(e)]
        return pos.model_copy(update=aggiorna)
    for p in esito.problemi:
        (aggiorna["problemi"] if p.gravita == Gravita.BLOCCA else aggiorna["avvisi"]).append(p.messaggio)
    # Persiane: il profilo è obbligatorio per una regola, senza un valore di base (Mattia, 17/12/2026).
    if (esito.bloccante and any(o.codice == PROFILO_PERSIANA for o in prodotto.opzioni)
            and PROFILO_PERSIANA not in {v.opzione for v in pos.varianti}
            and (prodotto.persiana or any(v.opzione == "TOM_PERSIANE_NEW" for v in pos.varianti))):
        aggiorna["da_scegliere"].append(PROFILO_PERSIANA)
    if prezzo.prezzo_unitario is None:
        aggiorna["problemi"].append(prezzo.avviso or "Prezzo non trovato nel listino")
    elif prezzo.avviso:
        aggiorna["avvisi"].append(prezzo.avviso)
    aggiorna["prezzo_unitario"] = prezzo.prezzo_unitario
    aggiorna["prezzo_totale"] = prezzo.prezzo_totale
    return pos.model_copy(update=aggiorna)


def _intero(valore) -> int | None:
    try:
        numero = round(float(valore))
    except (TypeError, ValueError):
        return None
    return numero if numero > 0 else None


def proponi(sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaProposta) -> PropostaAllegati:
    """L'IA legge gli allegati e propone le posizioni; il Configuratore le prezza."""
    v, p = service._versione_e_preventivo(sessione, versione_id)
    service._controlla_modificabile(p)
    service._controlla_bozza(v)
    articoli = _articoli(sessione)
    per_codice = {a.codice: a for a in articoli}
    uso: list[UsoIA] = []
    letto = _leggi_posizioni(sessione, versione_id, richiesta, articoli, uso)

    posizioni: list[PosizioneProposta] = []
    richieste_varianti: list[tuple[int, object, list[str]]] = []
    for numero, dati in enumerate(letto.get("posizioni") or [], start=1):
        articolo = per_codice.get(dati.get("articolo_codice") or "")
        try:
            quantita = Decimal(str(dati.get("quantita") or 1))
        except ArithmeticError:
            quantita = Decimal(1)
        ipotesi = [x for x in dati.get("ipotesi") or [] if x]
        if dati.get("articolo_codice") and articolo is None:
            ipotesi.append(f"L'articolo {dati['articolo_codice']} non è nel catalogo")
        posizioni.append(PosizioneProposta(
            descrizione_allegato=dati.get("descrizione"),
            articolo_id=articolo.id if articolo else None,
            larghezza_mm=_intero(dati.get("larghezza_mm")),
            altezza_mm=_intero(dati.get("altezza_mm")),
            quantita=quantita if quantita > 0 else Decimal(1),
            locale=(dati.get("locale") or "").strip()[:100] or None,
            sicurezza=max(0, min(100, int(dati.get("sicurezza") or 0))),
            ipotesi=ipotesi,
            disegno=_riquadro(dati.get("disegno"), len(richiesta.documenti)),
        ))
        varianti = [x for x in dati.get("varianti") or [] if x]
        if articolo is not None and varianti:
            prodotto = configuratore.get_prodotto(sessione, articolo.id)
            if prodotto is not None:
                richieste_varianti.append((numero, prodotto, varianti))

    if richieste_varianti:
        testo = "\n\n".join(_opzioni_testo(n, prod, var) for n, prod, var in richieste_varianti)
        risposta = _chiedi(_modello().genera_json, ISTRUZIONI_VARIANTI, testo, SCHEMA_VARIANTI,
                           livello=LivelloIA.LEGGERO, uso=uso)
        prodotti = {n: prod for n, prod, _ in richieste_varianti}
        for dati in risposta.get("posizioni") or []:
            numero = dati.get("numero")
            if numero not in prodotti:
                continue
            varianti, da_controllare = _varianti_proposte(prodotti[numero], dati.get("scelte") or [])
            pos = posizioni[numero - 1]
            posizioni[numero - 1] = pos.model_copy(update={
                "varianti": varianti,
                "ipotesi": pos.ipotesi + [x for x in dati.get("ipotesi") or [] if x] + da_controllare
                + [f"Non trovato nel listino: {x}" for x in dati.get("non_trovate") or [] if x],
            })

    return PropostaAllegati(
        posizioni=[prezza_posizione(sessione, pos) for pos in posizioni],
        domande=[d for d in letto.get("domande") or [] if d][:DOMANDE_MAX],
        note=letto.get("note"),
        costo_ia=_costo(uso),
    )


# ---------- Disegno dall'allegato ----------


def ritaglia(contenuto: bytes, mime: str, riquadro: RiquadroDisegno) -> bytes | None:
    """Ritaglio PNG del disegno: pagina del PDF (core.anteprima_documenti) o foto. None se non si riesce."""
    from PIL import Image

    try:
        if mime == "application/pdf":
            contenuto = core.anteprima_documenti().pagina_come_immagine(contenuto, riquadro.pagina, DPI_DISEGNO)
        immagine = Image.open(io.BytesIO(contenuto))
        immagine.load()
    except (core.ServizioNonDisponibile, ValueError, OSError) as e:
        log.warning("Disegno dall'allegato non ritagliato: %s", e)
        return None
    larghezza, altezza = immagine.size
    scatola = (
        int(riquadro.x0 * larghezza), int(riquadro.y0 * altezza),
        max(int(riquadro.x1 * larghezza), int(riquadro.x0 * larghezza) + 1),
        max(int(riquadro.y1 * altezza), int(riquadro.y0 * altezza) + 1),
    )
    uscita = io.BytesIO()
    ritaglio = immagine.crop(scatola)
    if ritaglio.mode not in ("RGB", "RGBA", "L"):
        ritaglio = ritaglio.convert("RGB")
    ritaglio.save(uscita, format="PNG")
    return uscita.getvalue()


def _disegno_allegato(
    sessione: Session, versione_id: uuid.UUID, allegati: list[tuple[str, str, bytes]], numero: int,
    riquadro: RiquadroDisegno | None, utente_id,
) -> uuid.UUID | None:
    if riquadro is None or riquadro.allegato > len(allegati):
        return None
    nome, mime, contenuto = allegati[riquadro.allegato - 1]
    if mime not in FORMATI_VISIVI:
        return None
    png = ritaglia(contenuto, mime, riquadro)
    if png is None:
        return None
    return core.documenti.salva(
        sessione, png, MODULO, f"disegno posizione {numero} ({nome}).png", riferimento_id=versione_id,
        utente_id=utente_id, mime="image/png",
    )


def leggi_disegno(sessione: Session, documento_id: uuid.UUID) -> DisegnoAllegato:
    """Disegno ritagliato dall'allegato, per le miniature della scheda (solo immagini salvate da Preventivi)."""
    info = core.documenti.get(sessione, documento_id)
    if info is None or info.modulo != MODULO or not info.mime.startswith("image/"):
        raise service.NonTrovato("Disegno non trovato")
    contenuto = base64.b64encode(core.documenti.leggi(sessione, documento_id)).decode("ascii")
    return DisegnoAllegato(documento_id=documento_id, immagine=f"data:{info.mime};base64,{contenuto}")


# ---------- Inserimento ----------


def _principale(righe: list[DatiRiga]) -> int | None:
    """Posizione (da 1) dell'ultima riga prodotto o libera non compresa: come "Importo compreso" nella scheda."""
    for posizione in range(len(righe), 0, -1):
        r = righe[posizione - 1]
        if r.compresa_in is None and r.tipo in (TipoRiga.PRODOTTO_CONFIGURATO, TipoRiga.LIBERA):
            return posizione
    return None


def inserisci(
    sessione: Session, versione_id: uuid.UUID, richiesta: RichiestaInserimento, utente_id: uuid.UUID | None = None,
    vede_costi: bool = True,
) -> VersioneInfo:
    """Crea una configurazione per ogni posizione e aggiunge le righe in fondo al preventivo."""
    v, p = service._versione_e_preventivo(sessione, versione_id)
    service._controlla_modificabile(p)
    service._controlla_bozza(v)
    allegati = _allegati(sessione, versione_id, richiesta.documenti)
    righe = service.righe_da_modificare(service.get_versione(sessione, versione_id))
    for numero, pos in enumerate(richiesta.posizioni, start=1):
        pos = prezza_posizione(sessione, pos)
        if pos.problemi:
            raise ErrorePreventivi(f"Posizione {numero}: " + "; ".join(pos.problemi))
        prodotto = configuratore.get_prodotto(sessione, pos.articolo_id)
        dati, _ = _dati_configurazione(prodotto, pos)
        try:
            cfg = configuratore.salva_configurazione(sessione, dati, None, utente_id)
        except configuratore.ErroreConfiguratore as e:
            raise ErrorePreventivi(f"Posizione {numero}: {e}") from e
        nuove = service.voci_configurazione(sessione, cfg.id)
        if not nuove:
            continue
        aggiorna: dict = {"locale": pos.locale}
        if not configuratore.disegno_configurazione(sessione, cfg.id, "interno"):
            aggiorna["disegno_documento_id"] = _disegno_allegato(
                sessione, versione_id, allegati, numero, pos.disegno, utente_id
            )
        nuove[0] = nuove[0].model_copy(update=aggiorna)
        if cfg.importo_compreso:
            principale = _principale(righe)
            nuove = [r.model_copy(update={"compresa_in": principale}) for r in nuove]
        righe += nuove
    return service.imposta_righe(sessione, versione_id, righe, utente_id, vede_costi=vede_costi)
