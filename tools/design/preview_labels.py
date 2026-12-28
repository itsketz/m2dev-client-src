#!/usr/bin/env python3
"""cl:[C-DESIGN-j] SIMULATION (kein echter Client!): Beschriftungen und Fenstertitel vorher/nachher.

Baut die Fenster mit preview.SimI nach (Bilder aus dem Repo, Knopftext Wine-Tahoma, gewachsene Knoepfe aus
[C-DESIGN-i]); Beschriftungen in Wine-Tahoma 12 px, Titel in UI_TITLE_FONT (Cinzel 13 bzw. Tahoma). "vorher" = Stand
vor [C-DESIGN-j] (gleiche Rechnung wie label_fit.py ohne die neuen Regeln), "neu" = label_fit.py-Nachbau von
root/ui.py: WidenLayoutForLabels (einfache Dialoge breiter), FitLabels/SetMaxWidth ("..." + Tooltip), Titel
Titelschrift -> Tahoma -> "...". Gekuerzte Texte bekommen in der Simulation eine gelbe Punktlinie (= Tooltip-
Flaeche); je Bild wird ein Tooltip beispielhaft gezeigt.

Aufruf: PYTHONPATH=tools/design SW2_PREVIEW_OUT=/tmp/cdesign5/preview preview_labels.py [szene ...]
Szenen: optionen gilde charakter dialoge hilfe (ohne Angabe: alle)."""
import os
import sys

sys.argv, _scenes = sys.argv[:1], sys.argv[1:]
import label_fit as LF  # noqa: E402
import button_fit as BF  # noqa: E402
import preview as P  # noqa: E402
from PIL import ImageDraw, ImageFont  # noqa: E402

OUT = P.OUT
S = "uiscript/uiscript/"
RULES = LF.load_ui_rules()
M12 = BF.Measure(12)
BF.UI = BF.load_ui_layout()


def pil_font(spec, text):
	m = LF.font(spec)
	if [ch for ch in str(text) if ord(ch) not in m.cmap and ch not in " \t"]:
		face, _, size = spec.partition(":")
		return ImageFont.truetype(BF.FALLBACK, max(9, int(int(size or 12) * 0.92)), layout_engine=ImageFont.Layout.BASIC)
	return m.ft


