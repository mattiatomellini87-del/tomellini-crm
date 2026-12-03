"""Password e token di accesso (PRIVATO)."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import impostazioni

_hasher = PasswordHasher()
_ALGORITMO = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verifica_password(password: str, hash_salvato: str) -> bool:
    try:
        return _hasher.verify(hash_salvato, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def crea_token(utente_id: uuid.UUID) -> str:
    adesso = datetime.now(UTC)
    dati = {
        "sub": str(utente_id),
        "iat": adesso,
        "exp": adesso + timedelta(minutes=impostazioni().durata_token_minuti),
    }
    return jwt.encode(dati, impostazioni().chiave_segreta, algorithm=_ALGORITMO)


def leggi_token(token: str) -> uuid.UUID | None:
    try:
        dati = jwt.decode(token, impostazioni().chiave_segreta, algorithms=[_ALGORITMO])
        return uuid.UUID(dati["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
