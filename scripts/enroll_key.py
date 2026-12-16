"""Administrator tool: store a user's DOLAPIKEY (typed, never on the command line), or re-encrypt all keys.

python scripts/enroll_key.py          asks for the key; it is filed under the user it belongs to
python scripts/enroll_key.py --rotate after moving the old secret to KEY_ENCRYPTION_SECRET_PREVIOUS
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import load_settings
from app.dolibarr.client import DolibarrClient
from app.security.auth import identity_for
from app.security.crypto import Vault
from app.security.keys import KeyStore


def main() -> None:
    s = load_settings()
    previous = s.key_encryption_secret_previous
    store = KeyStore(s.key_store_path, Vault(s.key_encryption_secret.get_secret_value(), previous.get_secret_value() if previous else None))
    if "--rotate" in sys.argv:
        print(f"re-encrypted {store.rotate()} key(s)")
        return
    key = getpass.getpass("DOLAPIKEY: ").strip()
    who = identity_for(DolibarrClient(key, base_url=str(s.dolibarr_base_url)))
    store.put(who.user_id, key)
    print(f"stored the key for {who.login} (user {who.user_id})")


if __name__ == "__main__":
    main()
