"""Materiali e nuovi prodotti (specifica 03, Allegato F): PVC VEKA 76, legno, acciaio EBE 85, tagliafuoco."""

from decimal import Decimal

import pytest

from app.modules.configuratore import service
from app.modules.configuratore.schemas import Anta, AperturaAnta, DatiConfigurazione, Gravita, LatoCerniere, Scelta

AR, BAT = AperturaAnta.ANTA_RIBALTA, AperturaAnta.BATTENTE
SX, DX = LatoCerniere.SINISTRA, LatoCerniere.DESTRA


def _prodotto(sessione, codice):
    return next(p for p in service.elenca_prodotti(sessione) if p.codice == codice)


def _dati(prodotto_id, scelte, ante=None, larghezza=1200, altezza=1400):
    return DatiConfigurazione(
        prodotto_id=prodotto_id, larghezza_mm=larghezza, altezza_mm=altezza, quantita=Decimal(1),
        scelte=[Scelta(opzione=k, valori=v) for k, v in scelte.items()],
        ante=ante or [Anta(apertura=AR, lato=SX), Anta(apertura=BAT, lato=DX)],
    )


BASE = {"USO": ["FINESTRA"], "VETRO": ["DOPPIO"], "COLORE_INTERNO": ["RAL_9010"], "MANIGLIA": ["STANDARD"],
        "POSA": ["SOLO_FORNITURA"], "CERNIERE": ["VISTA"]}


def test_un_materiale_per_sottocategoria(sessione):
    categorie = {c.codice: c for c in service.elenca_categorie(sessione)}
    for codice in ("SERRAMENTI_ALLUMINIO", "SERRAMENTI_PVC", "SERRAMENTI_LEGNO", "SERRAMENTI_ACCIAIO",
                   "SERRAMENTI_REI"):
        assert codice in categorie
    prodotti = {p.codice: p for p in service.elenca_prodotti(sessione)}
    assert prodotti["PVC-VEKA76"].categoria_id == categorie["SERRAMENTI_PVC"].id
    assert prodotti["ACC-EBE85"].categoria_id == categorie["SERRAMENTI_ACCIAIO"].id


@pytest.mark.parametrize("codice, scelte, atteso", [
    # Esempio dell'Allegato F.5: 2 ante anta-ribalta 1.200 × 1.400 (1,68 m²), solo fornitura.
    ("PVC-VEKA76", {"FINITURA": ["BIANCO_MASSA"]}, "826.56"),
    ("LEG-78", {"FINITURA": ["IMPREGNATO"], "ESSENZA": ["ABETE"]}, "1068.48"),
    ("ACC-EBE85", {"FINITURA": ["VERNICIATO"]}, "1995.84"),
])
def test_prezzi_esempio(sessione, codice, scelte, atteso):
    p = _prodotto(sessione, codice)
    prezzo = service.calcola_prezzo(sessione, _dati(p.id, {**BASE, **scelte}))
    assert prezzo.prezzo_unitario == Decimal(atteso)


def test_c77k_uguale(sessione, c77k):
    scelte = {**BASE, "FINITURA": ["VERNICIATO"], "ESTETICA": ["PIANO"], "POSA": ["POSA_RIMOZIONE"]}
    assert service.calcola_prezzo(sessione, _dati(c77k, scelte)).prezzo_unitario == Decimal("1225.80")


def test_legno_hemlock_e_acciaio_inox(sessione):
    legno = _prodotto(sessione, "LEG-78")
    abete = service.calcola_prezzo(sessione, _dati(legno.id, {**BASE, "FINITURA": ["IMPREGNATO"], "ESSENZA": ["ABETE"]}))
    hemlock = service.calcola_prezzo(
        sessione, _dati(legno.id, {**BASE, "FINITURA": ["IMPREGNATO"], "ESSENZA": ["HEMLOCK"]})
    )
    assert hemlock.prezzo_unitario == (abete.prezzo_unitario * Decimal("1.10")).quantize(Decimal("0.01"))
    acciaio = _prodotto(sessione, "ACC-EBE85")
    opzioni = {o.codice: o for o in service.get_prodotto(sessione, acciaio.id).opzioni}
    assert {v.codice for v in opzioni["FINITURA"].valori} >= {"INOX", "CORTEN", "OTTONE"}
    assert "ESTETICA" not in opzioni


def test_tagliafuoco(sessione):
    rei = _prodotto(sessione, "REI-ACC")
    assert "Glassfire" not in (rei.nome + (rei.descrizione or "") + (rei.sistema or ""))
    opzioni = {o.codice: o for o in service.get_prodotto(sessione, rei.id).opzioni}
    assert "FORMA" not in opzioni and "CLASSE_FUOCO" in opzioni
    scelte = {"USO": ["FINESTRA"], "VETRO": ["TAGLIAFUOCO"], "COLORE_INTERNO": ["RAL_9010"],
              "MANIGLIA": ["STANDARD"], "POSA": ["SOLO_FORNITURA"], "FINITURA": ["VERNICIATO"],
              "CLASSE_FUOCO": ["EI30"]}
    esito = service.valida_configurazione(sessione, _dati(rei.id, scelte))
    messaggi = {p.messaggio: p.gravita for p in esito.problemi}
    assert messaggi["Il serramento tagliafuoco si apre solo a battente"] == Gravita.BLOCCA
    battenti = [Anta(apertura=BAT, lato=SX), Anta(apertura=BAT, lato=DX)]
    esito = service.valida_configurazione(sessione, _dati(rei.id, scelte, ante=battenti))
    assert not esito.bloccante, esito.problemi
    assert any(p.gravita == Gravita.FUORI_STANDARD and "certificato" in p.messaggio for p in esito.problemi)
    ei30 = service.calcola_prezzo(sessione, _dati(rei.id, scelte, ante=battenti))
    ei60 = service.calcola_prezzo(sessione, _dati(rei.id, {**scelte, "CLASSE_FUOCO": ["EI60"]}, ante=battenti))
    assert ei30.prezzo_unitario == Decimal("2923.20")  # 1,68 × 1.740
    assert ei60.prezzo_unitario == Decimal("3654.00")  # +25%


def test_limiti_per_prodotto(sessione):
    pvc = _prodotto(sessione, "PVC-VEKA76")
    esito = service.valida_configurazione(
        sessione, _dati(pvc.id, {**BASE, "FINITURA": ["BIANCO_MASSA"]}, ante=[Anta(apertura=BAT, lato=SX)],
                        larghezza=1400, altezza=2450)
    )
    messaggi = " ".join(p.messaggio for p in esito.problemi)
    assert "1.300 mm del sistema VEKA Softline 76" in messaggi
    assert "2.400 mm del sistema VEKA Softline 76" in messaggi
