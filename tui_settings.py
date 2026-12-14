"""StopWatch TUI settings page (MicroPython / UIFlow2 browser workbench).

Paste into the "local MicroPython" editor; boot.py already called M5.begin().
An empty FONT block means the built-in font plus English labels; a generated
8px pixel font (tools/build_font.py) switches layout to a 2:1 CJK grid.
Serial: one "M5_TUI {...}" JSON line per state change.
"""
import gc
import json
import time

import M5

# >>> FONT BEGIN
ASCENT = 6
GLYPHS = {}
# <<< FONT END

PATH = "/flash/tui-settings.json"

# With an empty FONT block (the public repo ships it empty) the page falls back
# to the built-in display font and English labels; a CJK-capable pixel font is
# generated locally by tools/build_font.py.
PIXEL = bool(GLYPHS)

if PIXEL:
    TITLE = "\u8bbe\u7f6e"  # 设置
    HINT = "\u70b9\u5de6\u53f3\u8c03\u503c"  # 点左右调值
    HINT_ADJUST = "A+B \u8fd4\u56de"  # A+B 返回
else:
    TITLE = "SETTINGS"
    HINT = "TAP L/R TO CHANGE"
    HINT_ADJUST = "A+B BACK"
LABELS = (
    ("\u4eae\u5ea6", "\u5b57\u4f53", "\u65f6\u949f", "\u89e6\u6478")  # 亮度 字体 时钟 触摸
    if PIXEL
    else ("BRIGHTNESS", "FONT", "CLOCK", "TOUCH")
)
# Monochrome: black panel, grey labels, white values.
BG = 0x000000
LABEL = 0x9A9A9A
VALUE = 0xFFFFFF
BRIGHT_STEPS = (30, 60, 90, 120, 150, 180, 210, 255)
FONT_STEPS = (2, 3)
CAL_STEPS = (-8, 0, 8)

ROWS = len(LABELS)
CELL = 8
TITLE_SCALE = 4 if PIXEL else 3
TITLE_Y = 42 if PIXEL else 43
RULE_Y = 84
ROW_Y0 = 96
ROW_H = 62
ROW_GAP = 8
RECT_X = 56
RECT_W = 356
PAD = 16
FOOTER_Y = 392 if PIXEL else 384
FOOTER_SCALE = 2

cfg = {
    "v": 1,
    "brightness": 180,
    "font": 2,
    "clock24": True,
    "calx": 0,
    "caly": 0,
}

d = M5.Display
d.setRotation(0)
W, H = d.width(), d.height()

seq = 0
sel = 0
persist = False

MODE_BROWSE = 0
MODE_ADJUST = 1
COMBO_MS = 150

mode = MODE_BROWSE
pending = ""      # "a" / "b" waiting out the combo window
pending_ms = 0
combo_latch = False
a_prev = False
b_prev = False


def emit(kind, **fields):
    global seq
    seq += 1
    fields["kind"] = kind
    fields["seq"] = seq
    print("M5_TUI " + json.dumps(fields))


def nearest(steps, value):
    best = 0
    for k in range(1, len(steps)):
        if abs(steps[k] - value) < abs(steps[best] - value):
            best = k
    return best


def draw_text(x, y, s, color, scale):
    """Draw one string; y is the top of the 8px em box, not the baseline."""
    if not PIXEL:
        d.setTextSize(scale)
        d.setTextColor(color, BG)
        d.setCursor(x, y)
        d.print(s)
        return
    for ch in s:
        glyph = GLYPHS.get(ord(ch))
        if glyph is None:
            x += 4 * scale
            continue
        advance, gw, gh, xoff, yoff, rows = glyph
        top = y + (ASCENT - yoff - gh) * scale
        for r in range(gh):
            bits = rows[r]
            c = 0
            while c < gw:
                if bits & (0x80 >> c):
                    start = c
                    while c < gw and bits & (0x80 >> c):
                        c += 1
                    d.fillRect(
                        x + (xoff + start) * scale,
                        top + r * scale,
                        (c - start) * scale,
                        scale,
                        color,
                    )
                else:
                    c += 1
        x += advance * scale


