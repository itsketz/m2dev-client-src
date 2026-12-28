#!/usr/bin/env python3
"""cl:[C-DESIGN-j] Beschriftungen und Fenstertitel passen - statische Pruefung aller Text-Zeilen und Titel.

Wie button_fit.py ([C-DESIGN-i]): alle Layouts (uiscript/uiscript/*.py, fuer ae zusaetzlich locale/ae/ui/*.py) mit den
echten Texten jeder Sprache, Knoepfe schon mit ihrer gewachsenen Breite (button_fit.fit_layout). Gemessen werden

  * Beschriftungen ("type":"text", nicht in einer Titelleiste): Text gegen den naechsten Nachbarn in Leserichtung
    (Knopf, Feld, Bild, Slot, andere Beschriftung - nicht das Bild, auf dem der Text steht) und gegen die
    Innenkante des sichtbaren Elternfensters (Board/ThinBoard -4 px, Bild/Feld 0 px; unsichtbare "window"-Halter
    zaehlen nicht);
  * Fenstertitel (Text in einer "titlebar", "title" eines "board_with_titlebar"): gegen Titelleiste - 38 px
    (Schliessen-Knopf + Luft, wie ui.FitTitleFont), Schrift UI_TITLE_FONT (Cinzel 13 = fonts/cinzel.ttf), mit dem
    Rueckfall auf Tahoma aus [C-DESIGN-f] (vorher) bzw. zusaetzlich der Regel aus [C-DESIGN-j] (nachher).

"nachher" rechnet die Regeln aus root/ui.py (FitLabelRow, Fallbacks) per ast nach - gleiche Rechnung wie im Spiel.

Aufruf: label_fit.py [<m2dev-client/assets>] [--json out.json] [--locale de,ru] [--detail] [--base]
  --base: nur "vorher" (ohne die Regeln aus [C-DESIGN-j], z. B. fuer eine alte Revision)
Schrift wie button_fit.py (SW2_TAHOMA), Cinzel aus SW2_CINZEL (Standard <assets>/../fonts/cinzel.ttf)."""
import copy
import glob
import json
import os
import re
import sys

_args = sys.argv[1:]
OUT_JSON = None
LOCALES = None
DETAIL = "--detail" in _args
BASE_ONLY = "--base" in _args
for flag in ("--detail", "--base"):
	if flag in _args:
		_args.remove(flag)
if "--json" in _args:
	i = _args.index("--json")
	OUT_JSON = _args[i + 1]
	del _args[i:i + 2]
if "--locale" in _args:
	i = _args.index("--locale")
	LOCALES = _args[i + 1].split(",")
	del _args[i:i + 2]
if _args and __name__ == "__main__":
	os.environ["M2DEV_CLIENT"] = os.path.dirname(os.path.abspath(_args[0]))
sys.argv = sys.argv[:1]

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import button_fit as BF  # noqa: E402

from PIL import ImageFont  # noqa: E402

ASSETS = BF.ASSETS
CINZEL = os.environ.get("SW2_CINZEL", os.path.join(os.path.dirname(ASSETS), "fonts/cinzel.ttf"))


class FontMeasure(BF.Measure):
	"""Tahoma in beliebiger Groesse bzw. Cinzel (fehlende Zeichen wie BF.Measure ueber DejaVu)."""
	def __init__(self, size=12, face="tahoma"):
		from fontTools.ttLib import TTFont
		path = CINZEL if face == "cinzel" else BF.TAHOMA
		self.ft = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
		self.fb = ImageFont.truetype(BF.FALLBACK, size, layout_engine=ImageFont.Layout.BASIC)
		self.cmap = TTFont(path).getBestCmap()
		latin = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
		self.ratio = self.ft.getlength(latin) / self.fb.getlength(latin)
		self.cache = {}


_fonts = {}


def font(spec):
	"""'Tahoma:12' / 'Cinzel:13' -> FontMeasure"""
	face, _, size = (spec or "Tahoma:12").partition(":")
	face = face.strip().lower()
	face = "cinzel" if face == "cinzel" else "tahoma"
	try:
		size = int(size)
	except ValueError:
		size = 12
	key = (face, size)
	if key not in _fonts:
		_fonts[key] = FontMeasure(size, face)
	return _fonts[key]


def text_width(M, text):
	parts = str(text).replace("\\n", "\n").replace("/n", "\n").split("\n")
	return max(M.width(p.strip(" ")) for p in parts)


