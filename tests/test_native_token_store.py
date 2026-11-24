import os
import tempfile
import unittest
from pathlib import Path
from core.auth.native_dpapi import SecureTokenStorageError
from core.auth.native_token_store import NativeTokenStore

class NativeTokenStoreTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Requires real Windows DPAPI")
    def test_save_load_replace_clear(self):
        with tempfile.TemporaryDirectory() as temp:
            store = NativeTokenStore(Path(temp) / "isolated")
            self.assertIsNone(store.load())
            store.save("test-refresh-token-1")
            self.assertNotIn(b"test-refresh-token-1", store.path.read_bytes())
            self.assertEqual(store.load(), "test-refresh-token-1")
            store.save("test-refresh-token-2")
            self.assertEqual(store.load(), "test-refresh-token-2")
            store.clear()
            self.assertIsNone(store.load())

    def test_corrupt_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            store = NativeTokenStore(temp)
            store.path.write_bytes(b"")
            with self.assertRaises(SecureTokenStorageError):
                store.load()
            store.path.write_bytes(b"x"*16385)
            with self.assertRaises(SecureTokenStorageError):
                store.load()

if __name__ == "__main__":
    unittest.main()