class SimJ(P.SimI):
	def __init__(self, fit, xx, game):
		P.SimI.__init__(self, fit, xx)
		self.game = game
		self.tips = []

	def draw(self, c, e, px, py, pw, ph, hide=(), texts=None, ptype=None):
		t = e.get("type", "window")
		if t == "board_with_titlebar" and e.get("title"):
			title = e["title"]
			e2 = dict(e)
			e2["title"] = ""
			P.SimI.draw(self, c, e2, px, py, pw, ph, hide, texts, ptype)
			x, y, w, h = self.place(e, px, py, pw, ph)
			self.draw_title(c, e, x + 8, y + 7, w - 15, title)
			return
		if t != "text" or e.get("name") in hide:
			if e.get("text") and t in ("button", "radio_button", "toggle_button"):
				self.btn_font = pil_font("Tahoma:12", e.get("_sw2_text", e["text"]))  # Griechisch: DejaVu (Wine-Tahoma ohne)
			return P.SimI.draw(self, c, e, px, py, pw, ph, hide, texts, ptype)
		x, y, w, h = self.place(e, px, py, pw, ph)
		s = (texts or {}).get(e.get("name"), e.get("text", ""))
		if s:
			if ptype == "titlebar" and "fontsize" not in e and "fontname" not in e:
				self.draw_title(c, e, px, py, pw, s)
			else:
				spec = LF.text_font_spec({"node": e}, self.game)
				f = pil_font(spec, s)
				tw = LF.text_width(LF.font(spec), s)
				tx, ty = x, y
				al = "center" if e.get("all_align") else e.get("text_horizontal_align", "left")
				if e.get("all_align"):
					tx, ty = px + (pw - 0) // 2 + int(e.get("x", 0)), py + ph // 2 + int(e.get("y", 0)) - 7
				if al == "center":
					tx -= tw // 2
				elif al == "right":
					tx -= tw
				if e.get("text_vertical_align") == "center":
					ty = y - 7
				rgb = (int(e["r"] * 255), int(e["g"] * 255), int(e["b"] * 255)) if "r" in e else (218, 218, 218)
				self.text(c, tx, ty, s, rgb, f, outline=bool(e.get("outline")))
				if e.get("_full"):
					self.mark_cut(c, tx, ty, tw, e["_full"])
		for ch in e.get("children", ()):
			P.SimI.draw(self, c, ch, x, y, w, h, hide, texts, t)

	def draw_title(self, c, e, bx, by, bw, text):
		spec = LF.title_font_spec(self.game)
		shown, cut = text, False
		if self.fit:
			spec2, shown, cut = LF.title_after(text, bw, self.game, RULES)
			spec = spec if spec2 != "Tahoma" else self.game.get("UI_DEF_FONT", "Tahoma:12")
		else:
			if LF.text_width(LF.font(spec), text) > bw - 38:  # [C-DESIGN-f]: zu breit -> Tahoma
				spec = self.game.get("UI_DEF_FONT", "Tahoma:12")
		f = pil_font(spec, shown)
		tw = LF.text_width(LF.font(spec), shown)
		tx = bx + (bw - tw) // 2
		self.text(c, tx, by + 4 - 1, shown, self.title_rgb, f)
		if cut:
			self.mark_cut(c, tx, by + 3, tw, text)

	def mark_cut(self, c, x, y, w, full):
		d = ImageDraw.Draw(c)
		for k in range(0, max(1, w), 3):
			d.point((x + k, y + 14), fill=(230, 200, 40, 255))
		self.tips.append((x + w // 2, y - 19, full))

	def show_tip(self, c):
		if not self.tips:
			return
		x, y, full = self.tips[0]
		f = pil_font(self.game.get("UI_DEF_FONT", "Tahoma:12"), full)
		tw = int(f.getlength(full))
		self.text(c, x - tw // 2, y, full, (255, 255, 255), f, outline=True)


def build(rel, xx, tag, W, H, texts_dyn=None, title_override=None):
	"""Layout wie label_fit.run_locale: vorher (Stand [C-DESIGN-i]) bzw. neu (mit den [C-DESIGN-j]-Regeln)."""
	iface = BF.read_locale(os.path.join(LF.ASSETS, "locale/locale/%s/locale_interface.txt" % xx))
	game = BF.read_locale(os.path.join(LF.ASSETS, "locale/locale/%s/locale_game.txt" % xx))
	BF.make_modules(xx, iface, game)
	path = os.path.join(LF.ASSETS, rel)
	if xx == "ae" and os.path.exists(os.path.join(LF.ASSETS, "locale/locale/ae/ui", os.path.basename(rel))):
		path = os.path.join(LF.ASSETS, "locale/locale/ae/ui", os.path.basename(rel))

	def set_title(n):
		if isinstance(n, dict):
			if title_override and n.get("type") == "board_with_titlebar":
				n["title"] = title_override
			for ch in n.get("children", ()) or ():
				set_title(ch)
	after = tag != "vorher"
	if title_override and after:
		# Titel aus dem Code (uicommon.InputDialog.SetTitle usw.): vorher nur Tahoma-Rueckfall, neu wie im Code
		pass
	win, base, _ = LF.analyse_file(path, rel, xx, game, M12, RULES, after)
	set_title(win)
	if title_override and after and base in CODE_WIDEN:
		need = LF.text_width(LF.font(LF.title_font_spec(game)), title_override) - (int(win["width"]) - 15 - 38)
		if need > 0:
			need += need & 1
			CODE_WIDEN[base](win, need)
			BF.fit_layout(win, xx, M12, rel, W, H)
	if after:
		recs = []
		LF.walk(win, None, xx, recs)
		caps = LF.runtime_caps(recs, game, RULES)
		if base in LF.TREE_FIT:
			caps.update(LF.tree_caps(recs, game, RULES))
		for r in recs:
			if id(r) in caps:
				n = r["node"]
				n["_full"] = n["text"]
				n["text"] = LF.ellipsis(LF.font(LF.text_font_spec(r, game)), str(n["text"]), caps[id(r)])
	return win, game


def _widen_centered(win, need):
	# Nachbau der Dialog-Verbreiterung im Code (uicommon.InputDialog.SetTitle -> SetBoardWidth): alles mittig
	for n in [win] + list(win.get("children", ())):
		if isinstance(n, dict) and "width" in n:
			n["width"] = int(n["width"]) + need


def _widen_pickmoney(win, need):
	# root/uipickmoney.py SetTitleName: breiter, linksbuendiger Inhalt um need/2 nach rechts
	_widen_centered(win, need)
	for b in win["children"]:
		for ch in b.get("children", ()):
			if ch.get("name") in ("money_slot", "accept_button", "cancel_button"):
				ch["x"] = int(ch["x"]) + need // 2


CODE_WIDEN = {"inputdialog.py": _widen_centered, "inputdialogwithdescription.py": _widen_centered,
              "pickmoneydialog.py": _widen_pickmoney}


def scene(name, xx, tag, items, size, label):
	c = P.world_bg(size[0], size[1], 31)
	sim = None
	for it in items:
		rel, x, y = it[0], it[1], it[2]
		opt = it[3] if len(it) > 3 else {}
		win, game = build(rel, xx, tag, 1280, 720, title_override=opt.get("title"))
		sim = SimJ(tag != "vorher", xx, game)
		sim.window(c, win, 1280, 720, x=x, y=y, hide=opt.get("hide", ()), texts=opt.get("texts"))
		if tag != "vorher" and sim.tips and not getattr(scene, "_tipdone", False):
			sim.show_tip(c)
			scene._tipdone = True
	scene._tipdone = False
	P.mark(c, "SIMULATION %s [C-DESIGN-j] %s (%s) - Pillow-Nachbau, Wine-Tahoma 12 px, kein echter Client%s" % (
		tag, label, xx, "; gelb gepunktet = gekuerzt, Tooltip beim Ueberfahren" if tag != "vorher" else ""))
	out = "%s/j_%s_%s_%s.png" % (OUT, name, xx, tag)
	c.convert("RGB").save(out)
	print(out)


SCENES = {
	"optionen": (["ru", "gr", "de", "it"], [(S + "gameoptiondialog.py", 20, 30), (S + "systemoptiondialog.py", 420, 30)], (800, 470),
	             "Spieloptionen, Systemoptionen"),
	"gilde": (["ru", "gr", "fr", "de"], [(S + "declareguildwardialog.py", 20, 30), (S + "changegradenamedialog.py", 20, 250),
	                                           (S + "guildwindow.py", 400, 30, {"title": None}),
	                                           (S + "guildwindow_gradepage.py", 408, 60), (S + "buildguildbuildingwindow.py", 20, 380)],
	          (1000, 640), "Gildenkrieg, Rangname, Gildenfenster Raenge, Gildenbau"),
	"gilde_mitglieder": (["ru", "gr", "es"], [(S + "guildwindow.py", 20, 30), (S + "guildwindow_memberpage.py", 28, 60)], (420, 400),
	                     "Gildenfenster Mitglieder"),
	"charakter": (["ru", "gr", "pl", "de"], [(S + "characterwindow.py", 10, 30, {"hide": ("Character_Page", "Emoticon_Page", "Quest_Page", "Active_Skill_Group_Name")}),
	                                         (S + "dragonsoulwindow.py", 300, 30), (S + "dragonsoulrefinewindow.py", 640, 30)],
	              (1000, 600), "Fertigkeiten, Drachenstein-Fenster, Drachenstein-Verfeinerung"),
	"dialoge": (["fr", "ru", "gr", "de", "es"], [(S + "changepassworddialog.py", 20, 30), (S + "passworddialog.py", 20, 200),
	                                             (S + "questiondialog.py", 20, 420, {"texts": {"message": "Drachenherz lädt dich in seine Gruppe ein."}}),
	                                             (S + "marklistwindow.py", 390, 30), (S + "privateshopbuilder.py", 700, 30),
	                                             (S + "selectitemwindow.py", 700, 340), (S + "mallwindow.py", 980, 30)],
	            (1230, 640), "Passwort, Lager-Passwort, Frage, Gildenzeichen, Privatladen, Steinauswahl, Item-Shop-Lager"),
	"titel_code": (["de", "ru", "fr"], [(S + "inputdialog.py", 20, 30, {"title": "PRIVATE_SHOP_INPUT_NAME_DIALOG_TITLE"}),
	                                    (S + "inputdialogwithdescription.py", 280, 30, {"title": "SELECT_CHANGE_NAME_TITLE"}),
	                                    (S + "pickmoneydialog.py", 540, 30, {"title": "GUILD_HEAL_GSP"})], (800, 200),
	               "Titel aus dem Code: Ladenname, Namensaenderung, Drachengeist aufladen"),
	"hilfe": (["ru", "de", "fr"], [(S + "helpwindow.py", 0, -420)], (720, 300), "Hilfe-Overlay (Ausschnitt unten links)"),
}


def main():
	os.makedirs(OUT, exist_ok=True)
	for name in (_scenes or list(SCENES)):
		langs, items, size, label = SCENES[name]
		for xx in langs:
			game = BF.read_locale(os.path.join(LF.ASSETS, "locale/locale/%s/locale_game.txt" % xx))
			its = []
			for it in items:
				opt = dict(it[3]) if len(it) > 3 else {}
				if opt.get("title"):
					opt["title"] = game.get(opt["title"], opt["title"])
				elif "title" in opt:
					del opt["title"]
				its.append((it[0], it[1], it[2], opt))
			for tag in ("vorher", "neu"):
				scene(name, xx, tag, its, size, label)


if __name__ == "__main__":
	main()
