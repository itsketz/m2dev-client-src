#!/usr/bin/env python3
"""cl:[C-DESIGN-i] Knoepfe wachsen mit ihrem Text - statische Pruefung aller Text-Knoepfe.

Fuehrt alle Layouts (uiscript/uiscript/*.py, fuer ae zusaetzlich locale/ae/ui/*.py) mit den echten Texten jeder
Sprache aus (locale_interface.txt -> uiScriptLocale, locale_game.txt -> localeInfo), misst die Knopf-Beschriftung
mit Tahoma 12 px (wie UI_DEF_FONT, FreeType-Pixelgroesse 12, gehintete Vorschuebe) und vergleicht mit der Breite
des Knopfbildes (.sub-Rechteck bzw. Bildgroesse). Zusaetzlich die Knoepfe, die erst im Python-Code beschriftet
werden (Tabelle PY_SITES).

Ausgabe: je Sprache die Ueberlaeufe "vorher" (Text + 2*PAD > Bildbreite) und "nachher" (mit dem Mechanismus aus
root/ui.py: Knopf waechst mittig um die fehlenden Pixel, bleibt im Elternfenster) samt Konflikten nachher
(ragt aus dem Elternfenster, ueberdeckt einen Nachbarn).

Aufruf: button_fit.py [<m2dev-client/assets>] [--json out.json] [--locale de,ru] [--detail]
(auch als Modul fuer preview.py Schritt i: fit_layout())
Schrift: SW2_TAHOMA (Standard /tmp/cdesign4/winefonts/usr/share/wine/fonts/tahoma.ttf, Wine-Tahoma, metrisch
kompatibel zu MS Tahoma); fehlende Zeichen (Wine-Tahoma hat kein Griechisch) ueber DejaVu Sans, auf Tahoma-
Breite umgerechnet (Faktor aus dem lateinischen Alphabet)."""
import glob
import json
import os
import re
import struct
import sys
import types

from PIL import ImageFont


OUT_JSON = None
LOCALES = None
DETAIL = False
ASSETS = os.path.join(os.environ.get("M2DEV_CLIENT", "/home/claude/m2dev-client"), "assets")
if __name__ == "__main__":
	args = sys.argv[1:]
	DETAIL = "--detail" in args
	if DETAIL:
		args.remove("--detail")
	if "--json" in args:
		i = args.index("--json")
		OUT_JSON = args[i + 1]
		del args[i:i + 2]
	if "--locale" in args:
		i = args.index("--locale")
		LOCALES = args[i + 1].split(",")
		del args[i:i + 2]
	if args:
		ASSETS = os.path.abspath(args[0])

