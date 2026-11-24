"""Local directory of AutoPost accounts and their DPAPI-protected sessions."""
import hashlib
import json

from core.auth.native_token_store import NativeTokenStore


class CentralAccountStore:
    def __init__(self, directory):
        self.directory = directory
        self.index = NativeTokenStore(directory, filename="accounts.dpapi")

    def load(self):
        saved = self.index.load()
        if saved is None:
            return {"active": None, "accounts": {}}
        return json.loads(saved)

    def session(self, account_id):
        key = hashlib.sha256(account_id.encode("utf-8")).hexdigest()
        return NativeTokenStore(self.directory, filename=f"account-{key}.dpapi")

    def record(self, state, account_id, email):
        accounts = {account_id: email, **{key: value for key, value in state["accounts"].items()
                                        if key != account_id}}
        # The DPAPI store has a 16 KiB file limit. Escaping is unnecessary here.
        snapshot = json.dumps({"active": account_id, "accounts": accounts}, ensure_ascii=False)
        if len(snapshot.encode("utf-8")) > 12000:
            raise ValueError("Saved account list is full.")
        self.index.save(snapshot)
