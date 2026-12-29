"""[G-06] Schluesselpruefung Client: jede localeInfo.X-Referenz (root/*.py, uiscript/uiscript/*.py) und jeder
in localeinfo.py-Funktionen benutzte Gross-Name muss je Sprache als Schluessel oder als Name in localeinfo.py existieren;
dazu Kollisionen Schluessel == Funktionsname (ueberschreibt die Funktion bei LoadLocaleData).

[R2-15] aus der Arbeitsumgebung nach tools/python/ uebernommen und in die CI aufgenommen.
Aufruf: python3 -B keycheck_all.py [<m2dev-client>/assets] [-v]
  Pfad ohne Angabe: $M2DEV_CLIENT/assets, sonst ../m2dev-client/assets neben diesem Repo.
  Befunde werden mit keycheck_baseline.txt (bekannte, begruendete Luecken) verglichen:
  Exit 1 bei jedem NEUEN Befund; nicht mehr auftretende Baseline-Eintraege werden gemeldet."""
import ast, builtins, glob, os, re, sys, types
_ARGS = [a for a in sys.argv[1:] if not a.startswith('-')]
_HERE = os.path.dirname(os.path.abspath(__file__))
A = _ARGS[0] if _ARGS else os.path.join(os.environ.get('M2DEV_CLIENT') or
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))), 'm2dev-client'), 'assets')
for n in ('app', 'dbg'): sys.modules[n] = types.ModuleType(n)
sys.modules['app'].GetLocalePath = lambda: 'locale/en'; sys.modules['app'].GetLocalePathCommon = lambda: 'locale/common'
sys.modules['dbg'].TraceError = lambda *a: None; sys.modules['dbg'].Trace = lambda *a: None
builtins.pack_open = lambda f, m='r': open(f, m, encoding='utf-8')
src = open(A + '/root/localeinfo.py', encoding='utf-8').read()
tree = ast.parse(src)
defs, assigned = set(), set()
for node in tree.body:
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)): defs.add(node.name)
    elif isinstance(node, ast.Assign):
        for t in node.targets:
            for x in ast.walk(t):
                if isinstance(x, ast.Name): assigned.add(x.id)
    elif isinstance(node, (ast.Import, ast.ImportFrom)):
        for a in node.names: assigned.add((a.asname or a.name).split('.')[0])
    elif isinstance(node, (ast.If, ast.Try, ast.For, ast.With)):
        for x in ast.walk(node):
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store): assigned.add(x.id)
            if isinstance(x, ast.FunctionDef): defs.add(x.name)
for x in ast.walk(tree):
    if isinstance(x, ast.Global): assigned.update(x.names)
modnames = defs | assigned
# Namen in Funktionsruempfen (lesend), Grossbuchstaben
inner = {}
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef):
        local = {a.arg for a in node.args.args} | {x.id for x in ast.walk(node) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)} | {x.name for x in ast.walk(node) if isinstance(x, ast.FunctionDef)}
        for x in ast.walk(node):
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id.isupper() and x.id not in local and not hasattr(builtins, x.id):
                inner.setdefault(x.id, set()).add('localeinfo.py:%d' % x.lineno)
refs = {}
for f in sorted(glob.glob(A + '/root/*.py') + glob.glob(A + '/uiscript/uiscript/*.py')):
    for i, line in enumerate(open(f, encoding='utf-8', errors='replace'), 1):
        for mm in re.finditer(r'\blocaleInfo\.([A-Za-z_][A-Za-z0-9_]*)', line):
            refs.setdefault(mm.group(1), set()).add('%s:%d' % (f.split('/assets/')[1], i))
for k, v in inner.items(): refs.setdefault(k, set()).update(v)
ns = {'__name__': 'lc'}
try: exec(compile(src, 'localeinfo.py', 'exec'), ns)
except Exception as e: print('Hinweis beim Ausfuehren:', type(e).__name__, e)
LANGS = sorted(d.split('/')[-2] for d in glob.glob(A + '/locale/locale/*/') if glob.glob(d + 'locale_game.txt'))
total = 0; found = set()
for l in LANGS:
    d = {}; ns['LoadLocaleFile'](A + '/locale/locale/%s/locale_game.txt' % l, d)
    miss = sorted(k for k in refs if k not in d and k not in modnames)
    clash = sorted(k for k in d if k in defs)
    total += len(miss) + len(clash)
    found |= {(l, k, 'fehlend') for k in miss} | {(l, k, 'kollision') for k in clash}
    print('%-3s %4d Schluessel | fehlend %d %s | Kollision mit Funktion %d %s' % (l, len(d), len(miss), miss, len(clash), clash))
print('Sprachen: %d, Referenzen: %d, Befunde gesamt: %d' % (len(LANGS), len(refs), total))
# [R2-15] Vergleich mit den bekannten Befunden
base = set()
for line in open(os.path.join(_HERE, 'keycheck_baseline.txt'), encoding='utf-8'):
    parts = line.split('#')[0].split()
    if len(parts) >= 3: base.add(tuple(parts[:3]))
new = sorted(found - base); gone = sorted(base - found)
for f in new: print('NEU:', *f)
for f in gone: print('nicht mehr gefunden (Baseline-Eintrag entfernen):', *f)
print('Baseline: %d bekannt, %d neu, %d erledigt' % (len(found & base), len(new), len(gone)))
if not LANGS or not refs:
    print('FEHLER: keine Sprachen/Referenzen gefunden (Pfad %s?)' % A); sys.exit(2)
if new: sys.exit(1)
if '-v' in sys.argv:
    for k in sorted(refs):
        if any(k not in modnames for _ in [0]) and k in ('LOGIN_FAILURE_TIMEOUT', 'TOOLTIP_NEXT_SKILL_LEVEL_3') or k.startswith('REFINE_FAILURE'):
            print(k, sorted(refs[k])[:3])
