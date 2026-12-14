"""Subset a pixel BDF into the compact glyph table used by tui_settings.py.

The font itself is NOT part of this repository: pick a BDF you are allowed to
use, then run

    python tools/build_font.py --bdf path/to/font-8px.bdf --splice tui_settings.py

The script trims every glyph to its ink box, packs one row byte per scanline
(MSB = leftmost pixel) and rewrites the block between

    # >>> FONT BEGIN
    # <<< FONT END

in tui_settings.py. With an empty block the app falls back to the built-in
display font and English labels, so generating is optional.

If the upstream font has no licence, keep the generated table local: it is a
derivative of that font.
"""
from pathlib import Path
import sys

# Characters the settings page can show. Keep in sync with tui_settings.py.
CJK = "设置亮度字体时钟触摸倍点左右调值返回"
ASCII = " 0123456789+-(),.:/AB"
WANTED = {ord(ch) for ch in CJK + ASCII}


def parse(path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = {}
    i = 0
    while i < len(lines):
        if not lines[i].startswith("STARTCHAR"):
            i += 1
            continue
        enc = dwidth = None
        bbx = None
        rows = []
        i += 1
        while i < len(lines) and not lines[i].startswith("ENDCHAR"):
            line = lines[i]
            if line.startswith("ENCODING "):
                enc = int(line.split()[1])
            elif line.startswith("DWIDTH "):
                dwidth = int(line.split()[1])
            elif line.startswith("BBX "):
                bbx = tuple(int(v) for v in line.split()[1:5])
            elif line.startswith("BITMAP"):
                i += 1
                while i < len(lines) and not lines[i].startswith("ENDCHAR"):
                    rows.append(int(lines[i].strip(), 16))
                    i += 1
                break
            i += 1
        if enc is not None and enc >= 0 and enc in WANTED and bbx and dwidth:
            out[enc] = pack(dwidth, bbx, rows)
        i += 1
    return out


def pack(advance, bbx, rows):
    """Trim to the ink box and repack each row MSB-first into one byte."""
    w, h, xoff, yoff = bbx
    rows = (rows + [0] * h)[:h]
    min_c = min_r = 99
    max_c = max_r = -1
    for r in range(h):
        bits = rows[r]
        for c in range(w):
            if bits & (0x80 >> c):
                if c < min_c:
                    min_c = c
                if c > max_c:
                    max_c = c
                if r < min_r:
                    min_r = r
                if r > max_r:
                    max_r = r
    if max_c < 0:  # blank glyph (space)
        return (advance, 0, 0, 0, 0, b"")
    tw = max_c - min_c + 1
    th = max_r - min_r + 1
    packed = []
    for r in range(min_r, max_r + 1):
        bits = (rows[r] >> (7 - max_c)) & ((1 << tw) - 1)
        packed.append(bits << (8 - tw))
    return (advance, tw, th, xoff + min_c, yoff + h - 1 - max_r, bytes(packed))


def emit(glyphs, ascent):
    lines = ["ASCENT = %d" % ascent, "GLYPHS = {"]
    for enc in sorted(glyphs):
        adv, w, h, xo, yo, data = glyphs[enc]
        lines.append(
            "    0x%04X: (%d, %d, %d, %d, %d, bytes.fromhex(%r)),"
            % (enc, adv, w, h, xo, yo, data.hex())
        )
    lines.append("}")
    return "\n".join(lines)


def main(argv):
    bdf = Path(__file__).with_name("font") / "pixel-8px.bdf"
    target = None
    ascent = 6
    for i, arg in enumerate(argv):
        if arg == "--bdf":
            bdf = Path(argv[i + 1])
        elif arg == "--splice":
            target = Path(argv[i + 1])
        elif arg == "--ascent":
            ascent = int(argv[i + 1])

    if not bdf.exists():
        print("missing BDF:", bdf)
        print("pass --bdf <file> (see README: the font is not shipped here)")
        return 2

    glyphs = parse(bdf)
    missing = sorted(ch for ch in CJK + ASCII if ord(ch) not in glyphs)
    block = emit(glyphs, ascent)
    print("bdf:", bdf, "glyphs:", len(glyphs), "block bytes:", len(block.encode()))
    print("missing:", "".join(missing) if missing else "none")

    if target:
        text = target.read_text(encoding="utf-8")
        begin = text.index("# >>> FONT BEGIN")
        end = text.index("# <<< FONT END") + len("# <<< FONT END")
        text = text[:begin] + "# >>> FONT BEGIN\n" + block + "\n# <<< FONT END" + text[end:]
        target.write_text(text, encoding="utf-8", newline="\n")
        print("spliced", len(block.encode()), "bytes into", target)
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
