"""Baut pricecheck/icon.ico und die Bilder für die Webseite aus den SVG-Dateien. Braucht Chrome. python tools/build_icon.py"""
import base64, struct, subprocess, tempfile
from pathlib import Path
A = Path(__file__).resolve().parent.parent / "assets"; CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
def png(name, size, tmp, square=False):
    svg = (A / name).read_text("utf8")
    if square: svg = svg.replace('rx="14"', 'rx="0"')           # Apple rundet selbst ab
    page, out = Path(tmp) / "i.html", Path(tmp) / f"{size}.png"
    page.write_text(f'<body style="margin:0;overflow:hidden"><img style="display:block" width={size} height={size} src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">', "utf8")
    # kleine Fenster kann Chrome nicht, deshalb groß aufnehmen und zuschneiden
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profil", "--default-background-color=00000000", "--hide-scrollbars",
                    "--window-size=600,600", f"--screenshot={out}", page.as_uri()], check=True, capture_output=True, timeout=60)
    return crop(out.read_bytes(), size)
def crop(data, n):
    import zlib
    w, h, depth, color = struct.unpack(">IIBB", data[16:26]); bpp = {2: 3, 6: 4}[color]; pos, raw = 8, b""
    while pos < len(data):
        ln, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if kind == b"IDAT": raw += data[pos + 8:pos + 8 + ln]
        pos += ln + 12
    raw = zlib.decompress(raw); st = w * bpp; prev = bytearray(st); rows = []
    for y in range(n):
        f, line = raw[y * (st + 1)], bytearray(raw[y * (st + 1) + 1:(y + 1) * (st + 1)])
        for x in range(st):
            a = line[x - bpp] if x >= bpp else 0; b = prev[x]; c = prev[x - bpp] if x >= bpp else 0; p = a + b - c
            paeth = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            line[x] = (line[x] + (0, a, b, (a + b) // 2, paeth)[f]) & 255
        prev = line; px = line[:n * bpp]
        rows.append(b"\0" + (bytes(px) if bpp == 4 else b"".join(bytes(px[i:i + 3]) + b"\xff" for i in range(0, len(px), 3))))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(b"".join(rows), 9)) + part(b"IEND", b"")
def ico(images):
    head, body, at = struct.pack("<HHH", 0, 1, len(images)), b"", 6 + 16 * len(images)
    for n, d in images:
        head += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(d), at + len(body)); body += d
    return head + body
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    images = [(n, png("icon-small.svg" if n <= 32 else "icon.svg", n, tmp)) for n in (16, 20, 24, 32, 48, 64, 128, 256)]
    (A.parent / "pricecheck/icon.ico").write_bytes(ico(images)); (A / "favicon.ico").write_bytes(ico([i for i in images if i[0] in (16, 32, 48)]))
    (A / "apple-touch-icon.png").write_bytes(png("icon.svg", 180, tmp, True))
print({p.name: p.stat().st_size for p in A.iterdir()})
