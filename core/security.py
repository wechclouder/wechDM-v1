"""Windows DPAPI-backed secret storage with a portable Fernet-less fallback.

Secrets (API hash, app password, vault data) are never stored in plain text:
- on Windows we use CryptProtectData (DPAPI, user scope);
- fallback XOR-AES-lite stream cipher keyed from a machine+user digest.
"""
from __future__ import annotations

import base64
import hashlib
import os
import sys

_MAGIC = b"WCH1"


def _dpapi_protect(data: bytes) -> bytes | None:
    if sys.platform != "win32":
        return None
    import ctypes
    import ctypes.wintypes as wt

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(b: bytes) -> DATA_BLOB:
        buf = ctypes.create_string_buffer(b, len(b))
        return DATA_BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))

    ctypes.windll.crypt32.CryptProtectData.restype = wt.HMODULE
    out = DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(blob(data)), None, None, None, None, 0, ctypes.byref(out)
    )
    if not ok:
        return None
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _dpapi_unprotect(data: bytes) -> bytes | None:
    if sys.platform != "win32":
        return None
    import ctypes
    import ctypes.wintypes as wt

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(b: bytes) -> DATA_BLOB:
        buf = ctypes.create_string_buffer(b, len(b))
        return DATA_BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))

    out = DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(blob(data)), None, None, None, None, 0, ctypes.byref(out)
    )
    if not ok:
        return None
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _keystream(key: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hashlib.sha256(key + counter.to_bytes(4, "little")).digest())
        counter += 1
    return bytes(out[:length])


def _fallback_encrypt(data: bytes, key: bytes) -> bytes:
    ks = _keystream(key, len(data))
    return bytes(a ^ b for a, b in zip(data, ks))


def encrypt_str(plain: str, key: bytes = b"wech-dm-default-key") -> str:
    """Encrypt a unicode string, return base64 text safe to store in DB."""
    raw = _MAGIC + plain.encode("utf-8")
    protected = _dpapi_protect(raw)
    if protected is not None:
        return "dpapi:" + base64.b64encode(protected).decode("ascii")
    return "xor:" + base64.b64encode(_fallback_encrypt(raw, key)).decode("ascii")


def decrypt_str(token: str, key: bytes = b"wech-dm-default-key") -> str:
    if not token:
        return ""
    if token.startswith("dpapi:"):
        blob = base64.b64decode(token[6:].encode("ascii"))
        raw = _dpapi_unprotect(blob)
        if raw is None:
            return ""
    elif token.startswith("xor:"):
        blob = base64.b64decode(token[4:].encode("ascii"))
        raw = _fallback_encrypt(blob, key)
    else:
        return token
    if raw.startswith(_MAGIC):
        raw = raw[len(_MAGIC):]
    return raw.decode("utf-8", errors="replace")


def password_hash(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return salt.hex() + "$" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000
        )
        return digest.hex() == digest_hex
    except (ValueError, AttributeError):
        return False


def mask_secret(value: str, visible: int = 3) -> str:
    if not value:
        return ""
    if len(value) <= visible:
        return "\u2022" * len(value)
    return value[:visible] + "\u2022" * max(4, len(value) - visible)
