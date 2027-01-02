"""Anbindung an das Betriebssystem: unter Windows win.py, sonst linux.py."""
import sys

if sys.platform == "win32":
    from . import win
else:
    from . import linux as win
