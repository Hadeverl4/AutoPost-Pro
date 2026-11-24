"""Windows DPAPI token protection, opt-in only.

Returns opaque encrypted bytes; never logs plaintext or stores secrets on disk.
Callers decide storage location and must restrict filesystem permissions.
"""
import ctypes
import os
from ctypes import wintypes


class SecureTokenStorageError(RuntimeError):
    pass


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob(data):
    backing = ctypes.create_string_buffer(data)
    return _BLOB(len(data), ctypes.cast(backing, ctypes.POINTER(ctypes.c_byte))), backing


def _crypt(payload, encrypt):
    if os.name != "nt":
        raise SecureTokenStorageError("Windows DPAPI is required.")
    source, keepalive = _blob(payload)
    result = _BLOB()
    crypt32 = ctypes.windll.crypt32
    method = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    # CRYPTPROTECT_UI_FORBIDDEN prevents unexpected interactive prompts.
    ok = method(ctypes.byref(source), None, None, None, None, 0x01, ctypes.byref(result))
    if not ok:
        raise SecureTokenStorageError("Windows DPAPI operation failed.")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(result.pbData)


def encrypt_token(token):
    if not isinstance(token, str) or not token:
        raise ValueError("Nonempty token required.")
    return _crypt(token.encode("utf-8"), True)


def decrypt_token(ciphertext):
    if not isinstance(ciphertext, bytes) or not ciphertext:
        raise ValueError("Encrypted token bytes required.")
    try:
        return _crypt(ciphertext, False).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SecureTokenStorageError("Invalid decrypted token.") from exc