# ------------------------------------------------------------------ Regeln aus root/ui.py
def load_ui_rules():
	import ast
	src = open(os.path.join(ASSETS, "root/ui.py"), encoding="utf-8").read()
	tree = ast.parse(src)
	keep = []
	names = ("LabelRoom", "LabelIsPlaceholder", "WidenLayoutForLabels", "LayoutNodeSize", "TITLE_CLOSE_SPACE",
	         "LABEL_EDGE_MARGIN", "LABEL_GAP", "LABEL_MIN_IMAGE", "LABEL_WIDEN_LAYOUTS", "LABEL_CONTAINER_TYPES",
	         "LABEL_VISIBLE_TYPES", "LABEL_SOLID_TYPES")
	for node in tree.body:
		if isinstance(node, ast.FunctionDef) and node.name in names:
			keep.append(node)
		elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
				and node.targets[0].id in names:
			keep.append(node)
	g = {}
	exec(compile(ast.Module(body=keep, type_ignores=[]), "ui.py[C-DESIGN-j]", "exec"), g)
	return g


# ------------------------------------------------------------------ Geometrie
VISIBLE = ("board", "board_with_titlebar", "thinboard", "image", "expanded_image", "slotbar", "bar", "titlebar",
           "horizontalbar", "editline", "listbox", "listbox2", "listboxex", "button", "radio_button", "toggle_button")
BOARDS = ("board", "board_with_titlebar", "thinboard")
SOLID = ("button", "radio_button", "toggle_button", "dragbutton", "editline", "slotbar", "slot", "grid_table", "image",
         "expanded_image", "ani_image", "listbox", "listbox2", "listboxex", "scrollbar", "thin_scrollbar",
         "small_thin_scrollbar", "sliderbar", "gauge", "text", "thinboard", "bar", "box", "candidate_list")


def walk(n, parent, xx, out):
	"""wie BF.walk, mit Eltern-Verweis; Knoepfe mit ihrer Breite nach [C-DESIGN-i] (_sw2_dx/_sw2_w)."""
	try:
		x, y = int(n.get("x", 0)), int(n.get("y", 0))
	except Exception:
		x, y = 0, 0
	w, h = BF.node_size(n, xx)
	if n.get("type") == "sliderbar":
		w, h = BF.image_size("d:/ymir work/ui/game/windows/sliderbar.sub", xx) or (w, h)  # root/ui.py SliderBar.__init__
	pl, pt, pw, ph = parent["rect"] if parent else (0, 0, 1280, 720)
	al = n.get("horizontal_align", "left")
	if n.get("all_align"):
		al = "center"
	if al == "center":
		left = pl + (pw - w) // 2 + x
	elif al == "right":
		left = pl + pw - x
	else:
		left = pl + x
	va = n.get("vertical_align", "top")
	if n.get("all_align"):
		va = "center"
	if va == "center":
		top = pt + (ph - h) // 2 + y
	elif va == "bottom":
		top = pt + ph - y
	else:
		top = pt + y
	rec = {"node": n, "rect": (left, top, w, h), "parent": parent, "children": [], "type": n.get("type", "window"),
	       "name": str(n.get("name", "?"))}
	if n.get("_sw2_w"):
		rec["rect"] = (left + n.get("_sw2_dx", 0), top, n["_sw2_w"], h)
	out.append(rec)
	if parent:
		parent["children"].append(rec)
	for c in n.get("children", ()) or ():
		if isinstance(c, dict):
			walk(c, rec, xx, out)
	return rec


def text_font_spec(rec, game):
	n = rec["node"]
	if n.get("fontsize") == "LARGE":
		return game.get("UI_DEF_FONT_LARGE", "Tahoma:14")
	if n.get("fontname"):
		return n["fontname"]
	return game.get("UI_DEF_FONT", "Tahoma:12")


def label_rect(rec, tw, th):
	n = rec["node"]
	left, top, w, h = rec["rect"]
	al = n.get("text_horizontal_align", "left")
	if n.get("all_align"):
		al = "center"
	if al == "center":
		left -= tw // 2
	elif al == "right":
		left -= tw
	va = n.get("text_vertical_align", "top")
	if n.get("all_align"):
		va = "center"
	if va == "center":
		top -= th // 2
	elif va == "bottom":
		top -= th
	return (left, top, tw, th), al


def ancestors(rec):
	p = rec["parent"]
	while p:
		yield p
		p = p["parent"]


def container(rec):
	"""naechstes sichtbares Elternfenster (Board, Bild, Feld ...); schmale Bilder (Linien, Pfeile < 24 px) zaehlen nicht"""
	for p in ancestors(rec):
		if p["type"] in VISIBLE and p["rect"][2] > 0:
			if p["type"] in ("image", "expanded_image") and p["rect"][2] < 24:
				continue
			return p
	return None


