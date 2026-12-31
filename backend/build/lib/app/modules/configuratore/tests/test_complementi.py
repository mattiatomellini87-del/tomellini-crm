"""Complementi (specifica 03, Allegato G): zanzariere Bettio Neoscenica, tapparelle Seraplastic, scuri."""

from decimal import Decimal

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Gravita
from app.modules.configuratore.schemas import Anta
from app.modules.configuratore.tests.test_materiali import BAT, BASE, SX, _dati, _prodotto


def _prezzo(sessione, prodotto_id, scelte, **misure):
    return service.calcola_prezzo(sessione, _dati(prodotto_id, scelte, **misure))


def _problemi(sessione, prodotto_id, scelte, **misure):
    esito = service.valida_configurazione(sessione, _dati(prodotto_id, scelte, **misure))
    return {p.messaggio: p.gravita for p in esito.problemi}


def test_opzioni_su_tutti_i_serramenti_tranne_tagliafuoco(sessione):
    for codice in ("ALU-C77K", "PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        opzioni = {o.codice: o for o in service.get_prodotto(sessione, _prodotto(sessione, codice).id).opzioni}
        assert {v.codice for v in opzioni["ZANZARIERA"].valori} == {
            "NESSUNA", "NEOSCENICA_VERTICALE", "NEOSCENICA_ORIZZONTALE"}
        assert {v.codice for v in opzioni["TAPPARELLA"].valori} == {"NESSUNA", "SERA_ALLUMINIO", "SERA_PVC"}
        assert {v.codice for v in opzioni["SCURO"].valori} == {"NESSUNO", "ALLUMINIO", "LEGNO"}
        # la zanzariera generica degli accessori è archiviata (G.5)
        assert "ZANZARIERA" not in {v.codice for v in opzioni["ACCESSORI"].valori}
    rei = {o.codice for o in service.get_prodotto(sessione, _prodotto(sessione, "REI-ACC").id).opzioni}
    assert not rei & {"ZANZARIERA", "TAPPARELLA", "SCURO"}


def test_prezzo_tapparella_con_minimo_proprio(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"]}
    senza = _prezzo(sessione, c77k, scelte)
    con = _prezzo(sessione, c77k, {**scelte, "TAPPARELLA": ["SERA_ALLUMINIO"]})
    # 1.200 × 1.400 = 1,68 m², minimo 1,7 m² → 53 × 1,7 = 90,10 € (fattura, Allegato K, +20% Allegato M)
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("90.10")
    voce = next(v for v in con.voci if v.descrizione.startswith("Tapparella"))
    assert "stima da internet" not in voce.calcolo


def test_percentuali_della_finestra_non_toccano_i_complementi(sessione):
    legno = _prodotto(sessione, "LEG-78")
    scelte = {**BASE, "FINITURA": ["LACCATO"], "ESSENZA": ["HEMLOCK"]}
    senza = _prezzo(sessione, legno.id, scelte)
    con = _prezzo(sessione, legno.id, {**scelte, "SCURO": ["LEGNO"], "ZANZARIERA": ["NEOSCENICA_ORIZZONTALE"]})
    # scuro legno 456 × 1,68 = 766,08; zanzariera orizzontale 150 × 2,0 (minimo) = 300,00; niente +10% +10%
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("1066.08")


def test_regole(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"]}
    arco = {**scelte, "FORMA": ["ARCO_TUTTO_SESTO"], "TAPPARELLA": ["SERA_PVC"], "SCURO": ["LEGNO"]}
    messaggi = _problemi(sessione, c77k, arco)
    assert messaggi["La tapparella si monta solo su finestre rettangolari"] == Gravita.BLOCCA
    assert messaggi[
        "Scuro su finestra ad arco o a trapezio: misura da verificare con l'ufficio tecnico"] == Gravita.FUORI_STANDARD
    assert messaggi["Tapparella e scuro insieme: controlla che servano entrambi"] == Gravita.AVVISO
    # R27 archiviata con la predisposizione avvolgibile (Mattia, 14/12/2026).
    assert "Con la tapparella di solito serve la predisposizione avvolgibile" not in messaggi
    accessori = {o.codice: o for o in service.get_prodotto(sessione, c77k).opzioni}["ACCESSORI"]
    assert "AVVOLGIBILE" not in {v.codice for v in accessori.valori}

    larga = {**scelte, "ZANZARIERA": ["NEOSCENICA_VERTICALE"], "TIPOLOGIA": ["ANTE_2"]}
    messaggi = _problemi(sessione, c77k, larga, larghezza=2000)
    assert any(m.startswith("Zanzariera verticale oltre") for m in messaggi)


def test_descrizione_senza_complementi_non_scelti(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ZANZARIERA": ["NESSUNA"], "TAPPARELLA": ["SERA_PVC"],
              "SCURO": ["NESSUNO"]}
    anteprima = service.anteprima(sessione, _dati(c77k, scelte))
    assert "Tapparella: Seraplastic PVC" in anteprima.descrizione
    assert "Zanzariera" not in anteprima.descrizione and "Scuro" not in anteprima.descrizione


def test_disegno_complementi(sessione, c77k):
    """Allegato H: complementi nel disegno, simboli di apertura neri."""
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"]}
    semplice = service.anteprima(sessione, _dati(c77k, scelte)).disegno_interno
    assert 'stroke="#1A1A1A"' in semplice and "url(#rete)" not in semplice
    con = service.anteprima(sessione, _dati(c77k, {
        **scelte, "TAPPARELLA": ["SERA_PVC"], "ZANZARIERA": ["NEOSCENICA_VERTICALE"], "SCURO": ["LEGNO"]}))
    for svg in (con.disegno_interno, con.disegno_esterno):
        assert "url(#rete)" in svg
        assert svg.count("<rect") > semplice.count("<rect") + 4  # cassonetti, guide e ante dello scuro
    # il disegno si allarga per far stare gli scuri aperti ai lati
    vista = lambda s: float(s.split('viewBox="')[1].split()[2])  # noqa: E731
    assert vista(con.disegno_interno) > vista(semplice) + 1200


def test_cassonetto_in_legno_con_la_tapparella(sessione, c77k):
    # Mattia 14/12/2026: cassonetto in legno 100 €/m sulla larghezza, minimo 1 m, colore come il serramento.
    for codice in ("ALU-C77K", "PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        opzioni = {o.codice: o for o in service.get_prodotto(sessione, _prodotto(sessione, codice).id).opzioni}
        assert {v.codice for v in opzioni["CASSONETTO"].valori} == {"NESSUNO", "LEGNO", "MONOBLOCCO"}
        colori = opzioni["COLORE_CASSONETTO"]
        assert next(v for v in colori.valori if v.id == colori.predefinito_id).codice == "COME_SERRAMENTO"
        assert "RAL_7016" in {v.codice for v in colori.valori}
    rei = {o.codice for o in service.get_prodotto(sessione, _prodotto(sessione, "REI-ACC").id).opzioni}
    assert "CASSONETTO" not in rei

    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"], "TAPPARELLA": ["SERA_PVC"]}
    senza = _prezzo(sessione, c77k, scelte)
    con = _prezzo(sessione, c77k, {**scelte, "CASSONETTO": ["LEGNO"], "COLORE_CASSONETTO": ["COME_SERRAMENTO"]})
    assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("144.00")  # 120 × 1,2 m (Allegato M)
    stretta = {**scelte, "TIPOLOGIA": ["ANTE_1"], "CASSONETTO": ["LEGNO"]}
    piccola = _prezzo(sessione, c77k, stretta, ante=[Anta(apertura=BAT, lato=SX)], larghezza=800)
    voce = next(v for v in piccola.voci if v.descrizione.startswith("Cassonetto"))
    assert voce.importo == Decimal("120.00")  # minimo 1 m (120 €/m, Allegato M)
    # il colore diverso non costa di più
    antracite = _prezzo(sessione, c77k, {**scelte, "CASSONETTO": ["LEGNO"], "COLORE_CASSONETTO": ["RAL_7016"]})
    assert antracite.prezzo_unitario == con.prezzo_unitario


def test_cassonetto_senza_tapparella_blocca(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"], "CASSONETTO": ["LEGNO"]}
    messaggio = "Il cassonetto si sceglie solo con la tapparella"
    assert _problemi(sessione, c77k, scelte)[messaggio] == Gravita.BLOCCA
    assert _problemi(sessione, c77k, {**scelte, "TAPPARELLA": ["NESSUNA"]})[messaggio] == Gravita.BLOCCA
    assert messaggio not in _problemi(sessione, c77k, {**scelte, "TAPPARELLA": ["SERA_PVC"]})


def test_disegno_cassonetto_colorato_e_sporgente(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"], "TAPPARELLA": ["SERA_PVC"],
              "CASSONETTO": ["LEGNO"], "COLORE_CASSONETTO": ["RAL_7016"]}
    esterno = service.anteprima(sessione, _dati(c77k, scelte)).disegno_esterno
    assert 'fill="#383E42"' in esterno  # antracite RAL 7016
    assert 'width="1500.0" height="250.0"' in esterno  # 1.200 + 15 cm per lato


def test_scuri_ante_tipologia_e_ferramenta(sessione, c77k):
    # Allegati J e M (listini AluK + 20%, 14/12/2026): ferramenta T34 1 anta 76, 2 ante 143, a libro 190;
    # lamelle 45P fisse +13 €/m², orientabili +103 €/m² (minimo 1,5 m²); scuro alluminio T34 293 €/m².
    for codice in ("ALU-C77K", "PVC-VEKA76", "LEG-78", "ACC-EBE85"):
        opzioni = {o.codice: o for o in service.get_prodotto(sessione, _prodotto(sessione, codice).id).opzioni}
        assert {v.codice for v in opzioni["ANTE_SCURO"].valori} == {"ANTE_1", "ANTE_2", "LIBRO"}
        assert {v.codice for v in opzioni["TIPO_SCURO"].valori} == {"ANTONE", "LAMELLE_FISSE", "LAMELLE_ORIENTABILI"}
    base = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"]}
    scuro = {**base, "SCURO": ["LEGNO"], "TIPO_SCURO": ["ANTONE"]}
    senza = _prezzo(sessione, c77k, {**scuro, "SCURO": ["NESSUNO"], "TIPO_SCURO": []})
    for ante, ferramenta in (("ANTE_1", "76"), ("ANTE_2", "143"), ("LIBRO", "190")):
        con = _prezzo(sessione, c77k, {**scuro, "ANTE_SCURO": [ante]})
        # scuro legno 456 × 1,68 = 766,08 + ferramenta
        assert con.prezzo_unitario - senza.prezzo_unitario == Decimal("766.08") + Decimal(ferramenta)
    alluminio = _prezzo(sessione, c77k, {**scuro, "SCURO": ["ALLUMINIO"], "ANTE_SCURO": ["ANTE_2"]})
    assert alluminio.prezzo_unitario - senza.prezzo_unitario == Decimal("492.24") + Decimal("143")  # 293 × 1,68
    lamelle = _prezzo(sessione, c77k, {**scuro, "ANTE_SCURO": ["ANTE_2"], "TIPO_SCURO": ["LAMELLE_ORIENTABILI"]})
    fisse = _prezzo(sessione, c77k, {**scuro, "ANTE_SCURO": ["ANTE_2"], "TIPO_SCURO": ["LAMELLE_FISSE"]})
    antone = _prezzo(sessione, c77k, {**scuro, "ANTE_SCURO": ["ANTE_2"]})
    assert lamelle.prezzo_unitario - antone.prezzo_unitario == Decimal("173.04")  # 103 × 1,68
    assert fisse.prezzo_unitario - antone.prezzo_unitario == Decimal("21.84")  # 13 × 1,68


def test_scuri_regole(sessione, c77k):
    base = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"]}
    assert _problemi(sessione, c77k, {**base, "ANTE_SCURO": ["ANTE_2"]})[
        "Ante e tipologia dello scuro solo con lo scuro"] == Gravita.BLOCCA
    problemi = _problemi(sessione, c77k, {**base, "SCURO": ["ALLUMINIO"]})
    assert problemi["Scuro: indica le ante (1, 2 o a libro)"] == Gravita.BLOCCA
    assert problemi["Scuro: indica la tipologia (antone o lamelle)"] == Gravita.BLOCCA
    ok = _problemi(sessione, c77k, {**base, "SCURO": ["ALLUMINIO"], "ANTE_SCURO": ["LIBRO"], "TIPO_SCURO": ["ANTONE"]})
    assert not any("curo" in m and g == Gravita.BLOCCA for m, g in ok.items())


def test_disegno_scuro_a_libro_con_lamelle(sessione, c77k):
    base = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"], "SCURO": ["LEGNO"]}
    libro = service.anteprima(sessione, _dati(c77k, {**base, "ANTE_SCURO": ["LIBRO"],
                                                     "TIPO_SCURO": ["LAMELLE_FISSE"]})).disegno_esterno
    due = service.anteprima(sessione, _dati(c77k, {**base, "ANTE_SCURO": ["ANTE_2"],
                                                   "TIPO_SCURO": ["ANTONE"]})).disegno_esterno
    assert libro.count('width="300.0" height="1400.0"') == 4  # 2 + 2 pannelli da 300 mm
    assert due.count('width="600.0" height="1400.0"') >= 2
