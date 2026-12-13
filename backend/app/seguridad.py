"""Contraseñas y tokens de sesión."""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()
# Se verifica contra este hash cuando el correo no existe, para que responder tarde lo mismo
# y no delatar qué correos tienen cuenta.
_HASH_DE_RELLENO = _hasher.hash("relleno-que-nadie-usa")


def hashear_clave(clave: str) -> str:
    return _hasher.hash(clave)


def verificar_clave(clave_hash: str | None, clave: str) -> bool:
    try:
        return _hasher.verify(clave_hash or _HASH_DE_RELLENO, clave) and clave_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def necesita_rehash(clave_hash: str) -> bool:
    return _hasher.check_needs_rehash(clave_hash)


def nuevo_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
