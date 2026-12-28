#!/usr/bin/env python3
"""cl:[C-DESIGN-a]/[C-DESIGN-b..g] SIMULATION von Client-Bildschirmen (kein echter Client!).
Liest die Positionen aus den uiscript-Dateien (exec wie der PythonScriptLoader) und setzt die echten
Bilddateien aus dem Repo zusammen (Board/ThinBoard/TitleBar/Gauge wie in root/ui.py gekachelt).
Schrift: DejaVu Sans statt Tahoma. Aufruf: preview.py [login|loading|b|c|d|e|f|g|h|won|inv4|i|f18 ...] (ohne: alles)."""
import os
import re
import subprocess
import sys
import types

from PIL import Image, ImageDraw, ImageFont

CL = os.environ.get("M2DEV_CLIENT", "/home/claude/m2dev-client")
A = CL + "/assets"
UI = A + "/ETC/ymir work/ui/"
OUT = os.environ.get("SW2_PREVIEW_OUT", "/tmp/cdesign2/preview")
os.makedirs(OUT, exist_ok=True)

FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
FONT_L = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)

DE = {}
for fn in ("locale_interface.txt", "locale_game.txt"):
	for line in open(A + "/locale/locale/de/" + fn, encoding="utf-8"):
		parts = line.rstrip("\n").split("\t")
		if len(parts) >= 2 and parts[0] not in DE:
			DE[parts[0]] = parts[1]


_RES = {}
_IDX = {}


def _index(git_rev):
	"""klein geschriebener Pfad (wie PackMaker) -> echter Pfad unter assets/ (Platte oder git-Revision)."""
	if git_rev not in _IDX:
		idx = {}
		if git_rev:
			out = subprocess.run(["git", "-C", CL, "ls-tree", "-r", "--name-only", git_rev, "assets/"], capture_output=True, text=True).stdout
			names = [n[len("assets/"):] for n in out.splitlines()]
		else:
			names = []
			for dp, _, fns in os.walk(A):
				for fn in fns:
					names.append(os.path.relpath(os.path.join(dp, fn), A).replace(os.sep, "/"))
		for n in sorted(names):
			pack, _, rel = n.partition("/")
			idx.setdefault(rel.lower(), n)
		_IDX[git_rev] = idx
	return _IDX[git_rev]


def resolve(path, git_rev=None):
	"""d:/ymir work/... bzw. locale/... -> Datei im Repo (aktueller Stand oder git-Revision)."""
	key = (path.lower(), git_rev)
	if key in _RES:
		return _RES[key]
	p = path.lower().replace("\\", "/")
	rel = "ymir work/" + p[len("d:/ymir work/"):] if p.startswith("d:/ymir work/") else p
	n = _index(git_rev).get(rel)
	if n is None:
		raise FileNotFoundError(path)
	if git_rev:
		data = subprocess.run(["git", "-C", CL, "show", "%s:assets/%s" % (git_rev, n)], capture_output=True).stdout
		f = "/tmp/sw2_old_%s_" % re.sub(r"[^a-z0-9]", "_", git_rev.lower()) + re.sub(r"[^a-z0-9.]", "_", rel)
		open(f, "wb").write(data)
	else:
		f = os.path.join(A, n)
	_RES[key] = f
	return f


_IMG = {}


def load(path, git_rev=None):
	"""Bild laden; .sub wird wie CGraphicSubImage aufgeloest (Rechteck aus dem Atlas)."""
	key = (path.lower(), git_rev)
	if key in _IMG:
		return _IMG[key]
	f = resolve(path, git_rev)
	if f.endswith(".sub"):
		tok = {k.lower(): v for k, v in re.findall(r'^(\w+)\s+"?([^"\n]+?)"?\s*$', open(f, errors="replace").read(), re.M)}
		base = os.path.dirname(path) + "/" if tok["version"] == "2.0" else "d:/ymir work/ui/"
		img = load(base + tok["image"].lower(), git_rev)
		img = img.crop((int(tok["left"]), int(tok["top"]), int(tok["right"]), int(tok["bottom"])))
	else:
		img = Image.open(f).convert("RGBA")
	_IMG[key] = img
	return img


def exec_script(path, w, h, source=None):
	class Any(types.ModuleType):
		def __getattr__(self, name):
			return DE.get(name, name)
	loc = Any("uiScriptLocale")
	loc.LOGIN_PATH = "de/ui/login/"
	sys.modules["uiScriptLocale"] = loc
	g = {"SCREEN_WIDTH": w, "SCREEN_HEIGHT": h}
	exec(compile(source if source is not None else open(path, "rb").read(), path, "exec"), g)
	return g["window"]


def thinboard(canvas, x, y, w, h):
	"""ui.ThinBoard: Ecken/Linien (echte TGA) + Bar schwarz 51 %."""
	if w > 32 and h > 32:
		base = Image.new("RGBA", (w - 32, h - 32), (0, 0, 0, int(255 * 0.51)))
		canvas.alpha_composite(base, (x + 16, y + 16))
	P = UI + "pattern/thinboard_"
	c = {k: Image.open(P + "corner_%s.tga" % k).convert("RGBA") for k in ("lefttop", "leftbottom", "righttop", "rightbottom")}
	l = {k: Image.open(P + "line_%s.tga" % k).convert("RGBA") for k in ("left", "right", "top", "bottom")}
	canvas.alpha_composite(l["top"].resize((w - 32, 16)), (x + 16, y))
	canvas.alpha_composite(l["bottom"].resize((w - 32, 16)), (x + 16, y + h - 16))
	if h > 32:
		canvas.alpha_composite(l["left"].resize((16, h - 32)), (x, y + 16))
		canvas.alpha_composite(l["right"].resize((16, h - 32)), (x + w - 16, y + 16))
	canvas.alpha_composite(c["lefttop"], (x, y))
	canvas.alpha_composite(c["righttop"], (x + w - 16, y))
	canvas.alpha_composite(c["leftbottom"], (x, y + h - 16))
	canvas.alpha_composite(c["rightbottom"], (x + w - 16, y + h - 16))


def text(canvas, x, y, s, rgb=(218, 218, 218), center_in=None, vcenter_h=None, font=FONT):
	d = ImageDraw.Draw(canvas)
	bb = d.textbbox((0, 0), s, font=font)
	tw, th = bb[2] - bb[0], bb[3] - bb[1]
	if center_in is not None:
		x = x + (center_in - tw) // 2
	if vcenter_h is not None:
		y = y + (vcenter_h - th) // 2 - bb[1]
	d.text((x, y), s, fill=tuple(rgb) + (255,), font=font)


def color_of(e, default=(218, 218, 218)):
	if "r" in e:
		return (int(e["r"] * 255), int(e["g"] * 255), int(e["b"] * 255))
	return default


def draw_children(canvas, ox, oy, children, rev, skip_vkey_letters=False):
	for e in children:
		t = e.get("type", "window")
		x, y = ox + int(e["x"]), oy + int(e["y"])
		if t in ("image", "expanded_image"):
			im = load(e["image"], rev)
			if "x_scale" in e:
				im = im.resize((max(1, int(im.width * float(e["x_scale"]))), max(1, int(im.height * float(e["y_scale"])))), Image.BILINEAR)
			canvas.alpha_composite(im, (x, y)) if x >= 0 and y >= 0 else paste_clip(canvas, im, x, y)
		elif t in ("button", "toggle_button"):
			im = load(e["default_image"], rev)
			if e.get("vertical_align") == "center":
				pass
			canvas.alpha_composite(im, (x, y))
			label = e.get("text", "")
			if e["name"] == "RegisterButton":
				label = DE.get("REGISTER_BUTTON", "Registrieren")
			if e["name"].startswith("key_") and len(e["name"]) > 4 and e["name"][4:].isdigit():
				label = "qwertyuiopasdfghjklzxcvbnm1234567890-=[];',./"[(int(e["name"][4:]) * 7) % 45]
				text(canvas, x, y, label, (0, 0, 0) if rev else (217, 214, 208), center_in=im.width, vcenter_h=im.height, font=FONT_L)
			elif label:
				text(canvas, x, y, label, (255, 255, 255), center_in=im.width, vcenter_h=im.height)
		elif t == "text":
			pass  # wird vom Aufrufer mit Ausrichtung gezeichnet
		elif t == "line":
			d = ImageDraw.Draw(canvas)
			col = e["color"] & 0xFFFFFF
			rgb = ((col >> 16) & 255, (col >> 8) & 255, col & 255, 255)
			d.line((x, y, x + int(e["width"]), y + int(e["height"])), fill=rgb)
		if "children" in e and t not in ("thinboard",):
			draw_children(canvas, x, y, e["children"], rev)


def paste_clip(canvas, im, x, y):
	cx0, cy0 = max(0, -x), max(0, -y)
	crop = im.crop((cx0, cy0, min(im.width, canvas.width - x), min(im.height, canvas.height - y)))
	canvas.alpha_composite(crop, (max(0, x), max(0, y)))


def find(children, name):
	for e in children:
		if e.get("name") == name:
			return e
		if "children" in e:
			r = find(e["children"], name)
			if r:
				return r
	return None


def locale_bar(canvas, W, rev):
	thinboard(canvas, 0, 20, W, 35)
	codes = ["ae", "br", "en", "cz", "de", "dk", "es", "fr", "gr", "hu", "it", "nl", "pl", "pt", "ro", "ru", "tr"]
	step = W / len(codes)
	for i, c in enumerate(codes):
		canvas.alpha_composite(load("d:/ymir work/ui/intro/login/server_flag_%s.sub" % c, rev), (int(i * step) + 15, 30))