def text_width(s, scale):
    if not PIXEL:
        d.setTextSize(scale)
        return d.textWidth(s)
    total = 0
    for ch in s:
        glyph = GLYPHS.get(ord(ch))
        total += glyph[0] if glyph else 4
    return total * scale


def row_ty(y, scale):
    """Top-left y for text inside a ROW_H band; metrics differ per font mode."""
    if PIXEL:
        return y + (ROW_H - CELL * scale) // 2
    d.setTextSize(scale)
    fh = d.fontHeight()
    return y + (ROW_H - fh * 2 // 3) // 2 - fh // 5


def value_text(i):
    if i == 0:
        return "%d" % cfg["brightness"]
    if i == 1:
        return ("%d\u500d" % cfg["font"]) if PIXEL else ("%dX" % cfg["font"])
    if i == 2:
        if PIXEL:
            return "24\u65f6" if cfg["clock24"] else "12\u65f6"
        return "24H" if cfg["clock24"] else "12H"
    return "(%+d,%+d)" % (cfg["calx"], cfg["caly"])


def draw_row(i):
    y = ROW_Y0 + i * (ROW_H + ROW_GAP)
    scale = cfg["font"]
    ty = row_ty(y, scale)
    inverted = mode == MODE_ADJUST and i == sel
    if inverted:
        d.fillRect(RECT_X, y, RECT_W, ROW_H, VALUE)
        label_color, value_color = BG, BG
    else:
        d.fillRect(RECT_X, y, RECT_W, ROW_H, BG)
        label_color, value_color = LABEL, VALUE
    if i == sel and not inverted:
        d.fillRect(RECT_X, y, 4, ROW_H, VALUE)
        for dx, dy, w, h in ((0, 0, RECT_W, 2), (0, ROW_H - 2, RECT_W, 2),
                             (0, 0, 2, ROW_H), (RECT_W - 2, 0, 2, ROW_H)):
            d.fillRect(RECT_X + dx, y + dy, w, h, VALUE)
    draw_text(RECT_X + PAD, ty, LABELS[i], label_color, scale)
    value = value_text(i)
    draw_text(RECT_X + RECT_W - PAD - text_width(value, scale), ty, value, value_color, scale)


def draw_full():
    d.fillScreen(BG)
    draw_text((W - text_width(TITLE, TITLE_SCALE)) // 2, TITLE_Y, TITLE, VALUE, TITLE_SCALE)
    d.fillRect(RECT_X, RULE_Y, RECT_W, 2, LABEL)
    for i in range(ROWS):
        draw_row(i)
    hint = HINT_ADJUST if mode == MODE_ADJUST else HINT
    draw_text((W - text_width(hint, FOOTER_SCALE)) // 2, FOOTER_Y, hint, LABEL, FOOTER_SCALE)


def cal_index():
    return nearest(CAL_STEPS, cfg["calx"]) * 3 + nearest(CAL_STEPS, cfg["caly"])


def step(i, delta):
    if i == 0:
        idx = nearest(BRIGHT_STEPS, cfg["brightness"])
        cfg["brightness"] = BRIGHT_STEPS[(idx + delta) % len(BRIGHT_STEPS)]
        d.setBrightness(cfg["brightness"])
        return "brightness", cfg["brightness"]
    if i == 1:
        idx = FONT_STEPS.index(cfg["font"])
        cfg["font"] = FONT_STEPS[(idx + delta) % len(FONT_STEPS)]
        return "font", cfg["font"]
    if i == 2:
        cfg["clock24"] = not cfg["clock24"]
        return "clock24", cfg["clock24"]
    idx = (cal_index() + delta) % 9
    cfg["calx"] = CAL_STEPS[idx // 3]
    cfg["caly"] = CAL_STEPS[idx % 3]
    return "touchcal", "%+d,%+d" % (cfg["calx"], cfg["caly"])


def load():
    try:
        with open(PATH) as handle:
            obj = json.loads(handle.read())
    except OSError:
        return "no-file"
    except Exception as error:
        return "bad-file %s" % error
    # Older files may still carry "theme"; it is ignored, not an error.
    for key in ("v", "brightness", "font", "calx", "caly"):
        if key in obj:
            cfg[key] = int(obj[key])
    if "clock24" in obj:
        cfg["clock24"] = bool(obj["clock24"])
    cfg["brightness"] = BRIGHT_STEPS[nearest(BRIGHT_STEPS, cfg["brightness"])]
    if cfg["font"] not in FONT_STEPS:
        cfg["font"] = FONT_STEPS[0]
    cfg["calx"] = CAL_STEPS[nearest(CAL_STEPS, cfg["calx"])]
    cfg["caly"] = CAL_STEPS[nearest(CAL_STEPS, cfg["caly"])]
    return "loaded"


def save():
    payload = json.dumps(cfg)
    try:
        with open(PATH, "w") as handle:
            handle.write(payload)
    except OSError as error:
        return False, str(error)
    return True, len(payload)


def toggle_mode():
    global mode
    mode = MODE_BROWSE if mode == MODE_ADJUST else MODE_ADJUST
    draw_full()
    emit("key", btn="a+b", mode="adjust" if mode == MODE_ADJUST else "browse", row=sel)


def key_single(btn):
    global sel
    if mode == MODE_BROWSE:
        previous = sel
        sel = (sel + (1 if btn == "b" else -1)) % ROWS
        draw_row(previous)
        draw_row(sel)
        emit("key", btn=btn, mode="browse", row=sel)
        return
    key, value = step(sel, 1 if btn == "a" else -1)
    if key == "font":
        draw_full()
    else:
        draw_row(sel)
    ok, detail = save()
    emit("key", btn=btn, mode="adjust", row=sel, key=key, value=value)
    emit("save", ok=ok, detail=detail)


def row_at(y):
    for i in range(ROWS):
        top = ROW_Y0 + i * (ROW_H + ROW_GAP)
        if top <= y < top + ROW_H:
            return i
    return None


reason = load()
persist = reason == "loaded"
d.setBrightness(cfg["brightness"])
draw_full()
gc.collect()
emit("ready", w=W, h=H, persist=persist, load=reason, scheme="mono", mode="browse",
     family="xiaodianzhen-8px" if PIXEL else "builtin", pixel=PIXEL,
     glyphs=len(GLYPHS), heap=gc.mem_free(), **cfg)

was_touch = False
last_ms = time.ticks_ms() - 1000

while True:
    M5.update()
    now = time.ticks_ms()

    # A / B with a 150 ms combo window: A+B toggles browse <-> adjust.
    a_now = M5.BtnA.isPressed()
    b_now = M5.BtnB.isPressed()
    a_edge = a_now and not a_prev
    b_edge = b_now and not b_prev
    if a_now and b_now and (pending or a_edge or b_edge) and not combo_latch:
        combo_latch = True
        pending = ""
        toggle_mode()
    else:
        if not (a_now and b_now):
            combo_latch = False
        if a_edge and not pending and not b_now:
            pending = "a"
            pending_ms = now
        if b_edge and not pending and not a_now:
            pending = "b"
            pending_ms = now
        if pending and time.ticks_diff(now, pending_ms) >= COMBO_MS:
            key_single(pending)
            pending = ""
    a_prev = a_now
    b_prev = b_now

    if M5.Touch.getCount() > 0:
        x = M5.Touch.getX()
        y = M5.Touch.getY()
        if not was_touch and time.ticks_diff(now, last_ms) >= 220:
            last_ms = now
            sx = x - cfg["calx"]
            sy = y - cfg["caly"]
            row = row_at(sy)
            zone = "none" if row is None else ("left" if sx < W // 2 else "right")
            emit("tap", x=x, y=y, sx=sx, sy=sy, row=row, zone=zone)
            if row is not None:
                if mode == MODE_ADJUST:
                    # Touch always means browse mode again.
                    mode = MODE_BROWSE
                    draw_full()
                previous = sel
                sel = row
                key, value = step(row, -1 if zone == "left" else 1)
                if key == "font":
                    draw_full()
                else:
                    if previous != row:
                        draw_row(previous)
                    draw_row(row)
                ok, detail = save()
                persist = ok
                emit("set", key=key, value=value)
                emit("save", ok=ok, detail=detail)
        was_touch = True
    else:
        was_touch = False
    time.sleep_ms(20)
