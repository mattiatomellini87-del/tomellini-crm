"""Preventivo da allegati (specifica 04, §4.8). Il modello IA è finto: nessuna chiamata esterna, solo dati finti."""

import io
from decimal import Decimal as D

import pytest
from PIL import Image
from sqlalchemy import text

from app.core import service as core
from app.core.db import motore
from app.core.schemas import LivelloIA, Ruolo, UsoIA
from app.modules.configuratore import service as configuratore
from app.modules.configuratore.schemas import DatiConfigurazione, FiltriArticoli
from app.modules.preventivi import allegati, service
from app.modules.preventivi.allegati import SCHEMA_VARIANTI
from app.modules.preventivi.schemas import (
    NuovoPreventivo,
    PosizioneProposta,
    RichiestaInserimento,
    RichiestaProposta,
    RiquadroDisegno,
    RispostaDomanda,
    TipoRiga,
)

POLICARBONATO = "TOM-PAN-POLI-10-MM"  # al m², senza disegno del Configuratore
MOTORE = "TOM-MOTORIZ-TAPPARELLE"  # a pezzo
REI = "TOM-SERR-REI-1-ANTA"  # al m², con scelte obbligatorie


@pytest.fixture(autouse=True)
def pulizia_configurazioni():
    yield
    with motore().begin() as conn:
        conn.execute(text(
            "TRUNCATE configuratore.configurazioni_distinte, configuratore.configurazioni_righe, "
            "configuratore.configurazioni CASCADE"
        ))


class ModelloFinto:
    def __init__(self):
        self.posizioni: dict = {"posizioni": [], "domande": [], "note": None}
        self.varianti: dict = {"posizioni": []}
        self.chiamate: list = []
        self.opzioni: list = []  # parametri facoltativi di ogni chiamata (testo, livello)

    def _uso(self, uso, costo):
        if uso is not None:
            uso.append(UsoIA(modello="finto", token_entrata=10, token_uscita=1, costo_stimato=D(costo)))

    def genera_json(self, istruzioni, testo, schema, *, livello=LivelloIA.STANDARD, uso=None):
        self.chiamate.append(("testo", istruzioni, testo))
        self.opzioni.append({"testo": testo, "livello": livello})
        self._uso(uso, "0.01" if schema is SCHEMA_VARIANTI else "0.10")
        return self.varianti if schema is SCHEMA_VARIANTI else self.posizioni

    def genera_json_da_immagine(self, istruzioni, immagine, tipo_mime, schema, **_):
        raise AssertionError("non usata")

    def genera_json_da_documenti(self, istruzioni, documenti, schema, *, testo=None,
                                 livello=LivelloIA.STANDARD, uso=None):
        self.chiamate.append(("documenti", istruzioni, documenti))
        self.opzioni.append({"testo": testo, "livello": livello})
        self._uso(uso, "0.10")
        return self.posizioni


class AnteprimaFinta:
    def pagina_come_immagine(self, contenuto_pdf, pagina, dpi=150):
        return _png(400, 200)


@pytest.fixture
def modello(monkeypatch):
    finto = ModelloFinto()
    monkeypatch.setitem(core._servizi, "modello_ia", finto)
    monkeypatch.setitem(core._servizi, "anteprima_documenti", AnteprimaFinta())
    return finto


def _png(larghezza=200, altezza=100) -> bytes:
    uscita = io.BytesIO()
    Image.new("RGB", (larghezza, altezza), "white").save(uscita, format="PNG")
    return uscita.getvalue()


def _posizione(codice, larghezza=None, altezza=None, quantita=1, **altro) -> dict:
    dati = {
        "descrizione": f"Voce {codice}", "articolo_codice": codice, "larghezza_mm": larghezza,
        "altezza_mm": altezza, "quantita": quantita, "locale": None, "varianti": [], "sicurezza": 90,
        "ipotesi": [], "disegno": None,
    }
    return dati | altro


def _articolo(sessione, codice):
    return next(a for a in configuratore.elenca_articoli(sessione, FiltriArticoli(testo=codice)) if a.codice == codice)


def _carica(sessione, versione_id, *file):
    return [allegati.carica_allegato(sessione, versione_id, contenuto, nome) for nome, contenuto in file]


