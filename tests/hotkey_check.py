"""Ein Tastendruck darf nur einmal auslösen, auch wenn er lange gehalten wird. Ohne echte Tastendrücke."""
import ctypes, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pricecheck import win
down = [False]; fired = []; closed = []
win.is_game = lambda h: True; win.key_down = lambda vk: down[0]
def action(h): fired.append(time.time()); time.sleep(.15)              # so lange dauert etwa das Kopieren
h = win.HotkeyThread([("Ctrl+Shift+F9", action)], lambda: closed.append(1), lambda: False, print); h.start(); time.sleep(.3)
post = lambda i=10: ctypes.windll.user32.PostThreadMessageW(h.native_id, win.WM_HOTKEY, i, 0)
def press(repeats):
    down[0] = True
    for _ in range(repeats): post(); time.sleep(.03)
    down[0] = False; time.sleep(.35)
press(30); a = len(fired); press(1); b = len(fired); press(3); c = len(fired)
down[0] = True; post(); post(2); time.sleep(.3); down[0] = False; time.sleep(.2)
h.running = False; h.join(1)
print("Hotkey-Prüfung", "bestanden" if (a, b, c, len(fired), len(closed)) == (1, 2, 3, 4, 1) else "FEHLER", (a, b, c, len(fired), len(closed)))
