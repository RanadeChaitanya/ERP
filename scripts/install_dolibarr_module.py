"""Copies the Voice module (dolibarr-module/voice) into Dolibarr's custom folder: a new folder beside Dolibarr, no Dolibarr file is changed.
It is only switched ON in the demo database (scripts/enable_voice_module.php); the main database is not touched."""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path("D:/ERP/dolibarr-src/htdocs/custom/voice")


def main() -> int:
    shutil.copytree(ROOT / "dolibarr-module" / "voice", TARGET, dirs_exist_ok=True)
    print("module files copied to", TARGET)
    return 0


if __name__ == "__main__":
    sys.exit(main())
