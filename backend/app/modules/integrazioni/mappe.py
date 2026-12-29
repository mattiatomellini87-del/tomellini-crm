"""Ricerca degli indirizzi sulla mappa con Geoapify (core.mappe), specifica 07 §4.12.

Al servizio vanno solo via, CAP, comune, provincia e nazione. L'indirizzo e la chiave stanno
nell'URL della richiesta: non devono finire nei log né nei messaggi di errore.
"""

import logging
import os
import re
import unicodedata
from decimal import Decimal, InvalidOperation

import httpx

from app.core.schemas import ErroreMappe, PosizioneTrovata, PrecisionePosizione

URL_RICERCA = "https://api-eu.geoapify.com/v1/geocode/search"
TIMEOUT_SECONDI = 10
SEI_DECIMALI = Decimal("0.000001")
# Sotto questa affidabilità Geoapify ha cambiato via o comune, o ha stimato un civico che non conosce.
AFFIDABILITA_MINIMA = 0.8
PAROLE_GENERICHE = frozenset(
    "via viale piazza piazzale piazzetta pza zza corso cso largo vicolo strada contrada localita loc "
    "del dei della dello delle degli dell san santo santa sant don fratelli lli".split()
)

# httpx scrive nei log l'URL completo di ogni richiesta (livello INFO).
logging.getLogger("httpx").setLevel(logging.WARNING)


def _pulito(valore: str | None) -> str | None:
    return " ".join((valore or "").split()) or None


def _uguali(a: str | None, b: str | None) -> bool:
    return "".join((a or "").split()).casefold() == "".join((b or "").split()).casefold()


def _strada_prima_del_civico(via: str, numero: str | None) -> str | None:
    """La strada scritta prima del civico trovato, o None se nella via il civico è un altro.

    "Via Roma 12/A" con "12a" → "via roma "; con "12" → None.
    """
    parti = re.findall(r"\d+|[a-z]+", (numero or "").casefold())
    if not parti:
        return None
    civico = parti[0]
    for prima, dopo in zip(parti, parti[1:]):
        separatore = r"\s*[/-]\s*" if prima.isdigit() and dopo.isdigit() else r"\s*[/-]?\s*"
        civico += separatore + dopo
    trovati = list(re.finditer(rf"(?<!\w)(?<!\d/){civico}(?!\s*[/\w]|-\w)", via.casefold()))
    return via.casefold()[: trovati[-1].start()] if trovati else None


def _parole(strada: str) -> set[str]:
    senza_accenti = unicodedata.normalize("NFKD", strada.casefold()).encode("ascii", "ignore").decode()
    return {p for p in re.findall(r"[a-z]+", senza_accenti) if len(p) > 2} - PAROLE_GENERICHE


def _stessa_strada(richiesta: str, trovata: str | None) -> bool:
    """Vero se la via trovata contiene tutte le parole del nome richiesto (può avere in più il nome di battesimo)."""
    parole = _parole(richiesta)
    return bool(parole) and parole <= _parole(trovata or "")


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
        rank = trovato.get("rank") or {}
        affidabile = (rank.get("confidence") or 0) >= AFFIDABILITA_MINIMA
        via_giusta = (rank.get("confidence_street_level") or 0) >= AFFIDABILITA_MINIMA
        comune_giusto = (rank.get("confidence_city_level") or 0) >= AFFIDABILITA_MINIMA
        strada = _strada_prima_del_civico(via or "", trovato.get("housenumber"))
        cap_diverso = bool(cap and trovato.get("postcode") and not _uguali(cap, trovato["postcode"]))
        if (
            affidabile
            and trovato.get("result_type") in ("building", "amenity")
            and strada
            and _stessa_strada(strada, trovato.get("street"))
            and not cap_diverso
        ):
            precisione = PrecisionePosizione.CIVICO
        elif via and via_giusta and trovato.get("street") and not cap_diverso:
            precisione = PrecisionePosizione.VIA
        elif comune_giusto and trovato.get("city"):
            precisione = PrecisionePosizione.COMUNE
        else:
            return None
        return PosizioneTrovata(lat=lat, lng=lng, precisione=precisione)
