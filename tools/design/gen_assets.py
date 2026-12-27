#!/usr/bin/env python3
"""StarWorld 2 - Client-Design Phase 1 (cl:[C-DESIGN-a]): erzeugt alle neuen Bild-Assets.

Quellen (alle aus dem Projekt, keine Fremdgrafik):
  - Logo des Projektinhabers  /tmp/w01/input/starworld2_logo_original.png  (1672x941)
  - daraus freigestellt (Website-Build)  /tmp/w01/assets/_logo_full_src.png, _dragon_src.png
  - Website-Icon icon-512.png, eigene Koernung grain.png
Alles andere (Rauch, Glut, Rahmen, Knoepfe, Ladebalken) wird hier prozedural erzeugt.

Aufruf: SW2_DESIGN_SRC=<ordner> python3 gen_assets.py <ausgabeordner>
Danach Ausgabe nach m2dev-client/assets/ kopieren (ETC/, uiloading/) bzw. src/starworld2.ico nach
m2dev-client-src/src/UserInterface/. Ergebnis ist deterministisch (feste Zufalls-Seeds).
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC = os.environ.get("SW2_DESIGN_SRC", "/tmp/w01")  # Website-Build: input/, assets/ (nicht im Repo)
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/cdesign/out"

# Farben aus der Website (public/assets/css/style.css :root)
INK = (0x0b, 0x0a, 0x09)
RULE = (0x34, 0x30, 0x2d)
TEXT = (0xe4, 0xdd, 0xd2)
MUTED = (0xa3, 0x9a, 0x8c)
FAINT = (0x7a, 0x71, 0x66)
SILVER = (0xd9, 0xd6, 0xd0)
GOLD = (0xd7, 0xa6, 0x4a)
GOLD_HI = (0xf0, 0xc4, 0x6a)
RED = (0xc8, 0x23, 0x1b)
RED_HI = (0xe8, 0x47, 0x3a)


def p(*parts):
    path = os.path.join(OUT, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def save_tga(img, path):
    img = img.convert("RGBA")
    img.save(path, format="TGA", compression=None)


# ---------------------------------------------------------------- Hintergrund
def fbm(w, h, seed, base=5, octaves=6, gain=0.55):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cw = base * (2 ** o)
        ch = max(2, int(round(cw * h / w)))
        small = rng.random((ch + 1, cw + 1)).astype(np.float32)
        im = Image.fromarray(small, "F").resize((w, h), Image.BICUBIC)
        acc += amp * np.asarray(im)
        tot += amp
        amp *= gain
    acc /= tot
    acc -= acc.min()
    acc /= max(1e-6, acc.max())
    return acc


def smoke_layer(w, h, seed, strength=1.0):
    n1 = fbm(w, h, seed, base=4)
    n2 = fbm(w, h, seed + 17, base=7)
    # verwirbelt: zweite Noise verschiebt die Schwellen -> Schwaden statt Wolken
    s = np.clip((n1 * 0.65 + n2 * 0.35 - 0.42) * 2.2, 0, 1) ** 1.6
    s = np.asarray(Image.fromarray((s * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(w / 400)), np.float32) / 255.0
    return s * strength


def radial(w, h, cx, cy, rx, ry):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    return np.clip(1.0 - d, 0, 1) ** 1.5


def grain(w, h, amount=0.07):
    g = Image.open(os.path.join(SRC, "assets/grain.png")).convert("L")
    tile = Image.new("L", (w, h))
    for y in range(0, h, g.height):
        for x in range(0, w, g.width):
            tile.paste(g, (x, y))
    return (np.asarray(tile, np.float32) - 128.0) / 128.0 * amount


def embers(img, seed, count, region=None, max_r=2.6):
    w, h = img.size
    rng = np.random.default_rng(seed)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dots = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dg, dd = ImageDraw.Draw(glow), ImageDraw.Draw(dots)
    x0, y0, x1, y1 = region or (0, 0, w, h)
    for _ in range(count):
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        r = rng.uniform(0.6, max_r)
        a = int(rng.uniform(120, 255))
        col = (255, int(rng.uniform(110, 170)), int(rng.uniform(30, 60)))
        dg.ellipse((x - r * 4, y - r * 4, x + r * 4, y + r * 4), fill=col + (int(a * 0.35),))
        dd.ellipse((x - r, y - r, x + r, y + r), fill=col + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(max_r * 2.2))
    out = img.convert("RGBA")
    out.alpha_composite(glow)
    out.alpha_composite(dots.filter(ImageFilter.GaussianBlur(0.6)))
    return out.convert("RGB")


def smoky_background(w, h, seed, tint=(150, 140, 130), glow_at=(0.8, 0.0), red=0.0):
    base = np.zeros((h, w, 3), np.float32) + np.array(INK, np.float32)
    s = smoke_layer(w, h, seed)
    glow = radial(w, h, w * glow_at[0], h * glow_at[1], w * 0.75, h * 0.9)
    glow2 = radial(w, h, 0, h * 0.6, w * 0.55, h * 0.8)
    light = s * (0.22 + 0.30 * glow + 0.12 * glow2) + glow * 0.07 + glow2 * 0.03
    col = np.array(tint, np.float32)
    out = base + light[..., None] * col[None, None, :]
    if red:
        rg = radial(w, h, w * 0.85, h * 1.0, w * 0.6, h * 0.7) * red
        out += rg[..., None] * np.array(RED, np.float32)[None, None, :] * 0.35
    # Vignette
    vig = radial(w, h, w / 2, h / 2, w * 0.85, h * 0.95)
    out *= (0.55 + 0.45 * vig)[..., None]
    out += grain(w, h)[..., None] * 60.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def owner_crop(box, size, alpha=0.85, feather=40):
    """Silhouette aus dem Original-Logo des Inhabers (Pagode/Berge), weich ausgeblendet."""
    src = Image.open(os.path.join(SRC, "input/starworld2_logo_original.png")).convert("RGB")
    c = src.crop(box).resize(size, Image.LANCZOS)
    # elliptische, weiche Maske (keine sichtbaren Kanten)
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    e = np.clip((1.0 - d) / 0.6, 0, 1)
    e = e * e * (3 - 2 * e)
    m = Image.fromarray((e * 255 * alpha).astype(np.uint8), "L")
    return c, m


def lighten_paste(dst, src, mask, pos):
    region = dst.crop((pos[0], pos[1], pos[0] + src.width, pos[1] + src.height))
    from PIL import ImageChops
    mixed = ImageChops.lighter(region, src)
    region.paste(mixed, (0, 0), mask)
    dst.paste(region, pos)


# ---------------------------------------------------------------- Logo
def logo_textures():
    full = Image.open(os.path.join(SRC, "assets/_logo_full_src.png")).convert("RGBA")
    full = full.crop(full.getbbox())
    out = {}
    for name, width in (("l", 1024), ("s", 512)):
        h = int(round(full.height * width / full.width))
        im = full.resize((width, h), Image.LANCZOS)
        save_tga(im, p("ETC/ymir work/ui/intro/login", "sw2_logo_%s.tga" % name))
        out[name] = im.size
    return out


# ---------------------------------------------------------------- Rahmen/Knoepfe
def panel(w, h, accent=True, alpha=0.86):
    im = Image.new("RGBA", (w, h), INK + (int(255 * alpha),))
    a = np.asarray(im).astype(np.float32)
    # leichte Koernung + Verlauf nach unten dunkler
    g = grain(w, h, 0.05)
    grad = np.linspace(1.08, 0.92, h, dtype=np.float32)[:, None]
    a[..., :3] = np.clip(a[..., :3] * grad[..., None] + g[..., None] * 40.0, 0, 255)
    im = Image.fromarray(a.astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), outline=RULE + (255,))
    d.line((1, 1, w - 2, 1), fill=(255, 255, 255, 18))
    if accent:
        # Goldhaarlinie oben (wie die Trennlinie der Website), mittig ausgeblendet an den Enden
        for x in range(1, w - 1):
            t = 1.0 - abs((x - w / 2) / (w / 2))
            d.point((x, 0), fill=GOLD + (int(150 * t ** 0.7),))
        # rote Eckmarken links oben / rechts unten
        d.line((0, 0, 10, 0), fill=RED + (255,), width=1)
        d.line((0, 0, 0, 10), fill=RED + (255,), width=1)
        d.line((w - 11, h - 1, w - 1, h - 1), fill=RED + (255,), width=1)
        d.line((w - 1, h - 11, w - 1, h - 1), fill=RED + (255,), width=1)
    return im


def field(d, box):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(5, 5, 5, 245), outline=(42, 38, 35, 255))
    d.line((x0, y1, x1, y1), fill=FAINT + (255,))


def login_board():
    w, h = 208, 132
    im = panel(w, h)
    d = ImageDraw.Draw(im)
    field(d, (44, 21, 170, 41))
    field(d, (44, 58, 170, 78))
    save_tga(im, p("ETC/ymir work/ui/intro/login", "sw2_loginboard.tga"))


def button(w, h, kind, state):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    a = np.zeros((h, w, 4), np.float32)
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    if kind == "red":
        top, bot = {1: ((0xd2, 0x2a, 0x20), (0xa8, 0x1c, 0x15)),
                    2: ((0xe8, 0x47, 0x3a), (0xc0, 0x26, 0x1d)),
                    3: ((0x9a, 0x1a, 0x14), (0x8a, 0x16, 0x10))}[state]
    else:
        top, bot = {1: ((0x22, 0x1f, 0x1c), (0x14, 0x12, 0x11)),
                    2: ((0x2e, 0x2a, 0x26), (0x1c, 0x19, 0x17)),
                    3: ((0x10, 0x0f, 0x0e), (0x16, 0x14, 0x12))}[state]
    for i in range(3):
        a[..., i] = top[i] * (1 - t) + bot[i] * t
    a[..., 3] = 255
    a[..., :3] += grain(w, h, 0.04)[..., None] * 30
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    if kind == "red":
        edge = (0x7d, 0x14, 0x10, 255)
        d.rectangle((0, 0, w - 1, h - 1), outline=edge)
        if state != 3:
            d.line((1, 1, w - 2, 1), fill=(255, 255, 255, 40))
            d.line((1, h - 2, w - 2, h - 2), fill=(0x6a, 0x10, 0x0c, 255))
    else:
        edge = {1: (0x4a, 0x44, 0x3e, 255), 2: MUTED + (255,), 3: (0x3a, 0x35, 0x30, 255)}[state]
        d.rectangle((0, 0, w - 1, h - 1), outline=edge)
        if state != 3:
            d.line((1, 1, w - 2, 1), fill=(255, 255, 255, 22))
        if state == 2:
            d.line((2, h - 2, w - 3, h - 2), fill=RED + (255,))
    # Ecken leicht abrunden
    for (x, y) in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((x, y), (0, 0, 0, 0))
    if kind == "red" and state == 2:
        # [C-DESIGN-h] Glanzstern aus dem Logo auf der oberen Kante (nur Ueber-Zustand)
        paste_star(im, w - 12, 2, logo_star(21, 11, 10.0, 5.0))
    return im


def buttons():
    for kind, w, prefix in (("red", 88, "sw2_btn_red"), ("dark", 88, "sw2_btn_dark"), ("dark", 43, "sw2_btn_small")):
        for st in (1, 2, 3):
            save_tga(button(w, 21, kind, st), p("ETC/ymir work/ui/intro/login", "%s_%02d.tga" % (prefix, st)))


def panels():
    save_tga(panel(375, 400), p("ETC/ymir work/ui/intro/login", "sw2_panel_server.tga"))
    save_tga(panel(208, 30, accent=False), p("ETC/ymir work/ui/intro/login", "sw2_panel_connect.tga"))
    save_tga(panel(564, 254), p("ETC/ymir work/ui/intro/login", "sw2_panel_vkey.tga"))


# ---------------------------------------------------------------- Ladebildschirm
def gauge():
    w, h = 336, 30
    def frame():
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((2, 9, w - 3, 20), radius=2, fill=(8, 7, 6, 235), outline=(0x4a, 0x44, 0x3e, 255))
        d.line((4, 10, w - 5, 10), fill=(0, 0, 0, 255))
        return im
    empty = frame()
    save_tga(empty, p("ETC/ymir work/ui/intro/loading", "sw2_gauge_empty.tga"))
    full = frame()
    a = np.asarray(full).astype(np.float32)
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    col0, col1 = np.array(RED, np.float32), np.array(GOLD_HI, np.float32)
    band = (col0[None, None, :] * (1 - x[..., None] ** 2.2) + col1[None, None, :] * x[..., None] ** 2.2)
    rows = np.arange(h)[:, None]
    inside = (rows >= 11) & (rows <= 18)
    shade = np.where(rows == 11, 1.25, np.where(rows == 18, 0.7, 1.0)).astype(np.float32)
    mask = np.broadcast_to(inside, (h, w)) & (np.arange(w)[None, :] >= 3) & (np.arange(w)[None, :] <= w - 4)
    rgb = np.clip(band * shade[..., None], 0, 255)
    a[..., :3] = np.where(mask[..., None], rgb, a[..., :3])
    a[..., 3] = np.where(mask, 255, a[..., 3])
    full = Image.fromarray(a.astype(np.uint8), "RGBA")
    # Glut-Schimmer ueber dem Balken
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rectangle((3, 12, w - 4, 17), fill=GOLD_HI + (70,))
    glow = glow.filter(ImageFilter.GaussianBlur(3))
    full.alpha_composite(glow)
    save_tga(full, p("ETC/ymir work/ui/intro/loading", "sw2_gauge_full.tga"))


def spinner():
    w, h = 70, 74
    S = 4  # Supersampling
    cx, cy, r = w * S / 2, h * S / 2, 24 * S
    for i in range(24):
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(0x4a, 0x44, 0x3e, 200), width=2 * S)
        start = i * 15
        # Goldener Bogen mit Schweif
        for k in range(28):
            a0 = start + k * 6
            alpha = int(255 * (k + 1) / 28)
            d.arc((cx - r, cy - r, cx + r, cy + r), a0, a0 + 7, fill=GOLD + (alpha,), width=3 * S)
        # Glutpunkt an der Spitze
        ang = math.radians(start + 28 * 6)
        ex, ey = cx + r * math.cos(ang), cy + r * math.sin(ang)
        glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((ex - 9 * S, ey - 9 * S, ex + 9 * S, ey + 9 * S), fill=(255, 140, 40, 150))
        glow = glow.filter(ImageFilter.GaussianBlur(4 * S))
        im.alpha_composite(glow)
        ImageDraw.Draw(im).ellipse((ex - 3 * S, ey - 3 * S, ex + 3 * S, ey + 3 * S), fill=(255, 220, 150, 255))
        im = im.resize((w, h), Image.LANCZOS)
        save_tga(im, p("ETC/ymir work/ui/intro/loading", "sw2_spin_%02d.tga" % i))


def loading_screens():
    W, H = 1920, 1080
    # 0: Original-Logo des Inhabers (16:9), unten abgedunkelt fuer den Ladebalken
    src = Image.open(os.path.join(SRC, "input/starworld2_logo_original.png")).convert("RGB").resize((W, H), Image.LANCZOS)
    a = np.asarray(src).astype(np.float32)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    a *= np.clip(1.0 - np.clip((yy - 0.72) / 0.28, 0, 1) * 0.55, 0, 1)
    a += grain(W, H, 0.05)[..., None] * 30
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p("uiloading/ymir work/uiloading/starworld2", "loading0.jpg"), quality=90)

    dragon = Image.open(os.path.join(SRC, "assets/_dragon_src.png")).convert("RGBA")
    dragon = dragon.crop(dragon.getbbox())
    word = Image.open(os.path.join(SRC, "assets/_logo_word_src.png")).convert("RGBA")
    word = word.crop(word.getbbox())

    # 1: Rauch, grosser Drachenkopf rechts (halbtransparent), Schriftzug links
    bg = smoky_background(W, H, 101, glow_at=(0.85, 0.3))
    dh = int(H * 0.78)
    dr = dragon.resize((int(dragon.width * dh / dragon.height), dh), Image.LANCZOS)
    da = np.asarray(dr).astype(np.float32)
    da[..., :3] *= 0.75
    da[..., 3] *= 0.24
    # Quelle ist unten gerade abgeschnitten -> nach unten weich ausblenden
    fade = np.clip(np.linspace(1.0, 0.0, da.shape[0], dtype=np.float32) / 0.4, 0, 1) ** 1.5
    da[..., 3] *= fade[:, None]
    dr = Image.fromarray(da.astype(np.uint8), "RGBA")
    out = bg.convert("RGBA")
    out.alpha_composite(dr, (W - dr.width - int(W * 0.01), int(H * 0.10)))
    ww = int(W * 0.40)
    wr = word.resize((ww, int(word.height * ww / word.width)), Image.LANCZOS)
    out.alpha_composite(wr, (int(W * 0.06), int(H * 0.40)))
    out = embers(out.convert("RGB"), 7, 70, (0, H * 0.35, W, H))
    out.save(p("uiloading/ymir work/uiloading/starworld2", "loading1.jpg"), quality=90)

    # 2: Pagode und Berge aus dem Original des Inhabers, Rauch, Schriftzug oben
    bg = smoky_background(W, H, 202, glow_at=(0.75, 0.15), red=0.6)
    pag, pm = owner_crop((1080, 50, 1500, 305), (1000, 640), alpha=0.95, feather=60)
    lighten_paste(bg, pag, pm, (W - 1080, 150))
    mnt, mm = owner_crop((0, 170, 380, 355), (900, 438), alpha=0.9, feather=55)
    lighten_paste(bg, mnt, mm, (-20, 330))
    out = bg.convert("RGBA")
    ww = int(W * 0.40)
    wr = word.resize((ww, int(word.height * ww / word.width)), Image.LANCZOS)
    out.alpha_composite(wr, ((W - ww) // 2, int(H * 0.12)))
    out = embers(out.convert("RGB"), 9, 90, (0, H * 0.2, W, H))
    out.save(p("uiloading/ymir work/uiloading/starworld2", "loading2.jpg"), quality=90)


def login_background():
    W, H = 1920, 1080
    bg = smoky_background(W, H, 303, glow_at=(0.8, 0.0))
    pag, pm = owner_crop((1080, 50, 1500, 305), (760, 486), alpha=0.75, feather=50)
    lighten_paste(bg, pag, pm, (W - 820, 40))
    mnt, mm = owner_crop((0, 170, 380, 355), (760, 370), alpha=0.7, feather=50)
    lighten_paste(bg, mnt, mm, (0, 150))
    out = embers(bg, 11, 80, (0, H * 0.25, W, H))
    out.save(p("ETC/ymir work/ui/intro/login", "sw2_login_bg.jpg"), quality=90)


def icon(path_ico):
    src = Image.open(os.path.join(SRC, "assets/icon-512.png")).convert("RGBA")
    src.save(path_ico, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


# ---------------------------------------------------------------- Bildschirmtastatur
def vkeys():
    """Ersetzt die Tasten der Login-Bildschirmtastatur in gleicher Groesse (dunkel, Silber-Symbole).
    Beschriftung der Zeichentasten setzt der Client (intrologin.py, Farbe Silber)."""
    from PIL import ImageFont
    sizes = {"normal": (41, 40), "at": (45, 40), "backspace": (45, 40), "enter": (58, 40), "shift": (58, 40), "space": (293, 40)}
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15 * 4)
    for name, (w, h) in sizes.items():
        for suffix, st in (("", 1), ("_over", 2), ("_dn", 3)):
            S = 4
            im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            top, bot = {1: ((0x24, 0x21, 0x1e), (0x13, 0x12, 0x10)),
                        2: ((0x30, 0x2b, 0x27), (0x1a, 0x18, 0x16)),
                        3: ((0x10, 0x0f, 0x0e), (0x18, 0x16, 0x14))}[st]
            # Verlauf als Streifen
            for yy in range(2 * S, (h - 3) * S):
                t = (yy - 2 * S) / float((h - 5) * S)
                c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
                d.line((2 * S, yy, (w - 3) * S, yy), fill=c + (250,))
            edge = {1: (0x4a, 0x44, 0x3e, 255), 2: MUTED + (255,), 3: (0x3a, 0x35, 0x30, 255)}[st]
            d.rounded_rectangle((1 * S, 1 * S, (w - 2) * S, (h - 3) * S), radius=4 * S, outline=edge, width=S)
            if st != 3:
                d.line((4 * S, 2 * S + S // 2, (w - 5) * S, 2 * S + S // 2), fill=(255, 255, 255, 26), width=S)
            if st == 2:
                d.line((5 * S, (h - 5) * S, (w - 6) * S, (h - 5) * S), fill=RED + (255,), width=S)
            sil = SILVER + (255,)
            cx, cy = w * S / 2, (h - 2) * S / 2 + (S if st == 3 else 0)
            if name == "at":
                bb = d.textbbox((0, 0), "@", font=font)
                d.text((cx - (bb[2] + bb[0]) / 2, cy - (bb[3] + bb[1]) / 2), "@", font=font, fill=sil)
            elif name == "shift":
                a = 7 * S
                d.polygon([(cx, cy - a), (cx - a, cy), (cx - a / 2.5, cy), (cx - a / 2.5, cy + a), (cx + a / 2.5, cy + a), (cx + a / 2.5, cy), (cx + a, cy)], fill=sil)
            elif name == "backspace":
                a = 7 * S
                d.polygon([(cx - a, cy), (cx - a / 4, cy - a * 0.7), (cx - a / 4, cy - a * 0.25), (cx + a, cy - a * 0.25), (cx + a, cy + a * 0.25), (cx - a / 4, cy + a * 0.25), (cx - a / 4, cy + a * 0.7)], fill=sil)
            elif name == "enter":
                a = 7 * S
                d.line((cx + a, cy - a, cx + a, cy + a * 0.3), fill=sil, width=3 * S)
                d.line((cx + a + 1.5 * S, cy + a * 0.3, cx - a / 2, cy + a * 0.3), fill=sil, width=3 * S)
                d.polygon([(cx - a, cy + a * 0.3), (cx - a / 3, cy - a * 0.35), (cx - a / 3, cy + a * 0.95)], fill=sil)
            im = im.resize((w, h), Image.LANCZOS)
            save_tga(im, p("ETC/ymir work/ui/intro/login/vkey", "key_%s%s.tga" % (name, suffix)))


# ================================================================ Phase 2
# Gemeinsame Helfer: kachelbare (periodische) Rauch-Noise per FFT, Koernung aus grain.png (weisses
# Rauschen -> jeder Ausschnitt ist kachelbar). Alle Seeds fest -> deterministisch.
def tile_noise(w, h, seed, scale):
    """Periodisches, weiches Rauschen (Periode w x h), Mittel 0, Std 1."""
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    filt = np.exp(-((fx * fx + fy * fy) * (scale * scale)))
    filt[0, 0] = 0.0
    out = np.real(np.fft.ifft2(np.fft.fft2(n) * filt))
    return (out / max(1e-6, out.std())).astype(np.float32)


def grain_tile(w, h, x0=0, y0=0):
    g = np.asarray(Image.open(os.path.join(SRC, "assets/grain.png")).convert("L"), np.float32)
    ys = (np.arange(h) + y0) % g.shape[0]
    xs = (np.arange(w) + x0) % g.shape[1]
    return (g[ys][:, xs] - 128.0) / 128.0


def rgba(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def over(dst, x, y, col, a):
    """Einen Pixel mit Farbe col und Deckkraft a (0..1) ueber dst (float-Array HxWx4) legen."""
    if 0 <= y < dst.shape[0] and 0 <= x < dst.shape[1]:
        da = dst[y, x, 3] / 255.0
        na = a + da * (1 - a)
        if na > 0:
            dst[y, x, :3] = (np.array(col[:3], np.float32) * a + dst[y, x, :3] * da * (1 - a)) / na
        dst[y, x, 3] = na * 255.0


# ---------------------------------------------------------------- [C-DESIGN-b] Rahmen
BOARD_FILL = (19, 17, 15)  # entspricht .panel rgba(22,20,19,.72) auf --ink


def board_fill(size=128):
    """Kachelbare Fensterflaeche: fast schwarz, leichter Rauch + Koernung (Periode 128)."""
    smoke = tile_noise(size, size, 4101, 9.0) * 0.65 + tile_noise(size, size, 4102, 3.5) * 0.35
    g = grain_tile(size, size, 37, 11)
    a = np.zeros((size, size, 4), np.float32)
    for i, c in enumerate(BOARD_FILL):
        a[..., i] = c + smoke * (3.2 + i * -0.4) + g * 4.0
    a[..., 3] = 255
    return a


def board_set():
    """ui.Board: 32er Ecken, 128er Linien/Flaeche. Ein 192x192-Gesamtbild wird gezeichnet und zerschnitten,
    damit Ecken, Linien und Flaeche nahtlos aneinander passen (Flaeche mit Periode 128)."""
    F = board_fill()
    S = 192
    a = np.zeros((S, S, 4), np.float32)
    ys, xs = np.mgrid[0:S, 0:S]
    a[...] = F[ys % 128, xs % 128]
    dark = (6, 5, 5)
    hl = (0x4a, 0x44, 0x3e)
    for i in range(S):
        for (x, y, edge) in ((i, 0, "t"), (i, S - 1, "b"), (0, i, "l"), (S - 1, i, "r")):
            a[y, x, :3] = dark
        # Linie 1: --rule
        for (x, y) in ((i, 1), (i, S - 2), (1, i), (S - 2, i)):
            if 1 <= x <= S - 2 and 1 <= y <= S - 2:
                a[y, x, :3] = RULE
        # Linie 2: innen Lichtkante oben/links, Schatten unten/rechts
        if 2 <= i <= S - 3:
            over(a, i, 2, hl, 0.45)
            over(a, 2, i, hl, 0.30)
            over(a, i, S - 3, (0, 0, 0), 0.45)
            over(a, S - 3, i, (0, 0, 0), 0.45)
            over(a, i, 3, (0, 0, 0), 0.22)
            over(a, 3, i, (0, 0, 0), 0.22)
    # abgerundete Aussenecken
    for (x, y) in ((0, 0), (S - 1, 0), (0, S - 1), (S - 1, S - 1)):
        a[y, x, 3] = 0
    for (x, y) in ((1, 0), (0, 1), (S - 2, 0), (S - 1, 1), (0, S - 2), (1, S - 1), (S - 1, S - 2), (S - 2, S - 1)):
        a[y, x, 3] = 150
    # rote Eckmarken (links oben, rechts unten) wie die Phase-1-Tafeln, bewusst ungleich lang
    for k in range(1, 14):
        a[1, k, :3] = RED
        a[2, k, :3] = (0x8f, 0x19, 0x12) if k < 12 else a[2, k, :3]
    for k in range(1, 10):
        a[k, 1, :3] = RED
        a[k, 2, :3] = (0x8f, 0x19, 0x12) if k < 8 else a[k, 2, :3]
    for k in range(1, 14):
        a[S - 2, S - 1 - k, :3] = RED
    for k in range(1, 10):
        a[S - 1 - k, S - 2, :3] = RED
    img = rgba(a)
    d = "ETC/ymir work/ui/pattern"
    cuts = {"board_corner_lefttop": (0, 0, 32, 32), "board_line_top": (32, 0, 160, 32),
            "board_corner_righttop": (160, 0, 192, 32), "board_line_left": (0, 32, 32, 160),
            "board_base": (32, 32, 160, 160), "board_line_right": (160, 32, 192, 160),
            "board_corner_leftbottom": (0, 160, 32, 192), "board_line_bottom": (32, 160, 160, 192),
            "board_corner_rightbottom": (160, 160, 192, 192)}
    for name, box in cuts.items():
        save_tga(img.crop(box), p(d, name + ".tga"))


def titlebar_set():
    """ui.TitleBar (32x32-Teile, genutzt 23 px hoch): dunkle Leiste, Haarlinien, roter Pinselstrich unten
    (Anfang links, kachelbar in der Mitte, Ende rechts), Vertiefung fuer den Schliessen-Knopf (15x15 bei x=B-18, y=3).
    RTL (locale/ae): gespiegelt (Knopf links)."""
    W, H = 96, 32
    a = np.zeros((H, W, 4), np.float32)
    g = grain_tile(W, 23, 5, 3)
    t = np.linspace(0, 1, 23, dtype=np.float32)[:, None]
    top, bot = np.array((0x1f, 0x1c, 0x19), np.float32), np.array((0x13, 0x11, 0x0f), np.float32)
    for i in range(3):
        a[:23, :, i] = top[i] * (1 - t) + bot[i] * t + g * 3.5
    a[:23, :, 3] = 255
    a[0, :, :3] = RULE
    a[22, :, :3] = (6, 5, 5)
    a[21, :, :3] = RULE
    a[1, :, :3] = a[1, :, :3] * 0.6 + np.array((0x4a, 0x44, 0x3e)) * 0.4
    a[:23, 0, :3] = RULE
    a[:23, W - 1, :3] = RULE
    a[0, 0, 3] = a[0, W - 1, 3] = a[22, 0, 3] = a[22, W - 1, 3] = 0
    # Pinselstrich: Zeilen 18..20, Dicke schwankt mit Periode 32 (Mitte kachelbar), Fasern aus Koernung
    fib = grain_tile(32, 4, 91, 7)
    for x in range(3, W - 3):
        if x < 32:
            th = min(1.0, (x - 3) / 22.0) ** 0.8          # Anfang: duenn -> voll
        elif x >= 64:
            th = max(0.0, 1.0 - (x - 64) / 9.0) ** 1.2    # Ende vor der Knopf-Vertiefung
        else:
            th = 1.0
        ph = (x % 32) / 32.0 * 2 * math.pi
        thick = th * (2.2 + 0.55 * math.sin(ph) + 0.25 * math.sin(3 * ph + 1.3))
        for k in range(4):
            y = 20 - k
            cov = np.clip(thick - k, 0, 1)
            if cov <= 0:
                continue
            f = fib[k, x % 32]
            col = (np.clip(RED[0] + f * 30 + (12 if k == 1 else 0), 0, 255), RED[1] + f * 8, RED[2] + f * 6)
            over(a, x, y, col, float(cov) * (0.92 if k < 3 else 0.6))
    # Vertiefung unter dem Schliessen-Knopf (rechtes Teil x 13..30, y 2..19)
    for y in range(2, 20):
        for x in range(64 + 13, 64 + 31):
            edge = y in (2, 19) or x in (64 + 13, 64 + 30)
            a[y, x, :3] = (0x2a, 0x25, 0x23) if edge else a[y, x, :3] * 0.55
    img = rgba(a)
    # [C-DESIGN-h] Stern aus dem Logo: der Pinselstrich "zuendet" am Stern (wie die Flare-Linie unter dem Schriftzug)
    paste_star(img, 9, 19, logo_star(25, 15, 12.0, 7.0))
    d = "ETC/ymir work/ui/pattern"
    parts = {"left": img.crop((0, 0, 32, 32)), "center": img.crop((32, 0, 64, 32)), "right": img.crop((64, 0, 96, 32))}
    for k, im in parts.items():
        save_tga(im, p(d, "titlebar_%s.tga" % k))
    mir = img.transpose(Image.FLIP_LEFT_RIGHT)
    for k, box in (("left", (0, 0, 32, 32)), ("center", (32, 0, 64, 32)), ("right", (64, 0, 96, 32))):
        save_tga(mir.crop(box), p("locale/locale/ae/ui/pattern", "titlebar_%s.tga" % k))


THINBOARD_FILL = (11, 10, 9, 219)  # = ui.ThinBoard.BOARD_COLOR GenerateColor(0.0435, 0.0395, 0.0355, 0.86) (Abschneiden wie GrpBase::GetColor)


def thinboard_set():
    """ui.ThinBoard (16er Teile + einfarbige Bar): Flaeche exakt BOARD_COLOR, Rand --rule, Lichtkante,
    kurze rote Eckmarken links oben / rechts unten."""
    S = 48
    a = np.zeros((S, S, 4), np.float32)
    a[...] = THINBOARD_FILL
    for i in range(S):
        for (x, y) in ((i, 0), (i, S - 1), (0, i), (S - 1, i)):
            a[y, x] = RULE + (255,)
    for i in range(1, S - 1):
        over(a, i, 1, (0x4a, 0x44, 0x3e), 0.35)
        over(a, 1, i, (0x4a, 0x44, 0x3e), 0.20)
    for (x, y) in ((0, 0), (S - 1, 0), (0, S - 1), (S - 1, S - 1)):
        a[y, x, 3] = 0
    for k in range(1, 8):
        a[0, k] = RED + (255,)
    for k in range(1, 6):
        a[k, 0] = RED + (255,)
    for k in range(1, 8):
        a[S - 1, S - 1 - k] = RED + (255,)
    for k in range(1, 6):
        a[S - 1 - k, S - 1] = RED + (255,)
    img = rgba(a)
    d = "ETC/ymir work/ui/pattern"
    cuts = {"thinboard_corner_lefttop": (0, 0, 16, 16), "thinboard_line_top": (16, 0, 32, 16),
            "thinboard_corner_righttop": (32, 0, 48, 16), "thinboard_line_left": (0, 16, 16, 32),
            "thinboard_line_right": (32, 16, 48, 32), "thinboard_corner_leftbottom": (0, 32, 16, 48),
            "thinboard_line_bottom": (16, 32, 32, 48), "thinboard_corner_rightbottom": (32, 32, 48, 48)}
    for name, box in cuts.items():
        save_tga(img.crop(box), p(d, name + ".tga"))


def horizontalbar_set():
    """ui.HorizontalBar (32er Teile, 17 px): dunkles Band mit Haarlinien, links roter Randstrich (wie .flash/.notice)."""
    W = 96
    a = np.zeros((32, W, 4), np.float32)
    g = grain_tile(W, 17, 61, 2)
    t = np.linspace(0, 1, 17, dtype=np.float32)[:, None]
    for i, (c0, c1) in enumerate(zip((0x22, 0x1e, 0x1b), (0x15, 0x13, 0x11))):
        a[:17, :, i] = c0 * (1 - t) + c1 * t + g * 3.0
    a[:17, :, 3] = 255
    a[0, :, :3] = (0x3a, 0x35, 0x32)
    a[16, :, :3] = (0x0a, 0x09, 0x08)
    a[15, :, :3] = RULE
    a[:17, W - 1, :3] = RULE
    a[:17, 0, :3] = RED
    a[1:16, 1, :3] = (0x8f, 0x19, 0x12)
    a[0, W - 1, 3] = a[16, W - 1, 3] = 0
    img = rgba(a)
    d = "ETC/ymir work/ui/pattern"
    for k, box in (("left", (0, 0, 32, 32)), ("center", (32, 0, 64, 32)), ("right", (64, 0, 96, 32))):
        save_tga(img.crop(box), p(d, "horizontalbar_%s.tga" % k))


GAUGE_COLORS = {"red": ((0xe8, 0x47, 0x3a), (0x8a, 0x1a, 0x13)), "blue": ((0x6a, 0xa0, 0xe4), (0x24, 0x52, 0x94)),
                "pink": ((0xe0, 0x7a, 0x92), (0x8c, 0x34, 0x4c)), "purple": ((0xa4, 0x84, 0xd8), (0x56, 0x3a, 0x86))}


def gauge_set():
    """ui.Gauge (16x8, genutzt 7 px): Rinne dunkel mit --rule-Rand, Fuellung senkrechter Verlauf (waagrecht kachelbar)."""
    d = "ETC/ymir work/ui/pattern"
    trough = (0x0f, 0x0d, 0x0c)
    edge = (0x2a, 0x25, 0x23)
    for part in ("left", "center", "right"):
        a = np.zeros((8, 16, 4), np.float32)
        a[0:7, :, :3] = trough
        a[0:7, :, 3] = 255
        a[0, :, :3] = edge
        a[6, :, :3] = (0x3a, 0x35, 0x32)
        a[1, :, :3] = (0, 0, 0)
        if part == "left":
            a[0:7, 0, :3] = edge
            a[0, 0, 3] = a[6, 0, 3] = 0
        if part == "right":
            a[0:7, 15, :3] = (0x3a, 0x35, 0x32)
            a[0, 15, 3] = a[6, 15, 3] = 0
        save_tga(rgba(a), p(d, "gauge_slot_%s.tga" % part))
    for name, (hi, lo) in GAUGE_COLORS.items():
        a = np.zeros((8, 16, 4), np.float32)
        rows = {0: None, 1: 1.18, 2: 1.0, 3: 0.82, 4: 0.68, 5: 0.55, 6: None}
        for y, f in rows.items():
            if f is None:
                a[y, :, :3] = (0x0a, 0x09, 0x08)
            else:
                tt = (y - 1) / 4.0
                c = np.array(hi, np.float32) * (1 - tt) + np.array(lo, np.float32) * tt
                a[y, :, :3] = np.clip(c * (1.12 if y == 1 else 1.0), 0, 255)
        a[0:7, :, 3] = 255
        save_tga(rgba(a), p(d, "gauge_%s.tga" % name))


def scrollbar_thumb_set():
    """ui.ScrollBar.MiddleBar (10 px breit aus 16x4-Teilen): Silber-grauer Griff mit --rule-Rand, Enden gerundet."""
    d = "ETC/ymir work/ui/pattern"
    base = np.array((0x3a, 0x35, 0x31), np.float32)
    hi = np.array((0x5a, 0x53, 0x4c), np.float32)
    for part in ("top", "middle", "bottom"):
        a = np.zeros((4, 16, 4), np.float32)
        for x in range(10):
            tt = x / 9.0
            c = hi * (1 - tt) + base * tt
            a[:, x, :3] = c
            a[:, x, 3] = 255
        a[:, 0, :3] = (0x6a, 0x62, 0x59)
        a[:, 9, :3] = (0x1a, 0x17, 0x15)
        if part == "top":
            a[0, :10, :3] = (0x6a, 0x62, 0x59)
            a[0, 0, 3] = a[0, 9, 3] = 0
        if part == "bottom":
            a[3, :10, :3] = (0x1a, 0x17, 0x15)
            a[3, 0, 3] = a[3, 9, 3] = 0
        save_tga(rgba(a), p(d, "scrollbar_%s.tga" % part))


def step_b():
    board_set()
    titlebar_set()
    thinboard_set()
    horizontalbar_set()
    gauge_set()
    scrollbar_thumb_set()


# ---------------------------------------------------------------- DXT3 (eigener Kodierer)
# Pillow 13 schreibt DXT3 mit vertauschten Alpha-Nibbles (getestet: Pixel 2 bekommt den Alpha-Wert von Pixel 3)
# und einer falschen Linear-Size im Kopf -> eigener, exakter Kodierer. Bloecke, deren Pixel sich nicht aendern,
# werden byte-gleich aus der Vorlage uebernommen.
def _to565(c):
    c = np.clip(np.rint(c), 0, 255).astype(np.int32)
    return ((c[..., 0] >> 3) << 11) | ((c[..., 1] >> 2) << 5) | (c[..., 2] >> 3)


def _from565(v):
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1).astype(np.float32)


def dxt3_decode(data, w, h):
    n = (w // 4) * (h // 4)
    b = np.frombuffer(data, np.uint8, n * 16).reshape(n, 16)
    alpha = b[:, 0:8].copy().view("<u8").reshape(n)
    c0 = b[:, 8:10].copy().view("<u2").reshape(n).astype(np.int32)
    c1 = b[:, 10:12].copy().view("<u2").reshape(n).astype(np.int32)
    bits = b[:, 12:16].copy().view("<u4").reshape(n).astype(np.uint64)
    p0, p1 = _from565(c0), _from565(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) / 3.0, (p0 + 2 * p1) / 3.0], 1)
    px = np.zeros((n, 16, 4), np.float32)
    for i in range(16):
        k = ((bits >> np.uint64(2 * i)) & np.uint64(3)).astype(np.int64)
        px[:, i, :3] = pal[np.arange(n), k]
        px[:, i, 3] = ((alpha >> np.uint64(4 * i)) & np.uint64(15)).astype(np.float32) * 17
    img = px.reshape(h // 4, w // 4, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4)
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def dxt3_encode(rgba):
    h, w = rgba.shape[:2]
    bl = rgba.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4).astype(np.float32)
    n = bl.shape[0]
    a4 = np.clip(np.rint(bl[..., 3] / 17.0), 0, 15).astype(np.uint64)
    alpha = np.zeros(n, np.uint64)
    for i in range(16):
        alpha |= a4[:, i] << np.uint64(4 * i)
    col = bl[..., :3]
    wgt = (bl[..., 3] > 0).astype(np.float32) + 1e-3
    mean = (col * wgt[..., None]).sum(1) / wgt.sum(1)[:, None]
    d = col - mean[:, None, :]
    cov = np.einsum("nki,nkj,nk->nij", d, d, wgt)
    axis = np.ones((n, 3), np.float32)
    for _ in range(8):
        axis = np.einsum("nij,nj->ni", cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1e-6)
    proj = np.einsum("nki,ni->nk", d, axis)
    pmin = np.where(wgt > 0.5, proj, 1e9).min(1)
    pmax = np.where(wgt > 0.5, proj, -1e9).max(1)
    empty = pmin > pmax
    pmin, pmax = np.where(empty, 0, pmin), np.where(empty, 0, pmax)
    c0 = _to565(mean + axis * pmax[:, None])
    c1 = _to565(mean + axis * pmin[:, None])
    c0, c1 = np.maximum(c0, c1), np.minimum(c0, c1)
    p0, p1 = _from565(c0), _from565(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) / 3.0, (p0 + 2 * p1) / 3.0], 1)
    idx = ((col[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1).argmin(-1).astype(np.uint64)
    idx = np.where((c0 == c1)[:, None], 0, idx)
    bits = np.zeros(n, np.uint64)
    for i in range(16):
        bits |= idx[:, i] << np.uint64(2 * i)
    out = np.zeros((n, 16), np.uint8)
    out[:, 0:8] = alpha.astype("<u8").view(np.uint8).reshape(n, 8)
    out[:, 8:10] = c0.astype("<u2").view(np.uint8).reshape(n, 2)
    out[:, 10:12] = c1.astype("<u2").view(np.uint8).reshape(n, 2)
    out[:, 12:16] = bits.astype("<u4").view(np.uint8).reshape(n, 4)
    return out


def read_dxt3(data):
    import struct
    h, w = struct.unpack("<II", data[12:20])
    assert data[84:88] == b"DXT3", data[84:88]
    return dxt3_decode(data[128:], w, h)


def write_dxt3(path, rgba, template=None):
    """DXT3 ohne Mipmaps, Kopf wie die Gameforge-Dateien (Flags 0x81007, Linear-Size = Datenlaenge).
    template: Bytes der Vorlage - unveraenderte 4x4-Bloecke werden daraus byte-gleich uebernommen."""
    import struct
    h, w = rgba.shape[:2]
    blocks = dxt3_encode(rgba)
    if template is not None:
        old = np.frombuffer(template[128:], np.uint8, blocks.size).reshape(-1, 16)
        olddec = dxt3_decode(template[128:], w, h)
        same = (olddec.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 64)
                == rgba.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 64)).all(1)
        blocks[same] = old[same]
    body = blocks.tobytes()
    hdr = struct.pack("<4sIIIIIII44s", b"DDS ", 124, 0x81007, h, w, len(body), 0, 0, b"\0" * 44)
    pf = struct.pack("<II4sIIIII", 32, 4, b"DXT3", 0, 0, 0, 0, 0)
    caps = struct.pack("<IIIII", 0x1000, 0, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(hdr + pf + caps + body)


# ---------------------------------------------------------------- [C-DESIGN-c] Knoepfe/Slots in public.dds
CL_REPO = os.environ.get("M2DEV_CLIENT", "/home/claude/m2dev-client")
PRE_DESIGN_REV = "7922dc45"  # cl-Stand vor Phase 2: Vorlage fuer public.dds (Ziffern, Effekte, IME-Tafel bleiben)


def git_bytes(rel, rev=PRE_DESIGN_REV):
    import subprocess
    return subprocess.run(["git", "-C", CL_REPO, "show", "%s:%s" % (rev, rel)], capture_output=True, check=True).stdout


def sub_rects(folder, atlas):
    """Alle .sub unter cl:assets/<folder> mit image == atlas -> {name: (l, t, r, b)} (Geometrie bleibt exakt)."""
    import glob
    import re
    out = {}
    root = os.path.join(CL_REPO, "assets", folder)
    for f in sorted(glob.glob(os.path.join(root, "**/*.sub"), recursive=True)):
        tok = {k.lower(): v for k, v in re.findall(r'^\s*(\w+)\s+"?([^"\r\n]+?)"?\s*$', open(f, errors="replace").read(), re.M)}
        if tok.get("image", "").lower() == atlas:
            out[os.path.relpath(f, root).replace(os.sep, "/").lower()[:-4]] = tuple(int(tok[k]) for k in ("left", "top", "right", "bottom"))
    return out


def ss_draw(w, h, fn, S=4):
    """Supersampling: fn(draw, S) zeichnet auf w*S x h*S, Ergebnis LANCZOS verkleinert."""
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    fn(ImageDraw.Draw(im), S)
    return im.resize((w, h), Image.LANCZOS)


def small_square(w, h, state, red_over=False):
    """Kleiner dunkler Knopf (Schliessen, Pfeile): Zustand 1 dunkel, 2 hell/rot, 3 gedrueckt."""
    a = np.zeros((h, w, 4), np.float32)
    if red_over and state == 2:
        top, bot, edge = (0xd2, 0x2a, 0x20), (0xa8, 0x1c, 0x15), (0xe8, 0x47, 0x3a)
    elif red_over and state == 3:
        top, bot, edge = (0x8f, 0x19, 0x12), (0x7a, 0x15, 0x0f), (0x6e, 0x14, 0x10)
    else:
        top, bot = {1: ((0x26, 0x22, 0x1f), (0x16, 0x14, 0x12)), 2: ((0x33, 0x2e, 0x2a), (0x1e, 0x1b, 0x18)),
                    3: ((0x10, 0x0f, 0x0e), (0x18, 0x16, 0x14))}[state]
        edge = {1: (0x4a, 0x44, 0x3e), 2: MUTED, 3: (0x3a, 0x35, 0x30)}[state]
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    for i in range(3):
        a[..., i] = top[i] * (1 - t) + bot[i] * t
    a[..., 3] = 255
    a[0, :, :3] = a[-1, :, :3] = edge
    a[:, 0, :3] = a[:, -1, :3] = edge
    if state != 3:
        a[1, 1:-1, :3] = a[1, 1:-1, :3] * 0.8 + 255 * 0.2 * 0.5
    for (x, y) in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        a[y, x, 3] = 0
    return rgba(a)


def glyph(w, h, kind, col, dy=0):
    def fn(d, S):
        cx, cy = w * S / 2, h * S / 2 + dy * S
        r = min(w, h) * S * 0.24
        if kind == "x":
            d.line((cx - r, cy - r, cx + r, cy + r), fill=col, width=int(1.7 * S))
            d.line((cx - r, cy + r, cx + r, cy - r), fill=col, width=int(1.7 * S))
        elif kind == "min":
            d.line((cx - r, cy + r * 0.6, cx + r, cy + r * 0.6), fill=col, width=int(1.8 * S))
        elif kind in ("up", "down"):
            k = -1 if kind == "up" else 1
            rr = r * 1.15
            d.polygon([(cx - rr, cy - k * rr * 0.55), (cx + rr, cy - k * rr * 0.55), (cx, cy + k * rr * 0.75)], fill=col)
        elif kind == "grip":
            for i in (-1, 0, 1):
                yy = cy + i * 2.2 * S
                d.line((cx - r, yy, cx + r, yy), fill=col, width=S)
    return ss_draw(w, h, fn)


def grip_button(w, h, state):
    """Bildlauf-Griff (Mittelknopf): silbergrau, Lichtkante links, Rillen in der Mitte."""
    base = np.array({1: (0x3a, 0x35, 0x31), 2: (0x48, 0x42, 0x3c), 3: (0x2c, 0x28, 0x25)}[state], np.float32)
    hi = base + 32
    a = np.zeros((h, w, 4), np.float32)
    for x in range(w):
        tt = x / max(1, w - 1)
        a[:, x, :3] = hi * (1 - tt) + base * tt
    a[..., 3] = 255
    a[0, :, :3] = a[:, 0, :3] = (0x6a, 0x62, 0x59)
    a[-1, :, :3] = a[:, -1, :3] = (0x1a, 0x17, 0x15)
    for (x, y) in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        a[y, x, 3] = 0
    im = rgba(a)
    if h >= 9:
        im.alpha_composite(glyph(w, h, "grip", (0x9a, 0x91, 0x86, 255)))
    return im


def field_rect(w, h):
    """Wertefeld (parameter_slot_*): wie die Website-Eingabefelder (#0f0d0c, Unterkante #4a4440)."""
    a = np.zeros((h, w, 4), np.float32)
    a[..., :3] = (0x0f, 0x0d, 0x0c)
    a[..., 3] = 255
    a[..., :3] += grain_tile(w, h, 13, 5)[..., None] * 2.0
    a[0, :, :3] = a[:, 0, :3] = (0x08, 0x07, 0x06)
    a[:, -1, :3] = (0x2a, 0x25, 0x23)
    a[-1, :, :3] = (0x4a, 0x44, 0x40)
    return rgba(a)


def slot_base_img():
    """32x32 Slot wie .slot der Website: #141110, Rand #2c2725, leichte Innenvertiefung, Ecken abgeschraegt."""
    a = np.zeros((32, 32, 4), np.float32)
    yy, xx = np.mgrid[0:32, 0:32].astype(np.float32)
    dist = np.sqrt((xx - 15.5) ** 2 + (yy - 13.5) ** 2) / 22.0
    for i, c in enumerate((0x16, 0x13, 0x11)):
        a[..., i] = c * (1.15 - 0.35 * np.clip(dist, 0, 1)) + grain_tile(32, 32, 71, 9) * 2.5
    a[..., 3] = 255
    a[0, :, :3] = a[:, 0, :3] = (0x0a, 0x09, 0x08)
    a[1, 1:, :3] = a[1:, 1, :3] = (0x2c, 0x27, 0x25)
    a[-1, :, :3] = a[:, -1, :3] = (0x2c, 0x27, 0x25)
    for (x, y) in ((0, 0), (1, 0), (0, 1), (31, 0), (30, 0), (31, 1), (0, 31), (0, 30), (1, 31), (31, 31), (30, 31), (31, 30)):
        a[y, x, 3] = 0
    return rgba(a)


def slot_cover(state):
    """Deckel ueber Schnellleisten-/Fertigkeitsslots: Mitte durchsichtig, 1 Rand fein, 2 gold (wie .slot.filled),
    3 rot gedrueckt, 4 abgedunkelt (gesperrt)."""
    a = np.zeros((32, 32, 4), np.float32)
    if state == 3:
        a[2:30, 2:30] = (0, 0, 0, 64)
    if state == 4:
        a[1:31, 1:31] = (0x0b, 0x0a, 0x09, 150)
    edge = {1: (0x3a, 0x35, 0x32, 255), 2: (0x6b, 0x55, 0x31, 255), 3: (0xc8, 0x23, 0x1b, 255), 4: (0x2a, 0x25, 0x23, 255)}[state]
    for k in range(32):
        for (x, y) in ((k, 0), (k, 31), (0, k), (31, k)):
            a[y, x] = edge
    if state == 2:
        for k in range(1, 31):
            for (x, y) in ((k, 1), (k, 30), (1, k), (30, k)):
                a[y, x] = GOLD + (150,)
            for (x, y) in ((k, 2), (k, 29), (2, k), (29, k)):
                if a[y, x, 3] < 60:
                    a[y, x] = GOLD_HI + (50,)
    for (x, y) in ((0, 0), (31, 0), (0, 31), (31, 31)):
        a[y, x, 3] = 0
    return rgba(a)


def check_img(w, h):
    def fn(d, S):
        pts = [(4 * S, 8.5 * S), (9 * S, 13 * S), (20 * S, 2.5 * S)]
        d.line(pts, fill=(0, 0, 0, 160), width=int(3.6 * S), joint="curve")
        d.line(pts, fill=GOLD_HI + (255,), width=int(2.2 * S), joint="curve")
    return ss_draw(w, h, fn)


def public_part(name, w, h):
    """Bild fuer ein public/*.sub-Rechteck oder None (= Bestand behalten)."""
    import re
    m = re.match(r"(large|middle|small|xsmall|xlarge|big|xlarge_thin|small_thin)_button_0([123])$", name)
    if m:
        return button(w, h, "dark", int(m.group(2)))
    m = re.match(r"(close|minimize)_button_0([123])$", name)
    if m:
        st = int(m.group(2))
        im = small_square(w, h, st, red_over=True)
        im.alpha_composite(glyph(w, h, "x" if m.group(1) == "close" else "min", (255, 255, 255, 255) if st > 1 else SILVER + (255,), 1 if st == 3 else 0))
        return im
    m = re.match(r"scrollbar(_thin|_small_thin)?_(up|down)_button_0([123])$", name)
    if m:
        st = int(m.group(3))
        im = small_square(w, h, st)
        im.alpha_composite(glyph(w, h, m.group(2), ((0xf4, 0xf2, 0xee, 255) if st == 2 else SILVER + (255,)), 1 if st == 3 else 0))
        if st == 2:
            ImageDraw.Draw(im).line((2, h - 2, w - 3, h - 2), fill=RED + (255,))
        return im
    m = re.match(r"scrollbar(_thin|_small_thin)?_middle_button_0([123])$", name)
    if m:
        return grip_button(w, h, int(m.group(2)))
    if name.startswith("parameter_slot_"):
        return field_rect(w, h)
    if name == "slot_base":
        return slot_base_img()
    m = re.match(r"slot_cover_button_0([1234])$", name)
    if m:
        return slot_cover(int(m.group(1)))
    if name == "check_image":
        return check_img(w, h)
    return None  # Ziffern, Slot-Effekte, IME-Kandidatentafel, slot_toggle: Bestand


def step_c():
    tpl = git_bytes("assets/ETC/ymir work/ui/public.dds")
    atlas = read_dxt3(tpl).copy()
    rects = sub_rects("ETC/ymir work/ui", "public.dds")
    changed = []
    for name, (l, t, r, b) in sorted(rects.items()):
        short = name.split("/")[-1]
        im = public_part(short, r - l, b - t)
        if im is None:
            continue
        atlas[t:b, l:r] = 0
        atlas[t:b, l:r] = np.asarray(im.convert("RGBA"))
        changed.append(name)
    write_dxt3(p("ETC/ymir work/ui", "public.dds"), atlas, tpl)
    print("public.dds: %d Rechtecke neu, %d Bestand" % (len(changed), len(rects) - len(changed)))


# ---------------------------------------------------------------- [C-DESIGN-d] Charakterwahl/-erstellung, Reichswahl
SELECT_STAGE_X = 0.57  # Figuren stehen in der Mitte des Viewports x 270..W (introselect.CharacterRenderer) -> 1920: 1095 px


def select_background():
    """1920x1080: Rauch, Pagode/Berge aus dem Logo des Inhabers, dunkler Steinboden in Perspektive, warmer Lichtkreis
    unter den Figuren (weich, damit er bei 4:3 bis 21:9 passt), Glut."""
    W, H = 1920, 1080
    bg = smoky_background(W, H, 404, glow_at=(SELECT_STAGE_X, 0.05), red=0.35)
    pag, pm = owner_crop((1080, 50, 1500, 305), (820, 498), alpha=0.70, feather=50)
    lighten_paste(bg, pag, pm, (int(W * SELECT_STAGE_X) - 410, 70))
    mnt, mm = owner_crop((0, 170, 380, 355), (760, 370), alpha=0.85, feather=50)
    lighten_paste(bg, mnt, mm, (-40, 250))
    mnt2, mm2 = owner_crop((0, 170, 380, 355), (700, 340), alpha=0.75, feather=50)
    lighten_paste(bg, mnt2.transpose(Image.FLIP_LEFT_RIGHT), mm2.transpose(Image.FLIP_LEFT_RIGHT), (W - 660, 280))
    a = np.asarray(bg).astype(np.float32)
    horizon = int(H * 0.60)
    vx, vy = W * SELECT_STAGE_X, H * 0.47
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    below = np.clip((yy - horizon + 30) / 110.0, 0, 1) ** 1.3
    # Boden: Steinplatten aus Perspektivlinien (leicht unregelmaessig, wie von Hand gesetzt), weiche Flecken
    fn = np.asarray(Image.fromarray(tile_noise(W // 4, H // 4, 4401, 14.0), "F").resize((W, H), Image.BICUBIC), np.float32)
    floor = np.zeros((H, W, 3), np.float32) + np.array((24, 21, 18), np.float32) + fn[..., None] * 4.0
    lines = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(lines)
    rng = np.random.default_rng(4402)
    for k in range(-14, 15):
        x_bottom = vx + k * 300 + rng.uniform(-40, 40)
        d.line((vx + (x_bottom - vx) * (horizon - vy) / (H - vy), horizon, x_bottom, H), fill=int(rng.uniform(150, 230)), width=3)
    z = 1.0
    while True:
        y = vy + (H - vy) / z
        if y < horizon + 6:
            break
        d.line((0, y + rng.uniform(-3, 3), W, y + rng.uniform(-3, 3)), fill=int(rng.uniform(140, 220)), width=3)
        z += 0.5
    lines = np.asarray(lines.filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255.0
    depth = np.clip((yy - horizon) / (H - horizon), 0, 1)
    fade = (0.25 + 0.75 * depth)
    floor -= (lines * fade)[..., None] * 18.0
    hl = np.roll(lines, 2, axis=0)
    floor += (np.clip(hl - lines, 0, 1) * fade)[..., None] * np.array((0x4a, 0x44, 0x3e), np.float32)[None, None, :] * 0.22
    # Lichtkreis unter den Figuren
    glow = radial(W, H, vx, H * 0.80, W * 0.30, H * 0.22)
    floor += glow[..., None] * np.array((150, 70, 40), np.float32)[None, None, :] * 0.55
    floor += glow[..., None] ** 2 * np.array((240, 196, 106), np.float32)[None, None, :] * 0.10
    # Dunst am Horizont
    haze = np.exp(-((yy - horizon) / 45.0) ** 2)
    a = a * (1 - below[..., None]) + floor * below[..., None]
    a += haze[..., None] * np.array((60, 52, 46), np.float32)[None, None, :] * 0.35
    vig = radial(W, H, W / 2, H / 2, W * 0.9, H * 1.0)
    a *= (0.6 + 0.4 * vig)[..., None]
    a += grain(W, H, 0.05)[..., None] * 30
    out = embers(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB"), 13, 70, (0, H * 0.3, W, H))
    out.save(p("ETC/ymir work/ui/intro/select", "sw2_select_bg.jpg"), quality=90)


def brush_arrow(w, h, state, left):
    """Pfeilknopf aus dem roten Pinselstrich (Website/Logo, brush-stroke.png) mit silbernem Winkel an der Spitze."""
    src = Image.open(os.path.join(SRC, "assets/brush-stroke.png")).convert("RGBA")
    src = src.crop(src.getbbox())
    S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    br = src.resize((int(w * S * 0.96), int(h * S * 0.92)), Image.LANCZOS)
    a = np.asarray(br).astype(np.float32)
    f = {1: 0.78, 2: 1.0, 3: 0.55}[state]
    a[..., :3] *= f
    a[..., 3] *= {1: 0.92, 2: 1.0, 3: 0.95}[state]
    br = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    dy = S if state == 3 else 0
    im.alpha_composite(br, ((w * S - br.width) // 2, (h * S - br.height) // 2 + dy))
    d = ImageDraw.Draw(im)
    col = (0xf4, 0xf2, 0xee, 255) if state == 2 else SILVER + (255,)
    cx, cy = w * S * 0.80, h * S * 0.40 + dy
    r = h * S * 0.20
    d.line((cx - r * 0.7, cy - r, cx + r * 0.3, cy, cx - r * 0.7, cy + r), fill=(0, 0, 0, 170), width=int(4.2 * S), joint="curve")
    d.line((cx - r * 0.7, cy - r, cx + r * 0.3, cy, cx - r * 0.7, cy + r), fill=col, width=int(2.4 * S), joint="curve")
    im = im.resize((w, h), Image.LANCZOS)
    # Pinselstrich zeigt nach rechts oben -> fuer "links" spiegeln
    return im.transpose(Image.FLIP_LEFT_RIGHT) if left else im


def recolor(region, target, keep_outline=True):
    """Einfaerben mit Erhalt der Helligkeit (Struktur bleibt), helle unbunte Umrisslinien werden Silber."""
    a = region.astype(np.float32)
    rgb = a[..., :3]
    lum = (rgb * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1) / 255.0
    sat = (rgb.max(-1) - rgb.min(-1)) / np.maximum(rgb.max(-1), 1)
    t = np.array(target, np.float32)
    lo, hi = np.percentile(lum[a[..., 3] > 0], (5, 95)) if (a[..., 3] > 0).any() else (0, 1)
    ln = np.clip((lum - lo) / max(1e-3, hi - lo), 0, 1)
    new = t[None, None, :] * (0.30 + 0.85 * ln[..., None])
    if keep_outline:
        outline = (lum > 0.78) & (sat < 0.25)
        new = np.where(outline[..., None], np.array(SILVER, np.float32) * np.clip(lum[..., None] * 1.05, 0, 1), new)
    a[..., :3] = np.clip(new, 0, 255)
    return a.astype(np.uint8)


def empire_assets():
    d = "ETC/ymir work/ui/intro/pattern"
    # Hintergrund-Kachel 128 (vorher rotes Muster): rauchig dunkel mit leichtem Rot
    n = tile_noise(128, 128, 4501, 10.0) * 0.7 + tile_noise(128, 128, 4502, 3.0) * 0.3
    g = grain_tile(128, 128, 3, 77)
    a = np.zeros((128, 128, 4), np.float32)
    for i, (c, s) in enumerate(((26, 9.0), (17, 5.0), (15, 4.0))):
        a[..., i] = c + n * s + g * 4.0
    a[..., 3] = 255
    save_tga(rgba(a), p(d, "background_pattern.tga"))
    # Leiste oben/unten (64x64, Zeilen 0..45 deckend wie vorher, waagrecht einfarbig -> Kachelbreite egal)
    a = np.zeros((64, 64, 4), np.float32)
    a[:46, :, :3] = (9, 8, 7)
    a[:46, :, :3] += grain_tile(64, 46, 9, 1)[..., None] * 3.0
    a[:46, :, 3] = 255
    a[0, :, :3] = a[44, :, :3] = RULE
    a[45, :, :3] = (4, 4, 3)
    a[1, :, :3] = a[1, :, :3] * 0.7 + np.array(GOLD, np.float32) * 0.3
    a[43, :, :3] = a[43, :, :3] * 0.7 + np.array(GOLD, np.float32) * 0.3
    save_tga(rgba(a), p(d, "line_pattern.tga"))
    # introempire.dds: Karte und Reichsflaechen in den Website-Reichsfarben, Fahnen unveraendert
    tpl = git_bytes("assets/ETC/ymir work/ui/introempire.dds")
    atlas = read_dxt3(tpl).copy()
    rects = sub_rects("ETC/ymir work/ui/intro/empire", "introempire.dds")
    colors = {"atlas": (0x6a, 0x5a, 0x45), "empirearea_a": (0xc8, 0x23, 0x1b), "empirearea_b": (0xd9, 0xa6, 0x2a), "empirearea_c": (0x3d, 0x7f, 0xd0)}
    for name, col in colors.items():
        l, t, r, b = rects[name]
        atlas[t:b, l:r] = recolor(atlas[t:b, l:r], col, keep_outline=(name != "atlas"))
    write_dxt3(p("ETC/ymir work/ui", "introempire.dds"), atlas, tpl)
    # introselect.dds: Pfeilknoepfe (Drachen-Pfeile der Charakterwahl, Pfeile der Reichswahl) aus dem Pinselstrich
    tpl = git_bytes("assets/ETC/ymir work/ui/introselect.dds")
    atlas = read_dxt3(tpl).copy()
    rects = sub_rects("ETC/ymir work/ui/intro/select", "introselect.dds")
    for name, (l, t, r, b) in rects.items():
        import re
        m = re.match(r"(dragon_)?(left|right)_button_0([123])$", name)
        if not m:
            continue  # background_alpha (Abdunklung) bleibt
        atlas[t:b, l:r] = 0
        atlas[t:b, l:r] = np.asarray(brush_arrow(r - l, b - t, int(m.group(3)), m.group(2) == "left"))
    write_dxt3(p("ETC/ymir work/ui", "introselect.dds"), atlas, tpl)


def step_d():
    select_background()
    empire_assets()


# ---------------------------------------------------------------- [C-DESIGN-e] Taskleiste, Chat, HUD-Leisten
def silver_remap(region, lift=0.0):
    """Symbole/Knoepfe: Helligkeit bleibt (Form und Zustandsunterschiede), Farbe wird dunkel -> Silber."""
    a = region.astype(np.float32)
    lum = (a[..., :3] * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1) / 255.0
    t = np.clip(lum * (1.0 + lift), 0, 1) ** 0.95
    lo = np.array((0x0e, 0x0c, 0x0b), np.float32)
    hi = np.array((0xf4, 0xf2, 0xee), np.float32)
    a[..., :3] = lo * (1 - t[..., None]) + hi * t[..., None]
    return np.clip(a, 0, 255).astype(np.uint8)


def taskbar_base_img():
    W, H = 256, 37
    n = tile_noise(W, 64, 4601, 8.0)[:H]
    a = np.zeros((H, W, 4), np.float32)
    for i, c in enumerate((0x10, 0x0e, 0x0c)):
        a[..., i] = c + n * 2.5 + grain_tile(W, H, 21, 4) * 3.0
    a[..., 3] = 255
    a[0, :, :3] = RULE
    a[1, :, :3] = a[1, :, :3] * 0.7 + np.array(GOLD, np.float32) * 0.3
    a[2, :, :3] = a[2, :, :3] * 0.85 + 255 * 0.15 * 0.4
    return rgba(a)


def plate(w, h, x0=0, y0=0):
    a = np.zeros((h, w, 4), np.float32)
    for i, c in enumerate((0x14, 0x12, 0x10)):
        a[..., i] = c + grain_tile(w, h, 50 + x0, 7 + y0) * 3.0
    a[..., 3] = 255
    return a


def trough(a, x0, y0, w, h):
    a[y0:y0 + h, x0:x0 + w, :3] = (0x07, 0x06, 0x06)
    a[y0:y0 + h, x0:x0 + w, 3] = 255
    a[y0, x0:x0 + w, :3] = (0x02, 0x02, 0x02)
    a[y0 + h - 1, x0:x0 + w, :3] = (0x3a, 0x35, 0x32)
    a[y0:y0 + h, x0, :3] = (0x02, 0x02, 0x02)
    a[y0:y0 + h, x0 + w - 1, :3] = (0x3a, 0x35, 0x32)


def socket_ring(img, cx, cy, r, S=4):
    """Runde Fassung (Rand --rule, Lichtkante oben, dunkles Innen) per Supersampling auf ein RGBA-Bild."""
    w, h = img.size
    ov = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    X, Y, R = cx * S, cy * S, r * S
    d.ellipse((X - R - 2 * S, Y - R - 2 * S, X + R + 2 * S, Y + R + 2 * S), fill=(6, 5, 5, 255))
    d.ellipse((X - R - 1 * S, Y - R - 1 * S, X + R + 1 * S, Y + R + 1 * S), fill=RULE + (255,))
    d.ellipse((X - R, Y - R, X + R, Y + R), fill=(0x09, 0x08, 0x07, 255))
    d.arc((X - R - 1 * S, Y - R - 1 * S, X + R + 1 * S, Y + R + 1 * S), 200, 340, fill=(0x6a, 0x62, 0x59, 255), width=S)
    img.alpha_composite(ov.resize((w, h), Image.LANCZOS))


def hud_gauge_panel():
    """taskbar/gauge.sub (158x47): Fassung fuer die Kugel (RampageGauge 40x40 bei 8,4), Platte mit Rinnen fuer
    HP (59,14 95x11), SP (59,24 95x11), Ausdauer (59,38 95x6). Zeilen 0..9 ragen ueber die Taskleiste."""
    W, H = 158, 47
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = plate(W - 46, H - 10, 3, 1)
    a[0, :, :3] = RULE
    a[1, :, :3] = a[1, :, :3] * 0.7 + np.array(GOLD, np.float32) * 0.3
    a[:, -1, :3] = RULE
    trough(a, 58 - 46, 13 - 10, 97, 23)
    a[24 - 10, 58 - 46 + 1:58 - 46 + 96, :3] = (0x1c, 0x19, 0x17)
    trough(a, 58 - 46, 37 - 10, 97, 8)
    a[0, -1, 3] = 0
    im.alpha_composite(rgba(a), (46, 10))
    socket_ring(im, 28, 24, 20)
    # roter Pinsel-Akzent unter der Kugel
    d = ImageDraw.Draw(im)
    d.line((14, 45, 42, 45), fill=RED + (230,))
    d.line((18, 46, 38, 46), fill=(0x8f, 0x19, 0x12, 200))
    return im


def hud_exp_panel():
    """taskbar/exp_gauge.sub (105x37): Platte mit 4 runden Fassungen fuer EXP_Gauge_Point (19x19 bei x 5/30/55/80, y 9)."""
    W, H = 105, 37
    im = rgba(plate(W, H, 9, 2))
    a = np.asarray(im).astype(np.float32)
    a[0, :, :3] = RULE
    a[1, :, :3] = a[1, :, :3] * 0.7 + np.array(GOLD, np.float32) * 0.3
    a[:, 0, :3] = RULE
    a[:, -1, :3] = RULE
    im = rgba(a)
    for x in (5, 30, 55, 80):
        socket_ring(im, x + 9.5, 9 + 9.5, 9.5)
    return im


def hud_exp_point():
    """EXP-Kugel 19x19: Glut von Dunkelrot zu Rot/Gold (wie progress.exp der Website), Glanzpunkt."""
    S = 8
    w = 19
    im = Image.new("RGBA", (w * S, w * S), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:w * S, 0:w * S].astype(np.float32)
    c = w * S / 2
    r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (w * S / 2 - S)
    inside = r <= 1.0
    t = np.clip(1 - r, 0, 1)
    col = np.array((0x8a, 0x1a, 0x13), np.float32) * (1 - t[..., None]) + np.array((0xe8, 0x47, 0x3a), np.float32) * t[..., None]
    core = np.clip(1 - np.sqrt((xx - c) ** 2 + (yy - c * 1.1) ** 2) / (w * S * 0.28), 0, 1) ** 2
    col = col * (1 - core[..., None] * 0.6) + np.array(GOLD_HI, np.float32) * core[..., None] * 0.6
    a = np.zeros((w * S, w * S, 4), np.float32)
    a[..., :3] = col
    a[..., 3] = np.where(inside, 255, 0)
    im = rgba(a)
    d = ImageDraw.Draw(im)
    d.ellipse((c - 3.2 * S, c - 6.2 * S, c - 0.6 * S, c - 3.8 * S), fill=(255, 240, 220, 170))
    return im.resize((w, w), Image.LANCZOS)


HUD_BARS = {"hpgauge": ((0xf0, 0x5a, 0x4a), (0xc8, 0x23, 0x1b), (0x6e, 0x14, 0x10)),
            "spgauge": ((0x7a, 0xb0, 0xf0), (0x3d, 0x7f, 0xd0), (0x1c, 0x3c, 0x70)),
            "stgauge": ((0xf6, 0xd4, 0x86), (0xd7, 0xa6, 0x4a), (0x7a, 0x56, 0x1c))}


def hud_bar_frames(name, w, h):
    """7 Bilder (Animation 'delay 6'): senkrechter Verlauf, Glanzband wandert von links nach rechts."""
    hi, mid, lo = (np.array(c, np.float32) for c in HUD_BARS[name])
    out = []
    for f in range(7):
        a = np.zeros((h, w, 4), np.float32)
        for y in range(h):
            t = y / max(1, h - 1)
            c = hi * (1 - t * 2) + mid * (t * 2) if t < 0.5 else mid * (1 - (t - 0.5) * 2) + lo * ((t - 0.5) * 2)
            a[y, :, :3] = c
        a[..., 3] = 255
        a[0, :, 3] = a[h - 1, :, 3] = 245
        xs = np.arange(w, dtype=np.float32)
        center = (f / 7.0) * (w + 40) - 20
        band = np.exp(-((xs - center) / 9.0) ** 2) * 0.35
        a[..., :3] = a[..., :3] * (1 - band[None, :, None]) + 255 * band[None, :, None]
        a[..., :3] += grain_tile(w, h, 7 * f, 3)[..., None] * 6.0
        out.append(rgba(a))
    return out


def chat_bar_set():
    """Chat-Ziehleiste (64x32-Teile, links/rechts Zeilen 0..21, Mitte 5..19): dunkle Schiene, Endkappen mit
    rotem Rautenknopf, Mitte waagrecht kachelbar."""
    d = "ETC/ymir work/ui/pattern"
    W = 192
    a = np.zeros((32, W, 4), np.float32)
    for y in range(8, 17):
        t = (y - 8) / 8.0
        a[y, 6:W - 6, :3] = np.array((0x2a, 0x26, 0x22), np.float32) * (1 - t) + np.array((0x0e, 0x0c, 0x0b), np.float32) * t
        a[y, 6:W - 6, 3] = 255
    a[8, 6:W - 6, :3] = (0x5a, 0x53, 0x4c)
    a[16, 6:W - 6, :3] = (0x05, 0x04, 0x04)
    img = rgba(a)
    dr = ImageDraw.Draw(img)
    for cx in (12, W - 13):
        S = 4
        ov = Image.new("RGBA", (24 * S, 24 * S), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.polygon([(12 * S, 2 * S), (22 * S, 12 * S), (12 * S, 22 * S), (2 * S, 12 * S)], fill=(6, 5, 5, 255))
        od.polygon([(12 * S, 4 * S), (20 * S, 12 * S), (12 * S, 20 * S), (4 * S, 12 * S)], fill=RED + (255,))
        od.polygon([(12 * S, 6 * S), (16 * S, 10 * S), (12 * S, 11 * S), (8 * S, 10 * S)], fill=RED_HI + (255,))
        img.alpha_composite(ov.resize((24, 24), Image.LANCZOS), (cx - 12, 0))
    del dr
    save_tga(img.crop((0, 0, 64, 32)), p(d, "chat_bar_left.tga"))
    save_tga(img.crop((64, 0, 128, 32)), p(d, "chat_bar_middle.tga"))
    save_tga(img.crop((128, 0, 192, 32)), p(d, "chat_bar_right.tga"))


def chatlog_titlebar_set():
    """Chatprotokoll-Kopf (32x64-Teile, Zeilen 0..44): Titelstreifen wie ui.TitleBar (Zeilen 0..22) ueber
    Fensterflaeche, Pinselstrich; rechts Vertiefung fuer den Schliessen-Knopf."""
    d = "ETC/ymir work/ui/pattern"
    W = 96
    F = board_fill()
    a = np.zeros((64, W, 4), np.float32)
    ys, xs = np.mgrid[0:45, 0:W]
    a[:45] = F[ys % 128, xs % 128]
    a[0, :, :3] = (6, 5, 5)
    a[1, :, :3] = RULE
    a[:45, 0, :3] = (6, 5, 5)
    a[:45, 1, :3] = RULE
    a[:45, W - 1, :3] = (6, 5, 5)
    a[:45, W - 2, :3] = RULE
    a[2, 2:W - 2, :3] = a[2, 2:W - 2, :3] * 0.6 + np.array((0x4a, 0x44, 0x3e)) * 0.4
    a[25, 2:W - 2, :3] = RULE
    a[26, 2:W - 2, :3] = (6, 5, 5)
    for x in range(4, W - 4):
        th = 1.0 if 32 <= x < 64 else (min(1.0, (x - 4) / 24.0) if x < 32 else max(0.0, 1.0 - (x - 64) / 10.0))
        ph = (x % 32) / 32.0 * 2 * math.pi
        thick = th * (2.0 + 0.5 * math.sin(ph))
        for k in range(3):
            cov = float(np.clip(thick - k, 0, 1))
            if cov > 0:
                over(a, x, 24 - k, RED, cov * 0.9)
    for y in range(5, 22):
        for x in range(64 + 12, 64 + 29):
            edge = y in (5, 21) or x in (64 + 12, 64 + 28)
            a[y, x, :3] = (0x2a, 0x25, 0x23) if edge else a[y, x, :3] * 0.55
    a[0, 0, 3] = a[0, W - 1, 3] = 0
    img = rgba(a)
    save_tga(img.crop((0, 0, 32, 64)), p(d, "chatlogwindow_titlebar_left.tga"))
    save_tga(img.crop((32, 0, 64, 64)), p(d, "chatlogwindow_titlebar_middle.tga"))
    save_tga(img.crop((64, 0, 96, 64)), p(d, "chatlogwindow_titlebar_right.tga"))


TASKBAR_ICONS = ("character_button", "community_button", "inventory_button", "system_button", "mouse_button_", "chat_button",
                 "send_chat_button", "send_whisper_button", "open_chat_log_button", "ignore_button", "quickslot_")


def step_e():
    save_tga(taskbar_base_img(), p("ETC/ymir work/ui/pattern", "taskbar_base.tga"))
    for name in HUD_BARS:
        size = (95, 6) if name == "stgauge" else (95, 11)
        for i, im in enumerate(hud_bar_frames(name, *size)):
            save_tga(im, p("ETC/ymir work/ui/pattern/%s" % name, "%02d.tga" % (i + 1)))
    chat_bar_set()
    chatlog_titlebar_set()
    # taskbar.tga (512x256, TGA 32 Bit): Rechtecke aus game/taskbar/*.sub
    import io
    atlas = np.asarray(Image.open(io.BytesIO(git_bytes("assets/ETC/ymir work/ui/taskbar.tga"))).convert("RGBA")).copy()
    rects = sub_rects("ETC/ymir work/ui", "taskbar.tga")
    done = 0
    for name, (l, t, r, b) in sorted(rects.items()):
        short = name.split("/")[-1]
        if short == "gauge":
            im = np.asarray(hud_gauge_panel())
        elif short == "exp_gauge":
            im = np.asarray(hud_exp_panel())
        elif short == "exp_gauge_point":
            im = np.asarray(hud_exp_point())
        elif short.startswith(TASKBAR_ICONS):
            im = silver_remap(atlas[t:b, l:r], 0.08 if short.endswith("_02") else 0.0)
        else:
            continue  # Ziffern/F-Tasten-Zeichen und die Itemshop-Kugel-Animation bleiben
        atlas[t:b, l:r] = im
        done += 1
    Image.fromarray(atlas, "RGBA").save(p("ETC/ymir work/ui", "taskbar.tga"), format="TGA", compression=None)
    print("taskbar.tga: %d Rechtecke neu von %d" % (done, len(rects)))


# ---------------------------------------------------------------- [C-DESIGN-f] Titelschrift Cinzel
# Quelle: offizielles Google-Fonts-Repo (github.com/google/fonts, ofl/cinzel/Cinzel[wght].ttf + OFL.txt),
# SIL Open Font License 1.1, keine "Reserved Font Name" -> feste Staerke 700 als eigene Datei erlaubt.
CINZEL_SRC = os.environ.get("SW2_CINZEL_SRC", "/tmp/cdesign2/font_dl")
CINZEL_SHA256 = "f4d83d34d1f6c741193e4acf4b3dff9531e5a67b6aa65228d00a7db72a4e0f34"
OFL_SHA256 = "f2b3029aba64c378bf0963b62945eee15e564fe4330b934c8f2eb058282b5e83"


def step_f():
    import hashlib
    import shutil
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    src = os.path.join(CINZEL_SRC, "Cinzel[wght].ttf")
    lic = os.path.join(CINZEL_SRC, "OFL.txt")
    assert hashlib.sha256(open(src, "rb").read()).hexdigest() == CINZEL_SHA256, "Cinzel[wght].ttf: andere Datei als geprueft"
    assert hashlib.sha256(open(lic, "rb").read()).hexdigest() == OFL_SHA256, "OFL.txt: andere Datei als geprueft"
    font = TTFont(src, recalcTimestamp=False)
    inst = instancer.instantiateVariableFont(font, {"wght": 700}, updateFontNames=True)
    inst.save(p("fonts", "cinzel.ttf"))
    shutil.copyfile(lic, p("fonts", "OFL.txt"))


# ---------------------------------------------------------------- [C-DESIGN-g] Inventar/Charakterfenster-Details
def dark_remap(region, gain=1.0, gamma=1.25):
    """Hintergrundbilder (Ausruestungs-Puppe): Helligkeit -> dunkles Warmgrau, helle Linien werden Silber."""
    a = region.astype(np.float32)
    lum = (a[..., :3] * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1) / 255.0
    t = np.clip(lum * gain, 0, 1) ** gamma
    lo = np.array((0x0b, 0x0a, 0x09), np.float32)
    hi = np.array((0xd9, 0xd6, 0xd0), np.float32)
    a[..., :3] = lo * (1 - t[..., None]) + hi * t[..., None]
    return np.clip(a, 0, 255).astype(np.uint8)


def red_underline(arr):
    """Aktiver Reiter: roter Strich unten (wie der Pinselstrich unter dem aktiven Website-Reiter)."""
    h, w = arr.shape[:2]
    a = arr.astype(np.float32)
    for x in range(3, w - 3):
        th = min(1.0, (x - 2) / 6.0, (w - 3 - x) / 6.0)
        for k, y in enumerate((h - 3, h - 4)):
            if a[y, x, 3] > 0:
                f = th * (0.95 if k == 0 else 0.55)
                a[y, x, :3] = a[y, x, :3] * (1 - f) + np.array(RED, np.float32) * f
    return a.astype(np.uint8)


WINDOWS_PARTS = {
    "equipment_base": "dark", "box_face": "silver", "sliderbar": "silver", "sliderbar_cursor": "silver",
    "btn_minus_up": "silver", "btn_minus_over": "silver", "btn_minus_down": "silver", "btn_minus_dis": "silver",
    "btn_plus_up": "red", "btn_plus_over": "red", "btn_plus_down": "red",
    "btn_bigplus_up": "red", "btn_bigplus_over": "red", "btn_bigplus_down": "red",
}


def step_g():
    import io
    import re
    # Ausruestungs-Hintergrund des Inventars (Patch-Packs, 155x187, Format wie vorher: ohne Ring RGB, mit Ring RGBA)
    for pack, name in (("metin2_patch_w21_etc", "equipment_bg_without_ring.tga"), ("metin2_patch_dss_box", "equipment_bg_with_ring.tga")):
        raw = git_bytes("assets/%s/ymir work/ui/%s" % (pack, name))
        src = Image.open(io.BytesIO(raw))
        mode = src.mode
        arr = np.asarray(src.convert("RGBA")).copy()
        arr = dark_remap(arr, 1.15, 1.2)
        out = Image.fromarray(arr, "RGBA").convert(mode)
        # gleiches TGA-Format wie die Vorlage (Typ 10 = RLE, Typ 2 = unkomprimiert)
        out.save(p(pack + "/ymir work/ui", name), format="TGA", compression="tga_rle" if raw[2] == 10 else None)
    # windows.dds: Reiter, Gesichtsrahmen, Plus/Minus, Schieberegler, Ausruestungs-Puppe
    tpl = git_bytes("assets/ETC/ymir work/ui/windows.dds")
    atlas = read_dxt3(tpl).copy()
    rects = sub_rects("ETC/ymir work/ui/game/windows", "windows.dds")
    n = 0
    for name, (l, t, r, b) in sorted(rects.items()):
        m = re.match(r"(skill_)?tab_button(_small|_middle|_large)?_0([123])$", name)
        region = atlas[t:b, l:r]
        if m:
            new = silver_remap(region, 0.08 if m.group(3) == "2" else 0.0)
            if m.group(3) == "3" or (m.group(1) and m.group(3) == "2"):
                new = red_underline(new)
        elif name in WINDOWS_PARTS:
            kind = WINDOWS_PARTS[name]
            new = dark_remap(region, 1.15, 1.2) if kind == "dark" else (silver_remap(region) if kind == "silver" else recolor(region, RED))
        else:
            continue
        atlas[t:b, l:r] = new
        n += 1
    write_dxt3(p("ETC/ymir work/ui", "windows.dds"), atlas, tpl)
    print("windows.dds: %d Rechtecke neu von %d" % (n, len(rects)))


# ---------------------------------------------------------------- [C-DESIGN-h] Stern und Drachen-Muenze aus dem Logo
# Der Stern im "A" des Logos liegt auf der silbernen Schrift (Flare ueber den Buchstaben-Strichen) und laesst sich
# nicht sauber freistellen -> hier nachgezeichnet: 4-Punkt-Stern, lange waagrechte Flare-Arme, kuerzere senkrechte,
# weiss-gelber Kern, Gold -> Orange (Farben im Original gemessen: Kern #ffde66/#fff8de, Arme #ffd66e, Schein #f08610).
STAR_CORE = (255, 248, 222)
STAR_GOLD = (255, 214, 110)
STAR_GLOW = (240, 134, 16)


def logo_star(w, h, rx, ry, glow=1.0, S=8):
    """Stern w x h (Mitte = Bildmitte), Armlaengen rx (waagrecht) / ry (senkrecht) in Pixeln."""
    W, H = w * S, h * S
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) / 2.0, (H - 1) / 2.0
    dx, dy = np.abs(xx - cx) / S, np.abs(yy - cy) / S
    k = max(1.0, ry / 4.0)

    def arm(along, across, length, width):
        t = np.clip(along / length, 0, 1)
        wid = width * (1 - t) ** 1.6 + 0.12
        return np.exp(-(across / wid) ** 2) * (1 - t) ** 1.3

    harm = arm(dx, dy, rx, 0.9 * k)
    varm = arm(dy, dx, ry, 0.7 * k)
    r = np.sqrt(dx ** 2 + dy ** 2)
    core = np.exp(-(r / max(0.9, ry * 0.18)) ** 2)
    halo = np.exp(-(r / max(1.5, ry * 0.55)) ** 2) * 0.55 * glow
    arms = np.maximum(harm, varm)
    inten = np.clip(np.maximum(arms, core) + halo * (1 - core), 0, 1)
    hot = np.clip(np.maximum(core, arms ** 2.2), 0, 1)
    col = np.array(STAR_GLOW, np.float32) * (1 - arms[..., None]) + np.array(STAR_GOLD, np.float32) * arms[..., None]
    col = col * (1 - hot[..., None]) + np.array(STAR_CORE, np.float32) * hot[..., None]
    a = np.zeros((H, W, 4), np.float32)
    a[..., :3] = col
    a[..., 3] = inten * 255
    return rgba(a).resize((w, h), Image.LANCZOS)


def paste_star(img, cx, cy, star, strength=1.0):
    """Stern mit Mitte (cx, cy) auf img legen, Raender abgeschnitten."""
    if strength < 1.0:
        sa = np.asarray(star).astype(np.float32)
        sa[..., 3] *= strength
        star = rgba(sa)
    x0, y0 = cx - star.width // 2, cy - star.height // 2
    l, t = max(0, -x0), max(0, -y0)
    r, b = min(star.width, img.width - x0), min(star.height, img.height - y0)
    if r > l and b > t:
        img.alpha_composite(star.crop((l, t, r, b)), (x0 + l, y0 + t))


def gauge_star():
    """Kopf des Ladebalkens (introloading.py setzt ihn an das Ende der Fuellung)."""
    save_tga(logo_star(31, 21, 15.0, 8.0), p("ETC/ymir work/ui/intro/loading", "sw2_gauge_star.tga"))


COIN_R = 18.6       # Muenze 40x40 in der Fassung von taskbar/gauge.sub (Innenradius 20)
DRAGON_CROP = (150, 120, 560, 490)   # Kopf + Maehne aus _dragon_src.png (560x560)
DRAGON_EYE = (416, 305)              # Auge im Quellbild


def dragon_coin(over=False, S=8):
    """Itemshop-Muenze: dunkle Scheibe mit Goldring (Licht von links oben), goldener Logo-Drache, dunkler Rand."""
    w = 40
    W, c, R = w * S, w * S / 2.0, COIN_R
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    r = np.sqrt((xx - c + 0.5) ** 2 + (yy - c + 0.5) ** 2) / S
    ang = np.arctan2(yy - c, xx - c)
    a = np.zeros((W, W, 4), np.float32)
    shadow = np.clip(R + 1.4 - r, 0, 1)
    ring = np.clip(R - r, 0, 1) * np.clip(r - (R - 3.0), 0, 1)
    inner = np.clip((R - 3.0) - r, 0, 1)
    light = 0.5 + 0.5 * np.cos(ang + 2.3)
    lo = np.array((0x6e, 0x4a, 0x16), np.float32)
    hi = np.array(GOLD_HI if over else GOLD, np.float32)
    ringcol = lo * (1 - light[..., None]) + hi * light[..., None]
    # Fase: innen eine dunkle Kerbe, aussen eine helle Kante
    ringcol *= np.where((r > R - 3.0) & (r < R - 2.2), 0.55, 1.0)[..., None]
    t = np.clip(r / (R - 3.0), 0, 1)[..., None]
    fc = np.array((0x30, 0x12, 0x0c), np.float32) * (1 - t) + np.array(INK, np.float32) * t
    if over:
        fc = fc + np.array((0x46, 0x16, 0x08), np.float32) * (1 - t) ** 2
    col = fc * inner[..., None] + ringcol * ring[..., None]
    a[..., :3] = col / np.maximum(inner + ring, 1e-3)[..., None]
    a[..., 3] = np.maximum(shadow * 235, np.maximum(ring, inner) * 255)
    a[..., :3] *= np.where(inner + ring > 0.01, 1.0, 0.0)[..., None]
    coin = rgba(a)
    # Drache
    d = Image.open(os.path.join(SRC, "assets/_dragon_src.png")).convert("RGBA").crop(DRAGON_CROP)
    dw = int((R - 3.0) * 2 * S * 1.04)
    dh = int(round(d.height * dw / d.width))
    sc = dw / d.width
    d = d.resize((dw, dh), Image.LANCZOS)
    da = np.asarray(d).astype(np.float32)
    lum = da[..., :3].mean(-1, keepdims=True)
    da[..., :3] = np.clip((da[..., :3] - lum) * 1.15 + lum * (1.22 if over else 1.12), 0, 255)
    d = rgba(da)
    sh = Image.new("RGBA", d.size, (8, 5, 3, 0))
    sh.putalpha(d.split()[3].filter(ImageFilter.MaxFilter(2 * S - 1)).point(lambda v: int(v * 0.85)))
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    pos = (int(c - dw / 2 + 0.6 * S), int(c - dh / 2 + 0.4 * S))
    lay.alpha_composite(sh, pos)
    lay.alpha_composite(d, pos)
    # gluehendes Auge wie im Logo
    ex = pos[0] + (DRAGON_EYE[0] - DRAGON_CROP[0]) * sc
    ey = pos[1] + (DRAGON_EYE[1] - DRAGON_CROP[1]) * sc
    eye = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(eye).ellipse((ex - 1.3 * S, ey - 0.9 * S, ex + 1.3 * S, ey + 0.9 * S), fill=(255, 120, 30, 255))
    lay.alpha_composite(eye.filter(ImageFilter.GaussianBlur(0.5 * S)))
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).ellipse((c - (R - 2.6) * S, c - (R - 2.6) * S, c + (R - 2.6) * S, c + (R - 2.6) * S), fill=255)
    la = np.asarray(lay).astype(np.float32)
    la[..., 3] *= np.asarray(mask, np.float32) / 255.0
    coin.alpha_composite(rgba(la))
    return coin.resize((w, w), Image.LANCZOS)


def coin_frame(base, sheen=None, star=0.0, star_img=None):
    """sheen: Lage (-1..1) eines schraegen Glanzbands; star: Staerke des Glanzsterns auf dem Ring (rechts oben)."""
    a = np.asarray(base).astype(np.float32)
    if sheen is not None:
        yy, xx = np.mgrid[0:40, 0:40].astype(np.float32)
        u = ((xx - 20) + (yy - 20) * 0.6) / 24.0 - sheen
        band = np.exp(-(u / 0.16) ** 2) * 0.45
        lum = (a[..., :3] * np.array((0.299, 0.587, 0.114), np.float32)).sum(-1) / 255.0
        f = (band * np.clip(lum * 1.6, 0, 1))[..., None]
        a[..., :3] = a[..., :3] * (1 - f) + np.array(STAR_CORE, np.float32) * f
    im = rgba(a)
    if star > 0:
        ang = math.radians(-50)
        paste_star(im, int(round(20 + (COIN_R - 1.5) * math.cos(ang))), int(round(20 + (COIN_R - 1.5) * math.sin(ang))), star_img, star)
    return im


MALL_ANI = ("00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "11", "12", "13", "14", "15", "16")  # wie uiscript/taskbar.py
MALL_OVER_N = 8
MALL_OVER_TOP = 160   # freier Bereich in mall.tga (Zeilen 128..319 ungenutzt)


def mall_coin():
    """game/mall/mall.tga (256x320): die 17 Rechtecke 00..16 (RampageGauge, 16 Bilder, delay 6) und 8 neue
    Rechtecke sw2_over_0..7 (RampageGauge2 = Maus darueber). Rest des Atlas bleibt byte-gleich."""
    import io
    raw = git_bytes("assets/ETC/ymir work/ui/game/mall/mall.tga")
    atlas = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA")).copy()
    rects = sub_rects("ETC/ymir work/ui/game/mall", "mall.tga")
    base, base_over = dragon_coin(False), dragon_coin(True)
    st = logo_star(21, 17, 10.0, 7.0)
    frames = []
    for k in range(len(MALL_ANI)):
        sheen = -1.3 + k * 0.42 if k <= 6 else None            # Glanz laeuft einmal ueber die Muenze
        star = math.sin(math.pi * (k - 7) / 5.0) if 7 <= k <= 11 else 0.0   # danach blitzt der Stern auf
        frames.append(coin_frame(base, sheen, max(0.0, star), st))
    seq = dict(zip(MALL_ANI, frames))
    seq["10"] = seq["09"]   # 10.sub wird vom Layout nicht benutzt
    for name, im in seq.items():
        l, t, r, b = rects[name]
        assert (r - l, b - t) == (40, 40), name
        atlas[t:b, l:r] = np.asarray(im)
    out_rects = []
    for k in range(MALL_OVER_N):
        pulse = 0.65 + 0.35 * math.sin(2 * math.pi * k / MALL_OVER_N)
        im = coin_frame(base_over, None, pulse, st)
        l, t = (k % 6) * 40, MALL_OVER_TOP + (k // 6) * 40
        atlas[t:t + 40, l:l + 40] = np.asarray(im)
        out_rects.append((l, t, l + 40, t + 40))
    d = "ETC/ymir work/ui/game/mall"
    Image.fromarray(atlas, "RGBA").save(p(d, "mall.tga"), format="TGA", compression=None)
    for k, (l, t, r, b) in enumerate(out_rects):
        with open(p(d, "sw2_over_%d.sub" % k), "w", newline="\n") as fh:
            fh.write('title subImage\nversion 2.0\nimage "mall.tga"\nleft %d\ntop %d\nright %d\nbottom %d' % (l, t, r, b))
    print("mall.tga: %d Bilder + %d Ueber-Bilder" % (len(seq), MALL_OVER_N))


def step_h():
    titlebar_set()     # Stern am Pinselstrich (auch RTL)
    buttons()          # roter Knopf, Ueber-Zustand: Glanzstern
    gauge_star()       # Kopf des Ladebalkens
    mall_coin()        # Itemshop-Muenze mit Logo-Drache


def step_a():
    print("logo", logo_textures())
    login_board()
    buttons()
    panels()
    vkeys()
    gauge()
    spinner()
    login_background()
    loading_screens()
    icon(p("src", "starworld2.ico"))


STEPS = {"a": step_a, "b": step_b, "c": step_c, "d": step_d, "e": step_e, "f": step_f, "g": step_g, "h": step_h}

if __name__ == "__main__":
    # Aufruf: gen_assets.py <ausgabe> [schritt ...]   (ohne Schritt: alle; a = Phase 1, b..g = Phase 2, h = Stern/Drachen-Muenze)
    os.makedirs(OUT, exist_ok=True)
    for s in (sys.argv[2:] or sorted(STEPS)):
        STEPS[s]()
        print("schritt", s, "ok")
    print("ok")
