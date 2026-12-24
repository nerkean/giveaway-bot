"""Файл под паролем: AES-256-GCM, ключ из пароля получает scrypt. Без пароля содержимое не прочитать и незаметно не изменить."""
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"KLYAKSA1"
SALT, NONCE = 16, 12


def _key(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode())


def is_locked(path: Path) -> bool:
    with path.open("rb") as file:
        return file.read(len(MAGIC)) == MAGIC


def lock(source: Path, target: Path, password: str) -> None:
    salt, nonce = os.urandom(SALT), os.urandom(NONCE)
    target.write_bytes(MAGIC + salt + nonce + AESGCM(_key(password, salt)).encrypt(nonce, source.read_bytes(), MAGIC))


def unlock(source: Path, target: Path, password: str) -> bool:
    """False — пароль не тот или файл повреждён."""
    data = source.read_bytes()
    start = len(MAGIC)
    salt, nonce, body = data[start:start + SALT], data[start + SALT:start + SALT + NONCE], data[start + SALT + NONCE:]
    try:
        target.write_bytes(AESGCM(_key(password, salt)).decrypt(nonce, body, MAGIC))
    except (InvalidTag, ValueError):
        return False
    return True
