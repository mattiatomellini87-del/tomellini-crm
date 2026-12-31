"""Aperture nuove, traversi, inglesine, quote e peso dell'anta (specifica 03, Allegato Q)."""

from decimal import Decimal

from app.modules.configuratore import disegno, regole, service
from app.modules.configuratore.schemas import Anta, DatiConfigurazione, Gravita


def _tom(sessione, codice_esterno, larghezza, altezza, ante, cambia=None):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice_esterno == codice_esterno)
    dettaglio = service.get_prodotto(sessione, p.id)
    scelte = {o.codice: [v.codice for v in o.valori if v.id == o.predefinito_id] for o in dettaglio.opzioni}
    scelte.update(cambia or {})
    return DatiConfigurazione(
        prodotto_id=p.id, larghezza_mm=larghezza, altezza_mm=altezza, ante=ante,
        scelte=[{"opzione": k, "valori": v} for k, v in scelte.items()],
    )


def test_simboli_delle_aperture_nuove():
    A = disegno.AntaDisegno
    svg = disegno.svg(2400, 1500, [
        A(600, "scorrevole", "destra"), A(600, "alzante_scorrevole", "sinistra"),
        A(600, "bilico_orizzontale", None), A(600, "fissa_telaio", None),
    ])
    assert svg.count('fill="#1A1A1A"/>') >= 2  # punte delle frecce delle scorrevoli
    assert "stroke-dasharray" in svg  # asse del bilico
    # Quote di ogni anta sotto il disegno, oltre al totale.
    assert svg.count(">600</text>") == 4 and ">2400 mm</text>" in svg


def test_traversi_e_inglesine_tagliati_sul_vetro():
    svg = disegno.svg(1200, 1400, [disegno.AntaDisegno(1200, "battente", "sinistra", [700], 2, 3)])
    assert "<clipPath" in svg and 'clip-path="url(#vetro0-' in svg
    assert ">700</text>" in svg  # quota del traverso
    # Due disegni nella stessa pagina non condividono gli id.
    assert svg.split('clipPath id="')[1][:16] != disegno.svg(
        1200, 1400, [disegno.AntaDisegno(1200, "battente", "sinistra", [700])]
    ).split('clipPath id="')[1][:16]


def test_porta_a_spingere_tratteggiata_dall_interno():
    interno = disegno.svg(900, 2100, [disegno.AntaDisegno(900, "battente_esterna", "sinistra", antipanico=True)])
    esterno = disegno.svg(900, 2100, [disegno.AntaDisegno(900, "battente_esterna", "sinistra")], lato_vista="esterno")
    assert "stroke-dasharray" in interno
    assert "stroke-dasharray" not in esterno


def test_spessore_vetro_dal_nome():
    assert regole.spessore_vetro_mm("Doppio vetro 3+3 camera con gas 3+3 B.E. canalina calda") == 12
    assert regole.spessore_vetro_mm("Triplo vetro 3+3 / camera con gas Argon /4/ camera con gas Argon / 3+3 B.E.") == 16
    assert regole.spessore_vetro_mm("Vetro 4 camera 15 4") == 8
    assert regole.spessore_vetro_mm("Vetro 10mm temprato filo lucido 4 lati") == 10
    assert regole.spessore_vetro_mm("Valvola altimetrica") == 0


def test_limiti_peso():
    assert regole.limite_peso_anta("pvc", "battente", set()) == 130
    assert regole.limite_peso_anta("pvc", "battente", {"VEKA_MOTION_82"}) == 300
    assert regole.limite_peso_anta("alluminio", "porta", {"D77_TEST"}) == 150
    assert regole.limite_peso_anta("acciaio", "porta", set()) == 300
    assert regole.peso_anta_stimato(1000, 2000, 12, "pvc") == Decimal("75.0")  # 2 m² × 30 + 6 m × 2,5


def test_avviso_peso_anta_listino(sessione):
    pesante = "VETRO_66_C_6_C_66"  # triplo 6+6/6/6+6 = 30 mm, 75 kg/m²
    dati = _tom(sessione, "SERR PVC P FIN 1 ANT", 1000, 2400, [Anta(apertura="battente", lato="sinistra")],
                {"TOM_VETRI": [pesante]})
    esito = service.valida_configurazione(sessione, dati)
    avvisi = [p for p in esito.problemi if "peso stimato" in p.messaggio]
    assert avvisi and avvisi[0].gravita == Gravita.AVVISO and "130 kg" in avvisi[0].messaggio
    assert not esito.bloccante
    # Fissa: nessun avviso di peso.
    fissa = dati.model_copy(update={"ante": [Anta(apertura="fissa_telaio")]})
    assert not [p for p in service.valida_configurazione(sessione, fissa).problemi if "peso" in p.messaggio]


def test_scorrevole_chiede_il_verso(sessione):
    dati = _tom(sessione, "SCO 2 ANTE PVC", 2000, 2200, [Anta(apertura="scorrevole"), Anta(apertura="fissa")])
    esito = service.valida_configurazione(sessione, dati)
    assert any("verso di scorrimento" in p.messaggio for p in esito.problemi)
    assert esito.bloccante


def test_traverso_fuori_dall_anta_blocca(sessione):
    dati = _tom(sessione, "SERR PVC P FIN 1 ANT", 900, 2200,
                [Anta(apertura="battente", lato="destra", traversi_mm=[2500])])
    esito = service.valida_configurazione(sessione, dati)
    assert esito.bloccante and any("traverso" in p.messaggio for p in esito.problemi)


def test_anteprima_con_aperture_nuove(sessione):
    dati = _tom(sessione, "SCO 2 ANTE PVC", 2000, 2200, [
        Anta(apertura="alzante_scorrevole", lato="destra", inglesine_righe=2, inglesine_colonne=2),
        Anta(apertura="fissa_telaio"),
    ])
    esito = service.anteprima(sessione, dati)
    assert not esito.validazione.bloccante
    assert "<clipPath" in esito.disegno_interno


def test_prodotti_crm_aperture_nuove_come_battente(sessione, dati):
    # Per i prodotti CRM (C77K) le aperture nuove valgono come quelle di prima per regole e listino.
    d = dati(ante=[Anta(apertura="battente_esterna", lato="sinistra"), Anta(apertura="ribalta_maniglia_basso")])
    esito = service.anteprima(sessione, d)
    assert "a spingere" in esito.descrizione and "maniglia in basso" in esito.descrizione