def alternatives(a, b):
	"""a und b liegen in verschiedenen Seiten desselben Fensters (zwei sich ueberdeckende unsichtbare Halter, z. B.
	Charakterfenster Status/Fertigkeiten/Emotionen/Quests) - nie gleichzeitig sichtbar."""
	pa = [a] + list(ancestors(a))
	pb = [b] + list(ancestors(b))
	ida = [id(x) for x in pa]
	for k, x in enumerate(pb):
		if id(x) in ida:
			i = ida.index(id(x))
			if i == 0 or k == 0:
				return False
			ca, cb = pa[i - 1], pb[k - 1]
			if ca["type"] != "window" or cb["type"] != "window":
				return False
			al, at, aw, ah = ca["rect"]
			bl, bt, bw, bh = cb["rect"]
			ox = min(al + aw, bl + bw) - max(al, bl)
			oy = min(at + ah, bt + bh) - max(at, bt)
			return ox > 0 and oy > 0 and ox * oy * 2 >= min(aw * ah, bw * bh)
	return False


# Namen, die der Python-Code anspricht (Text wird dort gesetzt bzw. der Knoten versteckt) - werden nicht als
# Layout-Beschriftung gemessen (Platzhalter wie "999", "이름입니다", "Dies ist ein Gildenname")
CODE_NAMES = set()
for _f in glob.glob(os.path.join(ASSETS, "root/*.py")):
	CODE_NAMES.update(re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)"', open(_f, encoding="utf-8", errors="replace").read()))
	CODE_NAMES.update(re.findall(r"'([A-Za-z_][A-Za-z0-9_]*)'", open(_f, encoding="utf-8", errors="replace").read()))


def placeholder(text):
	t = str(text)
	return bool(re.search(u"[\uac00-\ud7a3]", t)) or not re.search(r"[^\d\s\-+/%.,:]", t)


def subtree(rec):
	yield rec
	for c in rec["children"]:
		for d in subtree(c):
			yield d


def obstacles_for(rec, recs, cont, trect, al, M):
	"""Nachbarn in derselben Zeile (Elternkoordinaten egal - global), nicht Hintergrund, nicht Vorfahr/Nachfahr."""
	anc = set(id(a) for a in ancestors(rec))
	mine = set(id(d) for d in subtree(rec))
	scope = list(subtree(cont)) if cont else recs
	l0, t0, tw, th = trect
	ax = rec["rect"][0]  # Ankerpunkt
	out = []
	for o in scope:
		if id(o) in anc or id(o) in mine or o["type"] not in SOLID:
			continue
		if (BF_base(o), o["name"]) in HIDDEN or alternatives(rec, o):
			continue
		if o["type"] == "text":
			if not str(o["node"].get("text", "")).strip() or placeholder(o["node"]["text"]):
				continue
			ow = text_width(M, o["node"]["text"])
			r, _ = label_rect(o, ow, 14)
		else:
			r = o["rect"]
		ol, ot, oww, ohh = r
		if oww <= 0 or ohh <= 0:
			continue
		# gleiche Zeile: mindestens 4 px senkrechte Ueberdeckung
		if min(t0 + th, ot + ohh) - max(t0, ot) < 4:
			continue
		# Hintergrund: enthaelt den Anker (oder den Textanfang) - kein Hindernis
		if ol <= ax < ol + oww or (ol <= l0 + 1 < ol + oww and ol <= l0 + tw - 1 < ol + oww):
			continue
		if al == "left" and ol + oww <= ax:
			continue
		if al == "right" and ol >= ax:
			continue
		out.append((ol, oww, o))
	return out


def BF_base(rec):
	return rec.get("_file", "")


HIDDEN = set()  # (Layout, Name): wird nur statt eines anderen Fensters gezeigt (Quelle in Klammern)


