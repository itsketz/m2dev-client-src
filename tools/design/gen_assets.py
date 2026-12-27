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


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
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
    print("ok")
