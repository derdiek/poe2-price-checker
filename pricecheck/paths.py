"""Speicherort für Einstellungen und Zwischenspeicher: als exe im Benutzerprofil, sonst im Projektordner."""
import os
import shutil
import sys
from pathlib import Path


def take_over(old, new):
    """Einstellungen aus dem Ordner der Versionen bis 0.9.5 einmalig übernehmen. Der alte Ordner bleibt liegen."""
    if (old / "config.json").exists() and not (new / "config.json").exists():
        try:
            shutil.copy2(old / "config.json", new / "config.json")
        except OSError:
            pass


if getattr(sys, "frozen", False) and sys.platform != "win32":
    DATA = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "lootscale"
    DATA.mkdir(parents=True, exist_ok=True)
elif getattr(sys, "frozen", False):
    _base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    DATA = _base / "PoE2PriceChecker"
    DATA.mkdir(parents=True, exist_ok=True)
    for _old in ("PoE2PriceCheck", "PoE2Preischeck"):        # neuester Name zuerst
        take_over(_base / _old, DATA)
else:
    DATA = Path(__file__).resolve().parent.parent