def check_label(rec, recs, game, rules, after):
	n = rec["node"]
	text = str(n.get("text", ""))
	if not text.strip() or placeholder(text) or rec["name"] in CODE_NAMES:
		return None
	M = font(text_font_spec(rec, game))
	tw = text_width(M, text)
	th = 14 if M is font("Tahoma:12") else 16
	trect, al = label_rect(rec, tw, th)
	cont = container(rec)
	l, t, w, h = trect
	problems = []
	lo_lim, hi_lim = -10 ** 6, 10 ** 6
	if cont:
		cl, ct, cw, ch = cont["rect"]
		m = 4 if cont["type"] in BOARDS else 0
		ax = rec["rect"][0]
		vmid = trect[1] + trect[3] // 2
		if (cl + m <= ax <= cl + cw - m or cont["type"] not in BOARDS) and ct <= vmid <= ct + ch:
			lo_lim, hi_lim = cl + m, cl + cw - m
	obs = obstacles_for(rec, recs, cont, trect, al, M)
	for (ol, ow, o) in obs:
		if l < ol + ow and ol < l + w:
			problems.append(("ueberdeckt", o["name"], (l + w) - ol if ol >= rec["rect"][0] else ol + ow - l))
	if cont and (l < lo_lim or l + w > hi_lim) and rec["rect"][0] >= lo_lim - 1 and rec["rect"][0] <= hi_lim + 1:
		problems.append(("ragt aus", cont["name"], max(lo_lim - l, l + w - hi_lim)))
	if not problems:
		return None
	return {"kind": "label", "text": text, "tw": tw, "align": al, "rect": trect, "problems": problems,
	        "obstacles": obs, "limits": (lo_lim, hi_lim), "cont": cont}


def title_font_spec(game):
	return game.get("UI_TITLE_FONT", game.get("UI_DEF_FONT", "Tahoma:12"))


def check_title(text, bar_width, game, rules, after):
	"""Rueckgabe (Ueberstand vorher in px, Zustand nachher)."""
	space = bar_width - 38
	spec = title_font_spec(game)
	tw_title = text_width(font(spec), text)
	tw_def = text_width(font(game.get("UI_DEF_FONT", "Tahoma:12")), text)
	# vorher ([C-DESIGN-f]): Titelschrift, zu breit -> Tahoma
	tw = tw_title if tw_title <= space else tw_def
	return {"kind": "title", "text": text, "tw_title": tw_title, "tw": tw, "space": space, "over": tw - space,
	        "font": spec if tw_title <= space else "Tahoma"}


def analyse_file(path, rel, xx, game, M12, rules, after):
	try:
		win = BF.run_layout(path, 1280, 720, xx)
	except Exception:
		return None, None, None
	if not isinstance(win, dict):
		return None, None, None
	base = os.path.basename(path)
	BF.apply_dyn(win, base, game, M12)
	scen = BF.SCENARIOS.get(base, [None])[0]
	if scen:
		BF.apply_scenario(win, scen, game)
	apply_dyn_labels(win, base, game)
	info = {"widen": 0}
	if after and base in rules["LABEL_WIDEN_LAYOUTS"]:
		tf = font(title_font_spec(game))
		info["widen"] = rules["WidenLayoutForLabels"](
			win, lambda node: rules["LayoutNodeSize"](node, lambda p: BF.image_size(p, xx)),
			lambda node: text_width(font(text_font_spec({"node": node}, game)), node.get("text", "")),
			lambda text: text_width(tf, text))
	names = BF.WIDEN.get(base)
	if names:
		# [C-DESIGN-i] Spieloptionen: fehlt den Knopfzeilen Platz, wird der Dialog breiter (root/uigameoption.py)
		win0 = copy.deepcopy(win)
		tmp = []
		BF.analyse(copy.deepcopy(win), rel, xx, M12, tmp, set())
		need = BF.shortfall(tmp)
		if need > 0:
			BF.widen(win0, names, need + (need & 1))
			win = win0
			info["button_widen"] = need + (need & 1)
	BF.fit_layout(win, xx, M12, rel)
	return win, base, info


def apply_dyn_labels(win, base, game):
	def rec(n):
		if not isinstance(n, dict):
			return
		k = DYN_LABEL.get((base, n.get("name")))
		if k and k in game:
			n["text"] = game[k]
		for c in n.get("children", ()) or ():
			rec(c)
	rec(win)


# Layout-Texte, die der Code ersetzt: (Layout, Name) -> localeInfo-Schluessel (Quelle)
DYN_LABEL = {
	("questiondialog.py", "message"): None,
}


