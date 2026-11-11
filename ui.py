import os
import sys
import math
import base64
import struct
import zlib
import tkinter as tk
from tkinter import font as tkfont

CANVAS = "#F3F4EF"
SURFACE = "#FFFFFF"
SURFACE_2 = "#EEEFE9"
BORDER = "#E5E6DF"
BORDER_STRONG = "#C9CBC2"
TEXT = "#101211"
MUTED = "#5F6259"
FAINT = "#9B9E93"
ACCENT = "#B8443F"
ACCENT_HOVER = "#9F3935"
ACCENT_PRESSED = "#8A2F2B"
ACCENT_CONTAINER = "#F6EAE9"
ACCENT_SOFT_HOVER = "#EFD9D7"
ON_ACCENT = "#FFFFFF"
ON_ACCENT_MUTED = "#FFF1EF"
WARN_TEXT = "#8A6100"
WARN_BG = "#FBF1D0"
DARK = "#241B18"
DARK_MUTED = "#D9D2CD"
LEMON = "#F2E14C"
GREEN = "#4D8C47"
if os.name == "nt":
    KEY = "#FE00FE"
else:
    KEY = "#F3F4EF"

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "шрифты")
CAP = 0.707

if os.name == "nt":
    REG, MED, SEMI = "Segoe UI", "Segoe UI", "Segoe UI Semibold"
elif sys.platform == "darwin":
    REG, MED, SEMI = "Helvetica Neue", "Helvetica Neue", "Helvetica Neue"
else:
    REG, MED, SEMI = "DejaVu Sans", "DejaVu Sans", "DejaVu Sans"
H1 = (SEMI, -28)
H2 = (SEMI, -17)
CARD_T = (SEMI, -15)
METRIC = (SEMI, -32)
BODY = (REG, -14)
BODY_M = (MED, -14)
BODY_S = (SEMI, -14)
TEXT13 = (REG, -13)
SMALL = (REG, -12)
SMALL_M = (MED, -12)
BADGE = (SEMI, -11)
MONO = ("Menlo" if sys.platform == "darwin" else "Consolas", -13)

CHIPS = {
    "норма": (MUTED, SURFACE_2),
    "в порядке": (MUTED, SURFACE_2),
    "внимание": (WARN_TEXT, WARN_BG),
    "есть замечания": (WARN_TEXT, WARN_BG),
    "плохо": (WARN_TEXT, WARN_BG),
    "авария": (ACCENT, ACCENT_CONTAINER),
    "критично": (ACCENT, ACCENT_CONTAINER),
    "неисправен": (TEXT, BORDER),
    "в центре": (MUTED, SURFACE_2),
    "в работе": (WARN_TEXT, WARN_BG),
    "новое": (ACCENT, ACCENT_CONTAINER),
    "датчик": (MUTED, SURFACE_2),
    "житель": (MUTED, SURFACE_2),
    "центр": (MUTED, SURFACE_2),
    "обмен": (MUTED, SURFACE_2),
}

BUTTONS = {
    "primary": (ACCENT, ON_ACCENT, None, ACCENT_HOVER, ACCENT_PRESSED),
    "secondary": (SURFACE, TEXT, BORDER_STRONG, SURFACE_2, BORDER),
    "outline": (None, ACCENT, ACCENT, ACCENT_CONTAINER, ACCENT_SOFT_HOVER),
    "soft": (ACCENT_CONTAINER, ACCENT, None, ACCENT_SOFT_HOVER, "#E8CCC9"),
    "ghost": (None, MUTED, None, SURFACE_2, BORDER),
}

TEXT_STYLES = {
    "h1": ("H1", TEXT),
    "h2": ("H2", TEXT),
    "card": ("CARD_T", TEXT),
    "metric": ("METRIC", TEXT),
    "body": ("BODY", TEXT),
    "body_m": ("BODY_M", TEXT),
    "body_s": ("BODY_S", TEXT),
    "muted": ("TEXT13", MUTED),
    "muted14": ("BODY", MUTED),
    "small": ("SMALL", MUTED),
    "small_m": ("SMALL_M", MUTED),
    "error": ("SMALL", ACCENT),
    "faint": ("SMALL", FAINT),
}

STYLE_FONT = {
    "text": ("BODY", TEXT),
    "name": ("BODY_M", TEXT),
    "bold": ("BODY_S", TEXT),
    "muted": ("BODY", MUTED),
    "accent": ("BODY_S", ACCENT),
    "small": ("SMALL", MUTED),
}

sprites = {}
fonts = {}
dialogs = []


def prepare():
    if os.name != "nt":
        return
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    if os.path.exists(FONT_DIR):
        for name in os.listdir(FONT_DIR):
            if name.endswith(".ttf"):
                ctypes.windll.gdi32.AddFontResourceExW(os.path.join(FONT_DIR, name), 0x10, 0)


def make_clear(win):
    if os.name == "nt":
        win.attributes("-transparentcolor", KEY)


