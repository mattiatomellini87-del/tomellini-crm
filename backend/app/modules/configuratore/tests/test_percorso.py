"""Percorso guidato (specifica 03, Allegato C): ante, colori, sopraluce, disegno e passaggi."""

from decimal import Decimal

from sqlalchemy import text

from app.core.schemas import Ruolo
from app.modules.configuratore import disegno, service
from app.modules.configuratore.schemas import Anta, AperturaAnta, LatoCerniere, PassoPercorso, StatoConfigurazione

AR, BAT, FIS, RIB = AperturaAnta.ANTA_RIBALTA, AperturaAnta.BATTENTE, AperturaAnta.FISSA, AperturaAnta.RIBALTA
SX, DX = LatoCerniere.SINISTRA, LatoCerniere.DESTRA


def _ante(*aperture_lati, larghezze=None):
    larghezze = larghezze or [None] * len(aperture_lati)
    return [Anta(apertura=a, lato=lato, larghezza_mm=w) for (a, lato), w in zip(aperture_lati, larghezze, strict=True)]


def test_prodotto_ha_passi_e_campioni(sessione, c77k):
    p = service.get_prodotto(sessione, c77k)
    opzioni = {o.codice: o for o in p.opzioni}
    assert "COLORE_INT" not in opzioni and "COLORE_EST" not in opzioni  # archiviate, non cancellate
    assert opzioni["USO"].passo == PassoPercorso.PRODOTTO
    assert opzioni["COLORE_INTERNO"].passo == PassoPercorso.COLORI
    assert not opzioni["TIPOLOGIA"].visibile and not opzioni["APERTURA"].visibile
    antracite = next(v for v in opzioni["COLORE_ESTERNO"].valori if v.codice == "RAL_7016")
    assert antracite.colore_hex == "#383E42"
    assert [o.codice for o in p.opzioni][:7] == [
        "USO", "FORMA", "FRECCIA_ARCO", "TIPOLOGIA", "ALTEZZA_MINORE", "LATO_ALTO", "SOPRALUCE"
    ]
    archiviata = sessione.execute(
        text("SELECT cfg_opz_stato FROM configuratore.opzioni WHERE cfg_opz_codice = 'COLORE_EST'")
    ).scalar()
    assert archiviata == "archiviata"


def test_ante_danno_tipologia_e_apertura_e_stesso_prezzo(sessione, dati):
    # 2 ante uguali, anta-ribalta: stesso prezzo dell'esempio dell'Allegato B (1.041,00 €).
    ante = _ante((AR, SX), (BAT, DX))
    prezzo = service.calcola_prezzo(sessione, dati(scelte={"POSA": ["POSA_RIMOZIONE"]}, ante=ante))
    assert prezzo.prezzo_unitario == Decimal("1321.56")


def test_tutte_fisse_e_vasistas(sessione, dati):
    fisso = service.anteprima(sessione, dati(ante=_ante((FIS, None))))
    assert not fisso.validazione.bloccante
    assert "Fisso" in fisso.descrizione
    vasistas = service.anteprima(sessione, dati(larghezza=800, altezza=600, ante=_ante((RIB, None))))
    assert "Vasistas" in vasistas.descrizione


def test_lato_cerniere_obbligatorio(sessione, dati):
    esito = service.valida_configurazione(sessione, dati(ante=_ante((BAT, None), (BAT, DX))))
    assert esito.bloccante
    assert any("Anta 1: indica il lato" in p.messaggio for p in esito.problemi)


def test_larghezze_ante_e_somma(sessione, dati):
    # Ante diverse: la più larga (1.550 mm) supera i 1.500 mm del sistema → fuori standard (R1).
    esito = service.valida_configurazione(
        sessione, dati(larghezza=2000, ante=_ante((FIS, None), (BAT, DX), larghezze=[450, 1550]))
    )
    assert any(p.gravita == "fuori_standard" and "Larghezza anta" in p.messaggio for p in esito.problemi)
    sbagliata = service.valida_configurazione(sessione, dati(ante=_ante((FIS, None), (BAT, DX), larghezze=[500, 500])))
    assert sbagliata.bloccante
    # Una sola larghezza indicata: l'altra anta prende il resto.
    ok = service.valida_configurazione(sessione, dati(ante=_ante((FIS, None), (BAT, DX), larghezze=[500, None])))
    assert not ok.bloccante


def test_altro_ral_chiede_il_codice(sessione, dati):
    assert service.valida_configurazione(sessione, dati(scelte={"COLORE_INTERNO": ["ALTRO"]})).bloccante
    ok = service.valida_configurazione(sessione, dati(scelte={"COLORE_INTERNO": ["ALTRO"]}, testi={"COLORE_ALTRO": "RAL 3003"}))
    assert not ok.bloccante


def test_sopraluce_vuole_altezza(sessione, dati):
    ante = _ante((AR, SX))
    assert service.valida_configurazione(sessione, dati(scelte={"SOPRALUCE": ["SOPRALUCE_FISSO"]}, ante=ante)).bloccante
    ok = service.valida_configurazione(
        sessione, dati(scelte={"SOPRALUCE": ["SOPRALUCE_FISSO"]}, ante=ante, sopraluce_mm=400)
    )
    assert not ok.bloccante


