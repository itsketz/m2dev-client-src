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


STEPS = {"a": step_a, "b": step_b}

if __name__ == "__main__":
    # Aufruf: gen_assets.py <ausgabe> [schritt ...]   (ohne Schritt: alle; a = Phase 1, b..g = Phase 2)
    os.makedirs(OUT, exist_ok=True)
    for s in (sys.argv[2:] or sorted(STEPS)):
        STEPS[s]()
        print("schritt", s, "ok")
    print("ok")
