"""Controlli formali fatti dal codice, senza IA (specifica 08, §4.1, passo 1).

Funzioni pure: nessun accesso al database né a servizi esterni.
"""

import re

_DISPARI_CF = {
    **{str(i): v for i, v in enumerate([1, 0, 5, 7, 9, 13, 15, 17, 19, 21])},
    **dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
               [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3, 6, 8, 12, 14, 16, 10, 22, 25, 24, 23])),
}
_FORMATO_CF = re.compile(r"^[A-Z]{6}[0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]$")
_FORMATO_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.IGNORECASE)
_FORMATO_SDI = re.compile(r"^[A-Z0-9]{6,7}$")


def solo_cifre_partita_iva(partita_iva: str) -> str:
    """Toglie spazi e il prefisso paese IT."""
    s = re.sub(r"\s", "", partita_iva).upper()
    return s.removeprefix("IT")


def partita_iva_valida(partita_iva: str | None) -> bool:
    """Partita IVA italiana: 11 cifre con cifra di controllo corretta."""
    if not partita_iva:
        return False
    s = solo_cifre_partita_iva(partita_iva)
    if not re.fullmatch(r"\d{11}", s) or s == "0" * 11:
        return False
    totale = 0
    for i, c in enumerate(s[:10]):
        n = int(c)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        totale += n
    return (10 - totale % 10) % 10 == int(s[10])


def codice_fiscale_valido(codice_fiscale: str | None) -> bool:
    """Codice fiscale di persona (16 caratteri, con omocodia) o di società (11 cifre come la P.IVA)."""
    if not codice_fiscale:
        return False
    s = re.sub(r"\s", "", codice_fiscale).upper()
    if re.fullmatch(r"\d{11}", s):
        return partita_iva_valida(s)
    if not _FORMATO_CF.match(s):
        return False
    totale = 0
    for i, c in enumerate(s[:15]):
        if i % 2 == 0:
            totale += _DISPARI_CF[c]
        else:
            totale += int(c) if c.isdigit() else ord(c) - ord("A")
    return chr(ord("A") + totale % 26) == s[15]


def codice_sdi_valido(codice_sdi: str | None) -> bool:
    """Codice destinatario: 7 caratteri (privati) o 6 (pubblica amministrazione)."""
    return bool(codice_sdi) and bool(_FORMATO_SDI.match(re.sub(r"\s", "", codice_sdi).upper()))


def email_valida(indirizzo: str | None) -> bool:
    return bool(indirizzo) and bool(_FORMATO_EMAIL.match(indirizzo.strip()))


def nome_confrontabile(testo: str | None) -> str:
    """Per confrontare due ragioni sociali: minuscolo, senza punteggiatura né forma societaria."""
    if not testo:
        return ""
    t = re.sub(r"[^a-z0-9]+", " ", testo.lower())
    t = re.sub(r"\b(s ?r ?l ?s?|s ?p ?a|s ?n ?c|s ?a ?s|unipersonale|soc|societa)\b", " ", t)
    return " ".join(t.split())
