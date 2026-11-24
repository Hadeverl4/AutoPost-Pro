"""Opt-in DPAPI-encrypted refresh token storage. Not used during startup."""
import pathlib
import tempfile
import os
from core.auth.native_dpapi import encrypt_token, decrypt_token, SecureTokenStorageError

class NativeTokenStore:
    def __init__(self, directory, filename="cloud_refresh.dpapi"):
        self.directory = pathlib.Path(directory)
        if pathlib.Path(filename).name != filename or "/" in filename or "\\" in filename:
            raise ValueError("Invalid storage filename.")
        self.path = self.directory / filename

    def save(self, token):
        ciphertext = encrypt_token(token)
        self.directory.mkdir(parents=True, exist_ok=True)
        if self.path.is_symlink():
            raise SecureTokenStorageError("Unsafe token path.")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=str(self.directory), delete=False) as f:
                temporary = f.name
                f.write(ciphertext)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)

    def load(self):
        if self.path.is_symlink():
            raise SecureTokenStorageError("Unsafe token path.")
        try:
            data = self.path.read_bytes()
        except FileNotFoundError:
            return None
        if not data or len(data) > 16384:
            raise SecureTokenStorageError("Invalid token file.")
        try:
            return decrypt_token(data)
        except Exception as exc:
            raise SecureTokenStorageError("Token decryption failed.") from exc

    def clear(self):
        if self.path.is_symlink():
            raise SecureTokenStorageError("Unsafe token path.")
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
