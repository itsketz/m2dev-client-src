#!/usr/bin/env python3
"""[F-15] Won-Symbol 16x16 (eigene Zeichnung): Goldrand, roter Kern, fuenfzackiger Goldstern. Deterministisch.
Aufruf: gen_won_icon.py <ausgabe.tga> <vorschau_x8.png>  ->  cl:assets/ETC/ymir work/ui/game/windows/sw2_won_icon.tga"""
import sys, math
from PIL import Image, ImageDraw
S = 8; N = 16 * S
im = Image.new('RGBA', (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
c = N / 2
def disc(r, col): d.ellipse((c - r, c - r, c + r, c + r), fill=col)
disc(7.6 * S, (74, 52, 20, 255))         # dunkler Aussenrand
disc(7.0 * S, (215, 166, 74, 255))       # Gold #d7a64a
disc(5.9 * S, (240, 196, 106, 255))      # Gold hell #f0c46a (Glanzring)
disc(5.2 * S, (120, 18, 14, 255))        # Kern dunkelrot
disc(4.6 * S, (200, 35, 27, 255))        # Rot #c8231b
# fuenfzackiger Stern (Website-Stern-Motiv), Mitte
pts = []
for k in range(10):
    a = math.pi / 5 * k - math.pi / 2
    r = (4.3 if k % 2 == 0 else 1.8) * S
    pts.append((c + r * math.cos(a), c + 0.3 * S + r * math.sin(a)))
d.polygon(pts, fill=(244, 226, 170, 255))
# Glanzpunkt oben links
d.ellipse((c - 5.6 * S, c - 5.6 * S, c - 3.6 * S, c - 3.6 * S), fill=(255, 240, 200, 150))
out = im.resize((16, 16), Image.LANCZOS)
out.save(sys.argv[1], format='TGA', compression=None)
out.resize((128, 128), Image.NEAREST).save(sys.argv[2])