def test_salva_ante_e_nuova_versione(sessione, dati):
    ante = _ante((AR, SX), (BAT, DX), larghezze=[700, 500])
    c = service.salva_configurazione(sessione, dati(ante=ante, scelte={"COLORE_ESTERNO": ["RAL_7016"]}))
    assert [a.larghezza_mm for a in c.ante] == [700, 500]
    assert c.ante[0].lato == SX
    assert "1) 700 mm anta-ribalta, cerniere a sinistra" in c.descrizione
    colore = next(o for o in c.opzioni if o.opzione_codice == "COLORE_ESTERNO")
    assert colore.valore_codice == "RAL_7016" and colore.passo == PassoPercorso.COLORI
    service.segna_in_uso(sessione, c.id)
    nuova = service.nuova_versione(sessione, c.id)
    assert nuova.ante == c.ante and nuova.stato == StatoConfigurazione.BOZZA


def test_disegno(sessione, dati):
    a = service.anteprima(sessione, dati(ante=_ante((AR, SX), (FIS, None)), scelte={"COLORE_ESTERNO": ["RAL_7016"]}))
    assert a.disegno_interno.startswith("<svg") and "#F1ECE1" in a.disegno_interno
    assert "#383E42" in a.disegno_esterno
    c = service.salva_configurazione(sessione, dati())
    svg = service.disegno_configurazione(sessione, c.id, "interno")
    assert svg.startswith("<svg") and "1200 mm" in svg


def test_disegno_specchiato_dall_esterno():
    ante = [disegno.AntaDisegno(400, "battente", "sinistra"), disegno.AntaDisegno(800, "fissa", None)]
    interno = disegno.svg(1200, 1400, ante, lato_vista="interno")
    esterno = disegno.svg(1200, 1400, ante, lato_vista="esterno")
    assert interno != esterno and ">F</text>" in esterno


def test_api_disegno(client, token_di, dati):
    h = token_di(client, Ruolo.UFFICIO, "ufficio@prova.test")
    r = client.post("/api/configuratore/configurazioni", json=dati().model_dump(mode="json"), headers=h)
    cid = r.json()["id"]
    d = client.get(f"/api/configuratore/configurazioni/{cid}/disegno?lato=esterno", headers=h)
    assert d.status_code == 200 and d.headers["content-type"].startswith("image/svg+xml")


def test_avvisi_dicono_il_passaggio(sessione, dati):
    # Altezza oltre il limite → misure; bicolore senza colore esterno → colori; lato mancante → apertura;
    # cerniere a scomparsa oltre 150 kg → apertura, dove si scelgono le cerniere (kit peso compreso dal 14/12/2026).
    esito = service.valida_configurazione(sessione, dati(altezza=2600))
    assert {p.passo for p in esito.problemi} == {PassoPercorso.MISURE}
    esito = service.valida_configurazione(sessione, dati(scelte={"FINITURA": ["VERNICIATO_BICOLORE"]}))
    assert any(p.passo == PassoPercorso.COLORI for p in esito.problemi)
    esito = service.valida_configurazione(sessione, dati(ante=_ante((BAT, None))))
    assert esito.problemi[0].passo == PassoPercorso.APERTURA
    pesante = dati(larghezza=1500, altezza=2900, scelte={"VETRO": ["TRIPLO"], "CERNIERE": ["SCOMPARSA"]},
                   ante=_ante((BAT, SX)))
    esito = service.valida_configurazione(sessione, pesante)
    assert any("150 kg" in p.messaggio and p.passo == PassoPercorso.APERTURA for p in esito.problemi)


def test_punta_del_simbolo_sul_lato_maniglia():
    """Battente con cerniere a sinistra: le linee si chiudono a destra, dove c'è la maniglia (Mattia, 07/12)."""
    import re

    svg = disegno.svg(1000, 1400, [disegno.AntaDisegno(1000, "battente", "sinistra")])
    linee = [tuple(map(float, m)) for m in re.findall(r'<line x1="([\d.]+)" y1="([\d.]+)" x2="([\d.]+)" y2="([\d.]+)"', svg)]
    assert len(linee) == 2
    assert all(x2 > x1 for x1, _, x2, _ in linee)
    assert linee[0][2] == linee[1][2]  # le due linee finiscono nello stesso punto, a destra


def test_duplica_configurazione_indipendente(sessione, dati):
    ante = _ante((AR, SX), (BAT, DX))
    originale = service.salva_configurazione(sessione, dati(ante=ante, sopraluce_mm=None, quantita=3))
    service.segna_in_uso(sessione, originale.id)
    copia = service.duplica_configurazione(sessione, originale.id)
    assert copia.id != originale.id and copia.codice != originale.codice and copia.versione == 1
    assert copia.stato == StatoConfigurazione.BOZZA and copia.quantita == 3
    assert [a.apertura for a in copia.ante] == [AR, BAT]
    assert copia.prezzo_unitario_listino == originale.prezzo_unitario_listino
    assert service.get_configurazione(sessione, originale.id).stato == StatoConfigurazione.IN_USO
