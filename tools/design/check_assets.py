#!/usr/bin/env python3
"""cl:[C-DESIGN-a..g] Pruefung: alle Bildpfade der Layouts/Skripte existieren in einem Pack-Ordner,
Formate (TGA/JPG/DDS/ICO) sind gueltig, .sub-Rechtecke liegen im Atlas, geaenderte Bilder behalten Groesse/Format.
Aufruf: check_assets.py <m2dev-client/assets> [src-ico] [--base <git-rev>]
  --base: Bilder, die seit <rev> geaendert wurden, muessen gleiche Groesse (und bei DDS gleiches FourCC) haben;
          zusaetzlich werden fehlende Pfade gegen den Stand <rev> verglichen (nur NEU fehlende sind Fehler)."""
import os
import re
import struct
import sys
import types

args = sys.argv[1:]
BASE = None
if "--base" in args:
	i = args.index("--base")
	BASE = args[i + 1]
	del args[i:i + 2]
ASSETS = args[0]
ICO = args[1] if len(args) > 1 else None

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

# ------------------------------------------------------------------ Phase 2: alle Layouts, alle .sub, geaenderte Bilder
import glob
import subprocess


def dds_info(path):
	d = open(path, "rb").read(128)
	if d[:4] != b"DDS ":
		return None
	h, w = struct.unpack("<II", d[12:20])
	fourcc = d[84:88]
	return w, h, fourcc.decode("latin1")


def img_size(path):
	low = path.lower()
	if low.endswith(".dds"):
		i = dds_info(path)
		return (i[0], i[1]) if i else None
	try:
		from PIL import Image
		with Image.open(path) as im:
			return im.size
	except Exception:
		return None


def disk(rel_lower):
	"""klein geschriebener Pack-Pfad -> Datei auf der Platte."""
	packs = index.get(rel_lower)
	if not packs:
		return None
	rel = rel_lower[3:] if rel_lower.startswith("d:/") else rel_lower
	return real.get((packs[0], rel))


real = {}
for pack in os.listdir(ASSETS):
	top = os.path.join(ASSETS, pack)
	if os.path.isdir(top):
		for dp, _, fns in os.walk(top):
			for fn in fns:
				full = os.path.join(dp, fn)
				real[(pack, os.path.relpath(full, top).replace(os.sep, "/").lower())] = full


class _Zero(int):
	def __call__(self, *a, **k):
		return _Zero(0)

	def __getattr__(self, n):
		return _Zero(0)


def run_any(path, w, h):
	class Loc(types.ModuleType):
		def __getattr__(self, name):
			if name.endswith("_PATH"):
				sub = {"WINDOWS_PATH": "windows/", "SELECT_PATH": "select/", "EMPIRE_PATH": "empire/", "LOGIN_PATH": "login/",
				       "GUILD_PATH": "guild/", "MAPNAME_PATH": "mapname/"}.get(name, "")
				return "locale/de/ui/" + sub
			return name

	class Mod(types.ModuleType):
		def __getattr__(self, name):
			return _Zero(0)
	for m in ("uiScriptLocale", "localeInfo"):
		sys.modules[m] = Loc(m)
	for m in ("app", "item", "player", "grp", "chr", "constInfo", "net", "wndMgr", "skill"):
		sys.modules[m] = Mod(m)
	g = {"SCREEN_WIDTH": w, "SCREEN_HEIGHT": h, "__builtins__": __builtins__}
	exec(compile(open(path, "rb").read(), path, "exec"), g)
	return g.get("window")


def layout_paths():
	out = set()
	bad = []
	files = sorted(glob.glob(os.path.join(ASSETS, "uiscript/uiscript/*.py")) + glob.glob(os.path.join(ASSETS, "locale/locale/ae/ui/*.py")))
	for f in files:
		for (w, h) in ((1024, 768), (1920, 1080)):
			try:
				win = run_any(f, w, h)
			except Exception as e:
				bad.append("%s: %s" % (os.path.relpath(f, ASSETS), e.__class__.__name__))
				break
			pl = []
			collect(win, pl)
			out.update(x.lower() for x in pl if isinstance(x, str))
	for f in sorted(glob.glob(os.path.join(ASSETS, "root/*.py"))):
		txt = open(f, encoding="utf-8", errors="replace").read()
		out.update(m.lower() for m in re.findall(r'"(d:/ymir work/ui/[^"%]+\.(?:tga|sub|dds|jpg|png))"', txt))
	return out, bad, len(files)