def render_login(W, H, state, rev=None, source=None, tag="neu"):
	win = exec_script(A + "/uiscript/uiscript/loginwindow.py", W, H, source)
	canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
	ch = win["children"]
	for e in ch:
		if e["type"] == "expanded_image":
			draw_children(canvas, 0, 0, [e], rev)
	locale_bar(canvas, W, rev)

	if state == "server":
		sb = find(ch, "ServerBoard")
		w, h = 375, int(sb["height"])
		x, y = (W - w) // 2, int(sb["y"])
		thinboard(canvas, x, y, w, h)
		draw_children(canvas, x, y, sb["children"], rev)
		title = find(sb["children"], "Title")
		text(canvas, x, y + int(title["y"]), title["text"], color_of(title), center_in=w)
		text(canvas, x + 14, y + 44, "StarWorld 2  (Beispiel)", (255, 255, 255))
		for i, c in enumerate(("CH1   NORM", "CH2   NORM", "CH3   NORM", "CH4   NORM")):
			text(canvas, x + 259, y + 44 + i * 16, c, (255, 255, 255) if i == 0 else (180, 180, 180))
	else:
		for name in ("VirtualKeyboard", "ConnectBoard"):
			e = find(ch, name)
			x, y = int(e["x"]), int(e["y"])
			w, h = int(e["width"]), int(e["height"])
			thinboard(canvas, x, y, w, h)
			kids = e["children"]
			if name == "ConnectBoard":
				kids = [dict(k, y=(h - 21) // 2) if k.get("type") == "button" else k for k in kids]
			draw_children(canvas, x, y, kids, rev)
			if name == "ConnectBoard":
				cn = find(kids, "ConnectName")
				text(canvas, x + 15, y, "StarWorld 2, CH1", color_of(cn), vcenter_h=h)
		lb = find(ch, "LoginBoard")
		x, y = int(lb["x"]), int(lb["y"])
		draw_children(canvas, x, y, [dict(lb, x=0, y=0)] if False else [], rev)
		canvas.alpha_composite(load(lb["image"], rev), (x, y))
		draw_children(canvas, x, y, [k for k in lb["children"] if k["type"] != "window"], rev)
		for wn in ("ID_Text_window", "Password_Text_window"):
			wnd = find(lb["children"], wn)
			t = wnd["children"][0]
			text(canvas, x + int(wnd["x"]), y + int(wnd["y"]), t["text"], color_of(t), center_in=int(wnd["width"]), vcenter_h=int(wnd["height"]))
		idl = find(lb["children"], "ID_EditLine")
		text(canvas, x + int(idl["x"]), y + int(idl["y"]), "drachenherz", color_of(idl, (255, 255, 255)), vcenter_h=18)
		pwl = find(lb["children"], "Password_EditLine")
		text(canvas, x + int(pwl["x"]), y + int(pwl["y"]), "**********", color_of(pwl, (255, 255, 255)), vcenter_h=18)

	d = ImageDraw.Draw(canvas)
	d.text((8, H - 18), "SIMULATION %s (%s, %dx%d) - Pillow-Nachbau aus uiscript/loginwindow.py, kein echter Client" % (tag, state, W, H), fill=(255, 255, 0, 255), font=FONT)
	out = "%s/login_%s_%s_%dx%d.png" % (OUT, tag, state, W, H)
	canvas.convert("RGB").save(out)
	print(out)


def render_loading(W, H, idx, pct=0.62):
	win = exec_script(A + "/uiscript/uiscript/loadingwindow.py", W, H)
	canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
	src = re.findall(r'"(d:/ymir work/uiloading/[^"]+)"', open(A + "/root/introloading.py", encoding="utf-8").read())
	bg = load(src[idx])
	s = max(W / bg.width, H / bg.height)
	bg = bg.resize((int(bg.width * s), int(bg.height * s)), Image.BILINEAR)
	paste_clip(canvas, bg, int((W - bg.width) / 2), int((H - bg.height) / 2))
	gb = find(win["children"], "GageBoard")
	gx, gy = int(gb["x"]), int(gb["y"])
	ani = gb["children"][0]
	canvas.alpha_composite(load(ani["images"][5]), (gx + int(ani["x"]), gy + int(ani["y"])))
	empty = find(gb["children"], "BackGage") if False else gb["children"][1]
	full = gb["children"][2]
	ge = load(empty["image"])
	canvas.alpha_composite(ge, (gx + int(empty["x"]), gy + int(empty["y"])))
	gf = load(full["image"])
	gf = gf.crop((0, 0, int(gf.width * pct), gf.height))
	canvas.alpha_composite(gf, (gx + int(full["x"]), gy + int(full["y"])))
	try:
		head = find(gb["children"], "GageHead")  # [C-DESIGN-h]: Position wie introloading.__SetGage
	except Exception:
		head = None
	if head:
		paste_clip(canvas, load(head["image"]), gx + 70 + int(336 * pct) - 15, gy + int(head["y"]))
	d = ImageDraw.Draw(canvas)
	d.text((8, H - 18), "SIMULATION Ladebildschirm %d (%dx%d, %d %%) - kein echter Client" % (idx, W, H, pct * 100), fill=(255, 255, 0, 255), font=FONT)
	out = "%s/loading%d_%dx%d.png" % (OUT, idx, W, H)
	canvas.convert("RGB").save(out)
	print(out)


# ================================================================ Phase 2: allgemeiner uiscript-Nachbau
PRE = {"b": "7922dc45", "c": "b9e8c603", "d": "606b9f77", "e": "a6063827", "f": "700b5534", "g": "d039575c"}  # cl-Stand vor [C-DESIGN-b] (Vorher-Bilder)
FONT_S = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
FONT_B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 11)


def src_at(rel, rev):
	"""Quelltext einer Datei unter assets/ (aktuell oder git-Revision)."""
	if rev:
		return subprocess.run(["git", "-C", CL, "show", "%s:assets/%s" % (rev, rel)], capture_output=True, text=True).stdout
	return open(os.path.join(A, rel), encoding="utf-8", errors="replace").read()


def gen_color(r, g, b, a=1.0):
	"""wie CGraphicBase::GetColor: (BYTE)(255*f) - abgeschnitten."""
	return tuple(int(255.0 * v) for v in (r, g, b, a))


def hexcolor(rgb, alpha=1.0):
	return gen_color((((rgb >> 16) & 255) + 0.5) / 255.0, (((rgb >> 8) & 255) + 0.5) / 255.0, ((rgb & 255) + 0.5) / 255.0, alpha)


def py_colors(source):
	"""NAME = grp.GenerateColor(...)/ui.HexColor(...)/HexColor(...)/0xAARRGGBB/ANDERER_NAME -> RGBA."""
	out = {}
	for m in re.finditer(r"^\s*(\w+)\s*=\s*(.+?)\s*(?:#.*)?$", source, re.M):
		name, val = m.group(1), m.group(2)
		g = re.match(r"grp\.GenerateColor\(([^)]*)\)", val)
		h = re.match(r"(?:ui\.)?HexColor\((0x[0-9a-fA-F]+)(?:,\s*([\d.]+))?\)", val)
		if g:
			out[name] = gen_color(*[float(x) for x in g.group(1).split(",")])
		elif h:
			out[name] = hexcolor(int(h.group(1), 16), float(h.group(2) or 1.0))
		elif re.match(r"0x[0-9a-fA-F]{8}$", val):
			v = int(val, 16)
			out[name] = ((v >> 16) & 255, (v >> 8) & 255, v & 255, (v >> 24) & 255)
		elif val in out:
			out[name] = out[val]
	return out


def comp(canvas, im, x, y):
	"""alpha_composite mit Beschneiden an allen Raendern."""
	x, y = int(x), int(y)
	if x >= canvas.width or y >= canvas.height or x + im.width <= 0 or y + im.height <= 0:
		return
	cx0, cy0 = max(0, -x), max(0, -y)
	crop = im.crop((cx0, cy0, min(im.width, canvas.width - x), min(im.height, canvas.height - y)))
	canvas.alpha_composite(crop, (max(0, x), max(0, y)))


def tiled(im, w, h):
	"""ExpandedImageBox.SetRenderingRect > 0: Textur wird wiederholt (Wrap)."""
	w, h = max(0, int(w)), max(0, int(h))
	t = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
	for yy in range(0, h, im.height):
		for xx in range(0, w, im.width):
			t.paste(im, (xx, yy))
	return t.crop((0, 0, max(1, w), max(1, h)))


def fill(canvas, x, y, w, h, rgba):
	if w > 0 and h > 0:
		comp(canvas, Image.new("RGBA", (int(w), int(h)), tuple(rgba)), x, y)


class Sim:
	"""Zeichnet uiscript-Fenster wie root/ui.py (Board, ThinBoard, TitleBar, HorizontalBar, Gauge, Slots ...)."""

	def __init__(self, rev=None, rtl=False):
		self.rev = rev
		self.rtl = rtl
		ui_src = src_at("root/ui.py", rev)
		self.uicol = py_colors(ui_src)
		m = re.search(r"BOARD_COLOR = grp\.GenerateColor\(([^)]*)\)", ui_src)
		self.thin_color = gen_color(*[float(v) for v in m.group(1).split(",")])
		self.slot3d = (self.uicol.get("SLOT3D_DARK_COLOR", gen_color(0.2, 0.2, 0.2)), self.uicol.get("SLOT3D_LIGHT_COLOR", gen_color(0.7, 0.7, 0.7)), self.uicol.get("SLOT3D_FILL_COLOR", gen_color(0, 0, 0)))
		# [C-DESIGN-f] Titelschrift wie ui.GetTitleFontName(): UI_TITLE_FONT aus de/locale_game.txt, Datei fonts/<name>.ttf
		self.title_font, self.title_rgb = FONT_S, (218, 218, 218)
		m = re.search(r"^UI_TITLE_FONT\t([^\r\n]+)", src_at("locale/locale/de/locale_game.txt", rev), re.M)
		if m and "TITLE_TEXT_RGB" in ui_src:
			face, _, size = m.group(1).partition(":")
			fpath = os.path.join(CL, "fonts", face.strip().lower() + ".ttf")
			if rev:
				data = subprocess.run(["git", "-C", CL, "show", "%s:fonts/%s.ttf" % (rev, face.strip().lower())], capture_output=True).stdout
				fpath = "/tmp/sw2_title_font_%s.ttf" % rev
				open(fpath, "wb").write(data)
			if os.path.exists(fpath) and os.path.getsize(fpath) > 0:
				self.title_font = ImageFont.truetype(fpath, int(size or 12))
			self.title_rgb = (244, 242, 238)

	def img(self, path):
		return load(path, self.rev)

	# --- Basisklassen aus ui.py
	def board(self, c, x, y, w, h):
		P = "d:/ymir work/ui/pattern/board_"
		w, h = max(64, w), max(64, h)
		comp(c, tiled(self.img(P + "base.tga"), w - 64, h - 64), x + 32, y + 32)
		comp(c, tiled(self.img(P + "line_top.tga"), w - 64, 32), x + 32, y)
		comp(c, tiled(self.img(P + "line_bottom.tga"), w - 64, 32), x + 32, y + h - 32)
		comp(c, tiled(self.img(P + "line_left.tga"), 32, h - 64), x, y + 32)
		comp(c, tiled(self.img(P + "line_right.tga"), 32, h - 64), x + w - 32, y + 32)
		comp(c, self.img(P + "corner_lefttop.tga"), x, y)
		comp(c, self.img(P + "corner_righttop.tga"), x + w - 32, y)
		comp(c, self.img(P + "corner_leftbottom.tga"), x, y + h - 32)
		comp(c, self.img(P + "corner_rightbottom.tga"), x + w - 32, y + h - 32)

	def thinboard(self, c, x, y, w, h):
		P = "d:/ymir work/ui/pattern/thinboard_"
		w, h = max(32, w), max(32, h)
		fill(c, x + 16, y + 16, w - 32, h - 32, self.thin_color)
		comp(c, tiled(self.img(P + "line_top.tga"), w - 32, 16), x + 16, y)
		comp(c, tiled(self.img(P + "line_bottom.tga"), w - 32, 16), x + 16, y + h - 16)
		comp(c, tiled(self.img(P + "line_left.tga"), 16, h - 32), x, y + 16)
		comp(c, tiled(self.img(P + "line_right.tga"), 16, h - 32), x + w - 16, y + 16)
		comp(c, self.img(P + "corner_lefttop.tga"), x, y)
		comp(c, self.img(P + "corner_righttop.tga"), x + w - 16, y)
		comp(c, self.img(P + "corner_leftbottom.tga"), x, y + h - 16)
		comp(c, self.img(P + "corner_rightbottom.tga"), x + w - 16, y + h - 16)

	def titlebar(self, c, x, y, w):
		w = max(64, w)
		P = "locale/ae/ui/pattern/titlebar_" if self.rtl else "d:/ymir work/ui/pattern/titlebar_"
		comp(c, self.img(P + "left.tga"), x, y)
		comp(c, tiled(self.img(P + "center.tga"), w - 64, 32), x + 32, y)
		comp(c, self.img(P + "right.tga"), x + w - 32, y)
		btn = self.img("d:/ymir work/ui/public/close_button_01.sub")
		comp(c, btn, x + 3 if self.rtl else x + w - btn.width - 3, y + 3)

	def hbar(self, c, x, y, w):
		w = max(96, w)
		P = "d:/ymir work/ui/pattern/horizontalbar_"
		comp(c, self.img(P + "left.tga"), x, y)
		comp(c, tiled(self.img(P + "center.tga"), w - 64, 32), x + 32, y)
		comp(c, self.img(P + "right.tga"), x + w - 32, y)

	def gauge(self, c, x, y, w, color, pct=0.7):
		P = "d:/ymir work/ui/pattern/gauge_"
		comp(c, self.img(P + "slot_left.tga"), x, y)
		comp(c, tiled(self.img(P + "slot_center.tga"), w - 32, 8), x + 16, y)
		comp(c, self.img(P + "slot_right.tga"), x + w - 16, y)
		gw = int((w - 24) * pct)
		if gw > 0:
			comp(c, tiled(self.img(P + color + ".tga"), gw, 8), x + 12, y)

	def bar3d(self, c, x, y, w, h):
		d = ImageDraw.Draw(c)
		dark, light, center = self.slot3d
		fill(c, x, y, w, h, center)
		d.line((x, y, x + w, y), fill=tuple(dark))
		d.line((x, y, x, y + h), fill=tuple(dark))
		d.line((x, y + h, x + w, y + h), fill=tuple(light))
		d.line((x + w, y, x + w, y + h), fill=tuple(light))

	def scrollbar(self, c, x, y, h, kind="scrollbar"):
		pre = {"scrollbar": "scrollbar_", "thin_scrollbar": "scrollbar_thin_"}.get(kind, "scrollbar_")
		up = self.img("d:/ymir work/ui/public/%sup_button_01.sub" % pre)
		dn = self.img("d:/ymir work/ui/public/%sdown_button_01.sub" % pre)
		if kind == "scrollbar":
			self.bar3d(c, x, y + 17, 15, h - 17 * 2 - 2)
			P = "d:/ymir work/ui/pattern/scrollbar_"
			th = 40
			comp(c, self.img(P + "top.tga"), x + 3, y + 17 + 3)
			comp(c, tiled(self.img(P + "middle.tga"), 16, th - 8), x + 3, y + 17 + 7)
			comp(c, self.img(P + "bottom.tga"), x + 3, y + 17 + 3 + th - 4)
		else:
			comp(c, self.img("d:/ymir work/ui/public/scrollbar_thin_middle_button_01.sub"), x, y + up.height + 2)
		comp(c, up, x, y)
		comp(c, dn, x, y + h - dn.height)

	def text(self, c, x, y, s, rgb, font=FONT_S, outline=False):
		d = ImageDraw.Draw(c)
		if outline:
			for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
				d.text((x + ox, y + oy), s, fill=(0, 0, 0, 255), font=font)
		d.text((x, y), s, fill=tuple(rgb[:3]) + (255,), font=font)

	# --- uiscript-Baum
	def size_of(self, e):
		t = e.get("type", "window")
		if t in ("image", "expanded_image", "ani_image"):
			path = e.get("image") or (e.get("images") or [None])[0]
			try:
				im = self.img(path)
				return im.width, im.height
			except Exception:
				return 0, 0
		if t in ("button", "radio_button", "toggle_button", "drag_button"):
			try:
				im = self.img(e["default_image"])
				return im.width, im.height
			except Exception:
				return int(e.get("width", 0)), int(e.get("height", 0))
		if t == "titlebar":
			return max(64, int(e.get("width", 0))), 23
		if t == "horizontalbar":
			return max(96, int(e.get("width", 0))), 17
		if t == "text":
			return 0, 0
		return int(e.get("width", 0)), int(e.get("height", 0))

	def place(self, e, px, py, pw, ph):
		w, h = self.size_of(e)
		x, y = int(e.get("x", 0)), int(e.get("y", 0))
		if e.get("all_align") and e.get("type") != "text":
			return px + (pw - w) // 2 + x, py + (ph - h) // 2 + y, w, h
		ha, va = e.get("horizontal_align"), e.get("vertical_align")
		ax = px + (pw - w) // 2 + x if ha == "center" else (px + pw - x if ha == "right" else px + x)
		ay = py + (ph - h) // 2 + y if va == "center" else (py + ph - y if va == "bottom" else py + y)
		return ax, ay, w, h

	def draw(self, c, e, px, py, pw, ph, hide=(), texts=None, ptype=None):
		if e.get("name") in hide:
			return
		t = e.get("type", "window")
		x, y, w, h = self.place(e, px, py, pw, ph)
		texts = texts or {}
		if t == "board":
			self.board(c, x, y, w, h)
		elif t == "board_with_titlebar":
			self.board(c, x, y, w, h)
			self.titlebar(c, x + 8, y + 7, w - 15)
			if e.get("title"):
				self.text_center(c, x + 8, y + 7 + 4 - 1, w - 15, e["title"], self.title_rgb, self.title_font)
		elif t == "thinboard":
			self.thinboard(c, x, y, w, h)
		elif t == "titlebar":
			self.titlebar(c, x, y, w)
		elif t == "horizontalbar":
			self.hbar(c, x, y, w)
		elif t == "gauge":
			self.gauge(c, x, y, w, e.get("color", "red"))
		elif t in ("slotbar",):
			self.bar3d(c, x, y, w, h)
		elif t in ("scrollbar", "thin_scrollbar", "small_thin_scrollbar"):
			self.scrollbar(c, x, y, int(e.get("size", h or 100)), t)
		elif t in ("image", "expanded_image", "ani_image"):
			path = e.get("image") or e["images"][0]
			im = self.img(path)
			if "rect" in e:
				l_, t_, r_, b_ = (float(v) for v in e["rect"])
				im = tiled(im, im.width * (1 + r_ + l_), im.height * (1 + b_ + t_))
			if "x_scale" in e:
				im = im.resize((max(1, int(im.width * float(e["x_scale"]))), max(1, int(im.height * float(e["y_scale"])))), Image.BILINEAR)
			comp(c, im, x, y)
		elif t in ("button", "radio_button", "toggle_button", "drag_button"):
			if "default_image" not in e:
				for ch in e.get("children", ()):
					self.draw(c, ch, x, y, w, h, hide, texts, t)
				return
			im = self.img(e["default_image"])
			comp(c, im, x, y)
			if e.get("text"):
				col = e.get("text_color")
				rgb = (col >> 16 & 255, col >> 8 & 255, col & 255) if isinstance(col, int) else (255, 255, 255)
				self.text_center(c, x, y + (im.height - 12) // 2 - 1, im.width, e["text"], rgb)
		elif t == "grid_table":
			if e.get("image"):
				im = self.img(e["image"])
				for j in range(int(e["y_count"])):
					for i in range(int(e["x_count"])):
						comp(c, im, x + i * int(e["x_step"]) + i * int(e.get("x_blank", 0)), y + j * int(e["y_step"]) + j * int(e.get("y_blank", 0)))
		elif t == "slot":
			if e.get("image"):
				im = self.img(e["image"])
				for sl in e["slot"]:
					comp(c, im, x + int(sl["x"]), y + int(sl["y"]))
		elif t == "bar":
			col = e.get("color", 0)
			fill(c, x, y, w, h, ((col >> 16) & 255, (col >> 8) & 255, col & 255, (col >> 24) & 255 or 255))
		elif t == "line":
			col = e.get("color", 0xffffffff)
			ImageDraw.Draw(c).line((x, y, x + w, y + h), fill=((col >> 16) & 255, (col >> 8) & 255, col & 255, 255))
		elif t == "text":
			s = texts.get(e.get("name"), e.get("text", ""))
			if s:
				in_title = ptype == "titlebar" and "fontsize" not in e and "fontname" not in e
				rgb = (int(e["r"] * 255), int(e["g"] * 255), int(e["b"] * 255)) if "r" in e else (self.title_rgb if in_title else (218, 218, 218))
				font = FONT_L if e.get("fontsize") == "LARGE" else (self.title_font if in_title else FONT_S)
				d = ImageDraw.Draw(c)
				bb = d.textbbox((0, 0), s, font=font)
				tw = bb[2] - bb[0]
				tx, ty = x, y
				if e.get("all_align"):
					tx, ty = px + (pw - tw) // 2 + int(e.get("x", 0)), py + (ph - 12) // 2 + int(e.get("y", 0))
				elif e.get("text_horizontal_align") == "center":
					tx = x - tw // 2
				elif e.get("text_horizontal_align") == "right":
					tx = x - tw
				if e.get("text_vertical_align") == "center":
					ty = y - 6
				self.text(c, tx, ty, s, rgb, font, outline=bool(e.get("outline")))
		for ch in e.get("children", ()):
			self.draw(c, ch, x, y, w, h, hide, texts, t)

	def text_center(self, c, x, y, w, s, rgb, font=FONT_S):
		d = ImageDraw.Draw(c)
		bb = d.textbbox((0, 0), s, font=font)
		self.text(c, x + (w - (bb[2] - bb[0])) // 2, y, s, rgb, font)

	def window(self, c, win, W, H, x=None, y=None, hide=(), texts=None):
		w, h = int(win.get("width", 0)), int(win.get("height", 0))
		wx = int(win["x"]) if x is None else x
		wy = int(win["y"]) if y is None else y
		for ch in win.get("children", ()):
			self.draw(c, ch, wx, wy, w, h, hide, texts)
		return wx, wy, w, h


class _Zero(int):
	def __call__(self, *a, **k):
		return _Zero(0)

	def __getattr__(self, name):
		return _Zero(0)


def load_ui_script(rel, W, H, rev=None, locale_dir="de"):
	"""uiscript ausfuehren wie PythonScriptLoader (SCREEN_WIDTH/HEIGHT, uiScriptLocale/localeInfo -> de-Texte)."""
	class Loc(types.ModuleType):
		def __getattr__(self, name):
			if name.endswith("_PATH"):
				sub = {"LOCALE_UISCRIPT_PATH": "", "WINDOWS_PATH": "windows/", "SELECT_PATH": "select/", "EMPIRE_PATH": "empire/",
				       "LOGIN_PATH": "login/", "GUILD_PATH": "guild/", "MAPNAME_PATH": "mapname/"}.get(name, "")
				return "locale/%s/ui/%s" % (locale_dir, sub)
			return DE.get(name, name)

	class Mod(types.ModuleType):
		def __getattr__(self, name):
			return _Zero(0)
	for m in ("uiScriptLocale", "localeInfo"):
		sys.modules[m] = Loc(m)
	for m in ("app", "item", "player", "grp", "chr", "constInfo", "net", "wndMgr", "skill"):
		sys.modules[m] = Mod(m)
	g = {"SCREEN_WIDTH": W, "SCREEN_HEIGHT": H}
	exec(compile(src_at(rel, rev), rel, "exec"), g)
	return g["window"]


def world_bg(W, H, seed=5):
	"""Neutraler Platzhalter fuer die 3D-Spielwelt (gedaempftes Gruen/Braun), damit Transparenz sichtbar wird."""
	import numpy as np
	rng = np.random.default_rng(seed)
	small = rng.random((9, 16, 3)).astype("float32")
	im = Image.fromarray((small * 255).astype("uint8"), "RGB").resize((W, H), Image.BICUBIC)
	a = np.asarray(im).astype("float32") / 255.0
	base = np.array((70, 86, 58), "float32")
	out = base * (0.6 + 0.6 * a)
	yy = np.linspace(0, 1, H, dtype="float32")[:, None, None]
	out = out * (0.75 + 0.35 * yy) + np.array((40, 50, 70), "float32") * (1 - yy) * 0.4
	return Image.fromarray(out.clip(0, 255).astype("uint8"), "RGB").convert("RGBA")


def tooltip_sim(c, x, y, rev, sim):
	"""Nachbau ItemToolTip (uitooltip.py): ThinBoard 190 breit, Zeilen 17 px, Farben aus der Datei (rev)."""
	col = py_colors(src_at("root/uitooltip.py", rev))
	line_cols = re.findall(r"horizontalLine\.SetColor\((.*)\)\s*$", src_at("root/uitooltip.py", rev), re.M)
	def lc(v):
		h = re.match(r"ui\.HexColor\((0x[0-9a-fA-F]+)\)", v)
		if h:
			return hexcolor(int(h.group(1), 16))
		n = int(v, 16)
		return ((n >> 16) & 255, (n >> 8) & 255, n & 255, 255)
	rows = [("Halbmondschwert +9", "TITLE_COLOR"), ("space", 5), ("Ab Stufe: 75", "NORMAL_COLOR"),
	        ("Angriffswert 197 - 231", "NORMAL_COLOR"), ("Magischer Angriffswert 75 - 95", "NORMAL_COLOR"),
	        ("Angriffsgeschwindigkeit +10%", "POSITIVE_COLOR"), ("line", 0),
	        ("Zaubergeschwindigkeit +20%", "POSITIVE_COLOR"), ("Kritischer Treffer +10%", "POSITIVE_COLOR"),
	        ("Durchbohrender Treffer +10%", "POSITIVE_COLOR"), ("Stark gegen Teufel +20%", "SPECIAL_POSITIVE_COLOR"),
	        ("space", 5), ("Freier Steinplatz", "CONDITION_COLOR"), ("Krieger, Sura", "NORMAL_COLOR"),
	        ("Ninja, Schamane: nicht tragbar", "NEGATIVE_COLOR"), ("space", 5), ("Verkaufspreis: 120.000 Yang", "PRICE_COLOR")]
	hgt = 12
	layout = []
	for r in rows:
		if r[0] == "space":
			hgt += r[1]
		elif r[0] == "line":
			layout.append(("line", hgt))
			hgt += 11
		else:
			layout.append((r, hgt))
			hgt += 17
	W = 190
	sim.thinboard(c, x, y, W, 10 + hgt)
	d = ImageDraw.Draw(c)
	for item_, yy in layout:
		if item_ == "line":
			for i, v in enumerate(line_cols[:2]):
				d.line((x + (W - 150) // 2, y + yy + 3 + i, x + (W - 150) // 2 + 150, y + yy + 3 + i), fill=lc(v))
			continue
		s, cname = item_
		rgb = col.get(cname, (255, 255, 255, 255))
		bb = d.textbbox((0, 0), s, font=FONT_S)
		sim.text(c, x + (W - (bb[2] - bb[0])) // 2, y + yy, s, rgb, outline=True)
	return W, 10 + hgt


def mark(c, label, top=False):
	d = ImageDraw.Draw(c)
	y0 = 0 if top else c.height - 22
	d.rectangle((0, y0, c.width, y0 + 22), fill=(0, 0, 0, 200))
	d.text((8, y0 + 4), label, fill=(255, 255, 0, 255), font=FONT)


def scene_b(tag, rev, W=1280, H=720):
	"""Inventar + Charakterfenster + Item-Tooltip + Bildlauf/Leisten auf Spielwelt-Platzhalter."""
	c = world_bg(W, H)
	sim = Sim(rev)
	inv = load_ui_script("uiscript/uiscript/inventorywindow.py", W, H, rev)
	sim.window(c, inv, W, H)
	chw = load_ui_script("uiscript/uiscript/characterwindow.py", W, H, rev)
	sim.window(c, chw, W, H, hide=("Skill_TitleBar", "Emoticon_TitleBar", "Quest_TitleBar", "Skill_Page", "Emoticon_Page", "Quest_Page"),
	           texts={"Character_Name": "Drachenherz", "Guild_Name": "Himmelsglut", "Level_Value": "118", "Exp_Value": "721126064", "RestExp_Value": "1768873936"})
	tooltip_sim(c, W - 176 - 200, H - 37 - 565 + 120, rev, sim)
	# Fenster mit Titel (BoardWithTitleBar) + Gauge + Eingabefeld + Bildlauf (ui.py-Klassen direkt)
	bx, by = 330, 40
	sim.board(c, bx, by, 300, 210)
	sim.titlebar(c, bx + 8, by + 7, 300 - 15)
	sim.text_center(c, bx + 8, by + 10, 285, "Optionen (BoardWithTitleBar)", sim.title_rgb, sim.title_font)
	sim.hbar(c, bx + 12, by + 38, 260)
	sim.text(c, bx + 20, by + 40, "HorizontalBar", (255, 255, 255))
	for i, colr in enumerate(("red", "pink", "purple", "blue")):
		sim.gauge(c, bx + 20, by + 70 + i * 16, 200, colr, 0.35 + 0.15 * i)
		sim.text(c, bx + 228, by + 66 + i * 16, colr, (218, 218, 218))
	sim.bar3d(c, bx + 20, by + 140, 180, 18)
	sim.text(c, bx + 25, by + 142, "SlotBar (Eingabe)", (228, 221, 210))
	sim.scrollbar(c, bx + 270, by + 36, 160)
	sim.thinboard(c, bx, by + 230, 300, 60)
	sim.text(c, bx + 16, by + 252, "ThinBoard (Dialog, Sprachleiste, Tooltip)", (218, 214, 208))
	mark(c, "SIMULATION %s [C-DESIGN-b] %dx%d - Pillow-Nachbau aus uiscript + root/ui.py, Spielwelt = Platzhalter, kein echter Client" % (tag, W, H))
	out = "%s/b_fenster_%s_%dx%d.png" % (OUT, tag, W, H)
	c.convert("RGB").save(out)
	print(out)


def scene_b_rtl(rev, tag):
	W, H = 420, 120
	c = world_bg(W, H)
	for i, rtl in enumerate((False, True)):
		sim = Sim(rev, rtl)
		sim.board(c, 10 + i * 205, 10, 195, 100)
		sim.titlebar(c, 18 + i * 205, 17, 180)
		sim.text_center(c, 18 + i * 205, 20, 180, "LTR" if not rtl else "RTL (ae)", (255, 255, 255))
	mark(c, "SIMULATION %s TitleBar LTR/RTL" % tag)
	out = "%s/b_titlebar_rtl_%s.png" % (OUT, tag)
	c.convert("RGB").save(out)
	print(out)


def zoom(src, box, factor, out):
	im = Image.open(src).crop(box)
	im.resize((im.width * factor, im.height * factor), Image.NEAREST).save(out)
	print(out)


def main_login_loading():
	for (W, H) in ((1920, 1080), (1280, 720)):
		render_login(W, H, "server")
		render_login(W, H, "login")


def run_b():
	scene_b("vorher", PRE["b"])
	scene_b("neu", None)
	scene_b("neu", None, 1920, 1080)
	scene_b_rtl(None, "neu")
	zoom("%s/b_fenster_neu_1280x720.png" % OUT, (330, 30, 650, 330), 3, "%s/b_fenster_neu_zoom.png" % OUT)


def scene_c(tag, rev, W=1280, H=720):
	"""Knoepfe/Slots aus public.dds: Optionen, Systemmenue, Frage-Dialog, Inventar, Zustandstafel der Knoepfe."""
	c = world_bg(W, H, 7)
	sim = Sim(rev)
	opt = load_ui_script("uiscript/uiscript/gameoptiondialog.py", W, H, rev)
	sim.window(c, opt, W, H, x=20, y=20)
	sysd = load_ui_script("uiscript/uiscript/systemdialog.py", W, H, rev)
	sim.window(c, sysd, W, H, x=340, y=20)
	q = load_ui_script("uiscript/uiscript/questiondialog.py", W, H, rev)
	sim.window(c, q, W, H, x=340, y=330, texts={"message": "Gegenstand wirklich verkaufen?"})
	inv = load_ui_script("uiscript/uiscript/inventorywindow.py", W, H, rev)
	sim.window(c, inv, W, H)
	# Zustandstafel: normal / ueber / gedrueckt fuer jede Knopfgroesse
	x0, y0 = 580, 40
	sim.thinboard(c, x0 - 14, y0 - 14, 440, 400)
	rows = ["xlarge_button", "large_button", "middle_button", "small_button", "xsmall_button", "small_thin_button", "xlarge_thin_button",
	        "big_button", "close_button", "minimize_button", "scrollbar_up_button", "scrollbar_down_button", "scrollbar_thin_up_button", "scrollbar_small_thin_up_button"]
	y = y0
	for r in rows:
		x = x0
		hmax = 0
		for st in (1, 2, 3):
			im = sim.img("d:/ymir work/ui/public/%s_0%d.sub" % (r, st))
			comp(c, im, x, y)
			if r.endswith(("xlarge_button", "large_button", "middle_button", "small_button", "xsmall_button", "thin_button")) and "scrollbar" not in r:
				sim.text_center(c, x, y + (im.height - 12) // 2 - 1, im.width, ("Normal", "Ueber", "Gedr.")[st - 1], (255, 255, 255))
			x += im.width + 8
			hmax = max(hmax, im.height)
		sim.text(c, x + 6, y + (hmax - 12) // 2, r, (163, 154, 140))
		y += hmax + 4
	x = x0
	for n in ("slot_base", "slot_cover_button_01", "slot_cover_button_02", "slot_cover_button_03", "slot_cover_button_04", "slot_toggle", "check_image", "parameter_slot_01"):
		if n.startswith("slot_cover"):
			comp(c, sim.img("d:/ymir work/ui/public/slot_base.sub"), x, y)
		im = sim.img("d:/ymir work/ui/public/%s.sub" % n)
		comp(c, im, x, y)
		x += im.width + 8
	mark(c, "SIMULATION %s [C-DESIGN-c] %dx%d - Knoepfe/Slots aus public.dds, Pillow-Nachbau, kein echter Client" % (tag, W, H))
	out = "%s/c_knoepfe_%s_%dx%d.png" % (OUT, tag, W, H)
	c.convert("RGB").save(out)
	print(out)


def run_c():
	scene_c("vorher", PRE["c"])
	scene_c("neu", None)
	zoom("%s/c_knoepfe_neu_1280x720.png" % OUT, (560, 20, 1010, 440), 2, "%s/c_knoepfe_neu_zoom.png" % OUT)


def figure_placeholder(c, W, H):
	"""Platzhalter fuer die 3D-Figur: Mitte des Viewports x 270..W (introselect.CharacterRenderer), Hoehe geschaetzt."""
	cx = (W + 270) // 2
	h = int(H * 0.42)
	top = int(H * 0.80) - h
	d = ImageDraw.Draw(c)
	d.ellipse((cx - h * 0.09, top, cx + h * 0.09, top + h * 0.17), outline=(255, 255, 0, 160), width=2)
	d.rectangle((cx - h * 0.14, top + h * 0.19, cx + h * 0.14, top + h * 0.62), outline=(255, 255, 0, 160), width=2)
	d.rectangle((cx - h * 0.11, top + h * 0.62, cx + h * 0.11, top + h), outline=(255, 255, 0, 160), width=2)
	d.text((cx - 60, top + h + 6), "3D-Figur (Lage geschaetzt)", fill=(255, 255, 0, 200), font=FONT)


def scene_select(tag, rev, W, H, create=False):
	c = Image.new("RGBA", (W, H), (0, 0, 0, 255))
	sim = Sim(rev)
	if create:
		win = load_ui_script("uiscript/uiscript/createcharacterwindow.py", W, H, rev)
		hide = ("name_assassin", "name_sura", "name_shaman", "hth_button", "int_button", "str_button", "dex_button")
		texts = {"character_name_value": "", "hth_value": "6", "int_value": "3", "str_value": "6", "dex_value": "3"}
	else:
		win = load_ui_script("uiscript/uiscript/selectcharacterwindow.py", W, H, rev)
		hide = ("name_assassin", "name_sura", "name_shaman", "EmpireFlag_B", "EmpireFlag_C", "create_button")
		texts = {"EmpireName": "Shinsoo", "GuildName": "Himmelsglut", "character_name_value": "Drachenherz", "character_level_value": "118",
		         "character_play_time_value": "1260", "character_hth_value": "70", "character_int_value": "20", "character_str_value": "90", "character_dex_value": "50"}
	sim.window(c, win, W, H, hide=hide, texts=texts)
	figure_placeholder(c, W, H)
	what = "Erstellung" if create else "Charakterwahl"
	mark(c, "SIMULATION %s [C-DESIGN-d] %s %dx%d - uiscript + echte Bilder, 3D-Figur nur Platzhalter, kein echter Client" % (tag, what, W, H))
	out = "%s/d_%s_%s_%dx%d.png" % (OUT, "erstellung" if create else "charakterwahl", tag, W, H)
	c.convert("RGB").save(out)
	print(out)


def scene_empire(tag, rev, W, H):
	c = Image.new("RGBA", (W, H), (0, 0, 0, 255))
	sim = Sim(rev)
	win = load_ui_script("uiscript/uiscript/selectempirewindow.py", W, H, rev)
	sim.window(c, win, W, H, hide=("EmpireArea_B", "EmpireArea_C", "EmpireAreaFlag_B", "EmpireAreaFlag_C", "EmpireFlag_B", "EmpireFlag_C"))
	mark(c, "SIMULATION %s [C-DESIGN-d] Reichswahl %dx%d (Shinsoo gewaehlt) - kein echter Client" % (tag, W, H))
	out = "%s/d_reichswahl_%s_%dx%d.png" % (OUT, tag, W, H)
	c.convert("RGB").save(out)
	print(out)


def run_d():
	scene_select("vorher", PRE["d"], 1920, 1080)
	for (W, H) in ((1920, 1080), (1280, 720), (1024, 768), (2560, 1080)):
		scene_select("neu", None, W, H)
	scene_select("neu", None, 1280, 720, create=True)
	scene_empire("vorher", PRE["d"], 1920, 1080)
	scene_empire("neu", None, 1920, 1080)
	scene_empire("neu", None, 1280, 720)


def scene_e(tag, rev, W=1280, H=720):
	"""Taskleiste (uiscript/taskbar.py), Chat-Ziehleiste und Chat-Hintergrund (uichat.py), Chatprotokoll-Kopf."""
	c = world_bg(W, H, 9)
	sim = Sim(rev)
	# Chat (Bearbeitungsmodus): Hintergrund-Balken in BOARD_MIDDLE_COLOR, Ziehleiste darueber
	chatcol = py_colors(src_at("root/uichat.py", rev)).get("BOARD_MIDDLE_COLOR", (0, 0, 0, 127))
	cx, cy, cw = 10, H - 37 - 25 - 150, 600
	fill(c, cx, cy + 22, cw, 150, chatcol)
	for i, (s_, col) in enumerate((("[Krieger] Drachenherz: Wer kommt mit in den Turm?", (255, 255, 255)), ("Du hast 1.200 Yang erhalten.", (255, 230, 186)),
	                               ("[Gruppe] Mondklinge: bin gleich da", (84, 230, 255)), ("Wochenend-Event: Doppelter Drop - Feldbosse", (255, 200, 120)))):
		sim.text(c, cx + 10, cy + 40 + i * 18, s_, col, outline=True)
	P = "d:/ymir work/ui/pattern/chat_bar_"
	comp(c, sim.img(P + "left.tga"), cx, cy)
	comp(c, tiled(sim.img(P + "middle.tga"), cw - 128, 32), cx + 64, cy)
	comp(c, sim.img(P + "right.tga"), cx + cw - 64, cy)
	# Chatprotokoll-Kopf (LTR, 45 px)
	lx, ly, lw = 660, 40, 420
	sim.board(c, lx, ly, lw, 220)
	P = "d:/ymir work/ui/pattern/chatlogwindow_titlebar_"
	comp(c, sim.img(P + "left.tga"), lx, ly)
	comp(c, tiled(sim.img(P + "middle.tga"), lw - 64, 64), lx + 32, ly)
	comp(c, sim.img(P + "right.tga"), lx + lw - 32, ly)
	btn = sim.img("d:/ymir work/ui/public/close_button_01.sub")
	comp(c, btn, lx + lw - 32 + 13, ly + 6)
	sim.text(c, lx + 20, ly + 6, "Chatprotokoll", (255, 255, 255))
	tb = load_ui_script("uiscript/uiscript/taskbar.py", W, H, rev)
	sim.window(c, tb, W, H, hide=("RampageGauge2",))
	mark(c, "SIMULATION %s [C-DESIGN-e] Taskleiste/Chat/HUD %dx%d - Pillow-Nachbau, kein echter Client" % (tag, W, H), top=True)
	out = "%s/e_hud_%s_%dx%d.png" % (OUT, tag, W, H)
	c.convert("RGB").save(out)
	print(out)


def run_e():
	scene_e("vorher", PRE["e"])
	scene_e("neu", None)
	scene_e("neu", None, 1920, 1080)
	zoom("%s/e_hud_neu_1280x720.png" % OUT, (0, 660, 640, 720), 2, "%s/e_hud_neu_zoom_links.png" % OUT)
	zoom("%s/e_hud_neu_1280x720.png" % OUT, (640, 660, 1280, 720), 2, "%s/e_hud_neu_zoom_rechts.png" % OUT)
	zoom("%s/e_hud_vorher_1280x720.png" % OUT, (0, 660, 640, 720), 2, "%s/e_hud_vorher_zoom_links.png" % OUT)
	zoom("%s/e_hud_vorher_1280x720.png" % OUT, (640, 660, 1280, 720), 2, "%s/e_hud_vorher_zoom_rechts.png" % OUT)


def run_f():
	scene_b("vorher_f", PRE["f"])
	scene_b("neu_f", None)
	scene_c("neu_f", None)
	zoom("%s/b_fenster_neu_f_1280x720.png" % OUT, (0, 150, 660, 360), 2, "%s/f_titel_zoom_neu.png" % OUT)
	zoom("%s/b_fenster_vorher_f_1280x720.png" % OUT, (0, 150, 660, 360), 2, "%s/f_titel_zoom_vorher.png" % OUT)


def run_g():
	scene_b("vorher_g", PRE["g"])
	scene_b("neu_g", None)
	zoom("%s/b_fenster_neu_g_1280x720.png" % OUT, (1100, 110, 1280, 400), 3, "%s/g_inventar_zoom_neu.png" % OUT)
	zoom("%s/b_fenster_vorher_g_1280x720.png" % OUT, (1100, 110, 1280, 400), 3, "%s/g_inventar_zoom_vorher.png" % OUT)
	zoom("%s/b_fenster_neu_g_1280x720.png" % OUT, (20, 160, 280, 530), 2, "%s/g_charakter_zoom_neu.png" % OUT)


PRE["h"] = "e1ed9251"  # cl-Stand vor [C-DESIGN-h]


def scene_taskbar(tag, rev, over=False, W=1280, H=720):
	"""Taskleiste links: Itemshop-Muenze (RampageGauge bzw. RampageGauge2 = Maus darueber)."""
	c = world_bg(W, H, 9)
	sim = Sim(rev)
	tb = load_ui_script("uiscript/uiscript/taskbar.py", W, H, rev)
	sim.window(c, tb, W, H, hide=("RampageGauge",) if over else ("RampageGauge2",))
	return c


def h_states(rev_old):
	"""Zustandstafel 4x: Titelleiste links, roter Knopf (ueber), Muenze normal (16 Bilder) / ueber (8), Ladebalken-Kopf."""
	sim_o, sim_n = Sim(rev_old), Sim(None)
	c = Image.new("RGBA", (520, 250), (24, 22, 20, 255))
	for row, sim in enumerate((sim_o, sim_n)):
		y = 8 + row * 30
		sim.titlebar(c, 8, y, 160)
		comp(c, sim.img("d:/ymir work/ui/intro/login/sw2_btn_red_02.tga"), 180, y)
		sim.text(c, 280, y + 4, ("vorher" if row == 0 else "neu"), (255, 255, 0))
	tb = src_at("uiscript/uiscript/taskbar.py", None)
	ani = re.findall(r'ROOT \+ "(mall/[^"]+)"', tb)
	normal = [a for a in ani if not a.startswith("mall/sw2_over")]
	overs = [a for a in ani if a.startswith("mall/sw2_over")]
	old_frames = re.findall(r'ROOT \+ "(mall/[^"]+)"', src_at("uiscript/uiscript/taskbar.py", rev_old))[:16]
	for i, a in enumerate(old_frames[::2]):
		comp(c, sim_o.img("d:/ymir work/ui/game/" + a), 8 + i * 44, 72)
	for i, a in enumerate(normal[::2]):
		comp(c, sim_n.img("d:/ymir work/ui/game/" + a), 8 + i * 44, 116)
	for i, a in enumerate(overs):
		comp(c, sim_n.img("d:/ymir work/ui/game/" + a), 8 + i * 44, 160)
	g = load("d:/ymir work/ui/intro/loading/sw2_gauge_full.tga").crop((0, 0, 200, 30))
	comp(c, load("d:/ymir work/ui/intro/loading/sw2_gauge_empty.tga").crop((0, 0, 260, 30)), 8, 206)
	comp(c, g, 8, 206)
	comp(c, load("d:/ymir work/ui/intro/loading/sw2_gauge_star.tga"), 8 + 200 - 15, 206 + 14 - 10)
	c = c.resize((c.width * 3, c.height * 3), Image.NEAREST)
	d = ImageDraw.Draw(c)
	for y, t in ((72, "Muenze vorher (jedes 2. Bild)"), (116, "Muenze neu, normal (jedes 2. Bild)"), (160, "Muenze neu, Maus darueber (8 Bilder)"), (206, "Ladebalken-Kopf (Stern)")):
		d.text((1075, y * 3 + 50), t, fill=(255, 255, 0, 255), font=FONT_L)
	mark(c, "SIMULATION [C-DESIGN-h] Zustaende 3x vergroessert - echte Bilddateien, kein echter Client")
	out = "%s/h_zustaende.png" % OUT
	c.convert("RGB").save(out)
	print(out)


def run_h():
	rev = PRE["h"]
	for tag, r in (("vorher", rev), ("neu", None)):
		c = world_bg(1280, 720)
		sim = Sim(r)
		bx, by = 330, 40
		sim.board(c, bx, by, 300, 120)
		sim.titlebar(c, bx + 8, by + 7, 300 - 15)
		sim.text_center(c, bx + 8, by + 10, 285, "Optionen", sim.title_rgb, sim.title_font)
		sim.board(c, bx + 320, by, 240, 120)
		sim.titlebar(c, bx + 328, by + 7, 240 - 15)
		sim.text_center(c, bx + 328, by + 10, 225, "Lager", sim.title_rgb, sim.title_font)
		mark(c, "SIMULATION %s [C-DESIGN-h] Titelleiste - kein echter Client" % tag)
		c.crop((320, 30, 900, 180)).resize((1160, 300), Image.NEAREST).convert("RGB").save("%s/h_titel_%s_zoom.png" % (OUT, tag))
		print("%s/h_titel_%s_zoom.png" % (OUT, tag))
		for over in (False, True):
			if tag == "vorher" and over:
				continue
			c = scene_taskbar(tag, r, over)
			z = c.crop((0, 720 - 60, 240, 720)).resize((960, 240), Image.NEAREST)
			mark(z, "SIMULATION %s%s Taskleiste links 4x - kein echter Client" % (tag, " (Maus darueber)" if over else ""), top=True)
			fn = "%s/h_taskbar_%s%s_zoom.png" % (OUT, tag, "_over" if over else "")
			z.convert("RGB").save(fn)
			print(fn)
		c = scene_taskbar(tag, r)
		mark(c, "SIMULATION %s [C-DESIGN-h] Taskleiste 1280x720 - kein echter Client" % tag, top=True)
		c.convert("RGB").save("%s/h_taskbar_%s_1280x720.png" % (OUT, tag))
	render_loading(1920, 1080, 0, 0.62)
	render_loading(1280, 720, 2, 0.35)
	render_login(1280, 720, "login")
	h_states(rev)


# ---------------------------------------------------------------- [F-15] Won (zweite Geldboerse)
PRE["won"] = "b917b858"  # cl-Stand vor [F-15]


def won_tooltip(c, x, y, rev, sim, price_text):
	"""Ausschnitt Item-Tooltip mit Kaufpreis (Farbe HIGH_PRICE_COLOR/PRICE_COLOR aus uitooltip.py)."""
	col = py_colors(src_at("root/uitooltip.py", rev))
	rows = [("Trank (rot, gross)", col.get("TITLE_COLOR", (255, 255, 255, 255))), ("Stellt 1500 TP wieder her.", col.get("NORMAL_COLOR", (218, 218, 218, 255))),
	        ("", None), (price_text, col.get("PRICE_COLOR", (240, 196, 106, 255)))]
	W = 210
	sim.thinboard(c, x, y, W, 12 + 17 * len(rows))
	d = ImageDraw.Draw(c)
	for i, (s_, rgb) in enumerate(rows):
		if not s_:
			continue
		bb = d.textbbox((0, 0), s_, font=FONT_S)
		sim.text(c, x + (W - (bb[2] - bb[0])) // 2, y + 8 + 17 * i, s_, rgb, outline=True)


def scene_won(tag, rev, W=1280, H=720):
	"""Inventar (Yang + Won), Handelsfenster (Yang + Won je Seite), Preisdialog Privatladen, Tooltip-Preis."""
	c = world_bg(W, H, 11)
	sim = Sim(rev)
	inv = load_ui_script("uiscript/uiscript/inventorywindow.py", W, H, rev)
	sim.window(c, inv, W, H, texts={"Money": "12.345.678 Yang", "Won": "1.234 Won"})
	ex = load_ui_script("uiscript/uiscript/exchangedialog.py", W, H, rev)
	sim.window(c, ex, W, H, x=40, y=40, texts={"TitleName": "Handel mit Drachenherz", "Owner_Money_Value": "5.000.000", "Owner_Won_Value": "10",
	                                           "Target_Money_Value": "0", "Target_Won_Value": "2"})
	if rev is None:
		pd = load_ui_script("uiscript/uiscript/priceinputdialog.py", W, H, rev)
		sim.window(c, pd, W, H, x=40, y=260, texts={"board": "Verkaufspreis eingeben", "WonValue": "10", "YangValue": "5000000", "WonUnit": "Won", "YangUnit": "Yang",
		                                           "PriceText": "Verkaufspreis: 10 Won 5.000.000 Yang"})
		won_tooltip(c, 340, 260, rev, sim, "Kaufpreis: 10 Won 5.000.000 Yang")
		won_tooltip(c, 340, 360, rev, sim, "Kaufpreis: 3 Won")
	else:
		won_tooltip(c, 340, 260, rev, sim, "Kaufpreis: 5.000.000 Yang")
	mark(c, "SIMULATION %s [F-15] %dx%d - Pillow-Nachbau aus uiscript + root/ui.py, Spielwelt = Platzhalter, kein echter Client" % (tag, W, H))
	out = "%s/won_%s_%dx%d.png" % (OUT, tag, W, H)
	c.convert("RGB").save(out)
	print(out)
	return out


def run_won():
	scene_won("vorher", PRE["won"])
	out = scene_won("neu", None)
	scene_won("neu", None, 1920, 1080)
	zoom(out, (1280 - 190, 720 - 37 - 600, 1280, 720 - 30), 3, "%s/won_inventar_neu_zoom.png" % OUT)
	zoom("%s/won_vorher_1280x720.png" % OUT, (1280 - 190, 720 - 37 - 600, 1280, 720 - 30), 3, "%s/won_inventar_vorher_zoom.png" % OUT)
	zoom(out, (30, 30, 560, 420), 2, "%s/won_dialoge_neu_zoom.png" % OUT)


PRE["inv4"] = "e14d52a8"  # cl-Stand vor [F-16] (2 Inventarseiten)


def _find(e, name):
	if e.get("name") == name:
		return e
	for ch in e.get("children", ()):
		r = _find(ch, name)
		if r:
			return r
	return None


def scene_inv4(tag, rev, page, W=1280, H=720):
	"""[F-16] Inventar mit 4 Seiten: Reiter I-IV unter der Ausruestung, aktiver Reiter (down-Bild, roter Strich)."""
	c = world_bg(W, H, 16)
	sim = Sim(rev)
	inv = load_ui_script("uiscript/uiscript/inventorywindow.py", W, H, rev)
	tab = _find(inv, "Inventory_Tab_%02d" % page)
	if tab:
		tab["default_image"] = tab["down_image"]
	wx, wy, w, h = sim.window(c, inv, W, H, texts={"Money": "12.345.678 Yang", "Won": "1.234 Won"})
	mark(c, "SIMULATION %s [F-16] %dx%d Seite %d aktiv - Pillow-Nachbau aus uiscript + root/ui.py, kein echter Client" % (tag, W, H, page))
	out = "%s/inv4_%s_%dx%d_seite%d.png" % (OUT, tag, W, H, page)
	c.convert("RGB").save(out)
	print(out, "Fenster", (wx, wy, w, h), "passt" if wx >= 0 and wy >= 0 and wx + w <= W and wy + h <= H else "PASST NICHT")
	return out, (wx, wy, w, h)


def run_inv4():
	scene_inv4("vorher", PRE["inv4"], 1)
	for (W, H) in ((1280, 720), (1024, 768), (1920, 1080)):
		for page in (1, 3, 4):
			out, (wx, wy, w, h) = scene_inv4("neu", None, page, W, H)
			if page == 3:
				zoom(out, (wx - 4, wy + 200, wx + w + 4, wy + 300), 4, "%s/inv4_reiter_neu_%dx%d_zoom.png" % (OUT, W, H))
	out = "%s/inv4_vorher_1280x720_seite1.png" % OUT
	wx, wy = 1280 - 176, 720 - 37 - 587
	zoom(out, (wx - 4, wy + 200, wx + 180, wy + 300), 4, "%s/inv4_reiter_vorher_zoom.png" % OUT)


# ---------------------------------------------------------------- [C-DESIGN-i] Knoepfe wachsen mit ihrem Text
PRE["i"] = "16f361e8"  # cl-Stand vor [C-DESIGN-i]
TAHOMA_PATH = os.environ.get("SW2_TAHOMA", "/tmp/cdesign4/winefonts/usr/share/wine/fonts/tahoma.ttf")


def stretch_image(im, width):
	"""Nachbau CButton::RenderStretched (src:EterPythonLib/PythonWindow.cpp): linke/rechte Bildhaelfte bleiben,
	ein Streifen (hoechstens 8 px) aus der Mitte wird wiederholt."""
	w0 = im.width
	if width <= w0 or w0 < 4:
		return im
	strip = min(8, w0 // 4)
	left = (w0 - strip) // 2
	right = w0 - left - strip
	out = Image.new("RGBA", (width, im.height), (0, 0, 0, 0))
	out.paste(im.crop((0, 0, left, im.height)), (0, 0))
	x = left
	end = width - right
	mid = im.crop((left, 0, left + strip, im.height))
	while x < end:
		part = min(strip, end - x)
		out.paste(mid.crop((0, 0, part, im.height)), (x, 0))
		x += part
	out.paste(im.crop((w0 - right, 0, w0, im.height)), (end, 0))
	return out


class SimI(Sim):
	"""Sim mit Tahoma-12-Knopftext (Wine-Tahoma, metrisch wie MS Tahoma) und - fuer "neu" - gewachsenen Knoepfen
	(Werte aus button_fit.fit_layout = gleiche Rechnung wie root/ui.py)."""

	def __init__(self, fit, xx="de"):
		Sim.__init__(self, None)
		self.fit = fit
		if xx in ("ru", "gr", "ae"):
			self.title_font = FONT_S  # UI_TITLE_FONT dieser Sprachen ist Tahoma (Cinzel ohne Kyrillisch/Griechisch)
		self.btn_font = ImageFont.truetype(TAHOMA_PATH, 12, layout_engine=ImageFont.Layout.BASIC)

	def draw(self, c, e, px, py, pw, ph, hide=(), texts=None, ptype=None):
		t = e.get("type", "window")
		if e.get("name") in hide or t not in ("button", "radio_button", "toggle_button") or "default_image" not in e or not e.get("text"):
			return Sim.draw(self, c, e, px, py, pw, ph, hide, texts, ptype)
		x, y, w, h = self.place(e, px, py, pw, ph)
		im = self.img(e.get("_state_image") or e["default_image"])
		s_text = str(e["text"])
		if self.fit and "_sw2_w" in e:
			x += int(e["_sw2_dx"])
			im = stretch_image(im, int(e["_sw2_w"]))
			s_text = e.get("_sw2_text", s_text)
		comp(c, im, x, y)
		col = e.get("text_color")
		rgb = (col >> 16 & 255, col >> 8 & 255, col & 255) if isinstance(col, int) else (199, 199, 199)
		tw = self.btn_font.getlength(s_text)
		self.text(c, int(x + (im.width - tw) / 2), y + (im.height - 13) // 2, s_text, rgb, self.btn_font)
		for ch in e.get("children", ()):
			Sim.draw(self, c, ch, x, y, im.width, im.height, hide, texts, t)


def load_loc(rel, W, H, xx, rev):
	"""uiscript mit den Texten der Sprache xx (locale_interface.txt/locale_game.txt) ausfuehren; Python-Texte wie im Spiel."""
	import button_fit as bf
	iface = bf.read_locale(os.path.join(A, "locale/locale/%s/locale_interface.txt" % xx))
	game = bf.read_locale(os.path.join(A, "locale/locale/%s/locale_game.txt" % xx))
	bf.make_modules(xx, iface, game)
	g = {"SCREEN_WIDTH": W, "SCREEN_HEIGHT": H, "__builtins__": __builtins__, "PLAYER_NAME_MAX_LEN": 24,
	     "DRAGON_SOUL_EQUIPMENT_SLOT_START": 0, "LOCALE_PATH": "locale/%s" % xx, "LOCALE_PATH_COMMON": "locale/common"}
	exec(compile(src_at(rel, rev), rel, "exec"), g)
	win = g["window"]
	return win, game


def place_i(c, sims, rel, xx, tag, x, y, W, H, hide=(), texts=None, scen=None, state=None):
	import button_fit as bf
	rev = PRE["i"] if tag == "vorher" else None
	win, game = load_loc(rel, W, H, xx, rev)
	M = bf.Measure(12)
	bf.apply_dyn(win, os.path.basename(rel), game, M)
	if scen:
		bf.apply_scenario(win, scen, game)
	if hide:
		def strip(n):
			if isinstance(n, dict) and "children" in n:
				n["children"] = tuple(ch for ch in n["children"] if not (isinstance(ch, dict) and ch.get("name") in hide))
				for ch in n["children"]:
					strip(ch)
		strip(win)
	if state:
		def st(n):
			if isinstance(n, dict):
				if n.get("name") in state and n.get(state[n["name"]]):
					n["_state_image"] = n[state[n["name"]]]
				for ch in n.get("children", ()) or ():
					st(ch)
		st(win)
	if tag != "vorher":
		names = bf.WIDEN.get(os.path.basename(rel))
		if names:
			# wie root/uigameoption.py: fehlt Platz, wird der Dialog breiter (Ergebnis-Pass auf einer Kopie)
			import copy
			win0 = copy.deepcopy(win)
			rows = []
			bf.analyse(copy.deepcopy(win0), os.path.basename(rel), xx, M, rows, set())
			need = bf.shortfall(rows)
			if need > 0:
				bf.widen(win0, names, need + (need & 1))
			win = win0
		bf.fit_layout(win, xx, M, os.path.basename(rel), W, H)
	return sims[tag].window(c, win, W, H, x=x, y=y, texts=texts)



def scene_i(name, tag, xx, items, size=(1000, 560), label=""):
	c = world_bg(size[0], size[1], 21)
	sims = {"vorher": SimI(False, xx), "neu": SimI(True, xx)}
	for it in items:
		place_i(c, sims, it[0], xx, tag, it[1], it[2], 1280, 720, **(it[3] if len(it) > 3 else {}))
	mark(c, "SIMULATION %s [C-DESIGN-i] %s (%s) - Pillow-Nachbau, Knopftext Wine-Tahoma 12 px, kein echter Client" % (tag, label or name, xx))
	out = "%s/i_%s_%s_%s.png" % (OUT, name, xx, tag)
	c.convert("RGB").save(out)
	print(out)
	return out


def i_states():
	"""Zustandstafel: Phase-2-Knopf (normal/ueber/gedrueckt) in Bildbreite und gestreckt, 4fach vergroessert."""
	sim = SimI(True)
	c = Image.new("RGBA", (720, 130), (24, 22, 20, 255))
	f = sim.btn_font
	y = 8
	for base in ("small", "middle", "large"):
		x = 8
		for st in (1, 2, 3):
			im = sim.img("d:/ymir work/ui/public/%s_button_%02d.sub" % (base, st))
			comp(c, im, x, y)
			big = stretch_image(im, im.width + 40)
			comp(c, big, x + im.width + 6, y)
			x += im.width + big.width + 16
		y += 26
	for st in (1, 2, 3):
		im = sim.img("d:/ymir work/ui/intro/login/sw2_btn_red_%02d.tga" % st)
		comp(c, stretch_image(im, 140), 8 + (st - 1) * 140, y + 4)
	ImageDraw.Draw(c).text((8, y + 34), "je Zeile: Bild 1:1 | gestreckt (+40 px) - normal, ueber, gedrueckt; unten: roter Login-Knopf 140 px", fill=(230, 230, 0, 255), font=f)
	big = c.resize((c.width * 3, c.height * 3), Image.NEAREST)
	out = "%s/i_zustaende_zoom.png" % OUT
	big.convert("RGB").save(out)
	print(out)


def i_target(tag, xx):
	"""Zielfenster (root/uitarget.py, im Code gebaut): 4 Knoepfe wie bei einem Spieler, Abstand vorher fest 68 px."""
	import button_fit as bf
	game = bf.read_locale(os.path.join(A, "locale/locale/%s/locale_game.txt" % xx))
	sim = SimI(tag != "vorher")
	M = bf.Measure(12)
	keys = ("TARGET_BUTTON_WHISPER", "TARGET_BUTTON_EXCHANGE", "TARGET_BUTTON_FIGHT", "TARGET_BUTTON_INVITE_PARTY")
	im = sim.img("d:/ymir work/ui/public/small_thin_button_01.sub")
	widths = []
	for k in keys:
		g = 0 if tag == "vorher" else bf.UI_GROW(M.width(game.get(k, k)), im.width)
		widths.append(im.width + g)
	step = 68
	if tag != "vorher":
		for w in widths:
			step = max(step, w + 7)
		step += step & 1
	n = len(keys)
	bw = max(150, n * (max(75, step + 7) if tag != "vorher" else 75))
	c = world_bg(max(700, bw + 40), 120, 23)
	bx = (c.width - bw) // 2
	sim.thinboard(c, bx, 10, bw, 65)
	sim.text(c, bx + 23, 23, "Drachenherz", (218, 218, 218))
	pos = -(n // 2) * step + (step // 2 if n % 2 == 0 else 0)
	for k, w in zip(keys, widths):
		cx = bx + bw // 2 + pos
		b = stretch_image(im, w)
		comp(c, b, cx - b.width // 2, 10 + 33)
		s_text = game.get(k, k)
		sim.text(c, int(cx - sim.btn_font.getlength(s_text) / 2), 10 + 33 + (b.height - 13) // 2, s_text, (199, 199, 199), sim.btn_font)
		pos += step
	mark(c, "SIMULATION %s [C-DESIGN-i] Zielfenster (%s) - kein echter Client" % (tag, xx))
	out = "%s/i_ziel_%s_%s.png" % (OUT, xx, tag)
	c.convert("RGB").save(out)
	print(out)


def run_i():
	import button_fit as bf
	bf.UI = bf.load_ui_layout()
	bf.UI_GROW = bf.UI["ButtonGrowWidth"]
	os.makedirs(OUT, exist_ok=True)
	S = "uiscript/uiscript/"
	scenes = [
		("handel", ["de", "ru", "nl"], [(S + "exchangedialog.py", 30, 30, {"texts": {"TitleName": "Handel", "Owner_Money_Value": "5.000.000", "Owner_Won_Value": "10", "Target_Money_Value": "0", "Target_Won_Value": "2"}}),
		                               (S + "questiondialog.py", 360, 30, {"texts": {"message": "Drachenherz lädt dich in seine Gruppe ein."}}),
		                               (S + "inputdialog.py", 360, 160),
		                               (S + "moneyinputdialog.py", 660, 30)], "Handel, Frage-/Eingabedialoge"),
		("login", ["de", "ru", "fr"], [(S + "loginwindow.py", -200, -250, {"hide": ("ServerBoard", "VirtualKeyboard", "LanguageBar", "bg", "sw2_logo")}),
		                               (S + "registerwindow.py", 620, 30)], "Login, Verbindungstafel, Registrieren"),
		("shop_lager", ["de", "ru"], [(S + "shopdialog.py", 20, 20, {"hide": ("MiddleTab1", "MiddleTab2", "SmallTab1", "SmallTab2", "SmallTab3", "CloseButton")}),
		                             (S + "shopdialog.py", 215, 20, {"hide": ("MiddleTab1", "MiddleTab2", "SmallTab1", "SmallTab2", "SmallTab3", "BuyButton", "SellButton")}),
		                             (S + "safeboxwindow.py", 410, 20),
		                             (S + "marklistwindow.py", 600, 20)], "Shop (NPC/privat), Lager, Gildenzeichen-Liste"),
		("optionen", ["ru", "de"], [(S + "gameoptiondialog.py", 20, 20), (S + "systemoptiondialog.py", 340, 20)], "Spiel-/Systemoptionen"),
		("gilde", ["ru", "de"], [(S + "declareguildwardialog.py", 20, 20), (S + "buildguildbuildingwindow.py", 380, 20)], "Gildenkrieg, Gildenbau"),
	]
	for (name, langs, items, label) in scenes:
		size = (1000, 600) if name != "login" else (1000, 420)
		if name == "optionen":
			size = (720, 520)
		for xx in langs:
			for tag in ("vorher", "neu"):
				scene_i(name, tag, xx, items, size, label)
	# Charakterwahl/-erstellung, Reichswahl (Texte "Weiter"/"Zurueck"), Fertigkeitsseite (Gruppen-Reiter, Szenario)
	for xx in ("ru", "de"):
		for tag in ("vorher", "neu"):
			c = world_bg(1280, 720, 22)
			sims = {"vorher": SimI(False, xx), "neu": SimI(True, xx)}
			place_i(c, sims, S + "createcharacterwindow.py", xx, tag, None, None, 1280, 720)
			place_i(c, sims, S + "selectempirewindow.py", xx, tag, None, None, 1280, 720)
			mark(c, "SIMULATION %s [C-DESIGN-i] Charaktererstellung + Reichswahl (%s) - kein echter Client" % (tag, xx))
			out = "%s/i_auswahl_%s_%s.png" % (OUT, xx, tag)
			c.convert("RGB").save(out)
			print(out)
	for xx in ("ru", "de", "nl"):
		for tag in ("vorher", "neu"):
			scen = bf.SCENARIOS["characterwindow.py"][4]  # Krieger: Gruppe gewaehlt + Reiten
			c = world_bg(300, 400, 24)
			sims = {"vorher": SimI(False, xx), "neu": SimI(True, xx)}
			place_i(c, sims, S + "characterwindow.py", xx, tag, 10, 10, 1280, 720, hide=("Character_Page", "Emoticon_Page", "Quest_Page", "Active_Skill_Group_Name"), scen=scen)
			mark(c, "SIMULATION %s Fertigkeiten (%s)" % (tag, xx))
			out = "%s/i_fertigkeiten_%s_%s.png" % (OUT, xx, tag)
			c.convert("RGB").save(out)
			print(out)
	for xx in ("de", "ru"):
		for tag in ("vorher", "neu"):
			i_target(tag, xx)
	i_states()


# ---------------------------------------------------------------- [F-18] Groesseres Handelsfenster (4 x 6 je Seite)
PRE["f18"] = "492cedbc"  # cl-Stand vor [F-18] (Handel 4 x 3 je Seite)


def _abs_pos(e, name, px=0, py=0):
	"""absolute Lage (x, y) des Elements name im Layout (wie Sim.place ohne Ausrichtungen)."""
	x, y = px + int(e.get("x", 0)), py + int(e.get("y", 0))
	if e.get("name") == name:
		return x, y
	for ch in e.get("children", ()):
		r = _abs_pos(ch, name, x, y)
		if r:
			return r
	return None


def _items_f18(rows):
	"""Beispielbelegung: (Feld, Symbol) - Symbolhoehe 32/64/96 = Groesse 1/2/3 wie im Spiel."""
	full = [(0, "03000"), (1, "00010"), (2, "11210"), (3, "27002"), (7, "27005"), (9, "13000"), (10, "16000"), (11, "27001"),
	        (12, "03010"), (14, "00020"), (15, "50513"), (19, "71001"), (13, "00030"), (21, "27003"), (22, "17000"), (23, "71084")]
	return [(pos, ic) for (pos, ic) in full if pos // 4 + {"03": 3, "00": 2, "11": 2}.get(ic[:2], 1) <= rows]


def scene_f18(tag, rev, W, H, full=True):
	"""Handelsfenster in der Bildschirmmitte (SetCenterPosition) neben dem Inventar, beide Seiten belegt."""
	c = world_bg(W, H, 18)
	sim = Sim(rev)
	inv = load_ui_script("uiscript/uiscript/inventorywindow.py", W, H, rev)
	iwx, iwy, iw, ih = sim.window(c, inv, W, H, texts={"Money": "12.345.678 Yang", "Won": "1.234 Won"})
	ex = load_ui_script("uiscript/uiscript/exchangedialog.py", W, H, rev)
	w, h = int(ex["width"]), int(ex["height"])
	wx, wy = (W - w) // 2, (H - h) // 2
	sim.window(c, ex, W, H, x=wx, y=wy, texts={"TitleName": "Handel mit Drachenherz", "Owner_Money_Value": "5.000.000", "Owner_Won_Value": "10",
	                                           "Target_Money_Value": "250.000", "Target_Won_Value": "2"})
	for slot in ("Owner_Slot", "Target_Slot"):
		g = _find(ex, slot)
		rows = int(g["y_count"])
		sx, sy = _abs_pos(ex, slot)
		items = _items_f18(rows) if (full or slot == "Owner_Slot") else [(i, "27001") for i in range(4 * rows)]
		if slot == "Target_Slot" and full:
			items = [(i, ("27001", "27002", "27005", "71001")[i % 4]) for i in range(4 * rows)]
		for (pos, ic) in items:
			try:
				im = Image.open("%s/icon/icon/item/%s.tga" % (A, ic)).convert("RGBA")
			except FileNotFoundError:
				continue
			comp(c, im, wx + sx + (pos % 4) * 32, wy + sy + (pos // 4) * 32)
	fits = wx >= 0 and wy >= 0 and wx + w <= W and wy + h <= H
	overlap = not (wx + w <= iwx or iwx + iw <= wx or wy + h <= iwy or iwy + ih <= wy)
	mark(c, "SIMULATION %s [F-18] %dx%d Handel %dx%d (%d Felder je Seite) - Pillow-Nachbau aus uiscript + root/ui.py, kein echter Client"
	     % (tag, W, H, int(_find(ex, "Owner_Slot")["x_count"]), int(_find(ex, "Owner_Slot")["y_count"]),
	        int(_find(ex, "Owner_Slot")["x_count"]) * int(_find(ex, "Owner_Slot")["y_count"])))
	out = "%s/f18_%s_%dx%d.png" % (OUT, tag, W, H)
	c.convert("RGB").save(out)
	print(out, "Handel", (wx, wy, w, h), "Inventar", (iwx, iwy, iw, ih), "passt" if fits else "PASST NICHT",
	      "ueberdeckt Inventar" if overlap else "frei neben dem Inventar")
	return out, (wx, wy, w, h)


def run_f18():
	for (W, H) in ((1024, 768), (1280, 720), (1920, 1080)):
		out, (wx, wy, w, h) = scene_f18("vorher", PRE["f18"], W, H)
		if W == 1280:
			zoom(out, (wx - 4, wy - 4, wx + w + 4, wy + h + 4), 2, "%s/f18_vorher_zoom.png" % OUT)
		out, (wx, wy, w, h) = scene_f18("neu", None, W, H)
		if W == 1280:
			zoom(out, (wx - 4, wy - 4, wx + w + 4, wy + h + 4), 2, "%s/f18_neu_zoom.png" % OUT)


if __name__ == "__main__":
	steps = sys.argv[1:] or ["login", "loading", "b", "c", "d", "e", "f", "g", "h", "won", "inv4", "i", "f18"]
	if "login" in steps:
		for (W, H) in ((1920, 1080), (1280, 720)):
			render_login(W, H, "server")
			render_login(W, H, "login")
		render_login(2560, 1440, "login")
		render_login(1024, 768, "login")
		# Vorher-Ansicht (Stand vor [C-DESIGN-a]) zum Vergleich
		old = subprocess.run(["git", "-C", CL, "show", "2664f2fb~1:assets/uiscript/uiscript/loginwindow.py"], capture_output=True).stdout
		render_login(1920, 1080, "login", rev="2664f2fb~1", source=old, tag="vorher")
	if "loading" in steps:
		render_loading(1920, 1080, 0)
		render_loading(1920, 1080, 1, 0.35)
		render_loading(1280, 720, 2, 0.85)
	if "b" in steps:
		run_b()
	if "c" in steps:
		run_c()
	if "d" in steps:
		run_d()
	if "e" in steps:
		run_e()
	if "f" in steps:
		run_f()
	if "g" in steps:
		run_g()
	if "h" in steps:
		run_h()
	if "won" in steps:
		run_won()
	if "inv4" in steps:
		run_inv4()
	if "i" in steps:
		run_i()
	if "f18" in steps:
		run_f18()
