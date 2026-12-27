#!/usr/bin/env python3
"""cl:[C-DESIGN-f] Rauchtest (Linux, ohne Client): ui.GetTitleFontName/FitTitleFont/BoardWithTitleBar mit Attrappen
fuer wndMgr/app/grp. Aufruf: PYTHONDONTWRITEBYTECODE=1 smoke_title_font.py <cl/assets/root> <cl-Ordner>"""
import sys, types, os
sys.dont_write_bytecode = True  # kein __pycache__ in cl:assets/root
os.chdir(sys.argv[2])  # Client-Ordner (fonts/ relativ)
texts, fonts, calls = {}, {}, []
class WM(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("Register"):
            return lambda *a: object()
        if n == "SetText":
            return lambda h, t: texts.__setitem__(id(h), t)
        if n == "GetText":
            return lambda h: texts.get(id(h), "")
        if n == "SetFontName":
            return lambda h, f: (fonts.__setitem__(id(h), f), calls.append(("font", f)))
        if n == "GetTextSize":
            return lambda h: (int(len(texts.get(id(h), "")) * (9.5 if "Cinzel" in fonts.get(id(h), "") else 7.5)), 12)
        if n in ("GetWindowWidth", "GetWidth"):
            return lambda h: 0
        return lambda *a, **k: 0
class Any(types.ModuleType):
    def __getattr__(self, n):
        return lambda *a, **k: 0
for m in ("app", "ime", "grp", "snd", "item", "skill", "dbg", "guild"):
    sys.modules[m] = Any(m)
sys.modules["app"].IsRTL = lambda: False
sys.modules["grp"].GenerateColor = lambda r, g, b, a=1.0: 0
sys.modules["wndMgr"] = WM("wndMgr")
li = types.ModuleType("localeInfo"); li.UI_DEF_FONT = "Tahoma:12"; li.UI_TITLE_FONT = "Cinzel:13"; li.UI_CLOSE = "x"
sys.modules["localeInfo"] = li
sys.path.insert(0, sys.argv[1])
import ui
print("GetTitleFontName ->", ui.GetTitleFontName())
# Breite wie im Spiel nachbilden: Window.GetWidth aus SetSize merken
sizes = {}
orig_setsize = ui.Window.SetSize
def SetSize(self, w, h):
    sizes[id(self)] = (w, h); orig_setsize(self, w, h)
ui.Window.SetSize = SetSize
ui.Window.GetWidth = lambda self: sizes.get(id(self), (0, 0))[0]
b = ui.BoardWithTitleBar()
b.SetTitleName("Inventar")          # vor SetSize: Leiste 64 breit -> Fallback
print("vor SetSize:", fonts[id(b.titleName.hWnd)])
b.SetSize(176, 300)                  # danach passt Cinzel
print("nach SetSize 176:", fonts[id(b.titleName.hWnd)], repr(texts[id(b.titleName.hWnd)]))
b.SetTitleName("Privaten Laden einrichten - sehr langer Titel")
print("langer Titel:", fonts[id(b.titleName.hWnd)], repr(texts[id(b.titleName.hWnd)]))
li.UI_TITLE_FONT = "Tahoma:12"
print("ru/gr/ae:", ui.GetTitleFontName())
del li.UI_TITLE_FONT
print("ohne Schluessel:", ui.GetTitleFontName())
os.chdir("/tmp")
li.UI_TITLE_FONT = "Cinzel:13"
print("ohne fonts/cinzel.ttf:", ui.GetTitleFontName())
print("ok")