def test_proposta_con_prezzi_dal_listino(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("pianta.png", _png()), ("computo.csv", b"voce;qta\npolicarbonato;2\n"))
    modello.posizioni = {"posizioni": [
        _posizione(POLICARBONATO, 1000, 2000, 2, locale="Garage",
                   disegno={"allegato": 1, "pagina": 1, "x0": 0.1, "y0": 0.1, "x1": 0.5, "y1": 0.9}),
        _posizione(MOTORE, sicurezza=60, ipotesi=["Quantità non indicata: messo 1 pezzo"]),
        _posizione("CODICE-INVENTATO"),
    ], "domande": ["Il colore è da confermare?"], "note": None}
    proposta = allegati.proponi(sessione, v, RichiestaProposta(documenti=[c.documento_id for c in caricati]))

    tipo, istruzioni, documenti = modello.chiamate[0]
    assert tipo == "documenti" and [d.tipo_mime for d in documenti] == ["image/png"]
    assert "policarbonato;2" not in istruzioni and "policarbonato | 2" in istruzioni  # CSV letto come testo
    assert POLICARBONATO in istruzioni  # catalogo passato all'IA

    poli, mot, inventato = proposta.posizioni
    atteso = configuratore.calcola_prezzo(sessione, DatiConfigurazione(
        prodotto_id=_articolo(sessione, POLICARBONATO).id, larghezza_mm=1000, altezza_mm=2000, quantita=D(2)))
    assert poli.prezzo_unitario == atteso.prezzo_unitario and poli.prezzo_totale == atteso.prezzo_totale
    assert poli.locale == "Garage" and poli.disegno.allegato == 1 and not poli.problemi
    assert mot.prezzo_unitario is not None and mot.sicurezza == 60 and mot.ipotesi == ["Quantità non indicata: messo 1 pezzo"]
    assert inventato.articolo_id is None and inventato.problemi == ["Scegli l'articolo"]
    assert any("CODICE-INVENTATO" in x for x in inventato.ipotesi)
    assert proposta.domande == ["Il colore è da confermare?"]


def test_solo_file_di_testo_e_risposte_alle_domande(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("richiesta.txt", b"2 lastre in policarbonato"))
    modello.posizioni = {"posizioni": [_posizione(POLICARBONATO)], "domande": [], "note": None}
    proposta = allegati.proponi(sessione, v, RichiestaProposta(
        documenti=[caricati[0].documento_id],
        risposte=[RispostaDomanda(domanda="Misure?", risposta="100 x 200 cm")],
    ))
    tipo, istruzioni, testo = modello.chiamate[0]
    assert tipo == "testo" and "2 lastre in policarbonato" in istruzioni
    # le risposte cambiano a ogni giro: vanno nella parte variabile, non nelle istruzioni (che restano in memoria)
    assert "100 x 200 cm" not in istruzioni and "100 x 200 cm" in testo
    assert proposta.posizioni[0].problemi == ["Mancano le misure"]  # articolo al m² senza misure


def test_varianti_solo_con_codici_esistenti(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("foto.jpg", _png()))
    prodotto = configuratore.get_prodotto(sessione, _articolo(sessione, REI).id)
    obbligatorie = [o for o in prodotto.opzioni if o.obbligatoria and o.visibile and o.valori]
    modello.posizioni = {"posizioni": [_posizione(REI, 900, 1200, varianti=["come da foto"])],
                         "domande": [], "note": None}
    modello.varianti = {"posizioni": [{"numero": 1, "ipotesi": [], "non_trovate": ["vetro blindato"], "scelte": [
        {"opzione": o.codice, "valore": o.valori[-1].codice, "testo": None} for o in obbligatorie
    ] + [{"opzione": obbligatorie[0].codice, "valore": "NON-ESISTE", "testo": None},
         {"opzione": "OPZIONE-INVENTATA", "valore": "X", "testo": None}]}]}
    pos = allegati.proponi(sessione, v, RichiestaProposta(documenti=[caricati[0].documento_id])).posizioni[0]
    chieste = [(x.opzione, x.valore) for x in pos.varianti if not x.di_base]
    assert chieste == [(o.codice, o.valori[-1].codice) for o in obbligatorie]
    assert any(obbligatorie[0].nome in x for x in pos.ipotesi)
    assert "Non trovato nel listino: vetro blindato" in pos.ipotesi
    assert pos.prezzo_unitario is not None