TAHOMA = os.environ.get("SW2_TAHOMA", "/tmp/cdesign4/winefonts/usr/share/wine/fonts/tahoma.ttf")
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ------------------------------------------------------------------ Schrift
class Measure:
	def __init__(self, size=12):
		from fontTools.ttLib import TTFont
		self.ft = ImageFont.truetype(TAHOMA, size, layout_engine=ImageFont.Layout.BASIC)
		self.fb = ImageFont.truetype(FALLBACK, size, layout_engine=ImageFont.Layout.BASIC)
		self.cmap = TTFont(TAHOMA).getBestCmap()
		latin = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
		self.ratio = self.ft.getlength(latin) / self.fb.getlength(latin)
		self.cache = {}

	def width(self, text):
		if text in self.cache:
			return self.cache[text]
		w = 0.0
		run = ""
		for ch in text:
			if ord(ch) in self.cmap or ch in " \t":
				run += ch
			else:
				if run:
					w += self.ft.getlength(run)
					run = ""
				w += self.fb.getlength(ch) * self.ratio
		if run:
			w += self.ft.getlength(run)
		w = int(-(-w // 1))
		self.cache[text] = w
		return w


# ------------------------------------------------------------------ Bildgroessen
index = {}
real = {}
for pack in os.listdir(ASSETS):
	top = os.path.join(ASSETS, pack)
	if not os.path.isdir(top):
		continue
	for dp, _, fns in os.walk(top):
		for fn in fns:
			full = os.path.join(dp, fn)
			rel = os.path.relpath(full, top).replace(os.sep, "/").lower()
			key = "d:/" + rel if rel.startswith("ymir work/") else rel
			index.setdefault(key, full)

_size_cache = {}


def file_size(full):
	low = full.lower()
	if low.endswith(".dds"):
		d = open(full, "rb").read(20)
		h, w = struct.unpack("<II", d[12:20])
		return (w, h)
	if low.endswith(".tga"):
		d = open(full, "rb").read(18)
		return struct.unpack("<HH", d[12:16])
	from PIL import Image
	with Image.open(full) as im:
		return im.size


def image_size(path, xx):
	if not isinstance(path, str):
		return None
	p = path.lower().replace("\\", "/")
	p = p.replace("locale/de/", "locale/%s/" % xx) if xx else p
	if p in _size_cache:
		return _size_cache[p]
	full = index.get(p)
	res = None
	if full:
		if p.endswith(".sub"):
			tok = {k.lower(): v for k, v in re.findall(r'^\s*(\w+)\s+"?([^"\r\n]+?)"?\s*$', open(full, errors="replace").read(), re.M)}
			try:
				l, t, r, b = (int(tok[k]) for k in ("left", "top", "right", "bottom"))
				res = (r - l, b - t)
			except Exception:
				res = None
		else:
			try:
				res = tuple(file_size(full))
			except Exception:
				res = None
	_size_cache[p] = res
	return res


# ------------------------------------------------------------------ Sprachen
def read_locale(path):
	d = {}
	try:
		for line in open(path, encoding="utf-8", errors="replace").read().splitlines():
			tok = line.split("\t")
			if len(tok) >= 2:
				d[tok[0]] = tok[1]
	except IOError:
		pass
	return d


ALL_LOCALES = sorted(os.path.basename(os.path.dirname(f)) for f in glob.glob(os.path.join(ASSETS, "locale/locale/*/locale_game.txt")))


class _Zero(int):
	def __call__(self, *a, **k):
		return _Zero(0)

	def __getattr__(self, n):
		return _Zero(0)


def make_modules(xx, iface, game):
	class Loc(types.ModuleType):
		def __getattr__(self, name):
			if name.endswith("_PATH"):
				sub = {"WINDOWS_PATH": "windows/", "SELECT_PATH": "select/", "EMPIRE_PATH": "empire/", "LOGIN_PATH": "login/",
				       "GUILD_PATH": "guild/", "MAPNAME_PATH": "mapname/", "LOCALE_UISCRIPT_PATH": ""}.get(name, "")
				return "locale/%s/ui/%s" % (xx, sub)
			return iface.get(name, "")

	class Info(types.ModuleType):
		def __getattr__(self, name):
			if name in game:
				return game[name]
			return _Zero(0)

	class Mod(types.ModuleType):
		def __getattr__(self, name):
			return _Zero(0)
	sys.modules["uiScriptLocale"] = Loc("uiScriptLocale")
	sys.modules["localeInfo"] = Info("localeInfo")
	for m in ("app", "item", "player", "grp", "chr", "constInfo", "net", "wndMgr", "skill", "ui", "uiScriptLocale_"):
		sys.modules[m] = Mod(m)


def run_layout(path, w, h, xx):
	g = {"SCREEN_WIDTH": w, "SCREEN_HEIGHT": h, "__builtins__": __builtins__, "PLAYER_NAME_MAX_LEN": 24,
	     "DRAGON_SOUL_EQUIPMENT_SLOT_START": 0, "LOCALE_PATH": "locale/%s" % xx, "LOCALE_PATH_COMMON": "locale/common"}
	exec(compile(open(path, "rb").read(), path, "exec"), g)
	return g.get("window")


# ------------------------------------------------------------------ Geometrie
BUTTON_TYPES = ("button", "radio_button", "toggle_button", "dragbutton")
SIZED = ("window", "board", "board_with_titlebar", "thinboard", "bar", "slotbar", "box", "editline", "listbox", "listbox2",
         "listboxex", "line", "titlebar", "horizontalbar", "slot", "grid_table", "candidate_list", "listbox_scroll", "scrollbar",
         "thin_scrollbar", "small_thin_scrollbar", "sliderbar", "gauge", "bar3d", "renderTarget")


def node_size(n, xx):
	t = n.get("type", "window")
	if t in BUTTON_TYPES:
		s = image_size(n.get("default_image"), xx)
		if s:
			return s
	if t in ("image", "expanded_image"):
		s = image_size(n.get("image"), xx)
		if s:
			sx = float(n.get("x_scale", 1.0)) if t == "expanded_image" else 1.0
			sy = float(n.get("y_scale", 1.0)) if t == "expanded_image" else 1.0
			return (int(s[0] * sx), int(s[1] * sy))
	if t == "ani_image" and n.get("images"):
		s = image_size(n["images"][0], xx)
		if s:
			return s
	if t == "grid_table":
		try:
			return (int(n["x_count"]) * int(n["x_step"]), int(n["y_count"]) * int(n["y_step"]))
		except Exception:
			pass
	try:
		return (int(n.get("width", 0)), int(n.get("height", 0)))
	except Exception:
		return (0, 0)


def walk(n, parent_rect, xx, out, path, siblings_out):
	"""parent_rect = (left, top, w, h) global. Haengt fuer jeden Knoten (dict, rect, parent_rect) an out an."""
	try:
		x, y = int(n.get("x", 0)), int(n.get("y", 0))
	except Exception:
		x, y = 0, 0
	w, h = node_size(n, xx)
	pl, pt, pw, ph = parent_rect
	al = n.get("horizontal_align", "left")
	if al == "center":
		left = pl + (pw - w) // 2 + x
	elif al == "right":
		left = pl + pw - x
	else:
		left = pl + x
	va = n.get("vertical_align", "top")
	if va == "center":
		top = pt + (ph - h) // 2 + y
	elif va == "bottom":
		top = pt + ph - y
	else:
		top = pt + y
	rect = (left, top, w, h)
	name = path + "/" + str(n.get("name", "?"))
	rec = {"node": n, "rect": rect, "parent": parent_rect, "path": name, "align": al, "children": []}
	out.append(rec)
	siblings_out.append(rec)
	for c in n.get("children", ()) or ():
		if isinstance(c, dict):
			walk(c, rect, xx, out, name, rec["children"])
	return rec


def load_ui_layout():
	"""ButtonGrowWidth/LayoutButtonRow und die Konstanten aus cl:assets/root/ui.py holen (gleiche Rechnung wie im Spiel)."""
	import ast
	src = open(os.path.join(ASSETS, "root/ui.py"), encoding="utf-8").read()
	tree = ast.parse(src)
	keep = []
	for node in tree.body:
		if isinstance(node, ast.FunctionDef) and node.name in ("ButtonGrowWidth", "LayoutButtonRow"):
			keep.append(node)
		elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
				and node.targets[0].id in ("BUTTON_TEXT_PAD", "BUTTON_EDGE_MARGIN", "BUTTON_ROW_GAP"):
			keep.append(node)
	mod = ast.Module(body=keep, type_ignores=[])
	g = {}
	exec(compile(mod, "ui.py[C-DESIGN-i]", "exec"), g)
	return g


UI = None


def text_rect(rec, M):
	"""Text-Knoten: Lage/Breite wie FitButtonRows (GetTextSize + text_horizontal_align)."""
	n = rec["node"]
	left, top, w, h = rec["rect"]
	tw = M.width(str(n.get("text", "")))
	al = n.get("text_horizontal_align", "left")
	if al == "center":
		left -= tw // 2
	elif al == "right":
		left -= tw
	return (left, top, tw, 14)


def fit_parent(sibs, M, xx):
	"""Nachbau FitButtonRows fuer eine Geschwister-Liste. Rueckgabe: Liste von Zeilen-Ergebnissen je gewachsenem Knopf."""
	out = []
	btns = []
	for rec in sibs:
		n = rec["node"]
		if n.get("type") in BUTTON_TYPES and n.get("text") and image_size(n.get("default_image"), xx):
			tw = M.width(str(n["text"]))
			g = UI["ButtonGrowWidth"](tw, rec["rect"][2])
			btns.append((rec, tw, g))
	grown = [b for b in btns if b[2] > 0]
	if not grown:
		return out
	pl, pt, pw, ph = sibs[0]["parent"]
	done = set()

	def local(r):
		return (r[0] - pl, r[1] - pt, r[2], r[3])
	for (g_rec, g_tw, g_g) in grown:
		if id(g_rec) in done:
			continue
		gl, gt, gw, gh = local(g_rec["rect"])
		row = [b for b in btns if b[0] is g_rec or (local(b[0]["rect"])[1] < gt + gh and gt < local(b[0]["rect"])[1] + local(b[0]["rect"])[3])]
		for b in row:
			done.add(id(b[0]))
		items = [(local(b[0]["rect"])[0], b[0]["rect"][2], b[0]["rect"][2] + b[2]) for b in row]
		obstacles = []
		obs_names = []
		for o in sibs:
			if [1 for b in row if b[0] is o]:
				continue
			if (os.path.basename(o["path"].split(".py/")[0] + ".py"), o["node"].get("name")) in HIDDEN:
				continue
			r = text_rect(o, M) if o["node"].get("type") == "text" else o["rect"]
			l, t, w, h = local(r)
			if w > 0 and h > 0 and t < gt + gh and gt < t + h:
				obstacles.append((l, w, o["node"].get("type") == "text"))
				obs_names.append(o["node"].get("name"))
		lefts, ok, caps = UI["LayoutButtonRow"](items, obstacles, pw)
		# Pruefung nachher: Ueberlappung untereinander / mit Hindernissen / Elternrand
		conflicts = []
		final = [(lefts[k], caps[k] or max(items[k][1], items[k][2])) for k in range(len(row))]
		for k in range(len(row)):
			l, w = final[k]
			if pw and (l < 0 or l + w > pw):
				conflicts.append("ragt aus dem Elternfenster (%d..%d von %d)" % (l, l + w, pw))
			for j in range(k + 1, len(row)):
				l2, w2 = final[j]
				alt = items[k][0] < items[j][0] + items[j][1] and items[j][0] < items[k][0] + items[k][1]
				if not alt and l < l2 + w2 and l2 < l + w:
					conflicts.append("ueberdeckt %s" % row[j][0]["node"].get("name"))
			for ob, on in zip(obstacles, obs_names):
				ol, ow = ob[0], ob[1]
				ob_under = l + 0 < ol + ow and ol < items[k][0] + items[k][1] and items[k][0] < ol + ow
				if not ob_under and l < ol + ow and ol < l + w:
					conflicts.append("ueberdeckt %s" % on)
		moved = [row[k][0]["node"].get("name") for k in range(len(row)) if lefts[k] != items[k][0] and row[k][2] == 0]
		for k, b in enumerate(row):
			b[0]["node"]["_sw2_dx"] = lefts[k] - items[k][0]
			b[0]["node"]["_sw2_w"] = caps[k] or max(items[k][1], items[k][2])
			b[0]["node"]["_sw2_cap"] = caps[k]
		for k, b in enumerate(row):
			if b[2] > 0:
				out.append({"rec": b[0], "tw": b[1], "grow": b[2], "new_left": lefts[k], "ok": ok, "cap": caps[k],
				            "conflicts": sorted(set(conflicts)), "moved": moved})
	return out


# Layout-Knoepfe, deren Text der Python-Code ersetzt: (Layout, Knopf) -> moegliche localeInfo-Schluessel
# (gemessen wird der breiteste - ungünstigster Fall); Quelle in Klammern
DYN = {
	("loginwindow.py", "RegisterButton"): ["REGISTER_BUTTON"],  # root/intrologin.py
	("loginwindow.py", "ServerExitButton"): ["UI_CLOSE"],  # root/intrologin.py
	("registerwindow.py", "AcceptButton"): ["REGISTER_SUBMIT"],  # root/uiregister.py
	("registerwindow.py", "CancelButton"): ["REGISTER_CANCEL"],  # root/uiregister.py
	("questiondialog.py", "accept"): ["UI_ACCEPT"],  # root/game.py SetAcceptText (Gruppenanfrage)
	("questiondialog.py", "cancel"): ["UI_DENY"],
	("popupdialog.py", "accept"): ["UI_CANCEL", "UI_OK"],  # root/networkmodule.py PopupDialog.Open
}


# Fenster, die nur statt der Knoepfe sichtbar sind (kein Hindernis): (Layout, Name)
HIDDEN = {("characterwindow.py", "Active_Skill_Group_Name")}  # root/uicharacter.py: Hide(), wenn die Gruppenknoepfe sichtbar sind

# Szenarien: alternative Textsaetze fuer ein Layout (je eines wird gemessen), z. B. je Klasse
SCENARIOS = {
	# root/uicharacter.py __SetSkillGroupName: (a) noch keine Gruppe: Gruppe 1 + 2; (b) Gruppe gewaehlt + Reiten:
	# Gruppenname (Knopf 1) + Reiten (Knopf 3 auf x 50); (c) selten: noch keine Gruppe + Reiten: alle drei
	"characterwindow.py": [
		{"Skill_Group_Button_1": "SKILL_GROUP_%s_1" % j, "Skill_Group_Button_2": "SKILL_GROUP_%s_2" % j, "_hide": ["Skill_Group_Button_3"]}
		for j in ("WARRIOR", "ASSASSIN", "SURA", "SHAMAN")] + [
		{"Skill_Group_Button_1": "SKILL_GROUP_%s_%d" % (j, g), "Skill_Group_Button_3": "SKILL_GROUP_HORSE", "_hide": ["Skill_Group_Button_2"],
		 "_x": {"Skill_Group_Button_3": 50}} for j in ("WARRIOR", "ASSASSIN", "SURA", "SHAMAN") for g in (1, 2)] + [
		{"Skill_Group_Button_1": "SKILL_GROUP_%s_1" % j, "Skill_Group_Button_2": "SKILL_GROUP_%s_2" % j, "Skill_Group_Button_3": "SKILL_GROUP_HORSE",
		 "_tag": "selten"} for j in ("WARRIOR", "ASSASSIN", "SURA", "SHAMAN")],
}


def apply_scenario(win, scen, game):
	def rec(n):
		if not isinstance(n, dict):
			return
		name = n.get("name")
		k = scen.get(name)
		if isinstance(k, str) and k in game:
			n["text"] = game[k]
		if name in scen.get("_x", {}):
			n["x"] = scen["_x"][name]
		kids = [c for c in (n.get("children", ()) or ()) if not (isinstance(c, dict) and c.get("name") in scen.get("_hide", ()))]
		if "children" in n:
			n["children"] = tuple(kids)
		for c in kids:
			rec(c)
	rec(win)


# Texte (keine Knoepfe), die der Code vor dem Anzeigen setzt: (Layout, Name) -> Text
DYN_TEXT = {
	("loginwindow.py", "ConnectName"): "Metin2, CH1 ",  # root/intrologin.py Z. 1038 "%s, %s " mit serverinfo.SERVER_NAME/CH1_NAME
}


def apply_dyn(win, base, game, M):
	def rec(n):
		if not isinstance(n, dict):
			return
		if (base, n.get("name")) in DYN_TEXT:
			n["text"] = DYN_TEXT[(base, n.get("name"))]
		keys = DYN.get((base, n.get("name")))
		if keys:
			alts = [game[k] for k in keys if k in game]
			if alts:
				n["text"] = max(alts, key=M.width)
		for c in n.get("children", ()) or ():
			rec(c)
	rec(win)


# Knoepfe, die erst im Python-Code angelegt und beschriftet werden: (Datei, Stelle, Bild, Textquelle, Schluessel)
PY_SITES = [
	# root/uitarget.py Zielfenster (mittig, Abstand 68 px - seit [C-DESIGN-i] Abstand nach breitestem Knopf)
	] + [("root/uitarget.py", "TargetBoard " + k, "d:/ymir work/ui/public/small_thin_button_01.sub", "game", k) for k in (
		"TARGET_BUTTON_WHISPER", "TARGET_BUTTON_EXCHANGE", "TARGET_BUTTON_FIGHT", "TARGET_BUTTON_ACCEPT_FIGHT", "TARGET_BUTTON_AVENGE",
		"TARGET_BUTTON_FRIEND", "TARGET_BUTTON_INVITE_PARTY", "TARGET_BUTTON_LEAVE_PARTY", "TARGET_BUTTON_EXCLUDE",
		"TARGET_BUTTON_INVITE_GUILD", "TARGET_BUTTON_REMOVE_GUILD", "TARGET_BUTTON_DISMOUNT", "TARGET_BUTTON_EXIT_OBSERVER",
		"TARGET_BUTTON_VIEW_EQUIPMENT", "TARGET_BUTTON_REQUEST_ENTER_PARTY", "TARGET_BUTTON_BUILDING_DESTROY")] + [
	# root/uichat.py Chatprotokoll-Filter (xsmall, Schritt 48 px - seit [C-DESIGN-i] nebeneinander nach Breite)
	] + [("root/uichat.py", "ChatLogWindow " + k, "d:/ymir work/ui/public/xsmall_button_01.sub", "game", k) for k in (
		"CHAT_ALL", "CHAT_NORMAL", "CHAT_PARTY", "CHAT_GUILD", "CHAT_SHOUT", "CHAT_INFORMATION", "CHAT_NOTICE")] + [
	# root/uiparty.py Erfahrungsverteilung (large)
	("root/uiparty.py", "PartyMenu level", "d:/ymir work/ui/public/large_button_01.sub", "game", "PARTY_EXP_DISTRIBUTION_MODE_LEVEL"),
	("root/uiparty.py", "PartyMenu parity", "d:/ymir work/ui/public/large_button_01.sub", "game", "PARTY_EXP_DISTRIBUTION_MODE_PARITY"),
]


# einfache Dialoge, die bei zu langen Knopfzeilen breiter werden (Nachbau, Quelle in Klammern): Layout -> Fensternamen
WIDEN = {"gameoptiondialog.py": ("GameOptionDialog", "board", "titlebar")}  # root/uigameoption.py __Load


def shortfall(rows):
	per = {}
	for r in rows:
		if r.get("cap"):
			key = r["path"].rsplit("/", 1)[0]
			per[key] = per.get(key, 0) + r["new_w"] - r["cap"]
	return max(per.values()) if per else 0


def widen(win, names, need):
	def rec(n):
		if isinstance(n, dict):
			if n.get("name") in names and "width" in n:
				n["width"] = int(n["width"]) + need
			for c in n.get("children", ()) or ():
				rec(c)
	rec(win)


def analyse(win, rel, xx, M, rows, seen):
	recs = []
	root_sib = []
	walk(win, (0, 0, 1280, 720), xx, recs, rel, root_sib)
	# Geschwister-Listen aufbauen
	def sib_lists(rec, acc):
		acc.append(rec["children"])
		for c in rec["children"]:
			sib_lists(c, acc)
	lists = [root_sib]
	for r in root_sib:
		sib_lists(r, lists)
	for sibs in lists:
		if not sibs:
			continue
		for res in fit_parent(sibs, M, xx):
			rec = res["rec"]
			n = rec["node"]
			text = str(n["text"])
			key = (rel, rec["path"], text)
			if key in seen:
				continue
			seen.add(key)
			rows.append({"file": rel, "path": rec["path"].split("/", 1)[1], "text": text, "image": n.get("default_image"),
			             "w": rec["rect"][2], "tw": res["tw"], "grow": res["grow"], "new_w": rec["rect"][2] + res["grow"],
			             "conflicts": res["conflicts"], "moved": res["moved"], "cap": res["cap"]})


def ellipsis(text, width, M):
	"""Nachbau Button.SetMaxWidth: Text mit "..." kuerzen, bis er in width - 2*PAD passt."""
	limit = width - 2 * UI["BUTTON_TEXT_PAD"]
	lo, hi = 0, len(text)
	while lo < hi:
		mid = (lo + hi + 1) // 2
		if M.width(text[:mid].rstrip() + "...") <= limit:
			lo = mid
		else:
			hi = mid - 1
	return text[:lo].rstrip() + "..."


def fit_layout(win, xx, M, rel="layout.py", W=1280, H=720):
	"""Fuer preview.py: Layout-Baum (mit den Texten der Sprache xx) wie im Spiel verteilen; jeder beschriftete Knopf
	bekommt _sw2_dx (Verschiebung), _sw2_w (Breite), _sw2_text (angezeigter Text, ggf. gekuerzt)."""
	global UI
	if UI is None:
		UI = load_ui_layout()
	recs = []
	root_sib = []
	walk(win, (0, 0, W, H), xx, recs, rel, root_sib)
	lists = [root_sib] + [r["children"] for r in recs]
	for sibs in lists:
		if sibs:
			fit_parent(sibs, M, xx)
	for r in recs:
		n = r["node"]
		if n.get("_sw2_cap"):
			n["_sw2_text"] = ellipsis(str(n["text"]), n["_sw2_cap"], M)
	return win


def main():
	global UI
	UI = load_ui_layout()
	M = Measure(12)
	shared = sorted(glob.glob(os.path.join(ASSETS, "uiscript/uiscript/*.py")))
	ae_own = {os.path.basename(f): f for f in glob.glob(os.path.join(ASSETS, "locale/locale/ae/ui/*.py"))}
	result = {}
	locales = LOCALES or ALL_LOCALES
	for xx in locales:
		iface = read_locale(os.path.join(ASSETS, "locale/locale/%s/locale_interface.txt" % xx))
		game = read_locale(os.path.join(ASSETS, "locale/locale/%s/locale_game.txt" % xx))
		make_modules(xx, iface, game)
		files = []
		for f in shared:
			b = os.path.basename(f)
			files.append(ae_own.get(b, f) if xx == "ae" else f)
		rows = []
		seen = set()
		for f in files:
			rel = os.path.relpath(f, ASSETS)
			for scen in SCENARIOS.get(os.path.basename(f), [None]):
				try:
					win = run_layout(f, 1280, 720, xx)
				except Exception:
					break
				if not isinstance(win, dict):
					break
				apply_dyn(win, os.path.basename(f), game, M)
				if scen:
					apply_scenario(win, scen, game)
				tag = rel + ("[%s]" % scen["_tag"] if scen and scen.get("_tag") else "")
				names = WIDEN.get(os.path.basename(f))
				if names:
					import copy
					win0 = copy.deepcopy(win)
					tmp = []
					analyse(win, tag, xx, M, tmp, set())
					need = shortfall(tmp)
					if need > 0:
						widen(win0, names, need + (need & 1))
						win = win0
				analyse(win, tag, xx, M, rows, seen)
		# Python-Stellen
		for (fn, site, img, src, key) in PY_SITES:
			if img is None:
				continue
			text = (game if src == "game" else iface).get(key, key)
			s = image_size(img, xx)
			if not s:
				continue
			tw = M.width(text)
			g = UI["ButtonGrowWidth"](tw, s[0])
			if g:
				rows.append({"file": fn, "path": site, "text": text, "image": img, "w": s[0], "tw": tw, "grow": g,
				             "new_w": s[0] + g, "conflicts": [], "moved": [], "cap": None})
		result[xx] = rows
	total_b = total_c = total_k = 0
	for xx in locales:
		rows = result[xx]
		conf = [r for r in rows if r["conflicts"]]
		capped = [r for r in rows if r.get("cap")]
		total_b += len(rows)
		total_c += len(conf)
		total_k += len(capped)
		print("%s: vorher %d Ueberlaeufe -> nachher 0 Ueberlaeufe; gewachsen %d, davon gekuerzt (Platz reicht nicht, Tooltip) %d; Konflikte %d"
		      % (xx, len(rows), len(rows) - len(capped), len(capped), len(conf)))
		if DETAIL:
			for r in rows:
				print("   %-34s %-36s %3d px Text / %3d px Knopf -> %3d%s  %r %s" % (r["file"][-34:], r["path"][-36:], r["tw"], r["w"], r.get("cap") or r["new_w"],
				      " (gekuerzt, voll %d)" % r["new_w"] if r.get("cap") else "", r["text"], "; ".join(r["conflicts"])))
	print("Summe: %d Ueberlaeufe vorher in %d Sprachen; nachher gekuerzt %d, Konflikte %d" % (total_b, len(locales), total_k, total_c))
	if OUT_JSON:
		json.dump(result, open(OUT_JSON, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()