def setup(root):
    global REG, MED, SEMI, H1, H2, CARD_T, METRIC, BODY, BODY_M, BODY_S, TEXT13, SMALL, SMALL_M, BADGE
    names = tkfont.families()
    if "Onest" in names and "Onest Medium" in names and "Onest SemiBold" in names:
        REG = "Onest"
        MED = "Onest Medium"
        SEMI = "Onest SemiBold"
    H1 = (SEMI, -28)
    H2 = (SEMI, -17)
    CARD_T = (SEMI, -15)
    METRIC = (SEMI, -32)
    BODY = (REG, -14)
    BODY_M = (MED, -14)
    BODY_S = (SEMI, -14)
    TEXT13 = (REG, -13)
    SMALL = (REG, -12)
    SMALL_M = (MED, -12)
    BADGE = (SEMI, -11)
    root.configure(bg=CANVAS)


def font_of(name):
    return globals()[name]


def get_font(font):
    if font not in fonts:
        fonts[font] = tkfont.Font(font=font)
    return fonts[font]


def text_width(font, text):
    return get_font(font).measure(text)


def fit(font, text, width):
    text = str(text)
    if text_width(font, text) <= width:
        return text
    while len(text) > 1 and text_width(font, text + "…") > width:
        text = text[:-1]
    return text + "…"


def put(c, x, cy, text, font, fill, anchor="w", tag="text"):
    cap = abs(font[1]) * CAP
    baseline = cy + cap / 2
    return base(c, x, baseline, text, font, fill, anchor, tag)


def base(c, x, baseline, text, font, fill, anchor="w", tag="text", width=None):
    descent = get_font(font).metrics("descent")
    corner_anchor = {"w": "sw", "e": "se", "center": "s"}[anchor]
    if anchor == "center":
        corner_anchor = "s"
    if width is None:
        return c.create_text(x, baseline + descent, text=text, font=font, fill=fill, anchor=corner_anchor, tags=tag)
    return c.create_text(x, baseline + descent, text=text, font=font, fill=fill, anchor="sw", width=width, tags=tag)