def test_risposte_dopo_i_documenti_varianti_leggere_e_costo(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("foto.jpg", _png()))
    modello.posizioni = {"posizioni": [_posizione(REI, 900, 1200, varianti=["come da foto"])],
                         "domande": [], "note": None}
    richiesta = RichiestaProposta(
        documenti=[caricati[0].documento_id], note="Tutto bianco",
        risposte=[RispostaDomanda(domanda="Colore?", risposta="RAL 9010")],
    )
    proposta = allegati.proponi(sessione, v, richiesta)
    _, istruzioni, _ = modello.chiamate[0]
    lettura, varianti = modello.opzioni
    assert "RAL 9010" not in istruzioni and "Tutto bianco" not in istruzioni
    assert "RAL 9010" in lettura["testo"] and "Tutto bianco" in lettura["testo"]
    assert lettura["livello"] == LivelloIA.STANDARD and varianti["livello"] == LivelloIA.LEGGERO
    assert proposta.costo_ia == D("0.11")

    # secondo giro: istruzioni identiche, così il fornitore le rilegge dalla memoria
    allegati.proponi(sessione, v, richiesta.model_copy(update={"risposte": []}))
    assert modello.chiamate[2][1] == istruzioni


def test_inserisci_righe_con_disegno_dall_allegato(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("pianta.png", _png()), ("tavola.pdf", b"%PDF-1.4 finto"))
    poli = allegati.prezza_posizione(sessione, PosizioneProposta(
        articolo_id=_articolo(sessione, POLICARBONATO).id, larghezza_mm=1000, altezza_mm=2000, quantita=D(2),
        locale="Garage", disegno=RiquadroDisegno(allegato=2, pagina=1, x0=0.0, y0=0.0, x1=0.5, y1=0.5),
    ))
    mot = allegati.prezza_posizione(sessione, PosizioneProposta(articolo_id=_articolo(sessione, MOTORE).id))
    versione = allegati.inserisci(sessione, v, RichiestaInserimento(
        documenti=[c.documento_id for c in caricati], posizioni=[poli, mot]))

    righe = versione.righe
    assert righe[0].tipo == TipoRiga.LIBERA  # la riga che c'era resta la prima
    prodotti = [r for r in righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO]
    assert len(prodotti) == 2
    assert prodotti[0].locale == "Garage" and prodotti[0].prezzo_unitario == poli.prezzo_unitario
    assert prodotti[0].disegno_documento_id is not None and prodotti[1].disegno_documento_id is None
    disegno = Image.open(io.BytesIO(core.documenti.leggi(sessione, prodotti[0].disegno_documento_id)))
    assert disegno.size == (200, 100)  # metà della pagina 400 × 200 resa dall'anteprima
    assert service.anteprima_pdf(sessione, v).startswith(b"%PDF")
    assert allegati.leggi_disegno(sessione, prodotti[0].disegno_documento_id).immagine.startswith("data:image/png")


def test_non_inserisce_posizioni_con_problemi(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("pianta.png", _png()))
    with pytest.raises(service.ErrorePreventivi, match="Posizione 1: Scegli l'articolo"):
        allegati.inserisci(sessione, v, RichiestaInserimento(
            documenti=[caricati[0].documento_id], posizioni=[PosizioneProposta()]))


def test_formati_e_ia_non_attiva(sessione, preventivo, monkeypatch):
    v = preventivo.versione_corrente_id
    with pytest.raises(service.ErrorePreventivi, match="formato"):
        allegati.carica_allegato(sessione, v, b"MZ", "programma.exe")
    caricati = _carica(sessione, v, ("pianta.png", _png()))
    monkeypatch.delitem(core._servizi, "modello_ia", raising=False)
    with pytest.raises(service.ErrorePreventivi, match="non è ancora attiva"):
        allegati.proponi(sessione, v, RichiestaProposta(documenti=[caricati[0].documento_id]))


def test_allegato_di_un_altro_preventivo_rifiutato(sessione, preventivo, cliente, modello):
    altro = service.crea_preventivo(sessione, NuovoPreventivo(soggetto_id=cliente["id"]))
    caricati = _carica(sessione, altro.versione_corrente_id, ("pianta.png", _png()))
    with pytest.raises(service.ErrorePreventivi, match="non trovato"):
        allegati.proponi(sessione, preventivo.versione_corrente_id,
                         RichiestaProposta(documenti=[caricati[0].documento_id]))