def collect(win, base, xx, game, rules, after):
	recs = []
	walk(win, None, xx, recs)
	for r in recs:
		r["_file"] = base
	found = []
	for r in recs:
		n = r["node"]
		if r["type"] == "board_with_titlebar" and n.get("title"):
			res = check_title(str(n["title"]), r["rect"][2] - 15, game, rules, after)
			res["where"] = r["name"]
			res["rec"] = r
			found.append(res)
		elif r["type"] == "text" and r["parent"] and r["parent"]["type"] == "titlebar":
			if n.get("fontsize") or n.get("fontname") or not str(n.get("text", "")).strip():
				continue
			if r["parent"]["rect"][2] <= 0:
				continue  # Breite setzt der Code (uirefine.py, uiattachmetin.py: nach dem Tooltip) - CODE_TITLES
			res = check_title(str(n["text"]), r["parent"]["rect"][2], game, rules, after)
			res["where"] = r["parent"]["name"] + "/" + r["name"]
			res["rec"] = r
			found.append(res)
		elif r["type"] == "text":
			res = check_label(r, recs, game, rules, after)
			if res:
				res["where"] = "/".join([a["name"] for a in reversed(list(ancestors(r)))][1:] + [r["name"]])
				res["rec"] = r
				found.append(res)
	return recs, found


RUNTIME_VISIBLE = ("board", "board_with_titlebar", "thinboard", "image", "expanded_image", "slotbar", "bar", "horizontalbar",
                   "button", "radio_button", "toggle_button", "dragbutton")


def runtime_caps(recs, game, rules):
	"""Nachbau ui.FitLabels (nur Geschwister, Elternrand) - Rueckgabe {id(rec): hoechste Breite}"""
	caps = {}
	for rec in recs:
		par = rec["parent"]
		if rec["type"] != "text" or not par or par["type"] == "titlebar":
			continue
		n = rec["node"]
		text = str(n.get("text", ""))
		if not text.strip() or rules["LabelIsPlaceholder"](text):
			continue
		M = font(text_font_spec(rec, game))
		tw = text_width(M, text)
		(l, t, w, h), al = label_rect(rec, tw, 14)
		anchor = rec["rect"][0] - par["rect"][0]
		obstacles = []
		others = []

		def flat(r0, depth):
			for c in r0["children"]:
				if c["type"] in rules["LABEL_SOLID_TYPES"]:
					others.append(c)
				elif c["type"] == "window" and depth < 3:
					flat(c, depth + 1)
		flat(par, 0)
		for o in others:
			if o is rec:
				continue
			if o["type"] == "text":
				if not str(o["node"].get("text", "")).strip():
					continue
				r, _ = label_rect(o, text_width(font(text_font_spec(o, game)), o["node"]["text"]), 14)
			else:
				r = o["rect"]
			ol, ot, ow, oh = r
			if ow > 0 and oh > 0 and min(t + h, ot + oh) - max(t, ot) >= 4:
				obstacles.append((ol - par["rect"][0], ow))
		pw = par["rect"][2]
		visible = par["type"] in RUNTIME_VISIBLE and pw >= rules["LABEL_MIN_IMAGE"]
		margin = rules["LABEL_EDGE_MARGIN"] if par["type"] in BOARDS else 0
		lo = hi = None
		inside = visible and 0 <= t + h // 2 - par["rect"][1] <= par["rect"][3]
		if inside and 0 <= anchor <= pw:
			lo, hi = margin, pw - margin
		elif inside:
			obstacles.append((0, pw))
		room = rules["LabelRoom"](anchor, al, tw, obstacles, lo, hi)
		if room is not None:
			caps[id(rec)] = room
	return caps


# Layouts, deren Code nach dem Laden ui.FitLabelsInTree aufruft (Quelle): Hindernisse im ganzen Fenster
TREE_FIT = {"helpwindow.py": "root/uihelp.py LoadDialogSinglePage", "helpwindow2.py": "root/uihelp.py LoadDialogMultiPage (je Seite)"}


def tree_caps(recs, game, rules):
	caps = {}
	for rec in recs:
		if rec["type"] != "text" or not rec["parent"] or rec["parent"]["type"] == "titlebar":
			continue
		text = str(rec["node"].get("text", ""))
		if not text.strip() or rules["LabelIsPlaceholder"](text):
			continue
		tw = text_width(font(text_font_spec(rec, game)), text)
		(l, t, w, h), al = label_rect(rec, tw, 14)
		anc = set(id(a) for a in ancestors(rec))
		obstacles = []
		for o in recs:
			if o is rec or id(o) in anc or o["type"] not in rules["LABEL_SOLID_TYPES"] or alternatives(rec, o):
				continue
			if o["type"] == "text":
				if not str(o["node"].get("text", "")).strip():
					continue
				r, _ = label_rect(o, text_width(font(text_font_spec(o, game)), o["node"]["text"]), 14)
			else:
				r = o["rect"]
			ol, ot, ow, oh = r
			if ow > 0 and oh > 0 and min(t + h, ot + oh) - max(t, ot) >= 4:
				obstacles.append((ol, ow))
		room = rules["LabelRoom"](rec["rect"][0], al, tw, obstacles, None, None)
		if room is not None:
			caps[id(rec)] = room
	return caps


