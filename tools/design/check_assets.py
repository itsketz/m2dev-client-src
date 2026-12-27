#!/usr/bin/env python3
"""cl:[C-DESIGN-a] Pruefung: alle Bildpfade der geaenderten Skripte existieren in einem Pack-Ordner,
Formate (TGA/JPG/ICO) sind gueltig. Aufruf: check_assets.py <m2dev-client/assets> [src-ico]"""
import os
import re
import struct
import sys
import types

ASSETS = sys.argv[1]
ICO = sys.argv[2] if len(sys.argv) > 2 else None

# Index aller Pack-Dateien: "d:/ymir work/..." bzw. relativer Pfad, klein geschrieben (wie PackMaker)
index = {}
for pack in os.listdir(ASSETS):
	top = os.path.join(ASSETS, pack)
	if not os.path.isdir(top):
		continue
	for dp, _, fns in os.walk(top):
		for fn in fns:
			rel = os.path.relpath(os.path.join(dp, fn), top).replace(os.sep, "/")
			if rel.startswith("ymir work/"):
				rel = "d:/" + rel
			index.setdefault(rel.lower(), []).append(pack)


def collect(obj, out):
	if isinstance(obj, dict):
		for k, v in obj.items():
			if k in ("image", "default_image", "over_image", "down_image", "disable_image") and isinstance(v, str):
				out.append(v)
			elif k == "images":
				out.extend(v)
			else:
				collect(v, out)
	elif isinstance(obj, (list, tuple)):
		for v in obj:
			collect(v, out)


def run_script(path, w, h):
	loc = types.ModuleType("uiScriptLocale")
	class Any(types.ModuleType):
		def __getattr__(self, name):
			return name
	loc = Any("uiScriptLocale")
	loc.LOGIN_PATH = "locale/de/ui/login/"
	sys.modules["uiScriptLocale"] = loc
	g = {"SCREEN_WIDTH": w, "SCREEN_HEIGHT": h, "__builtins__": __builtins__}
	exec(compile(open(path, "rb").read(), path, "exec"), g)
	return g


errors = 0
checked = set()
for script in ("uiscript/uiscript/loginwindow.py", "locale/locale/ae/ui/loginwindow.py", "uiscript/uiscript/loadingwindow.py"):
	for (w, h) in ((1024, 768), (1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440)):
		g = run_script(os.path.join(ASSETS, script), w, h)
		paths = []
		collect(g["window"], paths)
		for pth in paths:
			if pth.startswith("locale/"):
				continue  # Sprachpfade unveraendert
			checked.add(pth.lower())

src = open(os.path.join(ASSETS, "root/introloading.py"), encoding="utf-8").read()
for pth in re.findall(r'"(d:/ymir work/uiloading/[^"]+)"', src):
	checked.add(pth.lower())

for pth in sorted(checked):
	if pth not in index:
		print("FEHLT", pth)
		errors += 1

print("Pfade geprueft:", len(checked), "fehlend:", errors)


def check_tga(path):
	d = open(path, "rb").read()
	idlen, cmap, itype = d[0], d[1], d[2]
	w, h, bpp, desc = struct.unpack("<HHBB", d[12:18])
	ok = cmap == 0 and itype in (2, 10) and bpp == 32 and (desc & 0x0F) == 8
	if itype == 2:
		ok = ok and len(d) >= 18 + idlen + w * h * 4
	return ok, "TGA typ %d %dx%d %dbpp alpha %d" % (itype, w, h, bpp, desc & 0x0F)


def check_jpg(path):
	d = open(path, "rb").read()
	ok = d[:2] == b"\xff\xd8" and d.rstrip(b"\x00")[-2:] == b"\xff\xd9"
	# SOF0 (baseline) bzw. SOF2 suchen
	i, dims, kind = 2, None, None
	while i < len(d) - 9:
		if d[i] != 0xFF:
			i += 1
			continue
		m = d[i + 1]
		if m in (0xC0, 0xC2):
			h, w = struct.unpack(">HH", d[i + 5:i + 9])
			dims, kind = (w, h), "baseline" if m == 0xC0 else "progressiv"
			break
		seg = struct.unpack(">H", d[i + 2:i + 4])[0]
		i += 2 + seg
	return ok and dims is not None, "JPG %s %s" % (kind, dims)


fmt_err = 0
for pth in sorted(checked):
	for pack in index.get(pth, []):
		rel = pth[3:] if pth.startswith("d:/") else pth
		f = os.path.join(ASSETS, pack, rel)
		if not os.path.exists(f):
			# Gross-/Kleinschreibung auf der Platte
			f = os.path.join(ASSETS, pack, *[p for p in rel.split("/")])
		if f.lower().endswith(".tga"):
			ok, info = check_tga(f)
		elif f.lower().endswith(".jpg"):
			ok, info = check_jpg(f)
		else:
			ok, info = True, "andere"
		if not ok:
			fmt_err += 1
		print(("OK  " if ok else "BAD ") + pack + ": " + rel + "  " + info)

if ICO:
	d = open(ICO, "rb").read()
	res, typ, cnt = struct.unpack("<HHH", d[:6])
	sizes = []
	for k in range(cnt):
		w, h = d[6 + 16 * k], d[7 + 16 * k]
		sizes.append((w or 256, h or 256))
	ok = res == 0 and typ == 1 and cnt > 0
	fmt_err += 0 if ok else 1
	print(("OK  " if ok else "BAD ") + "ICO " + str(sizes))

print("Formatfehler:", fmt_err)
sys.exit(1 if errors or fmt_err else 0)
