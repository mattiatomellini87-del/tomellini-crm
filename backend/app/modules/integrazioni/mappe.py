"""Ricerca degli indirizzi sulla mappa con Geoapify (core.mappe), specifica 07 §4.12.

Al servizio vanno solo via, CAP, comune, provincia e nazione. L'indirizzo e la chiave stanno
nell'URL della richiesta: non devono finire nei log né nei messaggi di errore.
"""

import logging
import os
from decimal import Decimal, InvalidOperation

import httpx

from app.core.schemas import ErroreMappe, PosizioneTrovata, PrecisionePosizione

URL_RICERCA = "https://api-eu.geoapify.com/v1/geocode/search"
TIMEOUT_SECONDI = 10
SEI_DECIMALI = Decimal("0.000001")

# httpx scrive nei log l'URL completo di ogni richiesta (livello INFO).
logging.getLogger("httpx").setLevel(logging.WARNING)


def _pulito(valore: str | None) -> str | None:
    return " ".join((valore or "").split()) or None


def _uguali(a: str | None, b: str | None) -> bool:
    return "".join((a or "").split()).casefold() == "".join((b or "").split()).casefold()


def _numero_richiesto(via: str, numero: str | None) -> bool:
    """Vero se il civico trovato è tra quelli scritti nella via (es. "Via Roma 12/A" → 12/A)."""
    if not numero:
        return False
    compatta = "".join(via.split()).casefold()
    cercato = "".join(numero.split()).casefold()
    posizione = compatta.rfind(cercato)
    if posizione < 0:
        return False
    prima = compatta[:posizione][-1:]
    dopo = compatta[posizione + len(cercato):][:1]
    return not prima.isdigit() and not dopo.isalnum() and dopo != "/"


class MappeGeoapify:
    def __init__(self, chiave: str, http: httpx.Client | None = None):
        self._chiave = chiave
        self._http = http or httpx.Client(timeout=TIMEOUT_SECONDI)

    @classmethod
    def da_ambiente(cls) -> "MappeGeoapify | None":
        chiave = (os.environ.get("INT_MAPPE_CHIAVE") or "").strip()
        return cls(chiave) if chiave else None

    def trova_posizione(
        self,
        via: str | None,
        cap: str | None,
        comune: str | None,
        provincia: str | None = None,
        nazione: str | None = None,
    ) -> PosizioneTrovata | None:
        via, cap, comune, provincia = (_pulito(v) for v in (via, cap, comune, provincia))
        nazione = _pulito(nazione) or "Italia"
        if not comune:
            return None
        localita = " ".join(p for p in (cap, comune, f"({provincia})" if provincia else None) if p)
        parametri = {
            "text": ", ".join(p for p in (via, localita, nazione) if p),
            "format": "json",
            "lang": "it",
            "limit": "1",
            "apiKey": self._chiave,
        }
        if nazione.casefold() in ("italia", "italy", "it"):
            parametri["filter"] = "countrycode:it"
        risultati = self._chiedi(parametri)
        return self._posizione(risultati[0], via, cap) if risultati else None

    def _chiedi(self, parametri: dict) -> list[dict]:
        try:
            r = self._http.get(URL_RICERCA, params=parametri)
        except httpx.HTTPError as e:
            raise ErroreMappe(f"Geoapify non risponde: {type(e).__name__}") from None
        if r.status_code >= 400:
            raise ErroreMappe(
                f"errore di Geoapify {r.status_code}",
                da_riprovare=r.status_code in (408, 429) or r.status_code >= 500,
            )
        try:
            risultati = r.json()["results"]
        except (ValueError, KeyError, TypeError):
            raise ErroreMappe("risposta di Geoapify non leggibile") from None
        if not isinstance(risultati, list):
            raise ErroreMappe("risposta di Geoapify non leggibile")
        return risultati

    @staticmethod
    def _posizione(trovato: dict, via: str | None, cap: str | None) -> PosizioneTrovata | None:
        try:
            lat = Decimal(str(trovato["lat"])).quantize(SEI_DECIMALI)
            lng = Decimal(str(trovato["lon"])).quantize(SEI_DECIMALI)
        except (KeyError, TypeError, InvalidOperation):
            raise ErroreMappe("risposta di Geoapify senza coordinate") from None
        corrispondenza = (trovato.get("rank") or {}).get("match_type")
        cap_diverso = bool(cap and trovato.get("postcode") and not _uguali(cap, trovato["postcode"]))
        if (
            via
            and trovato.get("result_type") in ("building", "amenity")
            and corrispondenza in ("full_match", "match_by_building")
            and _numero_richiesto(via, trovato.get("housenumber"))
            and not cap_diverso
        ):
            precisione = PrecisionePosizione.CIVICO
        elif via and trovato.get("street") and not cap_diverso:
            precisione = PrecisionePosizione.VIA
        elif trovato.get("city"):
            precisione = PrecisionePosizione.COMUNE
        else:
            return None
        return PosizioneTrovata(lat=lat, lng=lng, precisione=precisione)