def ellipsis(M, text, width):
	lo, hi = 0, len(text)
	while lo < hi:
		mid = (lo + hi + 1) // 2
		if M.width(text[:mid].rstrip() + "...") <= width:
			lo = mid
		else:
			hi = mid - 1
	return text[:lo].rstrip() + "..." if lo else "..."


def title_after(text, bar_width, game, rules):
	space = bar_width - rules["TITLE_CLOSE_SPACE"]
	spec = title_font_spec(game)
	if text_width(font(spec), text) <= space:
		return spec, text, False
	M = font(game.get("UI_DEF_FONT", "Tahoma:12"))
	if text_width(M, text) <= space:
		return "Tahoma", text, False
	return "Tahoma", ellipsis(M, text, space), True


# Titel, die der Code setzt: (Layout, Fenster-Name des Titels, localeInfo-Schluessel, Quelle)
CODE_TITLES = [
	("inputdialog.py", "Board", k, src) for (k, src) in (
		("GUILD_NAME", "root/game.py AskGuildName"), ("PRIVATE_SHOP_INPUT_NAME_DIALOG_TITLE", "root/interfacemodule.py"),
		("MESSENGER_ADD_FRIEND", "root/uimessenger.py"))] + [
	("inputdialogwithdescription.py", "Board", k, "root/introselect.py") for k in ("SELECT_CHANGE_NAME_TITLE", "INPUT_PRIVATE_CODE_DIALOG_TITLE")] + [
	("priceinputdialog.py", "Board", "PRIVATE_SHOP_INPUT_PRICE_DIALOG_TITLE", "root/uiprivateshopbuilder.py")] + [
	("pickmoneydialog.py", "board", k, src) for (k, src) in (
		("PICK_MONEY_TITLE", "root/uiinventory.py, root/uisafebox.py"), ("PICK_ITEM_TITLE", "root/uiinventory.py"),
		("EXCHANGE_MONEY", "root/uiexchange.py"), ("EXCHANGE_WON", "root/uiexchange.py"), ("GUILD_OFFER_EXP", "root/uiguild.py"),
		("GUILD_DEPOSIT", "root/uiguild.py"), ("GUILD_WITHDRAW", "root/uiguild.py"), ("GUILD_HEAL_GSP", "root/uiguild.py"))] + [
	("passworddialog.py", "titlebar", k, "root/interfacemodule.py -> uisafebox.PasswordDialog.SetTitle") for k in ("PASSWORD_TITLE", "MALL_PASSWORD_TITLE")] + [
	("registerwindow.py", "Board", "REGISTER_TITLE", "root/uiregister.py")] + [
	("marklistwindow.py", "board", "SYMBOLLIST_TITLE", "root/uiuploadmark.py")] + [
	("guildwindow.py", "Board", k, "root/uiguild.py SelectPage") for k in (
		"GUILD_TILE_INFO", "GUILD_TILE_BOARD", "GUILD_TILE_MEMBER", "GUILD_TILE_SKILL", "GUILD_TILE_GRADE")]


# Dialoge, die bei zu langem Titel aus dem Code breiter werden (Quelle)
CODE_TITLE_WIDEN = {"inputdialog.py": "root/uicommon.py InputDialog.SetTitle -> SetBoardWidth",
                    "inputdialogwithdescription.py": "root/uicommon.py InputDialog.SetTitle (geerbt)",
                    "pickmoneydialog.py": "root/uipickmoney.py __ApplyLayout"}


def code_titles(wins, game, xx, rules, after, wins_after=None):
	wins_after = wins_after or {}
	rows = []
	for (lay, where, key, src) in CODE_TITLES:
		if key not in game or lay not in wins:
			continue
		recs = wins[lay]
		r = [r for r in recs if r["name"] == where]
		if not r:
			continue
		r = r[0]
		bar = r["rect"][2] - 15 if r["type"] == "board_with_titlebar" else r["rect"][2]
		res = check_title(game[key], bar, game, rules, after)
		if res["over"] <= 0:
			continue
		row = {"file": "root (" + src + ")", "layout": lay, "where": where + " " + key, "kind": "title", "text": game[key],
		       "over": res["over"], "space": res["space"], "tw": res["tw"], "font": res["font"]}
		if after:
			if lay in CODE_TITLE_WIDEN:
				row.update(after_font=title_font_spec(game), shown=game[key], status="verbreitert", widen=res["over"])
			else:
				ra = [r2 for r2 in wins_after.get(lay, []) if r2["name"] == where]
				if ra:
					bar = ra[0]["rect"][2] - 15 if ra[0]["type"] == "board_with_titlebar" else ra[0]["rect"][2]
				f2, shown, cut = title_after(game[key], bar, game, rules)
				row.update(after_font=f2, shown=shown, status="gekuerzt" if cut else "passt")
		rows.append(row)
	return rows


