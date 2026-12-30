"""Encryption of the provider keys (research.md, R6). The secret is only in the environment of the service."""

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .settings import get_settings

_NONCE = 12


class CannotDecrypt(Exception):
    """A4A_SECRET_KEY is not the one that encrypted it, or the data was changed."""


def _cipher() -> AESGCM:
    return AESGCM(base64.b64decode(get_settings().secret_key.get_secret_value()))


def encrypt(text: str, owner: str) -> bytes:
    """`owner` says what it belongs to. With another one it cannot be read, so it cannot be moved to other row."""
    nonce = os.urandom(_NONCE)
    return nonce + _cipher().encrypt(nonce, text.encode(), owner.encode())


def decrypt(data: bytes, owner: str) -> str:
    try:
        return _cipher().decrypt(data[:_NONCE], data[_NONCE:], owner.encode()).decode()
    except InvalidTag:
        raise CannotDecrypt from None