paths, bad_layouts, nfiles = layout_paths()
missing = sorted(x for x in paths if x not in index and not x.startswith("locale/de/"))
print("Layouts/Skripte: %d uiscript-Dateien, %d Bildpfade, %d fehlen, %d Layouts nicht ausfuehrbar (Stub)" % (nfiles, len(paths), len(missing), len(bad_layouts)))
base_missing = set()
if BASE:
	ls = subprocess.run(["git", "-C", ASSETS, "ls-tree", "-r", "--name-only", BASE, "."], capture_output=True, text=True).stdout.splitlines()
	old_index = set()
	for n in ls:
		pack, _, rel = n.partition("/")
		rel = rel.lower()
		old_index.add("d:/" + rel if rel.startswith("ymir work/") else rel)
	base_missing = {x for x in missing if x not in old_index}
	new_missing = [x for x in missing if x in old_index]
	print("  davon schon vor %s fehlend: %d, NEU fehlend (vorher vorhanden): %d" % (BASE, len(base_missing), len(new_missing)))
	for x in new_missing:
		print("  NEU FEHLT", x)
	errors += len(new_missing)
else:
	for x in missing[:40]:
		print("  fehlt", x)

changed = set()
if BASE:
	top_ = subprocess.run(["git", "-C", ASSETS, "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
	for n in subprocess.run(["git", "-C", ASSETS, "diff", "--name-only", BASE, "--", "."], capture_output=True, text=True).stdout.splitlines():
		changed.add(os.path.normcase(os.path.join(top_, n)))
	for n in subprocess.run(["git", "-C", ASSETS, "ls-files", "--others", "--exclude-standard", "--full-name", "."], capture_output=True, text=True).stdout.splitlines():
		changed.add(os.path.normcase(os.path.join(top_, n)))
sub_err = 0
sub_old = 0
nsub = 0
for (pack, rel), full in sorted(real.items()):
	if not rel.endswith(".sub"):
		continue
	nsub += 1
	tok = {k.lower(): v for k, v in re.findall(r'^\s*(\w+)\s+"?([^"\r\n]+?)"?\s*$', open(full, errors="replace").read(), re.M)}
	try:
		l, t, r, b = (int(tok[k]) for k in ("left", "top", "right", "bottom"))
	except Exception:
		print("SUB unlesbar", pack, rel)
		sub_err += 1
		continue
	img = tok.get("image", "").lower().replace("\\", "/")
	if tok.get("version") == "2.0":
		atl = disk(("d:/" if rel.startswith("ymir work/") else "") + os.path.dirname(rel) + "/" + img)
	else:
		atl = disk("d:/ymir work/ui/" + img)
	if atl is None:
		continue  # Atlas fehlt schon im Bestand (z. B. Saison-Packs) - nicht Teil dieser Pruefung
	sz = img_size(atl)
	if not sz or not (0 <= l < r <= sz[0] and 0 <= t < b <= sz[1]):
		touched = os.path.normcase(full) in changed or os.path.normcase(atl) in changed
		if BASE and not touched:
			sub_old += 1
			print("SUB ausserhalb (Bestand, unveraendert seit %s)" % BASE, pack, rel, (l, t, r, b), os.path.relpath(atl, ASSETS), sz)
			continue
		print("SUB ausserhalb", pack, rel, (l, t, r, b), "Atlas", os.path.relpath(atl, ASSETS), sz)
		sub_err += 1
print(".sub geprueft:", nsub, "Rechteck ausserhalb/unlesbar:", sub_err, "(Bestand unveraendert: %d)" % sub_old)

chg_err = 0
if BASE:
	diff = subprocess.run(["git", "-C", ASSETS, "diff", "--name-only", "--diff-filter=M", BASE, "--", "."], capture_output=True, text=True).stdout.splitlines()
	top = subprocess.run(["git", "-C", ASSETS, "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
	for n in diff:
		if not n.lower().endswith((".tga", ".dds", ".jpg", ".png")):
			continue
		full = os.path.join(top, n)
		old = subprocess.run(["git", "-C", top, "show", "%s:%s" % (BASE, n)], capture_output=True).stdout
		tmp = "/tmp/_chk_old" + os.path.splitext(n)[1]
		open(tmp, "wb").write(old)
		so, sn = img_size(tmp), img_size(full)
		ok = so == sn
		extra = ""
		if n.lower().endswith(".dds"):
			fo, fn_ = dds_info(tmp)[2], dds_info(full)[2]
			ok = ok and fo == fn_
			extra = " %s->%s" % (fo, fn_)
		if n.lower().endswith(".tga"):
			d_new, d_old = open(full, "rb").read(18), open(tmp, "rb").read(18)
			same_fmt = d_new[2] == d_old[2] and d_new[16] == d_old[16] and (d_new[17] & 0x0F) == (d_old[17] & 0x0F)
			tok_, info = check_tga(full)
			ok = ok and (tok_ or same_fmt) and same_fmt
			extra = " " + info + ("" if same_fmt else " (Format anders als vorher!)")
		if not ok:
			chg_err += 1
		print(("OK  " if ok else "BAD ") + "geaendert " + n + " " + str(so) + " -> " + str(sn) + extra)
	print("geaenderte Bilder mit anderer Groesse/Format:", chg_err)

sys.exit(1 if errors or fmt_err or sub_err or chg_err else 0)