# Layouts, die der Client nicht laedt bzw. Seiten, die nicht erreichbar sind (Quelle) - getrennt gezaehlt
UNUSED = {
	"fishingwindow.py": "kein LoadScriptFile in root/", "guildwindow_guildinfopage_jp.py": "kein LoadScriptFile in root/",
	"skillpointresetdialog.py": "kein LoadScriptFile in root/", "systemdialog_formall.py": "kein LoadScriptFile in root/",
	"taskbar_easter.py": "kein LoadScriptFile in root/", "taskbar_haloween.py": "kein LoadScriptFile in root/",
	"taskbar_valentine.py": "kein LoadScriptFile in root/",
	"guildwindow_baseinfopage.py": "root/uiguild.py: tabButtonDict[\"BASE_INFO\"].Disable() - Seite nicht erreichbar",
}


def run_locale(xx, files, rules, M12):
	iface = BF.read_locale(os.path.join(ASSETS, "locale/locale/%s/locale_interface.txt" % xx))
	game = BF.read_locale(os.path.join(ASSETS, "locale/locale/%s/locale_game.txt" % xx))
	BF.make_modules(xx, iface, game)
	rows = []
	wins = {}
	wins_after = {}
	for f in files:
		rel = os.path.relpath(f, ASSETS)
		b = os.path.basename(f)
		win, base, _ = analyse_file(f, rel, xx, game, M12, rules, False)
		if win is None:
			continue
		recs, found = collect(win, base, xx, game, rules, False)
		wins[b] = recs
		after = {}
		if rules:
			win2, _, info = analyse_file(f, rel, xx, game, M12, rules, True)
			recs2, found2 = collect(win2, base, xx, game, rules, True)
			wins_after[b] = recs2
			caps = runtime_caps(recs2, game, rules)
			if b in TREE_FIT:
				caps.update(tree_caps(recs2, game, rules))
			# Kuerzungen anwenden (die Nachpruefung sieht die gekuerzten Nachbarn)
			for r2 in recs2:
				if id(r2) in caps:
					n2 = r2["node"]
					n2["_full"] = n2["text"]
					n2["text"] = ellipsis(font(text_font_spec(r2, game)), str(n2["text"]), caps[id(r2)])
			for res in found2:
				after[(res["kind"], res["where"])] = (res, caps.get(id(res["rec"])), info)
			# Kuerzungen zur Laufzeit an Stellen, die vorher als passend galten (Kontrolle auf Fehlalarme)
			for r2 in recs2:
				if b in UNUSED:
					break
				if id(r2) in caps and not [1 for res in found if res["kind"] == "label" and res["rec"]["name"] == r2["name"]]:
					txt = str(r2["node"].get("_full", ""))
					if r2["name"] in CODE_NAMES:
						continue
					rows.append({"file": rel, "where": r2["name"], "kind": "extra_cap", "text": txt, "cap": caps[id(r2)]})
		for res in found:
			if res["kind"] == "title" and res["over"] <= 0:
				continue
			row = {"file": rel, "where": res["where"], "kind": res["kind"], "text": res["text"], "unused": UNUSED.get(b)}
			if res["kind"] == "title":
				row.update(over=res["over"], space=res["space"], tw=res["tw"], font=res["font"])
			else:
				row.update(tw=res["tw"], problems=[list(p) for p in res["problems"]])
			if rules:
				a = after.get((res["kind"], res["where"]))
				if res["kind"] == "title":
					rec2 = None
					for (k, w), v in after.items():
						if k == "title" and w == res["where"]:
							rec2 = v[0]["rec"]
					bar = (rec2 or res["rec"])["rect"][2] - 15 if (rec2 or res["rec"])["type"] == "board_with_titlebar" else (rec2 or res["rec"])["parent"]["rect"][2]
					f2, shown, cut = title_after(res["text"], bar, game, rules)
					wid = a[2]["widen"] if a else (v[2]["widen"] if rec2 else 0)
					row.update(after_font=f2, shown=shown, status="gekuerzt" if cut else ("verbreitert" if wid else "passt"),
					           widen=wid)
				elif a is None:
					row.update(status="verbreitert" if base in rules["LABEL_WIDEN_LAYOUTS"] else "passt")
				else:
					res2, cap, info = a
					# mit den gekuerzten Texten erneut pruefen (auch Nachbarn ausserhalb der Geschwister)
					chk = check_label(res2["rec"], recs2, game, rules, True)
					if cap is not None:
						row.update(status="gekuerzt", cap=cap, shown=res2["rec"]["node"]["text"])
					if chk:
						row.update(status="bleibt", rest=[list(p) for p in chk["problems"]])
					elif cap is None:
						row.update(status="passt")
			rows.append(row)
	rows.extend(code_titles(wins, game, xx, rules, bool(rules), wins_after))
	return rows