def test_api_solo_ufficio_e_amministratore(client, token_di, preventivo, sessione):
    sessione.commit()
    agente = token_di(client, Ruolo.AGENTE)
    ufficio = token_di(client, Ruolo.UFFICIO)
    url = f"/api/preventivi/versioni/{preventivo.versione_corrente_id}/allegati"
    file = {"file": ("pianta.png", _png(), "image/png")}
    assert client.post(url, files=file, headers=agente).status_code == 403
    risposta = client.post(url, files=file, headers=ufficio)
    assert risposta.status_code == 201 and risposta.json()[0]["nome"] == "pianta.png"
    assert client.get("/api/preventivi/allegati/articoli", headers=agente).status_code == 403
    articoli = client.get("/api/preventivi/allegati/articoli", headers=ufficio).json()
    assert any(a["codice"] == POLICARBONATO for a in articoli)


# ---------- Meno domande, scelte di base (22/12/2026) ----------


def _prezzata(sessione, codice, **altro):
    return allegati.prezza_posizione(sessione, PosizioneProposta(
        articolo_id=_articolo(sessione, codice).id, larghezza_mm=1200, altezza_mm=1400, **altro))


def test_al_massimo_cinque_domande_e_istruzioni(sessione, preventivo, modello):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("foto.jpg", _png()))
    modello.posizioni = {"posizioni": [], "domande": [f"Domanda {i}?" for i in range(9)], "note": None}
    proposta = allegati.proponi(sessione, v, RichiestaProposta(documenti=[caricati[0].documento_id]))
    assert proposta.domande == [f"Domanda {i}?" for i in range(5)]
    assert "Al massimo 5 in tutto" in modello.chiamate[0][1]


def test_scelte_di_base_come_ipotesi_e_trasporto(sessione):
    pos = _prezzata(sessione, "TOM-SERR-2-ANTE-DK-TEST")
    di_base = {v.opzione for v in pos.varianti if v.di_base}
    assert {"TOM_PROFILI_NEW", "TOM_VETRI", "TOM_TINTA_NEW", "TOM_TRASPORTO"} <= di_base
    assert not pos.problemi and not pos.avvisi
    # Il trasporto tolto dall'ufficio non torna; le obbligatorie sì.
    senza = allegati.prezza_posizione(sessione, pos.model_copy(update={
        "varianti": [v for v in pos.varianti if v.opzione not in ("TOM_TRASPORTO", "TOM_VETRI")]}))
    opzioni = {v.opzione for v in senza.varianti}
    assert "TOM_TRASPORTO" not in opzioni and "TOM_VETRI" in opzioni
    assert pos.prezzo_unitario - senza.prezzo_unitario == D("10")


def test_persiana_e_acciaio_dicono_cosa_scegliere(sessione):
    persiana = _prezzata(sessione, "TOM-PERS-FIN-2-AN-LAM-FI")
    assert persiana.problemi and persiana.da_scegliere == ["TOM_PROFILO_PERSIAN"]
    acciaio = _prezzata(sessione, "TOM-SER-ACCI-FIN-1-ANTA")
    assert acciaio.problemi and acciaio.da_scegliere == ["TOM_PROFILI_ACCIAIO"]


def test_inserisce_le_ante_giuste(sessione, preventivo):
    v = preventivo.versione_corrente_id
    caricati = _carica(sessione, v, ("pianta.png", _png()))
    versione = allegati.inserisci(sessione, v, RichiestaInserimento(
        documenti=[caricati[0].documento_id],
        posizioni=[_prezzata(sessione, "TOM-SERR-2-ANTE-DK-TEST"), _prezzata(sessione, "TOM-SERR-1-ANTA-FISSA")]))
    ante = [[(a["apertura"], a["lato"]) for a in r.configurazione_snapshot["ante"]]
            for r in versione.righe if r.tipo == TipoRiga.PRODOTTO_CONFIGURATO]
    assert ante == [[("battente", "sinistra"), ("battente", "destra")], [("fissa", None)]]
    assert any(r.voce == "TOM_TRASPORTO" for r in versione.righe)
