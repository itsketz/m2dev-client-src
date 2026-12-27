#!/usr/bin/env python3
"""cl:[C-DESIGN-a] SIMULATION des Login-/Ladebildschirms (kein echter Client!).
Liest die Positionen aus uiscript/loginwindow.py bzw. loadingwindow.py (exec wie der PythonScriptLoader)
und setzt die echten Bilddateien aus dem Repo zusammen. Schrift: DejaVu Sans statt Tahoma."""
import os
import re
import subprocess
import sys
import types

from PIL import Image, ImageDraw, ImageFont

CL = os.environ.get("M2DEV_CLIENT", "/home/claude/m2dev-client")
A = CL + "/assets"
UI = A + "/ETC/ymir work/ui/"
OUT = os.environ.get("SW2_PREVIEW_OUT", "/tmp/cdesign/preview")
os.makedirs(OUT, exist_ok=True)

FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
FONT_L = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)

DE = {}
for fn in ("locale_interface.txt", "locale_game.txt"):
	for line in open(A + "/locale/locale/de/" + fn, encoding="utf-8"):
		parts = line.rstrip("\n").split("\t")
		if len(parts) >= 2 and parts[0] not in DE:
			DE[parts[0]] = parts[1]


def resolve(path, git_rev=None):
	"""d:/ymir work/... -> Datei im Repo (aktueller Stand oder git-Revision)."""
	p = path.lower()
	if p.startswith("d:/ymir work/"):
		rel = "ymir work/" + p[len("d:/ymir work/"):]
		for pack in os.listdir(A):
			cand = os.path.join(A, pack, rel)
			if git_rev:
				r = subprocess.run(["git", "-C", CL, "show", "%s:assets/%s/%s" % (git_rev, pack, rel)], capture_output=True)
				if r.returncode == 0:
					tmp = "/tmp/sw2_old_" + re.sub(r"[^a-z0-9.]", "_", rel)
					open(tmp, "wb").write(r.stdout)
					return tmp
			elif os.path.exists(cand):
				return cand
	raise FileNotFoundError(path)


def load(path, git_rev=None):
	"""Bild laden; .sub wird wie CGraphicSubImage aufgeloest (Rechteck aus dem Atlas)."""
	f = resolve(path, git_rev)
	if f.endswith(".sub"):
		tok = dict(re.findall(r'^(\w+)\s+"?([^"\n]+?)"?\s*$', open(f).read(), re.M))
		base = os.path.dirname(path) + "/" if tok["version"] == "2.0" else "d:/ymir work/ui/"
		img = load(base + tok["image"].lower(), git_rev)
		return img.crop((int(tok["left"]), int(tok["top"]), int(tok["right"]), int(tok["bottom"])))
	return Image.open(f).convert("RGBA")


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
	d = ImageDraw.Draw(canvas)
	d.text((8, H - 18), "SIMULATION Ladebildschirm %d (%dx%d, %d %%) - kein echter Client" % (idx, W, H, pct * 100), fill=(255, 255, 0, 255), font=FONT)
	out = "%s/loading%d_%dx%d.png" % (OUT, idx, W, H)
	canvas.convert("RGB").save(out)
	print(out)


if __name__ == "__main__":
	for (W, H) in ((1920, 1080), (1280, 720)):
		render_login(W, H, "server")
		render_login(W, H, "login")
	render_login(2560, 1440, "login")
	render_login(1024, 768, "login")
	# Vorher-Ansicht (Stand vor [C-DESIGN-a]) zum Vergleich
	old = subprocess.run(["git", "-C", CL, "show", "2664f2fb~1:assets/uiscript/uiscript/loginwindow.py"], capture_output=True).stdout
	render_login(1920, 1080, "login", rev="2664f2fb~1", source=old, tag="vorher")
	render_loading(1920, 1080, 0)
	render_loading(1920, 1080, 1, 0.35)
	render_loading(1280, 720, 2, 0.85)