def hex_to_rgb(color):
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def corner(r, fill, border, bw, quad, hard):
    key = (r, fill, border, bw, quad, hard)
    if key in sprites:
        return sprites[key]
    fill_rgb = hex_to_rgb(fill)
    border_rgb = None
    if border:
        border_rgb = hex_to_rgb(border)
    key_rgb = hex_to_rgb(KEY)
    cx = r if quad in ("tl", "bl") else 0
    cy = r if quad in ("tl", "tr") else 0
    n = 4
    rows = []
    for j in range(r):
        row = bytearray()
        for i in range(r):
            count = 0
            sr = 0
            sg = 0
            sb = 0
            for sj in range(n):
                for si in range(n):
                    d = math.hypot(i + (si + 0.5) / n - cx, j + (sj + 0.5) / n - cy)
                    if d > r:
                        continue
                    color = fill_rgb
                    if border_rgb is not None and d > r - bw:
                        color = border_rgb
                    count += 1
                    sr += color[0]
                    sg += color[1]
                    sb += color[2]
            if hard:
                if count * 2 >= n * n:
                    row += bytes((sr // count, sg // count, sb // count, 255))
                else:
                    row += bytes((key_rgb[0], key_rgb[1], key_rgb[2], 255))
            elif count == 0:
                row += bytes((0, 0, 0, 0))
            else:
                row += bytes((sr // count, sg // count, sb // count, round(255 * count / (n * n))))
        rows.append(bytes(row))
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", r, r, 8, 6, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    sprites[key] = tk.PhotoImage(data=base64.b64encode(png))
    return sprites[key]


def rect(c, x1, y1, x2, y2, color, tag="box"):
    if x2 > x1 and y2 > y1:
        c.create_rectangle(x1, y1, x2, y2, fill=color, outline="", tags=tag)


def box(c, x1, y1, x2, y2, r, fill, border=None, bw=1, hard=False, tag="box"):
    r = min(r, (x2 - x1) // 2, (y2 - y1) // 2)
    b = 0
    if border:
        b = bw
    if r > 0:
        c.create_image(x1, y1, image=corner(r, fill, border, bw, "tl", hard), anchor="nw", tags=tag)
        c.create_image(x2 - r, y1, image=corner(r, fill, border, bw, "tr", hard), anchor="nw", tags=tag)
        c.create_image(x1, y2 - r, image=corner(r, fill, border, bw, "bl", hard), anchor="nw", tags=tag)
        c.create_image(x2 - r, y2 - r, image=corner(r, fill, border, bw, "br", hard), anchor="nw", tags=tag)
    if border:
        rect(c, x1 + r, y1, x2 - r, y1 + b, border, tag)
        rect(c, x1 + r, y2 - b, x2 - r, y2, border, tag)
        rect(c, x1, y1 + r, x1 + b, y2 - r, border, tag)
        rect(c, x2 - b, y1 + r, x2, y2 - r, border, tag)
    rect(c, x1 + b, y1 + r, x2 - b, y2 - r, fill, tag)
    rect(c, x1 + r, y1 + b, x2 - r, y2 - b, fill, tag)


def raise_widget(widget):
    tk.Misc.tkraise(widget)


def new_canvas(parent, width, height, bg=None):
    if bg is None:
        bg = parent["bg"]
    return tk.Canvas(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0)


def label(parent, text, kind="body"):
    font_name, color = TEXT_STYLES[kind]
    return tk.Label(parent, text=text, font=font_of(font_name), fg=color, bg=parent["bg"], anchor="w", justify="left")


def card(parent, r=20, pad=24, fill=SURFACE, border=BORDER, bg=None, auto=None, hard=False):
    if bg is None:
        bg = parent["bg"]
    c = new_canvas(parent, 2 * pad + 2, 2 * pad + 2, bg)
    c.inner = tk.Frame(c, bg=fill)
    c.win = c.create_window(pad, pad, window=c.inner, anchor="nw")
    c.opts = {"r": r, "pad": pad, "fill": fill, "border": border, "auto": auto, "hard": hard}
    c.bind("<Configure>", card_configure)
    if auto:
        c.inner.bind("<Configure>", card_fit)
    return c


def card_paint(c):
    o = c.opts
    w = c.winfo_width()
    h = c.winfo_height()
    c.delete("box")
    box(c, 0, 0, w, h, o["r"], o["fill"], o["border"], 1, o["hard"])
    c.tag_lower("box")
    inner_w = max(1, w - 2 * o["pad"])
    if o["auto"] == "hw":
        return
    if o["auto"]:
        c.itemconfigure(c.win, width=inner_w)
    else:
        c.itemconfigure(c.win, width=inner_w, height=max(1, h - 2 * o["pad"]))


def card_configure(event):
    card_paint(event.widget)


def card_fit(event):
    c = event.widget.master
    o = c.opts
    need_h = event.height + 2 * o["pad"]
    if int(c["height"]) != need_h:
        c.configure(height=need_h)
    if o["auto"] == "hw":
        need_w = event.width + 2 * o["pad"]
        if int(c["width"]) != need_w:
            c.configure(width=need_w)


def page(parent, title, text):
    frame = tk.Frame(parent, bg=CANVAS, padx=40, pady=32)
    head = new_canvas(frame, 100, 48, CANVAS)
    head.pack(fill="x", pady=(0, 20))
    base(head, 0, 22, title, H1, TEXT, "w", "title")
    frame.subtitle = base(head, 0, 43, text, TEXT13, MUTED, "w", "subtitle")
    frame.head = head
    frame.actions = tk.Frame(head, bg=CANVAS)
    head.create_window(0, 0, window=frame.actions, anchor="ne", tags="actions")
    head.bind("<Configure>", page_configure)
    return frame


def page_configure(event):
    c = event.widget
    c.coords("actions", event.width, 0)


def page_subtitle(frame, text):
    frame.head.itemconfigure(frame.subtitle, text=text)


def button(parent, text, command, kind="secondary", width=None, height=44):
    if width is None:
        width = text_width(BODY_S, text) + 40
    c = new_canvas(parent, width, height)
    c.text = text
    c.command = command
    c.kind = kind
    c.state = "normal"
    c.configure(cursor="hand2")
    c.bind("<Configure>", button_configure)
    c.bind("<Enter>", button_enter)
    c.bind("<Leave>", button_leave)
    c.bind("<ButtonPress-1>", button_press)
    c.bind("<ButtonRelease-1>", button_release)
    return c


def button_paint(c):
    c.delete("all")
    fill, fg, border, hover, pressed = BUTTONS[c.kind]
    if fill is None:
        fill = c["bg"]
    if c.state == "hover":
        fill = hover
    elif c.state == "pressed":
        fill = pressed
    w = c.winfo_width()
    h = c.winfo_height()
    bw = 1
    if c.kind == "outline":
        bw = 2
    box(c, 0, 0, w, h, 14, fill, border, bw)
    put(c, w / 2, h / 2, c.text, BODY_S, fg, "center")


def button_configure(event):
    button_paint(event.widget)


def button_text(c, text):
    c.text = text
    c.configure(width=text_width(BODY_S, text) + 40)
    button_paint(c)


def button_enter(event):
    event.widget.state = "hover"
    button_paint(event.widget)


def button_leave(event):
    event.widget.state = "normal"
    button_paint(event.widget)


def button_press(event):
    event.widget.state = "pressed"
    button_paint(event.widget)


def button_release(event):
    c = event.widget
    inside = 0 <= event.x < c.winfo_width() and 0 <= event.y < c.winfo_height()
    c.state = "hover"
    button_paint(c)
    if inside and c.command is not None:
        c.command()


def chip(parent, text="", bg=None):
    c = new_canvas(parent, 1, 1, bg)
    set_chip(c, text)
    return c


def set_chip(c, text):
    c.delete("all")
    if text not in CHIPS:
        c.configure(width=1, height=1)
        return
    fg, fill = CHIPS[text]
    w = text_width(SMALL_M, text) + 20
    c.configure(width=w, height=20)
    box(c, 0, 0, w, 20, 10, fill)
    put(c, w / 2, 10, text, SMALL_M, fg, "center")


def circle(parent, size, fill, text="", fg=ACCENT):
    c = new_canvas(parent, size, size)
    box(c, 0, 0, size, size, size // 2, fill)
    if text:
        put(c, size / 2, size / 2, text, SMALL_M, fg, "center")
    return c


def logo(parent, text, fill, fg):
    c = new_canvas(parent, 24, 24)
    box(c, 0, 0, 24, 24, 7, fill)
    put(c, 12, 12, text, BADGE, fg, "center")
    return c


def dot(parent, color, bg=None):
    c = new_canvas(parent, 8, 8, bg)
    box(c, 0, 0, 8, 8, 4, color)
    return c


def dot_set(c, color):
    c.delete("all")
    box(c, 0, 0, 8, 8, 4, color)


def paragraph(c, x, baseline, text, font, fill, width, pitch=None):
    if pitch is None:
        pitch = round(abs(font[1]) * 1.3)
    words = str(text).split(" ")
    line = ""
    for word in words:
        trial = word
        if line != "":
            trial = line + " " + word
        if line != "" and text_width(font, trial) > width:
            base(c, x, baseline, line, font, fill, "w")
            baseline += pitch
            line = word
        else:
            line = trial
    base(c, x, baseline, line, font, fill, "w")
    return baseline


def field(parent, width=None, icon=False, bg=None):
    if width is None:
        width = 200
    c = new_canvas(parent, width, 44, bg)
    c.focus_on = False
    c.error = False
    c.icon = icon
    c.entry = tk.Entry(c, font=BODY, bd=0, relief="flat", bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                       highlightthickness=0)
    c.win = c.create_window(14, 22, window=c.entry, anchor="w")
    c.bind("<Configure>", field_configure)
    c.entry.bind("<FocusIn>", field_focus_in)
    c.entry.bind("<FocusOut>", field_focus_out)
    return c


def field_paint(c):
    c.delete("box")
    w = c.winfo_width()
    border = BORDER_STRONG
    bw = 1
    if c.focus_on or c.error:
        border = ACCENT
        bw = 2
    box(c, 0, 0, w, 44, 12, SURFACE, border, bw)
    left = 14
    if c.icon:
        c.create_oval(17, 14, 29, 26, outline=MUTED, width=2, tags="box")
        c.create_line(28, 25, 33, 30, fill=MUTED, width=2, tags="box")
        left = 42
    c.coords(c.win, left, 22)
    c.itemconfigure(c.win, width=max(10, w - left - 14))
    c.tag_lower("box")


def field_configure(event):
    field_paint(event.widget)


def field_focus_in(event):
    c = event.widget.master
    c.focus_on = True
    field_paint(c)


def field_focus_out(event):
    c = event.widget.master
    c.focus_on = False
    field_paint(c)


def field_set(c, text):
    c.entry.delete(0, "end")
    c.entry.insert(0, text)


def field_get(c):
    return c.entry.get()


def field_error(c, on):
    c.error = on
    field_paint(c)


def select(parent, values, width=None, command=None, bg=None):
    if width is None:
        width = 200
    c = new_canvas(parent, width, 44, bg)
    c.values = list(values)
    c.value = ""
    c.command = command
    c.open = False
    c.configure(cursor="hand2")
    c.bind("<Configure>", select_configure)
    c.bind("<Button-1>", select_open)
    return c


def select_paint(c):
    c.delete("all")
    w = c.winfo_width()
    border = BORDER_STRONG
    bw = 1
    if c.open:
        border = ACCENT
        bw = 2
    box(c, 0, 0, w, 44, 12, SURFACE, border, bw)
    put(c, 14, 22, fit(BODY, c.value, w - 60), BODY, TEXT)
    c.create_line(w - 24, 20, w - 20, 24, w - 16, 20, fill=MUTED, width=2)


def select_configure(event):
    select_paint(event.widget)


def select_get(c):
    return c.value


def select_set(c, value):
    c.value = value
    select_paint(c)


def select_values(c, values):
    c.values = list(values)
    if c.value not in c.values:
        c.value = ""
        if len(c.values) > 0:
            c.value = c.values[0]
    select_paint(c)


def select_index(c, index):
    if 0 <= index < len(c.values):
        select_set(c, c.values[index])


def select_open(event):
    c = event.widget
    if c.open or len(c.values) == 0:
        return
    c.open = True
    select_paint(c)
    width = c.winfo_width()
    height = len(c.values) * 40 + 12
    win = tk.Toplevel(c)
    win.overrideredirect(True)
    win.configure(bg=KEY)
    make_clear(win)
    win.geometry(str(width) + "x" + str(height) + "+" + str(c.winfo_rootx()) + "+" + str(c.winfo_rooty() + 48))
    pc = new_canvas(win, width, height, KEY)
    pc.pack()
    pc.owner = c
    pc.win = win
    pc.hover = -1
    pc.bind("<Motion>", select_motion)
    pc.bind("<Button-1>", select_pick)
    win.bind("<Escape>", select_escape)
    win.pc = pc
    list_paint(pc)
    win.update_idletasks()
    win.wait_visibility()
    win.grab_set()
    win.focus_force()


def list_paint(pc):
    pc.delete("all")
    c = pc.owner
    w = int(pc["width"])
    h = int(pc["height"])
    box(pc, 0, 0, w, h, 14, SURFACE, BORDER, 1, True)
    for i in range(len(c.values)):
        y = 6 + i * 40
        if i == pc.hover:
            box(pc, 6, y, w - 6, y + 40, 10, CANVAS)
        font = BODY
        if c.values[i] == c.value:
            font = BODY_S
        put(pc, 20, y + 20, c.values[i], font, TEXT)


def select_motion(event):
    pc = event.widget
    row = (event.y - 6) // 40
    if row != pc.hover:
        pc.hover = row
        list_paint(pc)


def select_pick(event):
    pc = event.widget
    c = pc.owner
    row = (event.y - 6) // 40
    inside = 0 <= event.x < int(pc["width"]) and 0 <= event.y < int(pc["height"])
    list_close(pc)
    if inside and 0 <= row < len(c.values):
        c.value = c.values[row]
        select_paint(c)
        if c.command is not None:
            c.command()


def select_escape(event):
    list_close(event.widget.pc)


def list_close(pc):
    c = pc.owner
    c.open = False
    select_paint(c)
    pc.win.grab_release()
    pc.win.destroy()


def switch(parent, text, variable):
    f = tk.Frame(parent, bg=parent["bg"])
    c = new_canvas(f, 40, 24)
    c.variable = variable
    c.configure(cursor="hand2")
    c.pack(side="left")
    c.bind("<Button-1>", switch_click)
    t = label(f, text, "muted")
    t.pack(side="left", padx=(10, 0))
    t.canvas = c
    t.bind("<Button-1>", switch_click)
    switch_paint(c)
    return f


def switch_paint(c):
    c.delete("all")
    on = c.variable.get()
    track = BORDER_STRONG
    x = 3
    if on:
        track = ACCENT
        x = 19
    box(c, 0, 0, 40, 24, 12, track)
    box(c, x, 3, x + 18, 21, 9, SURFACE)


def switch_click(event):
    c = event.widget
    if hasattr(c, "canvas"):
        c = c.canvas
    c.variable.set(not c.variable.get())
    switch_paint(c)


def segments(parent, count, value, command=None):
    c = new_canvas(parent, 300, 44)
    c.count = count
    c.value = value
    c.command = command
    c.configure(cursor="hand2")
    c.bind("<Configure>", segments_configure)
    c.bind("<Button-1>", segments_click)
    return c


def segments_paint(c):
    c.delete("all")
    w = c.winfo_width()
    each = (w - 8 * (c.count - 1)) / c.count
    for i in range(1, c.count + 1):
        x1 = round((i - 1) * (each + 8))
        x2 = round(x1 + each)
        if i == c.value:
            box(c, x1, 0, x2, 44, 12, ACCENT_CONTAINER, ACCENT, 2)
            color = ACCENT
        else:
            box(c, x1, 0, x2, 44, 12, SURFACE_2)
            color = TEXT
        put(c, (x1 + x2) / 2, 22, str(i), BODY_S, color, "center")


def segments_configure(event):
    segments_paint(event.widget)


def segments_click(event):
    c = event.widget
    each = (c.winfo_width() - 8 * (c.count - 1)) / c.count
    index = int(event.x // (each + 8)) + 1
    if 1 <= index <= c.count:
        c.value = index
        segments_paint(c)
        if c.command is not None:
            c.command()


def pills(parent, labels, command):
    c = new_canvas(parent, 10, 32)
    c.labels = list(labels)
    c.value = c.labels[0]
    c.command = command
    c.hits = []
    c.configure(cursor="hand2")
    width = -8
    for text in c.labels:
        width += text_width(BODY_M, text) + 32 + 8
    c.configure(width=width)
    c.bind("<Configure>", pills_configure)
    c.bind("<Button-1>", pills_click)
    return c


def pills_paint(c):
    c.delete("all")
    c.hits = []
    x = 0
    for text in c.labels:
        w = text_width(BODY_M, text) + 32
        if text == c.value:
            box(c, x, 0, x + w, 32, 16, DARK)
            color = ON_ACCENT
        else:
            box(c, x, 0, x + w, 32, 16, SURFACE, BORDER)
            color = TEXT
        put(c, x + w / 2, 16, text, BODY_M, color, "center")
        c.hits.append((x, x + w, text))
        x += w + 8


def pills_configure(event):
    pills_paint(event.widget)


def pills_value(c):
    return c.value


def pills_click(event):
    c = event.widget
    for x1, x2, text in c.hits:
        if x1 <= event.x < x2:
            c.value = text
            pills_paint(c)
            if c.command is not None:
                c.command()


def nav_item(parent, text, command):
    c = new_canvas(parent, 208, 40)
    c.text = text
    c.command = command
    c.active = False
    c.badge = ""
    c.hover = False
    c.configure(cursor="hand2")
    c.bind("<Configure>", nav_configure)
    c.bind("<Enter>", nav_enter)
    c.bind("<Leave>", nav_leave)
    c.bind("<Button-1>", nav_click)
    return c


def nav_paint(c):
    c.delete("all")
    w = c.winfo_width()
    if c.active:
        box(c, 0, 0, w, 40, 12, ACCENT_CONTAINER)
        put(c, 12, 20, c.text, BODY_S, ACCENT)
    else:
        if c.hover:
            box(c, 0, 0, w, 40, 12, SURFACE_2)
        put(c, 12, 20, c.text, BODY_M, TEXT)
    if c.badge:
        bw = max(21, text_width(BADGE, c.badge) + 14)
        box(c, w - 12 - bw, 12, w - 12, 28, 8, ACCENT)
        put(c, w - 12 - bw / 2, 20, c.badge, BADGE, ON_ACCENT, "center")


def nav_configure(event):
    nav_paint(event.widget)


def nav_set(c, active, badge):
    c.active = active
    c.badge = badge
    nav_paint(c)


def nav_enter(event):
    event.widget.hover = True
    nav_paint(event.widget)


def nav_leave(event):
    event.widget.hover = False
    nav_paint(event.widget)


def nav_click(event):
    c = event.widget
    c.command(c.text)


def menu_label(parent, text, command):
    c = new_canvas(parent, text_width(TEXT13, text) + 20, 23)
    c.text = text
    c.command = command
    c.hover = False
    c.configure(cursor="hand2")
    c.bind("<Configure>", menu_label_configure)
    c.bind("<Enter>", menu_label_enter)
    c.bind("<Leave>", menu_label_leave)
    c.bind("<Button-1>", menu_label_click)
    return c


def menu_label_paint(c):
    c.delete("all")
    w = c.winfo_width()
    if c.hover:
        box(c, 0, 0, w, 23, 8, SURFACE_2)
    put(c, w / 2, 11.5, c.text, TEXT13, MUTED, "center")


def menu_label_configure(event):
    menu_label_paint(event.widget)


def menu_label_enter(event):
    event.widget.hover = True
    menu_label_paint(event.widget)


def menu_label_leave(event):
    event.widget.hover = False
    menu_label_paint(event.widget)


def menu_label_click(event):
    c = event.widget
    c.command(c)


def table(parent, columns, row_h=52, head_h=40, bg=SURFACE, gap=16, pad=12, selectable=True, radius=12, fit=False):
    frame = tk.Frame(parent, bg=bg)
    frame.fit = fit
    frame.radius = radius
    frame.gap = gap
    frame.pad = pad
    frame.selectable = selectable
    frame.head = new_canvas(frame, 10, max(head_h, 1), bg)
    frame.body = new_canvas(frame, 10, 10, bg)
    if head_h > 0:
        frame.head.pack(fill="x")
    frame.body.pack(fill="both", expand=True)
    frame.head.table = frame
    frame.body.table = frame
    frame.columns = columns
    frame.row_h = row_h
    frame.head_h = head_h
    frame.rows = []
    frame.selected = None
    frame.empty = ""
    frame.hits = []
    frame.on_select = None
    frame.on_button = None
    frame.bgc = bg
    frame.head.bind("<Configure>", table_head_configure)
    frame.body.bind("<Configure>", table_body_configure)
    frame.body.bind("<Button-1>", table_click)
    frame.body.bind("<MouseWheel>", table_wheel)
    frame.body.bind("<Enter>", table_enter)
    return frame


def table_enter(event):
    event.widget.focus_set()


def table_x(frame, width):
    fixed = 0
    flex = 0
    for col in frame.columns:
        if col[1] == 0:
            flex += 1
        else:
            fixed += col[1]
    free = width - 2 * frame.pad - frame.gap * (len(frame.columns) - 1) - fixed
    each = max(40, free // max(1, flex))
    result = []
    x = frame.pad
    for col in frame.columns:
        w = col[1]
        if w == 0:
            w = each
        result.append((x, w))
        x += w + frame.gap
    return result


def table_head_paint(c):
    t = c.table
    c.delete("all")
    for col, (x, w) in zip(t.columns, table_x(t, c.winfo_width())):
        if col[2] == "r":
            put(c, x + w, t.head_h / 2, col[0], SMALL_M, MUTED, "e")
        else:
            put(c, x, t.head_h / 2, col[0], SMALL_M, MUTED, "w")


def table_head_configure(event):
    table_head_paint(event.widget)


def cell_style(col, cell):
    style = "text"
    if len(col) > 3:
        style = col[3]
    if isinstance(cell, tuple) and cell[0] in STYLE_FONT:
        style = cell[0]
    return style


def table_body_paint(c):
    t = c.table
    c.delete("all")
    t.hits = []
    width = c.winfo_width()
    xs = table_x(t, width)
    rh = t.row_h
    if len(t.rows) == 0:
        put(c, width / 2, 40, t.empty, BODY, MUTED, "center")
    for i in range(len(t.rows)):
        row = t.rows[i]
        y0 = i * rh
        selected = row["id"] == t.selected and t.selectable
        if selected:
            box(c, 0, y0, width, y0 + rh, t.radius, CANVAS)
        else:
            rect(c, 0, y0 + rh - 1, width, y0 + rh, BORDER, "line")
        cy = y0 + rh / 2
        for col, (x, w), cell in zip(t.columns, xs, row["cells"]):
            draw_cell(c, t, col, x, w, cy, cell, row["id"], selected)
    c.configure(scrollregion=(0, 0, width, max(c.winfo_height(), len(t.rows) * rh)))


def table_body_configure(event):
    table_body_paint(event.widget)


def draw_cell(c, t, col, x, w, cy, cell, row_id, selected):
    if isinstance(cell, tuple) and cell[0] == "chip":
        fg, fill = CHIPS.get(cell[1], (MUTED, SURFACE_2))
        cw = text_width(SMALL_M, cell[1]) + 20
        x1 = x
        if col[2] == "r":
            x1 = x + w - cw
        box(c, x1, cy - 10, x1 + cw, cy + 10, 10, fill)
        put(c, x1 + cw / 2, cy, cell[1], SMALL_M, fg, "center")
        return
    if isinstance(cell, tuple) and cell[0] == "buttons":
        bx = x
        for text, kind in cell[1]:
            bw = text_width(BODY_S, text) + 40
            fill, fg, border, hover, pressed = BUTTONS[kind]
            if fill is None:
                fill = t.bgc
                if selected:
                    fill = CANVAS
            bwid = 1
            if kind == "outline":
                bwid = 2
            box(c, bx, cy - 22, bx + bw, cy + 22, 14, fill, border, bwid)
            put(c, bx + bw / 2, cy, text, BODY_S, fg, "center")
            t.hits.append((bx, cy - 22, bx + bw, cy + 22, row_id, text))
            bx += bw + 4
        return
    style = cell_style(col, cell)
    text = cell
    if isinstance(cell, tuple):
        text = cell[1]
    font_name, color = STYLE_FONT[style]
    font = font_of(font_name)
    text = fit(font, text, w)
    if col[2] == "r":
        put(c, x + w, cy, text, font, color, "e")
    else:
        put(c, x, cy, text, font, color, "w")


def table_set(t, rows, empty=""):
    t.rows = rows
    t.empty = empty
    if t.fit:
        height = max(len(rows) * t.row_h, 80)
        if height > 520:
            height = 520
        t.body.configure(height=height)
    ids = [row["id"] for row in rows]
    if t.selected not in ids:
        t.selected = None
    table_body_paint(t.body)


def table_select(t, row_id):
    t.selected = row_id
    table_body_paint(t.body)


def table_selected(t):
    return t.selected


def table_click(event):
    c = event.widget
    t = c.table
    y = c.canvasy(event.y)
    for x1, y1, x2, y2, row_id, text in t.hits:
        if x1 <= event.x < x2 and y1 <= y < y2:
            t.selected = row_id
            table_body_paint(c)
            if t.on_select is not None:
                t.on_select()
            if t.on_button is not None:
                t.on_button(row_id, text)
            return
    index = int(y // t.row_h)
    if t.selectable and 0 <= index < len(t.rows):
        t.selected = t.rows[index]["id"]
        table_body_paint(c)
        if t.on_select is not None:
            t.on_select()


def table_wheel(event):
    c = event.widget
    t = c.table
    if len(t.rows) * t.row_h > c.winfo_height():
        if sys.platform == "darwin":
            c.yview_scroll(-event.delta, "units")
        else:
            c.yview_scroll(int(-event.delta / 120) * 2, "units")


def kpi(parent, title, note):
    c = new_canvas(parent, 200, 106, CANVAS)
    c.title = title
    c.value = "0"
    c.note = note
    c.hot = False
    c.bind("<Configure>", kpi_configure)
    return c


def kpi_paint(c):
    c.delete("all")
    w = c.winfo_width()
    if c.hot:
        fill = ACCENT
        border = None
        main = ON_ACCENT
        small = ON_ACCENT
        top = "#F5DDDB"
        low = "#F0CFCC"
    else:
        fill = SURFACE
        border = BORDER
        main = TEXT
        small = MUTED
        top = MUTED
        low = MUTED
    box(c, 0, 0, w, 106, 20, fill, border)
    base(c, 22, 29, c.title, TEXT13, top, "w")
    base(c, 22, 64, c.value, METRIC, main, "w")
    base(c, 22, 85, c.note, SMALL, low, "w")


def kpi_configure(event):
    kpi_paint(event.widget)


def kpi_set(c, value, note, hot):
    c.value = value
    c.note = note
    c.hot = hot
    kpi_paint(c)


def make_toast(parent, command):
    c = card(parent, 16, 18, DARK, None, bg=CANVAS, auto="hw")
    row = tk.Frame(c.inner, bg=DARK)
    row.pack()
    mark = dot(row, LEMON, DARK)
    mark.pack(side="left", padx=(0, 14))
    texts = tk.Frame(row, bg=DARK)
    texts.pack(side="left")
    c.title = tk.Label(texts, text="", font=BODY_S, fg=ON_ACCENT, bg=DARK, anchor="w")
    c.title.pack(anchor="w")
    c.text = tk.Label(texts, text="", font=SMALL, fg=DARK_MUTED, bg=DARK, anchor="w")
    c.text.pack(anchor="w")
    link = tk.Label(row, text="Открыть", font=BODY_S, fg=LEMON, bg=DARK, cursor="hand2")
    link.pack(side="left", padx=(24, 0))
    link.bind("<Button-1>", command)
    return c


def dialog(root, width):
    dim = tk.Toplevel(root)
    dim.overrideredirect(True)
    dim.configure(bg=TEXT)
    dim.attributes("-alpha", 0.38)
    dim.geometry(str(root.winfo_width()) + "x" + str(root.winfo_height()) + "+" + str(root.winfo_rootx()) + "+" + str(root.winfo_rooty()))
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.configure(bg=KEY)
    make_clear(win)
    win.dim = dim
    win.root = root
    win.width = width
    win.result = False
    win.card = card(win, 24, 28, SURFACE, None, bg=KEY, auto="h", hard=True)
    win.card.configure(width=width)
    win.card.pack()
    win.inner = win.card.inner
    win.bind("<Escape>", dialog_escape)
    dialogs.append(win)
    return win


def dialog_show(win):
    root = win.root
    win.update_idletasks()
    height = win.inner.winfo_reqheight() + 56
    win.card.configure(height=height)
    x = root.winfo_rootx() + (root.winfo_width() - win.width) // 2
    y = root.winfo_rooty() + (root.winfo_height() - height) // 2
    win.geometry(str(win.width) + "x" + str(height) + "+" + str(x) + "+" + str(y))
    win.update_idletasks()
    win.wait_visibility()
    win.grab_set()
    win.focus_force()


def dialog_close(win, result=False):
    win.result = result
    if win in dialogs:
        dialogs.remove(win)
    win.grab_release()
    win.dim.destroy()
    win.destroy()


def dialog_ok(event=None):
    dialog_close(dialogs[-1], True)


def dialog_cancel(event=None):
    dialog_close(dialogs[-1], False)


def dialog_escape(event):
    dialog_cancel()


def dialog_title(win, title, text):
    label(win.inner, title, "h2").pack(anchor="w")
    if text:
        t = label(win.inner, text, "muted")
        t.config(wraplength=win.width - 56)
        t.pack(anchor="w", pady=(6, 0))


def dialog_buttons(win, buttons):
    row = tk.Frame(win.inner, bg=SURFACE)
    row.pack(fill="x", pady=(24, 0))
    for text, kind, command in reversed(buttons):
        button(row, text, command, kind).pack(side="right", padx=(12, 0))
    return row


def confirm(root, title, text, ok_text, kind="primary"):
    win = dialog(root, 460)
    dialog_title(win, title, text)
    dialog_buttons(win, [("Отмена", "secondary", dialog_cancel), (ok_text, kind, dialog_ok)])
    dialog_show(win)
    root.wait_window(win)
    return win.result


def message(root, title, text):
    win = dialog(root, 460)
    dialog_title(win, title, text)
    dialog_buttons(win, [("Понятно", "primary", dialog_ok)])
    win.bind("<Return>", dialog_ok)
    dialog_show(win)
    root.wait_window(win)


def popup_menu(root, anchor, items, width=280):
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.configure(bg=KEY)
    make_clear(win)
    height = 12
    for item in items:
        if item is None:
            height += 3
        else:
            height += 42
    pc = new_canvas(win, width, height, KEY)
    pc.pack()
    pc.items = items
    pc.win = win
    pc.hover = -1
    pc.rows = []
    pc.bind("<Motion>", menu_motion)
    pc.bind("<Button-1>", menu_click)
    win.pc = pc
    win.bind("<Escape>", menu_escape)
    win.geometry(str(width) + "x" + str(height) + "+" + str(anchor.winfo_rootx()) + "+" + str(anchor.winfo_rooty() + anchor.winfo_height() + 4))
    menu_paint(pc)
    win.update_idletasks()
    win.wait_visibility()
    win.grab_set()
    win.focus_force()


def menu_paint(pc):
    pc.delete("all")
    w = int(pc["width"])
    h = int(pc["height"])
    box(pc, 0, 0, w, h, 14, SURFACE, BORDER, 1, True)
    y = 6
    pc.rows = []
    for index in range(len(pc.items)):
        item = pc.items[index]
        if item is None:
            rect(pc, 6, y + 1, w - 6, y + 2, BORDER, "line")
            y += 3
            continue
        if index == pc.hover:
            box(pc, 6, y, w - 6, y + 40, 10, CANVAS)
        put(pc, 18, y + 20, item[0], BODY_M, TEXT)
        if item[1]:
            put(pc, w - 18, y + 20, item[1], SMALL, FAINT, "e")
        pc.rows.append((y, y + 40, index))
        y += 42


def menu_row(pc, y):
    for y1, y2, index in pc.rows:
        if y1 <= y < y2:
            return index
    return -1


def menu_motion(event):
    pc = event.widget
    index = menu_row(pc, event.y)
    if index != pc.hover:
        pc.hover = index
        menu_paint(pc)


def menu_click(event):
    pc = event.widget
    index = menu_row(pc, event.y)
    inside = 0 <= event.x < int(pc["width"]) and 0 <= event.y < int(pc["height"])
    menu_close(pc)
    if inside and index >= 0:
        pc.items[index][2]()


def menu_escape(event):
    menu_close(event.widget.pc)


def menu_close(pc):
    pc.win.grab_release()
    pc.win.destroy()
