"""Vetri Leali Vetri con base 3+3 / argon / 3+3 (specifica 03, Allegato N)."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.tests.test_materiali import BASE, _dati, _prodotto


def test_vetri_e_maggiorazioni(sessione):
    attesi = {"DOPPIO": None, "ACUSTICO": "+18 €/m²", "SICUREZZA": "+49 €/m²", "TRIPLO": "+42 €/m²",
              "TRIPLO_SATINATO": "+58 €/m²", "TRIPLO_ACUSTICO": "+102 €/m²", "ALTRO": None}
    for codice in ("ALU-C77K", "PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        vetro = {o.codice: o for o in service.get_prodotto(sessione, _prodotto(sessione, codice).id).opzioni}["VETRO"]
        assert {v.codice: v.maggiorazione for v in vetro.valori} == attesi  # STRATIFICATO archiviato
        doppio = next(v for v in vetro.valori if v.codice == "DOPPIO")
        assert doppio.nome == "Doppio stratificato 3+3 / argon / 3+3 basso emissivo"


def test_prezzo_triplo_acustico(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"]}
    base = service.calcola_prezzo(sessione, _dati(c77k, scelte))
    acustico = service.calcola_prezzo(sessione, _dati(c77k, {**scelte, "VETRO": ["TRIPLO_ACUSTICO"]}))
    assert base.listino_codice == "LIS-2027-06"
    # 102 €/m² × 1,68 m² = 171,36 €
    assert acustico.prezzo_unitario - base.prezzo_unitario == Decimal("171.36")


def test_cassonetto_senza_righe(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "TAPPARELLA": ["SERA_PVC"], "CASSONETTO": ["LEGNO"]}
    esterno = service.anteprima(sessione, _dati(c77k, scelte)).disegno_esterno
    senza = service.anteprima(sessione, _dati(c77k, {**BASE, "FINITURA": ["VERNICIATO"]})).disegno_esterno
    assert esterno.count("<line") == senza.count("<line")  # il cassonetto non aggiunge righe


def test_fisso_senza_cerniere_ne_maniglia(sessione, c77k):
    from app.modules.configuratore.schemas import Anta, AperturaAnta

    fisso = [Anta(apertura=AperturaAnta.FISSA)]
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "CERNIERE": ["SCOMPARSA"], "MANIGLIA": ["NOVAE"]}
    a = service.anteprima(sessione, _dati(c77k, scelte, ante=fisso))
    assert not a.validazione.bloccante
    assert not any(v.descrizione.startswith(("Cerniere", "Maniglia")) for v in a.prezzo.voci)
    assert "Cerniere" not in a.descrizione and "Maniglia" not in a.descrizione
    senza = {k: v for k, v in scelte.items() if k not in ("CERNIERE", "MANIGLIA")}
    assert not service.valida_configurazione(sessione, _dati(c77k, senza, ante=fisso)).bloccante


def test_fisso_senza_ferramenta_zanzariera_e_tapparella(sessione, c77k):
    from app.modules.configuratore.schemas import Anta, AperturaAnta

    fisso = [Anta(apertura=AperturaAnta.FISSA)]
    base = {**BASE, "FINITURA": ["VERNICIATO"], "ACCESSORI": ["VENEZIANA_25"]}
    scelte = {**base, "ACCESSORI": ["RC2", "VENEZIANA_25"], "ZANZARIERA": ["NEOSCENICA_VERTICALE"],
              "TAPPARELLA": ["SERA_PVC"], "CASSONETTO": ["MONOBLOCCO"], "POSA_MONOBLOCCO": ["ALPAC"],
              "SCURO": ["ALLUMINIO"], "ANTE_SCURO": ["ANTE_2"], "TIPO_SCURO": ["ANTONE"]}
    con = service.anteprima(sessione, _dati(c77k, scelte, ante=fisso))
    senza = service.anteprima(sessione, _dati(c77k, base, ante=fisso))
    assert not con.validazione.bloccante
    assert con.prezzo.prezzo_unitario == senza.prezzo.prezzo_unitario  # resta solo la veneziana
    assert any(v.descrizione.startswith("Accessori") for v in con.prezzo.voci)