def main():
	M12 = BF.Measure(12)
	BF.UI = BF.load_ui_layout()
	rules = None if BASE_ONLY else load_ui_rules()
	shared = sorted(glob.glob(os.path.join(ASSETS, "uiscript/uiscript/*.py")))
	ae_own = {os.path.basename(f): f for f in glob.glob(os.path.join(ASSETS, "locale/locale/ae/ui/*.py"))}
	locales = LOCALES or BF.ALL_LOCALES
	result = {}
	tot = {}
	for xx in locales:
		files = [ae_own.get(os.path.basename(f), f) if xx == "ae" else f for f in shared]
		rows = run_locale(xx, files, rules, M12)
		result[xx] = rows
		live = [r for r in rows if r["kind"] in ("label", "title") and not r.get("unused")]
		cnt = {"label": len([r for r in live if r["kind"] == "label"]), "title": len([r for r in live if r["kind"] == "title"]),
		       "unused": len([r for r in rows if r.get("unused")])}
		for st in ("verbreitert", "passt", "gekuerzt", "bleibt"):
			cnt[st] = len([r for r in live if r.get("status") == st])
		cnt["extra_cap"] = len([r for r in rows if r["kind"] == "extra_cap"])
		for k, v in cnt.items():
			tot[k] = tot.get(k, 0) + v
		if rules:
			print("%s: vorher Beschriftungen %d, Titel %d (+%d in nicht geladenen/erreichbaren Layouts) -> nachher verbreitert %d, "
			      "passt %d, gekuerzt+Tooltip %d, bleibt %d; zusaetzlich gekuerzt %d"
			      % (xx, cnt["label"], cnt["title"], cnt["unused"], cnt["verbreitert"], cnt["passt"], cnt["gekuerzt"], cnt["bleibt"], cnt["extra_cap"]))
		else:
			print("%s: Beschriftungen %d, Titel %d (+%d in nicht geladenen/erreichbaren Layouts)" % (xx, cnt["label"], cnt["title"], cnt["unused"]))
		if DETAIL:
			for r in rows:
				if r.get("unused"):
					continue
				st = r.get("status", "")
				if r["kind"] == "title":
					print("   T %-34s %-40s %3d/%3d px (%s) %r -> %s %s" % (r["file"][-34:], r["where"][-40:], r["tw"], r["space"], r["font"],
					      r["text"], st, (r.get("after_font", "") + " " + repr(r.get("shown", ""))) if st == "gekuerzt" else r.get("after_font", "")))
				elif r["kind"] == "label":
					print("   L %-34s %-40s %3d px %s %r -> %s %s %s" % (r["file"][-34:], r["where"][-40:], r["tw"],
					      "; ".join("%s %s +%d" % tuple(p) for p in r["problems"]), r["text"], st, repr(r.get("shown", "")) if r.get("shown") else "",
					      "; ".join("%s %s +%d" % tuple(p) for p in r.get("rest", []))))
				else:
					print("   K %-34s %-40s %r -> %d px" % (r["file"][-34:], r["where"][-40:], r["text"], r["cap"]))
	if rules:
		print("Summe %d Sprachen: vorher Beschriftungen %d, Titel %d -> verbreitert %d, passt %d, gekuerzt %d, bleibt %d; zusaetzlich gekuerzt %d; "
		      "nicht geladen/erreichbar %d" % (len(locales), tot["label"], tot["title"], tot["verbreitert"], tot["passt"], tot["gekuerzt"],
		                                        tot["bleibt"], tot["extra_cap"], tot["unused"]))
	else:
		print("Summe %d Sprachen: Beschriftungen %d, Titel %d; nicht geladen/erreichbar %d" % (len(locales), tot["label"], tot["title"], tot["unused"]))
	if OUT_JSON:
		json.dump(result, open(OUT_JSON, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()
