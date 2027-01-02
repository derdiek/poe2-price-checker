import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pricecheck import i18n, update
from pricecheck.system import win
from pricecheck.app import App, load_config

if __name__ == "__main__":
    i18n.set_language(load_config()["language"])
    if not win.single_instance(wait=25 if update.FLAG in sys.argv else 0):
        win.message(i18n.t("LootScale läuft bereits."))
    else:
        win.set_dpi_aware()
        update.clean_up()
        App().run()
