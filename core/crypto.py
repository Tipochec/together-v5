"""
Лёгкое сквозное (E2E) шифрование поверх pairing_key на стандартной библиотеке Python.

Формат токена (base64):
  nonce (16 байт) || mac (32 байта) || ciphertext (N байт)

Ключи выводятся из pairing_key через PBKDF2-HMAC-SHA256 (кэшируются в памяти).
Поток шифрования — HMAC-SHA256 в режиме счётчика (CTR), целостность — Encrypt-then-MAC.
Используется только при обоюдной поддержке (supports_e2e), полностью совместимо
со старыми версиями клиента без шифрования.
"""
import base64
import hashlib
import hmac
import json
import os
import struct
import threading

_SALT = b"together-e2e-v1-salt"
_ITERATIONS = 100_000
_KEY_CACHE = {}
_CACHE_LOCK = threading.Lock()


def derive_keys(pairing_key: str) -> tuple[bytes, bytes]:
    """Выводит пару (enc_key, mac_key) из pairing_key с кэшированием в памяти."""
    key_str = (pairing_key or "").strip()
    with _CACHE_LOCK:
        cached = _KEY_CACHE.get(key_str)
        if cached is not None:
            return cached

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        key_str.encode("utf-8"),
        _SALT,
        _ITERATIONS,
        dklen=64,
    )
    pair = (derived[:32], derived[32:])
    with _CACHE_LOCK:
        if len(_KEY_CACHE) > 32:
            _KEY_CACHE.clear()
        _KEY_CACHE[key_str] = pair
    return pair


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    """Генерирует псевдослучайную гамму нужной длины на основе HMAC-SHA256."""
    blocks = []
    counter = 0
    generated = 0
    while generated < length:
        blk = hmac.new(
            enc_key,
            nonce + struct.pack(">I", counter),
            hashlib.sha256,
        ).digest()
        blocks.append(blk)
        generated += len(blk)
        counter += 1
    return b"".join(blocks)[:length]


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    # Быстрое побайтовое XOR через int.from_bytes (без сторонних библиотек)
    if not a:
        return b""
    n = len(a)
    ia = int.from_bytes(a, "big")
    ib = int.from_bytes(b, "big")
    return (ia ^ ib).to_bytes(n, "big")


def encrypt_json(obj: dict, pairing_key: str) -> str:
    """Шифрует словарь obj ключом pairing_key и возвращает base64-строку."""
    enc_key, mac_key = derive_keys(pairing_key)
    plaintext = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    nonce = os.urandom(16)
    stream = _keystream(enc_key, nonce, len(plaintext))
    ct = _xor_bytes(plaintext, stream)
    tag = hmac.new(mac_key, b"v1" + nonce + ct, hashlib.sha256).digest()
    return base64.b64encode(nonce + tag + ct).decode("ascii")


def decrypt_json(token: str, pairing_key: str):
    """Проверяет MAC и расшифровывает токен; возвращает dict или None при ошибке."""
    if not token or not isinstance(token, str) or not pairing_key:
        return None
    try:
        raw = base64.b64decode(token.encode("ascii"), validate=True)
        if len(raw) < 48:
            return None
        nonce = raw[:16]
        tag = raw[16:48]
        ct = raw[48:]
        enc_key, mac_key = derive_keys(pairing_key)
        expected_tag = hmac.new(mac_key, b"v1" + nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(expected_tag, tag):
            return None
        stream = _keystream(enc_key, nonce, len(ct))
        plaintext = _xor_bytes(ct, stream)
        data = json.loads(plaintext.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None
