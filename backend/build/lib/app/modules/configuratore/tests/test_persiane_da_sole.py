"""Persiane vendute da sole (specifica 03, Allegato AB): disegno proprio, lato persiana, profilo obbligatorio."""

from app.modules.configuratore import disegno, persiane, service
from app.modules.configuratore.schemas import Anta, DatiConfigurazione, Gravita


def _persiana(sessione, codice, larghezza=1000, altezza=1400, ante=None, profilo="T34_TEST", tinta="PVC_TINTA_LEGNO"):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice == codice)
    scelte = {"TOM_TINTA_SCURI_NEW": [tinta]}
    if profilo:
        scelte["TOM_PROFILO_PERSIAN"] = [profilo]
    return DatiConfigurazione(prodotto_id=p.id, larghezza_mm=larghezza, altezza_mm=altezza, ante=ante or [],
                              scelte=[{"opzione": k, "valori": v} for k, v in scelte.items()])


def test_profilo_adatto_al_tipo():
    assert persiane.profilo_non_adatto("Persiana finestra a 2 ante ANTONE",
                                       "Profilo AluK T34 - SOLO PERSIANE A LIBRO")
    assert not persiane.profilo_non_adatto("Persiana finestra 2 ante LIBRO", "Profilo AluK T34 - SOLO PERSIANE A LIBRO")
    assert not persiane.profilo_non_adatto("Persiana finestra a 2 ante A DOGHE",
                                           "Profilo AluK T34 - SOLO PERSIANE AD ANTONE")
    assert not persiane.profilo_non_adatto("Persiana finestra a 2 ante A LAMELLE APRIBILI E BUGNE",
                                           "Profilo persiana legno abete - SOLO PERSIANE A LAMELLE APRIBILI E BUGNA")
    assert persiane.profilo_non_adatto("Persiana finestra a 1 anta A LAMELLE",
                                       "Profilo AluK 45P - SOLO PERSIANE A LAMELLE APRIBILI")
    assert not persiane.profilo_non_adatto("Persiana finestra a 2 ante ANTONE", "Profilo Persiana lamiera grecata")


def test_disegno_da_sola():
    due = disegno.svg_persiana(1200, 1400, 1, 1, "ANTONE")
    assert "Persiana 1200" in due and ">1200 mm</text>" in due and "stroke-dasharray" not in due
    libro = disegno.svg_persiana(1200, 1400, 2, 2, "ANTONE", libro=True)
    assert "stroke-dasharray" in libro  # piega delle ante a libro
    assert libro.count("<rect") > due.count("<rect")
    lamelle = disegno.svg_persiana(1200, 1400, 1, 1, "LAMELLE_ORIENTABILI")
    assert lamelle.count("<line") > due.count("<line")


def test_persiana_da_sola(sessione):
    p = next(x for x in service.elenca_prodotti(sessione) if x.codice == "TOM-PERS-P-FIN-3-ANTE")
    assert p.tipo_disegno == "persiana" and p.persiana.con_lato and p.persiana.principale == 2
    d = _persiana(sessione, "TOM-PERS-P-FIN-3-ANTE", 1400, 2200)
    esito = service.anteprima(sessione, d)
    assert "Persiana 1400" in esito.disegno_esterno
    assert "Persiana: 2 ante a sinistra, 1 anta a destra (viste dall'esterno)" in esito.descrizione
    d = d.model_copy(update={"ante": [Anta(apertura="fissa", lato="destra")]})
    esito_destra = service.anteprima(sessione, d)
    assert "Persiana: 1 anta a sinistra, 2 ante a destra" in esito_destra.descrizione
    assert esito_destra.prezzo.prezzo_totale == esito.prezzo.prezzo_totale  # il lato non cambia il prezzo
    c = service.salva_configurazione(sessione, d)
    assert [a.lato.value for a in c.ante] == ["destra"]
    assert "Persiana 1400" in service.disegno_configurazione(sessione, c.id, "esterno")


def test_ante_uguali_senza_lato(sessione):
    esito = service.anteprima(sessione, _persiana(sessione, "TOM-PERS-2-ANTE-TEST"))
    assert "Persiana:" not in esito.descrizione and "Persiana 1000" in esito.disegno_esterno
    assert service._Lavoro(sessione, _persiana(sessione, "TOM-PERS-2-ANTE-TEST")).ante[0].lato is None


def test_profilo_obbligatorio(sessione):
    senza = service.anteprima(sessione, _persiana(sessione, "TOM-PERS-2-ANTE-TEST", profilo=None))
    assert senza.validazione.bloccante
    assert any("profilo" in p.messaggio.lower() for p in senza.validazione.problemi)
    con = service.anteprima(sessione, _persiana(sessione, "TOM-PERS-2-ANTE-TEST"))
    assert not con.validazione.bloccante


def test_avviso_profilo_di_altro_tipo(sessione):
    esito = service.anteprima(sessione, _persiana(sessione, "TOM-PERS-2-ANTE-TEST", profilo="PERS_T34_LIBRO"))
    avvisi = [p for p in esito.validazione.problemi if p.gravita == Gravita.AVVISO and "Profilo per persiane" in p.messaggio]
    assert avvisi and not esito.validazione.bloccante
    giusto = service.anteprima(sessione, _persiana(sessione, "TOM-PERS-2-ANTE-TEST"))
    assert not [p for p in giusto.validazione.problemi if "Profilo per persiane" in p.messaggio]
