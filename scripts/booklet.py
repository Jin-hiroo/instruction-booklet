"""Builds a picture-led instruction booklet (PDF) from a JSON file that lists parts and steps, and checks it.

    python booklet.py plan.json                 -> booklet.pdf and report.json beside the plan (trial runs write report.check.json, report.part.json)
    python booklet.py plan.json --check         only the checks of steps and parts, no PDF (fast; room on the page is checked while drawing)
    python booklet.py plan.json --steps 4-9     only the pages with these steps, as <out>.part.pdf (for trying things out)
    python booklet.py plan.json --pages DIR     also every page as a picture (needs pypdfium2), for the reading test

The format of the plan is in references/plan-format.md. Exit code 1: the report has errors."""
import argparse, colorsys, functools, json, os, re, sys, time, unicodedata, zlib
from collections import Counter, OrderedDict
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R

HERE = os.path.dirname(os.path.abspath(__file__)); PW, PH = 765.354, 544.252; M = 14.2      # page and margin in points, as measured (270 x 192 mm)
THEME = dict(background='#e3e3e3', green='#009948', second='#c2007a', red='#e3000b', bar='#a9a3a0', bar_done='#666561', dpi=200, max_scale=2.0, icon_scale=1.1, highlight='auto', legend=True, wordless=True, per_page=4,
             font=os.path.join(HERE, '..', 'assets', 'Poppins-Light.ttf'), font_bold=os.path.join(HERE, '..', 'assets', 'Poppins-Medium.ttf'), max_parts=7, max_kinds=4)
FOOT = PH - 32      # nothing of a step below this line
VIEWS = dict(front=(-90, 0), back=(90, 0), left=(180, 0), right=(0, 0), top=(-90, 90), bottom=(-90, -90))      # straight on: holes can be counted, and what must line up lines up
REAL = 72 / 25.4      # points per mm in real size
RULER, RULER_H = (PW - 2 * M - 12) / 72 * 25.4, (PH - 112) / 72 * 25.4      # the largest part that fits on a page in real size, mm


class Plan(Exception): pass


UNITS = '(?:(?:in|ft)[ \u00b7\u22c5-]?lbf?|N m|mm[\u00b2\u00b3]|cm[\u00b2\u00b3]|m[\u00b2\u00b3]|mm|cm|km|\u00b5m|\u03bcm|m|inch|in|ft|N[\u00b7\u22c5]m|Nm|N|ms|min|s|h|\u00b0C|\u00b0F|C|mV|kV|V|mAh|mA|\u00b5A|\u03bcA|Ah|A|kW|mW|W|[kM]?[\u03a9\u2126]|[kM]?Hz|m[lL]|[lL]|mg|kg|g|oz|lb|AWG|rpm|[\u00b5\u03bcnp]?F|bar|k?Pa|dB|x|%)'
PART = '[\u00bc-\u00be\u2150-\u215e]'      # one half and so on as a single sign
NUM = rf'(?:\d+(?:\s+|-)\d+[/\u2044]\d+|(?:\d+[\s-]?)?{PART}|\d+(?:[.,]\d+)?(?:[/\u2044]\d+)?|[.,]\d+)'
QTY = rf'{NUM}(?:\s?{UNITS}(?![^\W_]))?'      # 2.5 mm, .5 mm, 1/8 in, 1 1/2 in
NAMES = set('GND VCC VDD VSS VIN VBUS USB SDA SCL MOSI MISO SCK PWM CLK DATA LED RST COM'.split())      # as they stand on boards
NO_NAMES = set('DO NO GO ON UP IN TO OF IF IT IS BE AT BY OR WE AN AS SO'.split())
TOOLS = (('ruler', 'tape measure|measuring tape|(?:steel )?ruler?'), ('knife', '(?:utility |craft )?knife|scalpel'), ('hex_key', 'hex(?:agon)? key|allen key'), ('screwdriver', 'screwdriver'), ('cutters', '(?:side |wire |flush )?cutters'), ('saw', '(?:hack)?saw'), ('file', 'file'), ('caliper', 'call?ipers?'), ('square', '(?:set |try )?square'), ('scale', '(?:luggage |spring )?scale'),
         ('tape', 'tape'), ('glue', 'glue'), ('drill', 'drill(?: bit)?'), ('pliers', 'pliers'), ('iron', '(?:soldering )?iron'), ('brush', '(?:paint ?)?brush'), ('wrench', '(?:open.end )?(?:wrench|spanner)'), ('hammer', 'hammer'), ('pen', 'pen|pencil|marker'), ('computer', 'computer|laptop|pc'))      # whole names (English) that have a picture; whatever else a name says would be lost, so then it has none. Others: "icons" in the plan


def plain(text, printed=()):
    """True if there is no word in it: numbers with units, sizes (M3), short names as they stand on a board (GND, A0), or exactly what a part has printed on it."""
    if text.strip() in printed: return True
    text = re.sub(r'((?:(?<![^\W_])|(?<=\d[xX\u00d7]))[\d\u00bc-\u00be\u2150-\u215e][\d.,/\u2044\u00bc-\u00be\u2150-\u215e]*)(\s*)(MM|CM|IN)(?![^\W_])', lambda z: z[1] + ' ' * bool(z[2]) + z[3].lower(), re.sub(r'(?<![^\W_])((?:M?\d[\d.,]*[xX])+)(?=[\d.,])', lambda z: z[0].replace('X', 'x'), text), flags=re.I)      # units in capitals; "X1 CM" are two names, no length
    rest = re.sub(rf'(?<![^\W_]){QTY}(?![^\W_])', ' ', re.sub(r'\s+[x\u00d7]\s+(?=[\d.,])|(?<=\d)[x\u00d7](?=[\d.,])|[\u00d8\u2300]', ' ', text))
    for w in re.split(r'[\s,;:/()+=<>\u2264\u2265\u00b1\u00d7\u00b0"\'\u2013\u2212~#\u2044-]+', rest):
        w = w.strip('.!?')
        if not any(z.isalpha() for z in w) or w in NAMES: continue
        if not re.fullmatch(r'[A-Z]|(?:GPIO|[A-Z]{1,3})\d[\d.,]*[A-Za-z]?|\d[A-Z]\d', w) and not (re.fullmatch('[A-Z]{2}', w) and w not in NO_NAMES): return False
    return True


def amount(text):
    """The number and the unit of a size."""
    m = re.match(NUM, text); v = 0.
    for z in re.split(r'[\s-]+', m[0].replace('\u2044', '/')):
        for y in re.findall(rf'{PART}|[^\u00bc-\u00be\u2150-\u215e]+', z): a, _, b = y.replace(',', '.').partition('/'); v += unicodedata.numeric(y) if re.fullmatch(PART, y) else float(a) / (float(b or 1) or 1)
    return v, text[m.end():].strip()


def over_zero(text): return any(not z.strip('0.,') for z in re.findall(r'\d\s*[/\u2044]\s*(\d+(?:[.,]\d+)*|[.,]\d+)', text))      # 1/0 in and 1/0.0 in are no sizes


def bare(text, ranges=2):
    """A size without words, if nothing is lost by it: "17.5 to 18.0 mm" -> "17.5 - 18.0 mm", "at most 3 mm" -> "\u2264 3 mm".
    ranges: 2 a dimension; 1 no "from ... to", which may be a change; 0 none (in a table "1 to 4" may be a wire)."""
    if re.search(r'(?<![\w.])[-\u2212\u2013]\s?[\d.,]', text): return text      # below zero: a dash between two numbers could be misread
    def span(m):      # only a range: "from 5 V to 3 V" may be a way or a change
        (a, u), (b, v) = amount(m[1]), amount(m[2]); return f'{m[1]} - {m[2]}' if a < b and u in ('', v) else m[0]
    if ranges == 2 or ranges and not re.search(r'(?i)\bfrom\b', text): text = re.sub(rf'(?:\b[Ff]rom\s+)?(?<![^\W_])({QTY})\s+to\s+({QTY})(?![^\W_])', span, text)
    n = rf'(?=\.?\d|{PART})'; text = re.sub(rf'(?i)\bat least\s+{n}', '\u2265 ', re.sub(rf'(?i)^([^\d\u00bc-\u00be\u2150-\u215e]*)\bmin(?:imum|\.)?\s+{n}', '\\1\u2265 ', text))      # behind a number it may be minutes
    return re.sub(rf'(?i)\b(?:at most|up to|max(?:imum|\.)?)\s+{n}', '\u2264 ', text)


def trimmed(z):
    """Without the commas and the brackets that stood between a name and its size; "5 mm (3/16 in)" keeps its own."""
    z = z.strip(' ,;'); return z[1:-1].strip() if re.fullmatch(r'\([^()]*\)', z) else z


@functools.lru_cache(4096)
def size_in(name):
    """The size in a name, as it is written, and whether it is surely the whole size: "Screw M3 x 16" -> ("M3 x 16", True)."""
    W = bare(name, 1).split(); digits = lambda s: sum(z.isnumeric() for z in s)
    if not digits(name): return '', True
    if len(W) > 12: return '', False
    size, end = max(((' '.join(W[i:j]), j) for i in range(len(W)) for j in range(i + 1, len(W) + 1) if digits(''.join(W[i:j])) and plain(' '.join(W[i:j]))), key=lambda q: len(q[0]), default=('', 0))
    rest = ' '.join(W[:end])[:len(' '.join(W[:end])) - len(size)] if size else ''; limit = re.search(r'(?i)\b(?:than|exceed(?:ing)?|limit(?:ed)?|under|over|above|below|about|approx|from|to|least|most|min|minimum|max|maximum|not?|without|bis|maximal|minimal|mindestens)\b', rest)      # anywhere in the name it may change the size: "maximum of 5 Nm", "max torque 5 Nm"
    size = trimmed(size); return size, not limit and digits(size) == digits(name) and end == len(W) and size.count('(') == size.count(')')      # a word behind the number may belong to its unit


GEAR = (('eyes', '(?:safety |protective )?(?:glasses|goggles)'), ('gloves', '(?:safety |protective |work )?gloves'), ('mask', '(?:dust )?mask'))
def gear(text):
    """What to wear: the pictures for it if they say all of it ("no gloves" must not show gloves), else none."""
    out = []
    for k, w in GEAR:
        if re.search(rf'(?i)\b{w}\b', text): out.append(k); text = re.sub(rf'(?i)\b{w}\b', ' ', text)
    return [] if re.sub(r'\band\b|[\s,&+]', '', text) else out


def known(d, keys, where):
    bad = set(d) - set(keys.split())
    if bad: raise Plan(f'{where}: unknown key {sorted(bad)}; allowed: {keys}')


def fit_scale(b, w, h, cap): return min(cap, w / (b[2] - b[0] + 1e-9), h / (b[3] - b[1] + 1e-9))


def short(v): return repr(v) if len(repr(v)) < 80 else repr(v)[:76] + ' ...'


def nums(v, n, where, low=None):
    """n finite numbers (n = 0: a single one), all above `low` if given."""
    flat = lambda q: [y for x in q for y in flat(x)] if isinstance(q, (list, tuple, np.ndarray)) else [q]
    try: a = np.array(v, float) if all(isinstance(x, (int, float, np.number)) and not isinstance(x, bool) for x in flat(v)) else np.array([np.nan])      # "20" and true are no numbers
    except (TypeError, ValueError, OverflowError): a = np.array([np.nan])
    if a.shape != ((n,) if n else ()) or not np.isfinite(a).all() or low is not None and (a <= low).any(): raise Plan(f'{where}: {short(v)} should be {f"{n} numbers" if n else "a number"}{"" if low is None else f" above {low}"}')
    if (np.abs(a) > 1e7).any() or low is not None and (a < 1e-4).any(): raise Plan(f'{where}: {short(v)} cannot be meant: sizes and places are in mm')
    return a


KINDS = dict(object=(dict, 'an object {...}'), list=(list, 'a list [...]'), text=(str, 'a text'), flag=(bool, 'true or false'))


def kinds(d, where, **keys):
    """Refuses a value of the wrong kind: kinds(step, 'step 1', note='text', tools='list text')."""
    for k, q in keys.items():
        if k not in d: continue
        a, *b = q.split()
        if not isinstance(d[k], KINDS[a][0]): raise Plan(f'{where}: "{k}" should be {KINDS[a][1]}, not {short(d[k])}')
        for x in (d[k].values() if a == 'object' else d[k]) if b else ():
            if not isinstance(x, KINDS[b[0]][0]): raise Plan(f'{where}: everything in "{k}" should be {KINDS[b[0]][1]}, not {short(x)}')


def aim(d, key, where):
    """Checks a view. A name such as "top" is replaced by its two angles."""
    if key not in d: return
    if isinstance(d[key], str):
        if d[key] not in VIEWS: raise Plan(f'{where}, "{key}": {d[key]!r} should be two angles or one of {sorted(VIEWS)}')
        d[key] = list(VIEWS[d[key]])
    nums(d[key], 2, f'{where}, "{key}"')


def turned(v, w, by=.001): return np.degrees(np.arccos(np.clip((np.trace(R.basis(v) @ R.basis(w).T) - 1) / 2, -1, 1))) > by      # degrees between two views; two pairs of angles may mean the same one


def things(d, key, where):
    """The list of objects under a key; refuses anything else."""
    if key in d and not (isinstance(d[key], list) and all(isinstance(z, dict) for z in d[key])): raise Plan(f'{where}, "{key}" should be a list of objects')
    return d.get(key, [])


def colour(c, where):
    try: return R.ImageColor.getrgb(c)[:3]
    except ValueError: raise Plan(f'{where}: {c!r} is no colour; write "#1e5bb8" or a name such as "red"')


def place_of(q, where):
    """The 4 x 4 matrix of "matrix", or of "at" and "rot"."""
    if 'matrix' not in q: return R.pose(nums(q.get('at', (0, 0, 0)), 3, f'{where}, "at"'), nums(q.get('rot', (0, 0, 0)), 3, f'{where}, "rot"'))
    if 'at' in q or 'rot' in q: raise Plan(f'{where}: give either "matrix" or "at" and "rot"')
    M = q['matrix']; M = nums([x for z in M for x in z] if isinstance(M, list) and all(isinstance(z, list) for z in M) else M, 16, f'{where}, "matrix"').reshape(4, 4)
    if not np.allclose(M[:3, :3] @ M[:3, :3].T, np.eye(3), atol=1e-3) or np.linalg.det(M[:3, :3]) < 0 or not np.allclose(M[3], (0, 0, 0, 1)): raise Plan(f'{where}: the "matrix" may only turn and move; for a mirrored or scaled part use "mirror" or "scale" of the part')
    return M


HARDWARE = dict(screw=('d length', 'head tip drive'), insert=('d length', 'outer'), tube=('d inner length', ''), nut=('d', 'across height'), washer=('d', 'outer height'), rod=('d length', ''), box=('size', ''))


def hardware(q, where):
    kinds(dict(make=q), where, make='object'); kinds(q, where, type='text', head='text', tip='text', drive='text')
    if q.get('type') not in HARDWARE: raise Plan(f'{where}: "type" must be one of {sorted(HARDWARE)}')
    need, may = HARDWARE[q['type']]; known(q, f'type {need} {may}', where)
    for k in need.split():
        if k not in q: raise Plan(f'{where}: a {q["type"]} needs "{k}"')
    for k in set(q) - {'type', 'head', 'tip', 'drive'}: nums(q[k], 3 if k == 'size' else 0, f'{where}, "{k}"', 0)
    if q.get('head', 'socket') not in ('socket', 'button', 'countersunk', 'hex'): raise Plan(f'{where}: "head" must be socket, button, countersunk or hex')
    if q.get('drive', 'hex') not in ('hex', 'cross') or q.get('head') == 'hex' and 'drive' in q: raise Plan(f'{where}: "drive" must be hex (hex key) or cross (cross-head screwdriver), and a hexagon head has none')
    if q.get('tip', 'flat') not in ('flat', 'point'): raise Plan(f'{where}: "tip" must be flat (machine screw) or point (wood or sheet-metal screw)')
    if q['type'] == 'tube' and q['inner'] >= q['d'] or q['type'] == 'insert' and q.get('outer', 2 * q['d']) <= 1.1 * q['d']: raise Plan(f'{where}: the outside of a {q["type"]} must be larger than its hole')
    if q.get('head') == 'countersunk' and q['length'] <= .6 * q['d']: raise Plan(f'{where}: a countersunk screw is measured with its head, so it must be longer than that')
    if q['type'] == 'washer' and q.get('outer', 3 * q['d']) <= 1.1 * q['d'] or q['type'] == 'nut' and q.get('across', 3 * q['d']) <= 1.1 * q['d']: raise Plan(f'{where}: the outside of a {q["type"]} must be larger than its hole')


SIGNS = ('power_off', 'power_on', 'wait', 'glue', 'hand', 'tight', 'loose', 'measure', 'cut', 'drill', 'file', 'heat', 'one_way', 'test', 'wear', 'type', 'click', 'tape')
SPANS = ('wait', 'tight', 'measure', 'cut', 'drill', 'heat')      # "10 to 15 min" is a range here
RED_SIGNS = ('power_off', 'one_way', 'heat', 'wear')
SIGN_WORDS = dict(power_off='power off:', power_on='power on:', wait='wait', glue='glue:', hand='finger-tight', tight='tighten', loose='leave loose', measure='measure', cut='cut', drill='drill', file='file or sand', heat='heat', one_way='cannot be undone:', test='test:', wear='wear', type='type:', click='push until it clicks', tape='tape:')
NEEDS_TEXT = dict(wait='how long', measure='what and how much', cut='length', drill='diameter', heat='temperature or tool', one_way='what cannot be undone', test='what must happen', wear='what to wear', glue='which, and where', tape='which, and round or on what', tight='how far', power_off='which plug', type='the command')


def table(z, where, parts, used, placed=True, quiet=False):
    """A page with rows: printing, cutting, wiring, faults. A cell is a text, {"part": id, "rot": [..]} (picture) or {"color": "#..", "text": ".."}."""
    known(z, 'title note columns rows widths' + (' place' if placed else ''), where); kinds(z, where, title='text', note='text', columns='list text', rows='list', widths='list')
    if not (quiet or str(z.get('title', '')).strip()) or not z.get('columns') or not z.get('rows'): raise Plan(f'{where}: "title", "columns" and "rows" are needed')
    if z.get('place', 'front') not in ('front', 'back'): raise Plan(f'{where}: "place" must be front or back; inside the booklet give the "table" to the step it stands before')
    n = len(z['columns'])
    u = nums(z['widths'], n, f'{where}, "widths"', 0) if 'widths' in z else np.ones(n)
    if (PW - 2 * M) * u.min() / u.sum() < 40: raise Plan(f'{where}: a column is narrower than 40 points: fewer columns, or other "widths"')
    for i, q in enumerate(z['rows'], 1):
        if not isinstance(q, list) or len(q) != n: raise Plan(f'{where}, row {i}: {n} cells are needed, one for each column')
        for c in q:
            if isinstance(c, dict):
                known(c, 'part rot view text' if 'part' in c else 'color text', f'{where}, row {i}'); kinds(c, f'{where}, row {i}', part='text', color='text', text='text'); aim(c, 'view', f'{where}, row {i}')
                if 'part' in c:
                    if c['part'] not in parts: raise Plan(f'{where}, row {i}: no part {c["part"]!r}')
                    used.add(c['part']); nums(c.get('rot', (0, 0, 0)), 3, f'{where}, row {i}, "rot"')
                elif 'color' in c: c['color'] = '#%02x%02x%02x' % colour(c['color'], f'{where}, row {i}')      # as for the theme: the PDF reads "#fff" as another colour
                else: raise Plan(f'{where}, row {i}: a cell needs "part", "color" or is a text')
            elif not isinstance(c, str): raise Plan(f'{where}, row {i}: {short(c)} should be a text (write numbers in quotes)')
    return z


def alike(a, b):
    """Is colour a so close to the arrow colour b that an arrow would be lost on it? A grey and a colour never are."""
    (h, s, v), (g, t, u) = (colorsys.rgb_to_hsv(*(np.array(c, float) / 255)) for c in (a, b))
    if t <= .3 or u <= .2: return (s <= .3 or v <= .2) and abs(v - u) < .25
    return s > .3 and v > .2 and abs((h - g + .5) % 1 - .5) < .125


def course(q):
    """The way of a thick arrow in model coordinates: straight with "by", an arc with "about", "axis" and "turn"."""
    a = np.array(q['at'], float)
    if 'by' in q: return np.array([a, a + np.array(q['by'], float)])
    c, k = np.array(q['about'], float), np.array(q.get('axis', (0, 0, 1)), float); k /= np.linalg.norm(k); v = a - c
    return np.array([c + v * np.cos(w) + np.cross(k, v) * np.sin(w) + k * (k @ v) * (1 - np.cos(w)) for w in np.radians(np.linspace(0, q['turn'], max(7, int(abs(q['turn']) / 6))))])


def edge_on(q, view):
    """Is the way of a thick arrow seen so that nobody can read it?"""
    B = R.basis(view)
    if 'by' in q: l = np.array(q['by'], float); return not l.any() or np.linalg.norm(B[:2] @ l) < .35 * np.linalg.norm(l)
    k = np.array(q.get('axis', (0, 0, 1)), float); return abs(B[2] @ k) < .35 * np.linalg.norm(k)


def away(box, points):
    """How far the nearest of the points lies outside the box (left, bottom, right, top)."""
    return min(np.hypot(*np.maximum(0, np.maximum(np.array(box[:2]) - p, p - np.array(box[2:])))) for p in points)


def straight(item, view):
    """Is a part seen straight on, with a good part of what shows of it facing the reader? None: seen along an axis of its file, but nothing flat proves that it lies straight in there."""
    g, T = item[:2]; f = T[:3, :3].T @ R.basis(view)[2]; own = np.abs(f).max() > .9999
    if own and getattr(g, 'sure', False): return True      # a stand-in always lies along its own axes, a file may hold the part at any slant
    c = np.cross(g.V[g.F[:, 1]] - g.V[g.F[:, 0]], g.V[g.F[:, 2]] - g.V[g.F[:, 0]])
    for x in (*np.eye(3), *np.linalg.eigh(np.cov(g.V.T))[1].T):      # a round body (rod, wheel) seen across its axis looks the same however it is turned about it
        if abs(x @ f) < .014:
            u = np.cross(x, np.eye(3)[np.abs(x).argmin()]); u /= np.linalg.norm(u); w = np.cross(x, u); a = np.linspace(0, np.pi, 18, endpoint=False); d = np.ptp(g.V @ (np.outer(u, np.cos(a)) + np.outer(w, np.sin(a))), axis=0); z = c @ u + 1j * (c @ w); n = np.abs(z); z = z / np.maximum(n, 1e-12)
            if d.min() > .98 * d.max() and max(abs((n * z ** k).sum()) for k in range(2, 8)) < .3 * n.sum(): return True      # the outline is round, and so is most of the surface: a round flange does not make a square shaft round
    d = c @ f; n = np.linalg.norm(c, axis=1)
    if d[d > .9999 * n].sum() > .3 * d[d > 0].sum(): return True
    if not own: return False
    base = .1 * n[np.abs(d) > .02 * n].sum()      # of everything that is not seen from its edge
    if np.abs(d[np.abs(d) > .9999 * n]).sum() > base: return True      # a flat side lies in the paper, though it may be the far one (a roof on its base)
    lean = (np.abs(d) > .02 * n) & (np.abs(d) < .9999 * n); _, i = np.unique(np.round(c[lean] / n[lean, None] / .02), axis=0, return_inverse=True); return False if lean.any() and np.bincount(i.reshape(-1), n[lean]).max() > base else None      # a large flat side at a slant


AXES = dict(x=(0, 0, 0), y=(0, 0, -90), z=(0, 90, 0))      # how a part is turned so that this axis of it runs along the paper


def spread(P):
    """How far points reach along their own main directions, the shortest first: the true thickness, width and length of something that lies at any slant."""
    return np.sort(np.ptp(P @ np.linalg.eigh(np.cov(P.T))[1], axis=0))


def lying(part):
    """A part lying on its side in real size, its length along the paper: (items, view, box, width, height in points)."""
    v = VIEWS['front']; T = R.pose(rot=AXES[part.along]); q = np.ptp(R.move(T, part.geo.V), axis=0)      # along the paper, away from the reader, up
    if q[1] > 1.3 * q[2] and (q[1] <= RULER_H or q[2] < 5): T = R.pose(rot=(90, 0, 0)) @ T      # something flat lies on its broad side, as the reader will lay it down; on its narrow one only if the page is too low
    it = [(part.geo, T, part.color)]; e = R.extent(it, v); return it, v, e, (e[2] - e[0]) * REAL, (e[3] - e[1]) * REAL


def ruled(part):
    """Is this part drawn in real size? What no page can hold is an error, and is not drawn."""
    return bool(part.q.get('ruler')) and part.long <= RULER and lying(part)[4] <= RULER_H * REAL + 1e-6


def leaning(part):
    """Does a part lie at a slant in its file, so that its size along the axis is not its length? Then it is longer another way, and few of its edges follow the axis or stand square to it."""
    g = part.geo; long = spread(g.V)[-1]; d = g.V[g.E[:, 1]] - g.V[g.E[:, 0]]; l = np.linalg.norm(d, axis=1); c = np.abs(d[:, 'xyz'.index(part.along)]) / np.maximum(l, 1e-12)
    return long > 1.02 * part.long and l[(c > .9998) | (c < .017)].sum() < .5 * max(l.sum(), 1e-9)


def cramped(q, view, sc):
    """Is a turning arrow so small on paper that its thick line covers itself? sc: points per mm."""
    if 'by' in q: return False
    k = np.array(q.get('axis', (0, 0, 1)), float); k /= np.linalg.norm(k); v = np.subtract(q['at'], q['about']); r = np.linalg.norm(v - k * (v @ k)) * sc * abs(R.basis(view)[2] @ k); return r < (18 if abs(q['turn']) > 240 else 11 if abs(q['turn']) > 90 else 7)


def length(P): return np.hypot(*np.diff(np.array(P, float), axis=0).T).sum()


def fat_arrow(P, both=False):
    """The outlines of a thick arrow along the points P on the page; the drawing and the checks use the same ones."""
    P = np.array(P, float); S = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; l = S[-1]; on = lambda s: np.array([np.interp(s, S, P[:, 0]), np.interp(s, S, P[:, 1])]); h = min(11, (.35 if both else .5) * l)
    def side(u, v): d = (v - u) / max(np.hypot(*(v - u)), 1e-6); return np.array([-d[1], d[0]])
    def band(s0, s1):
        X = [s0, *[s for s in S if s0 < s < s1], s1] if len(P) > 2 else [s0, s1]; Q = [on(s) for s in X]; N = [side(on(max(s - .5, 0)), on(min(s + .5, l))) * 3.6 for s in X]; return [q + n for q, n in zip(Q, N)], [q - n for q, n in zip(Q, N)]
    a, b, s, z = P[0], P[-1], on(l - h), on(h); n, m = side(s, b), side(a, z)
    if both: L, K = band(h, l - h); return [[a, z + m * 7.5, *L, s + n * 7.5, b, s - n * 7.5, *K[::-1], z - m * 7.5]]
    out = [[b, s + n * 7.5, s + n * 3.6, s - n * 3.6, s - n * 7.5]]
    for x, y in ((0, .16), (.24, .44), (.52, 1.)): L, K = band((l - h) * x, (l - h) * y); out.append([*L, *K[::-1]])
    return out


def close_up(d, t): return d.get('width') or 2 * min(62, max(46, d.get('radius', 20) * t['max_scale']))      # width of the red close-up in points


def dim_line(z, view, box, sc):
    """A dimension on the picture: its two ends, and the two points it measures (the ends may be moved aside with "shift")."""
    B = R.basis(view)[:2]; a, b, m = (np.array(z.get(k, (0, 0, 0)), float) for k in ('from', 'to', 'shift')); f = lambda q: np.array([(B[0] @ q - box[0]) * sc, (box[3] - B[1] @ q) * sc]); return f(a + m), f(b + m), f(a), f(b)


NUMBER = r'([1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?|(?<![A-Za-z]{2})(?<!\d)[.,]\d+)'; UNIT = r'(mm|cm|inch(?:es)?|in|")(?![A-Za-z])'; TO = '(to|bis|-|\u2013|\u301c|\uff5e|~|\u304b\u3089)'; OFF = r'(\u00b1|\+\s*/\s*-)'
MOST, LEAST = r'max(?:imum)?\b\.?|at most|no(?:t)? (?:more|greater|larger|longer) than|not (?:over|above)|up to|\u6700\u5927|<=|\u2264', r'min(?:imum)?\b\.?|at least|no(?:t)? (?:less|smaller|shorter) than|not (?:under|below)|\u6700\u5c0f|>=|\u2265'
BELOW, ABOVE = r'less than|smaller than|shorter than|under|below|<', r'more than|greater than|larger than|longer than|over|above|>'      # without the limit itself
def ends(text, words): return any(re.search((r'(?<![^\W_])' if z[0].isascii() and z[0].isalpha() else '') + z + '$', text) for z in re.split(r'\|(?![^(]*\))', words))      # "Cover 80 mm" is not "over 80 mm"


def dim_text(a, b, u, v, tw, th, W, H):
    """Where the text of a dimension from a to b lies in a picture of W x H points: (x, y, width, height). u, v: the points it measures."""
    d = b - a; l = max(np.hypot(*d), 1e-6); d = d / l; n = np.array([-d[1], d[0]]); mid = (a + b) / 2; head = min(9, .4 * l)
    if l < abs(d[0]) * tw + abs(d[1]) * th + 2 * head + 6:      # no room between the heads: beside the line, on the side away from the part or with more space
        k = n * (abs(n[0]) * tw / 2 + abs(n[1]) * th / 2 + 6); out = mid - (u + v) / 2; mid = (mid + k if out @ n > 0 else mid - k) if np.hypot(*out) > 1 else max((mid + k, mid - k), key=lambda q: min(q[0], W - q[0], q[1], H - q[1]))
    return min(max(mid[0], tw / 2 + 3), W - tw / 2 - 3) - tw / 2, min(max(mid[1], th / 2 + 3), H - th / 2 - 3) - th / 2, tw, th


def length_label(z):
    """A label with its unit as "mm", "cm" or "in", however it is written: 1 inch, 1/2", 12 MM, 1 in."""
    z = re.sub(r'(?<=\d)\s*([/\u2044])\s*(?=\d)', r'\1', z.strip())
    for a, b in ((r'(?:inch(?:es)?|in|["\u2033\u201d\u201c\u201f]|\'\'|\u2019\u2019)\.?', 'in'), (r'(?:millimet(?:er|re)s?|mm)\.?', 'mm'), (r'(?:centimet(?:er|re)s?|cm)\.?', 'cm')): z = re.sub(rf'(?i)(?<![A-Za-z])\s*{a}$', ' ' + b, z)
    return z


def said(text):
    """The length a text gives, in mm: (least, most, are these limits that are written out? "strict": without the limit itself), or None."""
    if over_zero(text): return None
    text = re.sub(rf'(?<![\d.,/\u2044])(?:\d+(?:\s+|-)\d+[/\u2044]\d+|\d+[/\u2044]\d+|(?:\d+[\s-]?)?{PART})(?![\d/\u2044]|[.,]\d)', lambda m: f'{amount(m[0])[0]:.6g}', text)      # 3/8 in
    if re.search(r'\d\s?[/\u2044]\s?[.,]?\d', text): return None      # 100/2.5 mm: no size that could be compared
    q = re.search(NUMBER + r'\s*(?:' + UNIT + r')?(?:\s*(?:' + TO + '|' + OFF + r')\s*' + NUMBER + r')?\s*(?:' + UNIT + ')?', text) if re.search(r'\d\s*' + UNIT, text) else None
    while q and not (q[2] or q[6]): q = re.compile(q.re.pattern).search(text, q.end())      # "2x 30 mm": the first number is not the length
    if not q: return None
    f = lambda z: float(z.replace(',', '') if re.fullmatch(r'[1-9]\d{0,2}(,\d{3})+(\.\d+)?', z) else z.replace(',', '.')); size = lambda u: dict(m=1, c=10).get((u or q[2])[0], 25.4); k = size(q[6] or q[2]); a, b = f(q[1]) * size(q[2] or q[6]), f(q[5]) * k if q[5] else None
    if q[4]: return a - b, a + b, True
    if q[3]: return min(a, b), max(a, b), True
    before, after = text[:q.start()].rstrip().lower(), text[q.end():].lstrip()
    if ends(before, MOST) or after[:2] == '\u4ee5\u4e0b': return 0., a, True
    if ends(before, LEAST) or after[:2] == '\u4ee5\u4e0a': return a, 1e9, True
    if ends(before, BELOW): return 0., a, 'strict'
    if ends(before, ABOVE): return a, 1e9, 'strict'
    return a, a, False


class Part:
    def __init__(self, pid, q, base):
        known(q, 'mesh make mirror color name label shape ref loose ruler icon_view icon_rot scale paint print attached outline state_of', f'part {pid}'); kinds(q, f'part {pid}', mesh='text', color='text', name='text', loose='flag', attached='flag'); self.attached = q.get('attached', False); thin = q.get('outline', 'normal') == 'thin'; self.id = pid; self.q = q; self.color = q.get('color', '#9aa0a6'); self.name = q.get('name', pid); self.label = str(q['label']) if 'label' in q else None
        self.round = q.get('shape', 'circle') == 'circle'; self.loose = q.get('loose', False); aim(q, 'icon_view', f'part {pid}'); self.view = tuple(q.get('icon_view', R.VIEW)); self.rot = R.pose(rot=nums(q.get('icon_rot', (0, 0, 0)), 3, f'part {pid}, "icon_rot"'))
        if ('mesh' in q) == ('make' in q): raise Plan(f'part {pid}: give either "mesh" (a file) or "make" (a stand-in)')
        if q.get('mirror') not in (None, 'x', 'y', 'z'): raise Plan(f'part {pid}: "mirror" must be "x", "y" or "z"')
        if q.get('shape', 'circle') not in ('circle', 'square'): raise Plan(f'part {pid}: "shape" must be "circle" or "square"')
        self.rgb = np.array(colour(self.color, f'part {pid}'), float)
        if 'make' in q: hardware(q['make'], f'part {pid}, "make"')
        if q.get('outline', 'normal') not in ('normal', 'thin'): raise Plan(f'part {pid}: "outline" must be "normal" or "thin"')
        size, flip = nums(q.get('scale', 1), 0, f'part {pid}, "scale"', 0), q.get('mirror'); body = lambda file: (lambda g: g.changed(size, flip) if 'scale' in q or flip else g)(R.load(os.path.join(base, file)) if file else R.make(q['make'])); bodies, prints = [], []
        for z in things(q, 'paint', f'part {pid}'):
            w = f'part {pid}, "paint"'; known(z, 'mesh color', w); kinds(z, w, mesh='text', color='text')
            if len(z) < 2: raise Plan(f'{w}: give "mesh" and "color"')
            colour(z['color'], w); bodies.append((z['mesh'], z['color']))
        for z in things(q, 'print', f'part {pid}'):
            w = f'part {pid}, "print"'; known(z, 'text at rot size color align', w); kinds(z, w, text='text', color='text', align='text'); colour(z.get('color', '#ffffff'), w)
            if not z.get('text', '').strip(): raise Plan(f'{w}: "text" is empty')
            if z.get('align', 'center') not in ('left', 'center', 'right'): raise Plan(f'{w}: "align" must be left, center or right')
            T = R.pose(nums(z.get('at'), 3, f'{w}, "at"') * size, nums(z.get('rot', (0, 0, 0)), 3, f'{w}, "rot"')); F = np.ones(3); al = z.get('align', 'center')
            if flip: F['xyz'.index(flip)] = -1; al = dict(left='right', right='left').get(al, al)      # the place is mirrored, the letters are not
            prints.append((z['text'], F * T[:3, 3], F * T[:3, 0] * (-1 if flip else 1), F * T[:3, 1], float(nums(z.get('size', 2), 0, f'{w}, "size"', 0) * size), z.get('color', '#ffffff'), al))
        try: self.geo = body(q.get('mesh'))
        except ValueError as x: raise Plan(f'part {pid}: {x}')
        self.marked = bool(bodies or prints)      # something on it shows how it is turned
        if bodies or prints:
            try: self.geo = self.geo.painted([(body(f), c) for f, c in bodies], prints)
            except ValueError as x: raise Plan(f'part {pid}: {x}')
        self.geo.thin = thin; self.geo.sure = 'make' in q; r = q.get('ruler', False)
        if not (isinstance(r, bool) or r in ('x', 'y', 'z')): raise Plan(f'part {pid}: "ruler" must be true or false, or the axis along which the part is long: "x", "y" or "z"')
        z = self.geo.size; self.along = r if isinstance(r, str) else 'z' if q.get('make', {}).get('length') or z[2] > .999 * z.max() else 'xyz'[z.argmax()]; self.long = z['xyz'.index(self.along)]      # what has a "length" (screw, rod, tube, insert) is measured along its axis, all else along its longest side


class Put:
    """One thing a step adds: a part, or a sub-assembly made earlier or in a box of this step."""
    def __init__(self, q, where):
        known(q, 'part model id at rot matrix from arrows snap highlight again with unseen', where); kinds(q, where, part='text', model='text', id='text', arrows='list', **{'with': 'text'}, snap='flag', highlight='flag', again='flag', unseen='flag'); self.again = q.get('again', False); self.was = None; self.back = self.leads = self.mute = False      # set by returns(); mute: no room or no need for its label
        if self.again and 'part' not in q: raise Plan(f'{where}: only a "part" can come "again"')
        if ('part' in q) == ('model' in q): raise Plan(f'{where}: give either "part" or "model"')
        if not (q.get('part') or q.get('model')): raise Plan(f'{where}: the name of the part or model is empty')
        self.part, self.model, self.id = q.get('part'), q.get('model'), q.get('id'); self.M = place_of(q, where); off = nums(q['from'], 3, f'{where}, "from"') if 'from' in q else None
        if off is not None and not off.any(): raise Plan(f'{where}: "from" is where the part comes from, [0, 0, 0] says nothing: leave it away')
        self.carried = q.get('with')
        if self.carried is not None and (not self.again or {'from', 'arrows', 'highlight'} & set(q)): raise Plan(f'{where}: "with" is for a part that comes "again" as a piece of a finished unit. It moves with the item it names and has no "from", "arrows" or "highlight" of its own')
        self.unseen = q.get('unseen', False)
        if self.unseen and (not self.again or {'from', 'arrows', 'highlight', 'with'} & set(q)): raise Plan(f'{where}: "unseen" is for a part that comes "again" where it stood before, only because its unit is now drawn in single pieces. It has no "from", "arrows", "highlight" or "with"')
        if off is None and 'arrows' in q: raise Plan(f'{where}: "arrows" only work together with "from"')
        for a in q.get('arrows') or (): nums(a, 3, f'{where}, "arrows"')
        self.off = off; self.arrows = q.get('arrows'); self.snap = q.get('snap', False); self.highlight = q.get('highlight', False if self.unseen else None)

    def named(self):
        """Does it get its label in the picture? Not a finished unit that goes in as one piece, nor what only comes back as it was behind something."""
        return self.carried is None and not self.unseen and not self.leads and not self.mute

    def rests(self):
        """Did it only come back as it was, so that no picture has to show it? What the plan marks with "highlight" has to be seen."""
        return self.unseen or self.back and not self.highlight

    def shown(self):
        T = np.eye(4)
        if self.off is not None: T[:3, 3] = self.off
        return T @ self.M


class Step: pass


class Fonts:
    """The two typefaces and their true widths; the checks and the drawing measure with the same ones."""
    def __init__(self, book):
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        self.b = book; self.f = {}; self.has = {}; self.measure = pdfmetrics.stringWidth
        for n, k in (('L', 'font'), ('B', 'font_bold')):
            f = os.path.abspath(os.path.join(book.base, book.t[k])); name = f'{n}{zlib.crc32(f.encode())}'
            try: pdfmetrics.registerFont(TTFont(name, f))
            except Exception as x: raise Plan(f'theme, "{k}": {book.t[k]} cannot be read as a TrueType font ({x})')
            self.f[n] = name; self.has[n] = pdfmetrics.getFont(name).face.charToGlyph

    def written(self, s, font, exact=False):
        """The same sign in another form where the typeface lacks it: 3/8, \u00d8, \u00b5. exact: what is typed stays as it is, and a sign that is missing is an error."""
        if exact or s.isascii() or not self.b.quiet: return s
        no = lambda z: ord(z) not in self.has[font]; s = re.sub(rf'(?:(\d)\s?)?({PART})', lambda m: (m[1] + ' ' if m[1] else '') + unicodedata.normalize('NFKC', m[2]).replace('\u2044', '/') if no(m[2]) else m[0], s)
        return ''.join({'\u2300': '\u00d8', '\u03bc': '\u00b5', '\u22c5': '\u00b7', '\u2044': '/', '\u2212': '-', '\u2126': '\u03a9'}.get(z, z) if no(z) else z for z in s)

    def width(self, s, font, size, exact=False): return self.measure(self.written(s, font, exact), self.f[font], size)


class Book:
    def __init__(self, path):
        self.base = os.path.dirname(os.path.abspath(path)); q = json.load(open(path, encoding='utf-8')); kinds(dict(plan=q), 'plan', plan='object'); known(q, 'title subtitle out theme parts models main bom tools consumables safety ready open tables words icons final_view', 'plan'); kinds(q, 'plan', title='text', subtitle='text', out='text', main='text', theme='object', words='object text', icons='object text', parts='object object', models='object object', bom='object', tools='list text', consumables='list text', safety='list text', ready='list text', open='list text'); self.q = q; self.errors, self.warnings = [], []
        self.t = dict(THEME, **q.get('theme', {})); known(self.t, ' '.join(THEME), 'theme'); kinds(self.t, 'theme', wordless='flag'); self.quiet = self.t['wordless']; self.told, self.late = {}, []; self.t['legend'] = q.get('theme', {}).get('legend', not self.quiet); self.words = dict(dict(parts='Parts', before='Before you start', tools='Tools', ruler='Real size (1:1): lay the screw on the picture', lay='Real size (1:1): lay yours on the picture. All must be covered.', signs='Signs in this booklet', new='new in this step', push='goes in here', slide='move what is already there',
            place='belongs here', turn='turn the model', look='look closely', loose='not in the bag, lies apart', twice='make this twice', length='length of the part', side='side or size, printed at the part', preview='faint: the next steps build this', sheet='compare or test', bar='how far you are', compare='Compare: does yours look like this?', consumables='Used up', open='Not known yet: find out before you build', ready='Must be ready before step 1', fail='If not:', book='more on the last pages', back='not so: back to this step', **{f'sign_{k}': v for k, v in SIGN_WORDS.items()}), **q.get('words', {}))
        for k in ('parts', 'models'):
            if k not in q: raise Plan(f'"{k}" is missing')
        for k in ('tools', 'consumables', 'safety', 'ready', 'open'):
            if not all(x.strip() for x in q.get(k, [])): raise Plan(f'"{k}" has a blank line: leave it away')
        for k, n in (q.get('bom') or {}).items(): nums(n, 0, f'bom, "{k}"')
        for k in ('title', 'subtitle'):
            if k in q and not str(q[k]).strip() or 'title' not in q: raise Plan(f'"{k}" is empty or missing')
        kinds(self.t, 'theme', legend='flag', font='text', font_bold='text', **{k: 'text' for k in ('background', 'green', 'second', 'red', 'bar', 'bar_done')})
        for k in ('background', 'green', 'second', 'red', 'bar', 'bar_done'): self.t[k] = '#%02x%02x%02x' % colour(self.t[k], f'theme, "{k}"')      # the PDF reads "#fff" as another colour
        for k in ('dpi', 'max_scale', 'icon_scale', 'max_parts', 'max_kinds'): nums(self.t[k], 0, f'theme, "{k}"', 0)
        if not 36 <= self.t['dpi'] <= 400: raise Plan('theme: "dpi" must be 36 to 400; more needs too much memory')
        if self.t['per_page'] not in (1, 2, 4): raise Plan('theme: "per_page" must be 1, 2 or 4')
        self.fonts = Fonts(self)
        if self.t['highlight'] not in ('auto', True, False): raise Plan('theme: "highlight" must be "auto", true or false')
        known(self.words, 'parts before tools ruler signs new push slide place turn look loose twice length side preview compare consumables open ready fail sheet lay bar book back ' + ' '.join(f'sign_{k}' for k in SIGNS), 'words')
        for k, v in self.words.items():
            if not str(v or '').strip(): raise Plan(f'words, "{k}" is empty')
        self.models = q['models']; self.main = q.get('main', 'main'); used = set(); self.flat = {}; self.rooms = {}; self.doubled = set(); self.laid = {}; self.moved = {}; self.stand = {}; self.inner = {}; self.small = {}; self.boxed = set()
        if self.main not in self.models: raise Plan(f'no model {self.main!r}')
        aim(q, 'final_view', 'plan'); self.listed = set(); self.same = {}; self.name = {};      # same: the part a picture stands for (a switch with its lever pressed is still that one switch)
        for k, v in q['parts'].items():
            a = v.get('state_of', k)
            if a != k and (not isinstance(a, str) or a not in q['parts'] or 'state_of' in q['parts'][a]): raise Plan(f'part {k}: "state_of" must name another part that is not itself a state')
            if 'state_of' in v and a == k: raise Plan(f'part {k}: "state_of" must name another part')
            for z in ('ruler', 'ref', 'loose', 'attached', 'icon_view', 'icon_rot'):
                if a != k and z in v: raise Plan(f'part {k}: "{z}" belongs to {a}, the part this is a state of')
            self.same[k] = a
        for m, d in self.models.items():
            known(d, 'view how steps', f'model {m}'); kinds(d, f'model {m}', steps='list object'); aim(d, 'view', f'model {m}')
            if d.get('how') not in (None, 'box', 'pages'): raise Plan(f'model {m}: "how" must be "box" or "pages"')
            if not d.get('steps') or not d['steps'][0].get('add'): raise Plan(f'model {m}: its first step must add something. Words that come before any part belong into "safety"')
            ids = set()
            for i, s in enumerate(d['steps'], 1): self.read(s, m, i, q['parts'], used, ids)
        self.icons = q.get('icons', {})
        for k, v in self.icons.items():
            if v in q['parts']: self.listed.add(v)
            elif v not in dict(TOOLS): raise Plan(f'icons, {k!r}: {v!r} is neither a part nor one of {" ".join(dict(TOOLS))}')
        self.tables = [table(z, f'table {i}', q['parts'], self.listed) for i, z in enumerate(things(q, 'tables', 'plan'), 1)]
        used |= {self.same[k] for k in used}; self.listed = self.listed | {self.same[k] for k in self.listed}; self.listed -= used; self.parts = OrderedDict((k, Part(k, v if self.same[k] == k else {**{a: c for a, c in q['parts'][self.same[k]].items() if a not in ('mesh', 'make', 'paint', 'print', 'ruler', 'scale', 'mirror')}, **v}, self.base)) for k, v in q['parts'].items() if k in used | self.listed)
        self.printed = {z['text'].strip() for v in self.parts.values() for z in v.q.get('print', [])}
        for k in q['parts']:
            if k not in used and k not in self.icons.values(): self.warnings.append(f'part {k} is ' + ('shown in a table' if k in self.listed else 'defined') + ' but no step uses it')
        self.items(self.main); self.steps = []; self.walk(self.main, 1, 1, ())
        for i, s in enumerate(self.steps, 1): s.n = i; s.where = f'step {i} ({s.model} {s.i + 1})'

    def read(self, s, m, i, parts, used, ids):
        """Refuses what is misspelt, contradictory or would be ignored in silence."""
        w = f'{m} step {i}'; known(s, 'add pose view note tools signs check sheet wrong slide section table zoom focus per_page turn', w); kinds(s, w, add='list object', note='text', tools='list text', turn='flag')
        if 'note' in s and not s['note'].strip() or not all(x.strip() for x in s.get('tools', [])): raise Plan(f'{w}: a "note" or a tool is blank: leave it away')
        for z in things(s, 'signs', w):
            known(z, 'sign text', f'{w}, "signs"'); kinds(z, f'{w}, "signs"', sign='text', text='text')
            if z.get('sign') not in SIGNS: raise Plan(f'{w}, "signs": "sign" must be one of {" ".join(SIGNS)}')
            if z['sign'] == 'type' and '\t' in z.get('text', ''): raise Plan(f'{w}, "signs": the command has a tab, which nobody can see on paper: write blanks, or put it into a file')
            if z['sign'] in NEEDS_TEXT and not z.get('text', '').strip(): raise Plan(f'{w}, "signs": "{z["sign"]}" needs a "text" ({NEEDS_TEXT[z["sign"]]})')
        if 'signs' in s and not s['signs']: raise Plan(f'{w}: "signs" is empty: leave it away')
        if 'table' in s:
            if not isinstance(s['table'], dict): raise Plan(f'{w}, "table" should be an object')
            s['table'] = table(s['table'], f'{w}, "table"', parts, self.listed, False, self.quiet)
        s['puts'] = [Put(a, f'{w}, item {j}') for j, a in enumerate(s.get('add', []), 1)]
        for p in s['puts']:
            if p.carried is not None:
                lead = [z for z in s['puts'] if z.id == p.carried and z is not p]
                if not lead or lead[0].carried is not None or lead[0].off is None: raise Plan(f'{w}: "with": {p.carried!r} must be the "id" of another item of this step that has a "from"')
                p.off = lead[0].off
        off = {z.get('id') for z in things(s, 'pose', w) if z.get('away') and isinstance(z.get('id'), str)}
        for p in s['puts']:
            if p.part and p.part not in parts: raise Plan(f'{w}: no part {p.part!r}')
            if p.model and p.model not in self.models: raise Plan(f'{w}: no model {p.model!r}')
            if p.part: used.add(p.part)
            if p.id is not None and (not p.id.strip() or p.id in ids - off or [z.id for z in s['puts']].count(p.id) > 1): raise Plan(f'{w}: "id" {p.id!r} is empty or given twice in this model')
        for z in things(s, 'pose', w):
            known(z, 'id at rot matrix away as unseen', f'{w}, "pose"'); kinds(z, f'{w}, "pose"', away='flag', unseen='flag'); kinds({k: v for k, v in z.items() if k == 'as'}, f'{w}, "pose"', **{'as': 'text'}); place_of(z, f'{w}, "pose"')
            if not z.get('away') and not set(z) & {'at', 'rot', 'matrix', 'as'}: raise Plan(f'{w}, "pose": nothing changes for {z.get("id")!r}: give "at", "rot", "matrix", "as" or "away": true')
            if z.get('unseen') and not set(z) & {'at', 'rot', 'matrix'}: raise Plan(f'{w}, "pose": "unseen" says that a move needs no arrow, but nothing is moved here')
            if z.get('away') and len(z) > 2: raise Plan(f'{w}, "pose": something taken away gets no new place')
            if not isinstance(z.get('id'), str) or z['id'] not in ids: raise Plan(f'{w}, "pose": no earlier step of this model adds an item with the "id" {z.get("id")!r}')
        if len({z['id'] for z in s.get('pose', [])}) < len(s.get('pose', [])): raise Plan(f'{w}, "pose": one "id" is moved twice')
        for z in s.get('pose', []):
            a = self.name[m, z['id']]
            if 'as' in z:
                if z['as'] not in parts or not a or self.same[z['as']] != a: raise Plan(f'{w}, "pose": "as" must name a part that is a "state_of" the same part as {z["id"]!r}, or that part itself')
                used.add(z['as'])
        ids.difference_update(off); ids.update(p.id for p in s['puts'] if p.id is not None); self.name.update({(m, p.id): self.same[p.part] if p.part else None for p in s['puts'] if p.id is not None})
        aim(s, 'view', w)
        for k in ('check', 'sheet', 'wrong', 'slide', 'pose', 'section'):
            if k in s and not s[k]: raise Plan(f'{w}: "{k}" is empty: leave it away')
            if k not in ('slide', 'pose') and k in s and not isinstance(s[k], dict): raise Plan(f'{w}, "{k}" should be an object')
        if 'zoom' in s: nums(s['zoom'], 0, f'{w}, "zoom"', 0)
        if 'focus' in s:
            nums(s['focus'], 3, f'{w}, "focus"')
            if not s.get('zoom'): raise Plan(f'{w}: "focus" only works together with "zoom"')
        if s.get('per_page', 1) not in (1, 2, 4): raise Plan(f'{w}: "per_page" must be 1, 2 or 4')
        if s.get('section'):
            known(s['section'], 'title name text', f'{w}, "section"'); kinds(s['section'], f'{w}, "section"', name='text', text='text')
            if m != self.main or not str(s['section'].get('title', '')).strip(): raise Plan(f'{w}: a "section" needs a "title" and stands in the main model')
        if s.get('check'):
            d = s['check']; known(d, 'view focus radius width frames dims', f'{w}, "check"'); nums(d.get('focus'), 3, f'{w}, "check", "focus"'); nums(d.get('radius', 20), 0, f'{w}, "check", "radius"', 0); nums(d.get('width', 124), 0, f'{w}, "check", "width"', 0)
            if not 80 <= d.get('width', 124) <= 240: raise Plan(f'{w}, "check", "width": 80 to 240 points')
            aim(d, 'view', f'{w}, "check"')
        if s.get('sheet'):
            d = s['sheet']; known(d, 'view focus radius frames moves note fail back tags dims hide real', f'{w}, "sheet"'); kinds(d, f'{w}, "sheet"', hide='list text'); aim(d, 'view', f'{w}, "sheet"')
            if ('focus' in d) != ('radius' in d): raise Plan(f'{w}, "sheet": give both "focus" and "radius", or neither for the whole model')
            if not isinstance(d.get('real', False), bool): raise Plan(f'{w}, "sheet": "real" should be true or false')
            if d.get('real') and 'focus' in d: raise Plan(f'{w}, "sheet": "real" (real size) shows the whole unit: leave out "focus" and "radius", and what is not needed with "hide"')
            if 'focus' in d: nums(d['focus'], 3, f'{w}, "sheet", "focus"'); nums(d['radius'], 0, f'{w}, "sheet", "radius"', 0)
            kinds(d, f'{w}, "sheet"', note='text', fail='text')
            if 'fail' in d and not (d['fail'].strip() and (d.get('real') or str(d.get('note', '')).strip())): raise Plan(f'{w}, "sheet": "fail" (what to do if it is not so) needs a "note" that says what must be so')
            if 'note' in d and not d['note'].strip(): raise Plan(f'{w}, "sheet": "note" is empty: leave it away')
            if 'back' in d and (type(d['back']) is not int or not self.quiet): raise Plan(f'{w}, "sheet": "back" is the number of the step to go back to if it is not so' + ('' if self.quiet else '; it belongs to a wordless booklet, here write "fail"'))
            for z in things(d, 'tags', f'{w}, "sheet"'):
                known(z, 'at text', f'{w}, "sheet", "tags"'); kinds(z, f'{w}, "sheet", "tags"', text='text'); nums(z.get('at'), 3, f'{w}, "sheet", "tags", "at"')
                if not z.get('text', '').strip(): raise Plan(f'{w}, "sheet", "tags": "text" is empty')
            if not (d.get('real') or d.get('frames') or d.get('moves') or d.get('dims') or str(d.get('note', '')).strip()): raise Plan(f'{w}, "sheet": say what to compare: "frames" around what must line up, "moves" for what must move, "dims" for a distance, or a "note"')
        for k in ('check', 'sheet'):
            for z in things(s.get(k) or {}, 'frames', f'{w}, "{k}"'): known(z, 'at size', f'{w}, "{k}", "frames"'); nums(z.get('at'), 3, f'{w}, "{k}", "frames", "at"'); nums(z.get('size'), 2, f'{w}, "{k}", "frames", "size"', 0)
        for k in ('check', 'sheet'):
            for z in things(s.get(k) or {}, 'dims', f'{w}, "{k}"'):
                q = f'{w}, "{k}", "dims"'; known(z, 'from to text shift', q); kinds(z, q, text='text'); [nums(z.get(i), 3, f'{q}, "{i}"') for i in ('from', 'to')]; nums(z.get('shift', (0, 0, 0)), 3, f'{q}, "shift"')
                if not z.get('text', '').strip(): raise Plan(f'{q}: "text" is empty: write the distance, "17.5 to 18.0 mm"')
                if not np.subtract(z['to'], z['from']).any(): raise Plan(f'{q}: "from" and "to" are the same point')
        if s.get('wrong'):
            d = s['wrong']; known(d, 'at rot matrix view', f'{w}, "wrong"'); aim(d, 'view', f'{w}, "wrong"'); place_of(d, f'{w}, "wrong"')
            if not s['puts']: raise Plan(f'{w}: "wrong" shows the last item the step adds, but the step adds nothing')
            if s['puts'][-1].carried is not None: raise Plan(f'{w}: "wrong" shows the last item in a wrong place, but that one is only a piece of a unit ("with"). Put the item it is about last, or draw both states on a "sheet"')
        for k, D in (('slide', things(s, 'slide', w)), ('sheet", "moves', things(s.get('sheet') or {}, 'moves', f'{w}, "sheet"'))):
            for d in D:
                if not isinstance(d.get('both', False), bool): raise Plan(f'{w}, "{k}": "both" must be true or false')
                z = f'{w}, "{k}"'; known(d, 'at by both about axis turn', z); nums(d.get('at'), 3, z + ', "at"')
                if ('by' in d) == ('turn' in d): raise Plan(f'{z}: give either "by" (a straight move) or "about", "axis" and "turn" (a turning one)')
                if 'by' in d:
                    nums(d['by'], 3, z + ', "by"')
                    if 'about' in d or 'axis' in d: raise Plan(f'{z}: "about" and "axis" belong to "turn"')
                else:
                    c, x = nums(d.get('about'), 3, z + ', "about"'), nums(d.get('axis', (0, 0, 1)), 3, z + ', "axis"'); nums(d['turn'], 0, z + ', "turn"')
                    if np.linalg.norm(x) < 1e-6 or not 10 <= abs(d['turn']) <= 330: raise Plan(f'{z}: "axis" must not be zero, "turn" is 10 to 330 degrees or -10 to -330')
                    if np.linalg.norm(np.cross(x / np.linalg.norm(x), np.array(d['at'], float) - c)) < 1e-3: raise Plan(f'{z}: "at" lies on the axis: take the point of the part that travels')

    def not_in_box(self, m):
        """What a sub-assembly has that a white box cannot show. Whatever is listed here needs pages of its own, or the reader would never see it."""
        S = self.models[m]['steps']; bad = {k for i, s in enumerate(S) for k in s if s[k] and k not in ('add', 'puts', 'per_page') and not (k == 'view' and i == 0)}
        return sorted(bad) + (['a sub-assembly of its own'] if any(p.model for s in S for p in s['puts']) else [])

    def how(self, m):
        """"box" or "pages"."""
        h = self.models[m].get('how'); bad = self.not_in_box(m)
        if h == 'box' and bad: raise Plan(f'model {m}: a white box cannot show {bad}. Leave "how" away, then it gets pages of its own')
        return h or ('box' if len(self.models[m]['steps']) <= 3 and not bad and not self.tiny(m) else 'pages')

    def bounds(self, s):
        """What the picture of a step has to hold: the parts, the places they go to, and both ends of every thick arrow."""
        if not s.prior and not s.puts: return np.zeros(4)      # everything lies aside at this moment
        e = R.extent(self.draw(s.prior + [x for p in s.puts for T in ((p.shown(), p.M) if p.off is not None else (p.M,)) for x in self.expand(p, T)]), s.view); P = [R.basis(s.view)[:2] @ np.array(v, float) for q in s.q.get('slide', []) for v in course(q)]
        return np.r_[np.min([e[:2], *P], 0), np.max([e[2:], *P], 0)]

    def box_scale(self, m):
        """Points per mm in the white box of m."""
        Z = self.stages(m); return min(fit_scale(self.bounds(z), 190 if len(Z) < 3 else 150, 108, min(1.25 * self.t['max_scale'], 3)) for z in Z)

    def tiny(self, m):
        """Would something in the white box of m be too small to see? Then pages of its own are better."""
        if m not in self.small:
            size = lambda xs, v: (lambda e: max(e[2] - e[0], e[3] - e[1]))(R.extent(self.draw(xs), v)); self.small[m] = min(size(self.expand(p, p.M), z.view) for z in self.stages(m) for p in z.puts) * self.box_scale(m) < 6
        return self.small[m]

    def items(self, m, seen=()):
        """Everything a model consists of: [(part id, matrix)]."""
        if m in seen: raise Plan(f'model {m} contains itself')
        if m not in self.flat:
            *_, self.flat[m] = self.states(m, seen + (m,))
            if not self.flat[m] and m != self.main: raise Plan(f'model {m}: at its end nothing is there, everything has been put "away", but another model uses it')
        return self.flat[m]

    def returns(self, m, n, puts, aside):
        """Which of the things that lie aside each item of a step is that comes "again". p.was: (step in which it was taken away, part, place, id); p.back: it was only taken away and put back in this one step, as it was.
        `aside` holds what a unit consisted of when it was taken away, so nothing can come back that is not there, nor twice."""
        free = list(range(len(aside))); kind = lambda k, p: self.same[aside[k][1]] == self.same[p.part]; there = lambda k, p, T=None, tol=.05: self.fills(aside[k][1], aside[k][2], p.part, p.M if T is None else T, tol); mine = lambda k, p: p.id is not None and aside[k][3] == p.id
        def take(p, k): p.was = aside[k]; free.remove(k)
        def crew(p, k):      # the pieces that ride on p, if p is the thing k: each finds its own among what was taken away together with it, first those that stand as they stood in the unit
            left = [x for x in free if x != k and aside[x][0] == aside[k][0]]; got = {}; F = aside[k][2] @ np.linalg.inv(p.M)
            for exact in (True, False):
                for q in puts:
                    if p.id is None or q.carried != p.id or q in got: continue
                    x = max((x for x in left if kind(x, q) and (not exact or there(x, q, F @ q.M, .2))), key=lambda x: (mine(x, q), x), default=None)
                    if x is not None: got[q] = x, exact; left.remove(x)
            return got
        explicit = [p for p in puts if p.again]
        for p in explicit:      # 1. what stands as it stood: only that one thing can be it
            k = max((k for k in free if p.unseen and kind(k, p) and self.unmoved(p, aside[k])), key=lambda k: (aside[k][0] == n, mine(k, p), k), default=None)
            if k is not None: take(p, k)
        for p in puts:      # 2. units, each as a whole, also behind a part that is fixed to a bought one
            p.leads = p.id is not None and any(q.carried == p.id for q in puts); K = [k for k in free if kind(k, p)] if p.leads and not p.was and (p.again or p.part and self.parts[p.part].attached) else []
            G = {k: g for k in K for g in [crew(p, k)] if g or p.again}
            if not G: continue
            k = max(G, key=lambda k: (len(G[k]), sum(e for _, e in G[k].values()), mine(k, p), there(k, p), k)); take(p, k)
            for q, (x, _) in G[k].items(): take(q, x)
        for fit in (mine, there, lambda k, p: True):      # 3. all others: by name, by place, any one of its kind
            for p in explicit:
                k = max((k for k in free if not p.was and kind(k, p) and fit(k, p)), key=lambda k: (mine(k, p), there(k, p), k), default=None)
                if k is not None: take(p, k)
        for p in explicit:
            if not p.was: raise Plan(f'{m} step {n + 1}: {p.part!r} cannot come "again": no "pose" of this model has taken one (or a unit with one in it) "away" before, or it has come back already')
        for p in puts:      # 4. what is fixed to a bought part comes back without a word
            k = max((k for k in free if not p.again and not p.was and p.part and self.parts[p.part].attached and kind(k, p) and (mine(k, p) or there(k, p))), key=lambda k: (mine(k, p), there(k, p), k), default=None)
            if k is not None: take(p, k)
        for p in puts:
            if not p.was: p.leads = False; continue
            same = self.unmoved(p, p.was); lead = next((q for q in puts if p.carried is not None and q.id == p.carried), None); p.back = same and p.was[0] == n and p.off is None and (lead is None or lead.off is None)      # with an arrow it is shown how it goes in: that is work
            if p.unseen and not same: raise Plan(f'{m} step {n + 1}: {p.part!r} is "unseen", but it does not stand as it stood when it was taken "away" at {[round(float(v), 2) for v in p.was[2][:3, 3]]}: the reader has to see what moves, turns or changes. Leave "unseen" away, or let it come "with" the piece that carries it')
            if p.back and p.highlight is None: p.highlight = False
        aside[:] = [aside[k] for k in free]

    def unmoved(self, p, was):
        """Does a thing that comes back stand as it stood? Not only in the same space: nothing on it has turned, and a thin sheet has not moved by its thickness."""
        _, i, T, _ = was; V = self.parts[p.part].geo.V; return i == p.part and np.abs(R.move(T, V) - R.move(p.M, V)).max() <= min(.02, .1 * self.thick(i))

    def thick(self, i):
        """The smallest thickness of a part, however it lies in its file."""
        g = self.parts[i].geo
        if not hasattr(g, 'thick'): g.thick = max(min(g.size.min(), spread(g.V)[0]), 1e-6)
        return g.thick

    def states(self, m, seen=()):
        """What stands there while each step is done, everything where "pose" has put it by then; the last one: the finished model."""
        if m not in self.stand:
            out = []; xs = []; at = {}; aside = []; flat = lambda: [x for q in xs for x in q]      # one entry per item, so that one can go without disturbing the others
            for n, s in enumerate(self.models[m]['steps']):
                for z in s.get('pose', []):      # "as" alone changes the look and keeps the place; "rot" alone keeps the place, too
                    p, a, i, T = old = at[z['id']]; i = z.get('as', i); T = place_of(z, f'{m}, "pose"') if set(z) & {'at', 'matrix'} else R.pose(T[:3, 3], z['rot']) if 'rot' in z else T
                    if 'at' in z and 'rot' not in z and not np.allclose(old[3][:3, :3], np.eye(3), atol=1e-6): self.warnings.append(f'model {m} step {n + 1}, "pose": {z["id"]!r} was turned, and "at" without "rot" turns it back to the way its file holds it. Give "rot" as well: the old one if it only slides, [0, 0, 0] if it is meant')
                    self.moved.setdefault((m, n), []).append((z, p, old, i, T))
                    if z.get('away'): aside += [(n, k, X, z['id']) for k, X in ([(i, T)] if i else self.expand(p, T, seen))]
                    if not z.get('away') and i == old[2] and np.allclose(T, old[3], rtol=0, atol=1e-6): raise Plan(f'model {m}, "pose": nothing changes for {z["id"]!r}: it already stands there and looks like this. Leave it away')
                    at[z['id']] = p, a, i, T; xs[a] = [] if z.get('away') else [(i, T)] if i else self.expand(p, T, seen)
                out.append(flat()); self.laid[m, n] = list(aside)      # what lies aside in this step, before any of it comes back
                self.returns(m, n, s['puts'], aside)
                for p in s['puts']:
                    if p.id is not None: at[p.id] = p, len(xs), p.part, p.M
                    xs.append(self.expand(p, p.M, seen))
            self.stand[m] = out + [flat()]
        return self.stand[m]

    def expand(self, p, T, seen=()): return [(p.part, T)] if p.part else [(i, T @ X) for i, X in self.items(p.model, seen)]

    def stages(self, m):
        """The steps inside the white box of m, checked like all others."""
        if m not in self.inner:
            out = self.inner[m] = []; d = self.models[m]; view = tuple(d['steps'][0].get('view', d.get('view', R.VIEW)))
            for i, q in enumerate(d['steps']):
                s = Step(); s.q, s.model, s.i, s.prior, s.puts, s.view, s.turn, s.where = q, m, i, self.states(m)[i], q['puts'], view, False, f'white box {m}, stage {i + 1}'; s.parts = Counter(self.same[p.part] for p in s.puts if not self.parts[p.part].attached and not p.again); s.joins, s.boxes, s.subs = [], [], {}; out.append(s)
        return self.inner[m]

    def box_stages(self): return [z for m in self.inner if m in self.boxed for z in self.inner[m]]

    def walk(self, m, times, total, seen):
        """Steps in building order: a sub-assembly made on its own pages comes just before the step that needs it.
        times: how many one parent takes; total: how many the reader has to make."""
        d = self.models[m]; view = tuple(d.get('view', R.VIEW)); views = []
        for i, q in enumerate(d['steps']):
            subs = Counter(p.model for p in q['puts'] if p.model); start = len(self.steps)
            for x, n in subs.items():
                if self.how(x) == 'pages':
                    if x in seen: raise Plan(f'model {x} is needed in two different steps: give the count in one step, or make a copy under another name')
                    seen = self.walk(x, n, total * n, seen + (x,))
            s = Step(); s.q, s.model, s.i, s.prior, s.puts, s.times, s.total = q, m, i, self.states(m)[i], q['puts'], times, total; s.view = tuple(q.get('view', view)); seen_ = None if not i else i - 1 if s.prior else max((p.was[0] - 1 for p in s.puts if p.was), default=None); s.turn = q.get('turn', seen_ is not None and turned(s.view, views[seen_], 20.01)); view = s.view; views.append(view)      # against the view in which something of it was seen last
            s.first, s.last = i == 0 and m != self.main, i == len(d['steps']) - 1 and total > 1; s.boxes = [x for x in subs if self.how(x) == 'box']; self.boxed.update(s.boxes); s.joins = [p for p in q['puts'] if p.model and self.how(p.model) == 'pages']; s.subs = subs; s.section = None
            c = Counter(self.same[p.part] for p in s.puts if p.part and not p.again)
            for x in s.boxes:
                self.stages(x)
                for pid, _ in self.items(x): c[self.same[pid]] += subs[x]
            s.parts = OrderedDict((k, c[k]) for k in self.parts if c[k] and not self.parts[k].attached); self.steps.append(s); self.steps[start].section = q.get('section')      # a chapter begins with what is made for its first step
        return seen

    def draw(self, xs): return [(self.parts[i].geo, T, self.parts[i].color) for i, T in xs]

    # ---------- checks ----------
    def count(self):
        """What the reader takes and makes, counted from the pictures: [parts taken by hand, printed in the parts boxes, sub-assemblies made, and needed]."""
        hand, box, made, need = (Counter() for _ in range(4))
        for s in self.steps:
            for k, n in s.parts.items(): box[k] += n * s.total
            for p in s.puts:
                if p.part and not self.parts[p.part].attached and not p.again: hand[self.same[p.part]] += s.total
            for x, n in s.subs.items():
                if x not in s.boxes: continue
                made[x] += n * s.total
                for z in self.inner[x]:
                    for k, c in z.parts.items(): hand[k] += c * n * s.total
            if s.first: made[s.model] += s.total      # the number beside its faint picture
        todo = [(self.main, 1)]      # needed: from the plan itself, without the numbers on the pages
        while todo:
            m, k = todo.pop()
            for x, n in Counter(p.model for q in self.models[m]['steps'] for p in q['puts'] if p.model).items(): need[x] += n * k; todo.append((x, n * k))
        return hand, box, made, need

    def total(self): return Counter(self.same[i] for i, _ in self.items(self.main) if not self.parts[i].attached)      # what is fixed to a bought part (its cable) is drawn, but nobody has to look for it

    def say(self, text, ranges=0):
        """How a text stands on a wordless page: limits as signs, but what is printed on a part stays as it is."""
        return text if text.strip() in self.printed else bare(text, ranges)

    def tool(self, name):
        """What stands for a tool: ('icon' or 'part', which one, its size), or None if a picture would not say all of the name."""
        k = self.icons.get(name)
        if k: z, whole = size_in(name); return ('part' if k in self.parts else 'icon', k, z) if whole else None
        for i, w in TOOLS:
            m = re.search(rf'(?i)(?<![\w-])(?:{w})(?![\w-])', name)
            if m:
                z = trimmed(' '.join((name[:m.start()] + ' ' + name[m.end():]).split()))
                if plain(bare(z, 1)): return 'icon', i, bare(z, 1)
        return None

    def silence(self):
        """A wordless booklet: no word stands in a step. What the plan can only say in words goes to the last pages (`told`, `late`), and each time that is a warning."""
        E, W = self.errors.append, self.warnings.append; ok = lambda x, ranges=0: plain(self.say(x, ranges), self.printed)
        for s in self.steps:
            T = []; q = s.q; d = q.get('sheet') or {}
            def tell(what, text, hint): T.append(text); W(f'{s.where}: {what} is words, so it stands on the last pages and not in the step. {hint}')
            if s.section:
                if not plain(str(s.section['title']), self.printed): E(f'{s.where}: the "title" of a section is a number or a letter, not a word')
                if s.section.get('text'): tell('the "text" of the section', s.section['text'], 'Leave it away if the picture of the finished unit says it')
            if q.get('note'): tell('the "note"', q['note'], 'Draw it: an arrow, a "check", "dims", "wrong", a sign with a number, or one more step')
            for z in q.get('tools', []):
                if not self.tool(z): tell(f'the tool {z!r}', z, 'Its picture would not say all of that: give it one under "icons", or a plain name with its size')
            for z in q.get('signs', []):
                if z.get('text') and z['sign'] != 'type' and not (gear(z['text']) if z['sign'] == 'wear' else ok(z['text'], z['sign'] in SPANS)): tell(f'the text of the sign "{z["sign"]}"', f'{self.words["sign_" + z["sign"]].rstrip(":")}: {z["text"]}', 'Leave a number with its unit there and show the rest in the picture')
            for k, h in (('note', '"moves", "frames", "dims" or a part in its other state ("state_of") show what must be so'), ('fail', '"back" gives the step to go back to')):
                if d.get(k): tell(f'"{k}" of the "sheet"', (self.words['fail'] + ' ' if k == 'fail' else '') + d[k], h)
            if 'back' in d and not 1 <= d['back'] <= s.n: E(f'{s.where}, "sheet": "back" names step {d["back"]}, but only steps 1 to {s.n} are done by then')
            for z in d.get('tags', []):
                if not ok(z['text']): E(f'{s.where}, "sheet": the tag "{z["text"]}" is a word: use the "label" of the part or what is printed on it, or a frame')
            for k in ('check', 'sheet'):
                for z in (q.get(k) or {}).get('dims', []):
                    if not ok(z['text'], 2): E(f'{s.where}, "{k}": the text "{z["text"]}" of a dimension has words: only numbers and a unit')
            if q.get('table'):
                z = q['table']; cells = [z.get('title', ''), *z['columns'], *(c.get('text', '') if isinstance(c, dict) else c for r in z['rows'] for c in r)]
                if z.get('note') or not all(map(ok, cells)): self.late.append((s.n, z)); W(f'{s.where}: the "table" has words, so it stands on the last pages and not before the step. To keep it before the step: no "title" and "note", "" as headings, and only colours, pictures of parts, values with units and pin names')
            if T: self.told[s.n] = T
        printed = self.labelled()
        for v in self.parts.values():
            if v.label and v.id in printed and v.id not in self.listed and not plain(v.label, self.printed): E(f'part {v.id}: the label "{v.label}" is a word: use a length, L or R, or a letter')

    def labelled(self):
        """The parts whose own label is printed somewhere: beside them in a picture, in a parts box, in the list of parts or under their picture in real size."""
        P = [p for s in self.steps + self.box_stages() for p in s.puts if p.part]
        return {i for i in {p.part for p in P if p.named()} | {self.same[p.part] for p in P if not self.parts[self.same[p.part]].attached} | {k for k, p in self.parts.items() if ruled(p) and k not in self.listed} if self.parts[i].label}

    def check(self):
        if self.quiet: self.silence()
        total = self.total(); E, W = self.errors.append, self.warnings.append; bom = self.q.get('bom'); hand, box, made, need = self.count()
        for name, c in (('steps', hand), ('parts boxes', box)):
            if c != total: E(f'the {name} add up to {dict(c)}, the finished model has {dict(total)}')
        if made != need: E(f'sub-assemblies to make by the numbers on the pages: {dict(made)}, needed: {dict(need)}')
        if bom is not None:
            for k in sorted(set(bom) | set(total)):
                if bom.get(k, 0) != total.get(k, 0): E(f'part {k}: {total.get(k, 0)} in the steps, {bom.get(k, 0)} in the parts list')
        else: W('no "bom" in the plan: nothing proves that the steps use every part. Take it from the project\'s own parts list, not from the steps')
        for s in self.steps + self.box_stages(): self.look(s)
        if not self.items(self.main): E('at the end nothing is there: everything has been put "away"')
        for m in self.models:
            if m != self.main and m not in {p.model for x in self.models.values() for s in x['steps'] for p in s['puts']}: W(f'model {m} is never used')
        P = [p for p in self.parts.values() if not p.attached and self.same[p.id] == p.id and p.id not in self.listed]
        def known_(a):      # the length of a part as far as it is sure: (least, most). The file of a screw may have its head in it, which does not belong to its length
            k = a.q.get('make', {}); l = float(k['length'] * a.q.get('scale', 1)) if k.get('length') else a.long if a.q.get('ruler') or k.get('type') == 'box' else None
            return [] if l is None else [(l if a.geo.sure else .5 * l, l)]
        drawn = self.labelled()
        for a in (p for p in self.parts.values() if p.label and p.id in drawn):      # every label that is printed somewhere, also on another state of a part and on what is fixed to one
            if over_zero(a.label): W(f'part {a.id}: the label "{a.label}" is no size: something divided by zero'); continue
            m = re.fullmatch(rf'(?:.*\d\s*[xX\u00d7]\s*)?({NUM})\s*(mm|cm|in)?', length_label(a.label)); L = known_(a) + (known_(self.parts[self.same[a.id]]) if self.same[a.id] != a.id else [])      # a spring that is pressed keeps the name of its free length
            if not (m and L and a.round): continue
            t = amount(m[1])[0]
            if not any(low - max(.5, .02 * l) <= t * k <= l + max(.5, .02 * l) for low, l in L for k in ({'mm': (1,), 'cm': (10,), None: (1, 25.4)}.get(m[2], (25.4,)))): W(f'part {a.id}: the label "{a.label}" in a circle is read as its length, but it is {L[0][1]:g} mm long. Correct one of them, or use "shape": "square" if the label means something else')
        for a in (p for p in self.parts.values() if p.q.get('ruler') and p.id not in self.listed):      # what is fixed to a bought part, too: the first pages draw it
            it, v, _, w, h = lying(a); w, h = w / REAL, h / REAL
            if w > RULER or h > RULER_H: E(f'part {a.id} is {w:.1f} x {h:.1f} mm, the page has room for {RULER:.1f} x {RULER_H:.1f} mm in real size: leave "ruler" away and write the length in "label"'); continue
            if spread(R.move(it[0][1], it[0][0].V) @ R.basis(v)[:2].T)[0] < .5 * spread(it[0][0].V)[1]: W(f'part {a.id} shows its narrow side in real size: export it along its axes, so that it lies flat, or leave "ruler" away if the page is too low for its broad side')
            if h < .1: W(f'part {a.id} is only {h:.2g} mm wide, a hair in real size: leave "ruler" away and write the length in "label"')
            if leaning(a) or a.q['ruler'] is True and straight(it[0], v) is False: W(f'part {a.id} lies at a slant in its file, so its picture in real size may be too short: export it along an axis' + ('' if isinstance(a.q['ruler'], str) else ', or name the axis that is its length: "ruler": "x"'))
        for i, a in enumerate(P):
            for b in P[i + 1:]:
                x, y = np.sort(a.geo.size), np.sort(b.geo.size); same = np.abs(x - y) / np.maximum(np.maximum(x, y), 1e-9) < .06
                near = same.sum() == 3 or same.sum() == 2 and (np.minimum(x, y) / np.maximum(np.maximum(x, y), 1e-9)).min() > .45
                if near and np.abs(a.rgb - b.rgb).max() < 24 and not (a.label and b.label and a.label != b.label): W(f'{a.id} and {b.id} look alike: give them different colours or a "label" each')

    def compared(self, s):
        """What a comparing page shows: everything built so far without the parts under "hide"."""
        away = s.q['sheet'].get('hide', []); return [x for x in s.prior + [x for p in s.puts for x in self.expand(p, p.M)] if x[0] not in away]

    def sheet_view(self, s):
        """The comparing page of a step: (what is built so far, view, box of the picture with its margin, points per mm)."""
        d = s.q['sheet']; v = tuple(d.get('view', s.view)); it = self.draw(self.compared(s)); B = R.basis(v)[:2]; w, h = PW - 2 * M, FOOT - 56 - (32 if d.get('fail') and not self.quiet else 0)
        if 'focus' in d: f, r = B @ np.array(d['focus'], float), d['radius']; return it, v, np.array([f[0] - r * w / h, f[1] - r, f[0] + r * w / h, f[1] + r]), h / (2 * r)
        e = R.extent(it, v); P = [B @ np.array(z['at'], float) + np.array(z['size'], float) * k for z in d.get('frames', []) for k in (-.5, .5)] + [B @ np.array(z, float) for q in d.get('moves', []) for z in course(q)] + [B @ np.add(q[k], m) for q in d.get('dims', []) for k in ('from', 'to') for m in ((0, 0, 0), q.get('shift', (0, 0, 0)))]
        lo, hi = np.min([e[:2], *P], 0), np.max([e[2:], *P], 0); g = 0 if d.get('real') else .03 * max(hi - lo); lo, hi = lo - g, hi + g; sc = REAL if d.get('real') else min((w - 20) / (hi - lo)[0], (h - 20) / (hi - lo)[1], 3 * self.t['max_scale'])
        if d.get('real'): m = np.maximum(0, np.array([320, 160]) / sc - (hi - lo) - 20 / sc) / 2; lo, hi = lo - m, hi + m      # room for the texts beside a small unit
        return it, v, np.r_[lo - 10 / sc, hi + 10 / sc], sc

    def sheet_arrows(self, s, v, box, sc):
        """The thick arrows of a comparing page: [(move, its way)] in points from the top left corner of its picture."""
        B = R.basis(v); f = lambda q: np.array([(B[0] @ q - box[0]) * sc, (box[3] - B[1] @ q) * sc]); return [(q, np.array([f(v) for v in course(q)])) for q in s.q['sheet'].get('moves', [])]

    def framed(self, s, kind, items, v, box, sc, over=()):
        """Every frame has to lie in its picture, to be large enough on paper and to hold something. What shows in it, below its red line and the arrows `over` it, goes into the report: a reader takes whatever stands out there for the thing meant."""
        frames = s.q[kind].get('frames', []); where = f'{s.where}, "{kind}"'; eps = 1e-6 * (box[2:] - box[:2]).max(); names = [i for i, _ in (self.compared(s) if kind == 'sheet' else s.prior + [x for p in s.puts for x in self.expand(p, p.M)])]; B = R.basis(v)[:2]
        if frames and not hasattr(s, 'inside'): s.inside = {}
        for i, z in enumerate(frames, 1):
            c, h = B @ np.array(z['at'], float), np.array(z['size'], float) / 2; out = s.inside.setdefault(kind, []); out.append(None)      # the n-th entry always belongs to the n-th frame
            if (c - h < box[:2] - eps).any() or (c + h > box[2:] + eps).any(): self.errors.append(f'{where}: frame {i} leaves the picture: another "at", a smaller "size" or a larger "radius"'); continue
            if 2 * h.min() * sc < 7: self.warnings.append(f'{where}: frame {i} is only {2 * h.min() * sc:.1f} points high or wide on the page, too small to look into: a larger "size", or a smaller "radius"')
            k = min(max(150 / h.max(), 12 / h.min()), (4e6 / (4 * h[0] * h[1])) ** .5); q = R.project(items, v, k, (*(c - h), *(c + h)))[1]; q = q[:max(1, int(2 * h[1] * k + .5)), :max(1, int(2 * h[0] * k + .5))]      # enough samples along both sides, and only those that lie in the frame
            l = (1.9 if kind == 'sheet' else 1.5) / sc * k; a = int(np.ceil(l)) if min(q.shape) > 2.5 * l else 0; free = np.zeros(q.shape, bool); free[a:q.shape[0] - a, a:q.shape[1] - a] = True; full = (q >= 0) & free      # not what lies under the line of the frame
            if full.sum() < .05 * free.sum() and max(full.any(0).mean(), full.any(1).mean()) < .3: self.errors.append(f'{where}: frame {i} is empty: nothing is there in this view'); continue      # something thin counts if it runs through a good part of the frame
            n = np.bincount(q[full], minlength=len(items)); im = Image.new('1', q.shape[::-1]); o = np.array([c[0] - h[0] - box[0], box[3] - c[1] - h[1]])
            for g in over: ImageDraw.Draw(im).polygon([tuple((np.array(x) / sc - o) * k) for x in g], fill=1)
            m = np.bincount(q[full & ~np.asarray(im)], minlength=len(items)); names_ = lambda J: ', '.join(dict.fromkeys(names[j] for j in J)); gone = [j for j in np.flatnonzero(n >= 4) if m[j] < .3 * n[j]]
            big = [j for j in gone if n[j] >= .2 * free.sum()]; small = [j for j in gone if j not in big]
            if big: self.errors.append(f'{where}: an arrow covers {names_(big)} in frame {i}: move the "at" of the arrow aside'); continue
            if small: self.warnings.append(f'{where}: an arrow covers {names_(small)} in frame {i}: if that is what the reader has to find, move the "at" of the arrow aside')
            c = Counter()
            for j in np.flatnonzero(m >= 4): c[names[j]] += int(m[j])
            out[-1] = {x: max(.0001, round(float(y / free.sum()), 4)) for x, y in c.most_common()}

    def measured(self, s, kind, items, v, box, sc):
        """Dimensions must lie in their picture, be seen without foreshortening, and agree with the model."""
        w = f'{s.where}, "{kind}"'; size = (box[2:] - box[:2]) * sc
        for z in s.q[kind].get('dims', []):
            a, b, *P = dim_line(z, v, box, sc); l = float(np.linalg.norm(np.subtract(z['to'], z['from']))); seen = np.hypot(*(b - a)) / sc
            if any((q < 0).any() or (q > size).any() for q in (a, b, *P)): self.errors.append(f'{w}: the dimension "{z["text"]}" leaves the picture: a larger "radius" or a smaller "shift"'); continue
            if abs(R.basis(v)[2] @ np.subtract(z['to'], z['from'])) > .1001: self.errors.append(f'{w}: the dimension "{z["text"]}" is seen at a slant, so it cannot be compared: take a straight "view" across it, with "from" and "to" at the same depth')
            elif seen * sc < 8: self.errors.append(f'{w}: the dimension "{z["text"]}" is only {seen * sc:.1f} points long on the page: a smaller "radius"')
            for k in ('from', 'to'):      # a distance is measured between edges: is there one within half a millimetre or 2 points on paper?
                c = R.basis(v)[:2] @ np.array(z[k], float); g = max(.5, 2 / sc); deep, ids, *_ = R.project(items, v, 24 / g, (c[0] - g, c[1] - g, c[0] + g, c[1] + g)); q = np.where(ids >= 0, deep, -1e9); step = np.abs(np.diff(q, 2, axis=0)).max(initial=0), np.abs(np.diff(q, 2, axis=1)).max(initial=0)
                if len(np.unique(ids)) < 2 and max(step) < .5: self.warnings.append(f'{w}: at the "{k}" end of the dimension "{z["text"]}" there is no edge in this view, so the reader cannot tell where to measure from')
            if abs((a - P[0]) @ (b - a)) / max(np.hypot(*(b - a)), 1e-6) > 2: self.warnings.append(f'{w}: "shift" moves the dimension "{z["text"]}" along itself, so it no longer stands beside what it measures: move it across')
            t = said(z['text'])
            if not t: self.warnings.append(f'{w}: the dimension "{z["text"]}" gives no length in mm, cm or inches, so nothing compares it with the model')
            near = lambda q: (0 if q in (0., 1e9) else -.001 - 1e-6 * q) if t[2] == 'strict' else .001 + 1e-6 * q if t[2] else max(.1, .01 * q)      # a plain length may be rounded; limits are meant as they are written, and "< 100 mm" is not 100 mm
            if t and not t[0] - near(t[0]) <= l <= t[1] + near(t[1]): self.warnings.append(f'{w}: the dimension says "{z["text"]}", but its points are {l:.6g} mm apart in the model. Wrong points, or something stands in another place than at the moment of measuring ("pose")')

    def look_sheet(self, s):
        """Checks on the comparing page of a step."""
        E, W = self.errors.append, self.warnings.append; where = s.where
        there = {i for i, _ in s.prior} | {i for p in s.puts for i, _ in self.expand(p, p.M)}; no = [z for z in s.q['sheet'].get('hide', []) if z not in there]
        if no: E(f'{where}, "sheet": "hide" names {", ".join(no)}, which is not there at this moment')
        if not self.compared(s): E(f'{where}, "sheet": "hide" leaves nothing to compare'); return
        d = s.q['sheet']; it, v, box, sc = self.sheet_view(s); B = R.basis(v)[:2]; A = self.sheet_arrows(s, v, box, sc); size = (box[2:] - box[:2]) * sc; self.framed(s, 'sheet', it, v, box, sc, [g for q, a in A for g in fat_arrow(a, q.get('both'))])
        self.measured(s, 'sheet', it, v, box, sc)
        if d.get('real'):
            room = np.array([PW - 2 * M, FOOT - 56 - (32 if d.get('fail') and not self.quiet else 0)])
            if (size > room + .01).any(): E(f'{where}, "sheet": in real size the picture is {size[0] / sc:.0f} x {size[1] / sc:.0f} mm, the page has room for {room[0] / sc:.0f} x {room[1] / sc:.0f} mm: leave parts out with "hide", or give the distances with "dims" instead of "real"')
            u = R.extent(it, v); u = u[2:] - u[:2]
            k = max(box[2:] - box[:2]); k = max(300 / k, min(3 / max(u.min(), 1e-9), 4000 / k)); q = R.project(it, v, k, box)[1]; n = np.bincount(q[q >= 0], minlength=len(it)); how = [straight(z, v) for z in it]; flat, maybe = (sum(c for c, h in zip(n, how) if h is x) for x in (True, None))
            def onend(z):      # a rod seen from its end, a plate from its edge: the direction that proves it, else None
                X = R.move(z[1], z[0].V); w, U = np.linalg.eigh(np.cov(X.T)); d = np.ptp(X @ U, axis=0); o = np.argsort(d); (a, c, l), (p_, q_) = d[o], spread(X @ B.T)
                return (U[:, o[0]], q_) if c > 5 * a and p_ < .5 * c or p_ < .5 * min(1, c) else (U[:, o[2]], 0) if l > 3 * c and q_ < .5 * l else None
            no = [(c, x, np.r_[X.min(0), X.max(0)]) for c, z in zip(n, it) if c for x, X in [(onend(z), R.move(z[1], z[0].V))] if x is not None]; big = max(no, key=lambda x: x[0], default=(0, (None, 0), None)); same = sum(c for c, x, _ in no if abs(x[0] @ big[1][0]) > .98)
            corner = big[1][1] and any(x[1] >= 5 and abs(x[0] @ big[1][0]) <= .98 and (b[:3] <= big[2][3:] + 1).all() and (big[2][:3] <= b[3:] + 1).all() for _, x, b in no)      # several side by side do not make a flat side; two plates at a corner, also a short one, make an outline that can be compared
            if not n.sum() or same > .9 * n.sum() and not corner: E(f'{where}, "sheet": "real", but the unit is seen from its edge, a line or a dot without width: a "view" that looks at its flat side')
            elif flat < .5 * n.sum() <= flat + maybe: W(f'{where}, "sheet": "real" is true to size only if the part lies straight in its file, and nothing flat on it proves that: compare the size on paper with the parts list')
            elif flat < .5 * n.sum(): E(f'{where}, "sheet": "real" is true to size only where the unit is seen straight on, and most of it is seen at a slant here: a "view" such as "top" or "front", or the two angles that look straight at its flat side')
        if 'focus' in d:
            q = R.project(it, v, 300 / (box[3] - box[1]), box)[1][3:297, 3:-3] >= 0      # without what lies under its red edge
            if q.sum() < 30: E(f'{where}: the "sheet" is empty: the focus is wrong')
            elif max(np.ptp(np.flatnonzero(q.any(a))) for a in (0, 1)) < 30: E(f'{where}: what the "sheet" shows is tiny: a smaller "radius" or another "focus"')
        for z in d.get('tags', []):
            q = (B @ np.array(z['at'], float) - box[:2]) * sc
            if (q < 9).any() or (q > size - 9).any(): E(f'{where}: the tag "{z["text"]}" of the "sheet" lies outside its picture or on its edge')
        gone = set(d.get('hide', [])); V = lambda x: np.concatenate([R.move(T, g.V) for g, T, _ in self.draw([x])]); inside = lambda q, U: ((q >= U.min(0) - .5) & (q <= U.max(0) + .5)).all(); every = s.prior + [x for p in s.puts for x in self.expand(p, p.M)] if gone else []; shown_, hidden = [V(x) for x in every if x[0] not in gone], [(x[0], V(x)) for x in every if x[0] in gone]
        for what, q in [(f'the tag "{z["text"]}"', z['at']) for z in d.get('tags', [])] + [('an arrow', z['at']) for z in d.get('moves', [])]:
            q = np.array(q, float); n = next((i for i, U in hidden if inside(q, U)), None)
            if n and not any(inside(q, U) for U in shown_): W(f'{where}, "sheet": {what} stands at {n}, which "hide" has taken out of this picture')
        u = R.extent(it, v); u = max(u[2:] - u[:2]) * sc
        e = R.extent(it, v); far = max([away(e, [B @ p for p in course(q)]) * sc for q in d.get('moves', [])] + [away(e, [B @ np.array(z['at'], float)]) * sc for z in d.get('frames', [])] + [0])
        if 'focus' not in d and not d.get('real') and u < .3 * max(size) and (u < 40 or far > u or not (d.get('frames') or A)): E(f'{where}: the model is tiny on the "sheet", {u:.0f} of {max(size):.0f} points: ' + ('a frame or an arrow lies far away from it' if d.get('frames') or A else 'aim at it with "focus" and "radius"'))
        for q, a in A:
            n = length(a); P = np.array([x for g in fat_arrow(a, q.get('both')) for x in g])
            if edge_on(q, v): E(f'{where}: an arrow of the "sheet" points at the reader, so it is not readable. Take another "view"')
            elif any((z < -.01).any() or (z > size + .01).any() for z in a): E(f'{where}: an arrow of the "sheet" leaves the picture: a shorter arrow or a larger "radius"')
            elif (P < 1).any() or (P > size - 1).any(): E(f'{where}: an arrow of the "sheet" runs over the edge of its picture: a larger "radius" or a shorter arrow')
            elif cramped(q, v, sc): E(f'{where}: a turning arrow of the "sheet" is too small on paper, its line covers itself: a point further from the axis, a smaller "turn" or a smaller "radius" of the picture')
            elif n < (26 if q.get('both') else 14): E(f'{where}: an arrow of the "sheet" is too short to be seen: a longer "by", a larger "turn" or a point further from the axis')

    def dim_box(self, z, view, box, sc, size):
        """A dimension as it is drawn, in points from the top left corner of its picture: (text, its two ends, the two points it measures, place of the text). The checks and the drawing use the same."""
        a, b, u, v = dim_line(z, view, box, sc); t = self.say(z['text'], 2) if self.quiet else z['text']; W, H = (box[2:] - box[:2]) * sc; return t, a, b, u, v, dim_text(a, b, u, v, self.fonts.width(t, 'B', size) + 8, size + 6, W, H)

    def uncovered(self, d, v, f, r):
        """What of a close-up (200 x 200 samples around f) stays free of its own dimensions, their texts and the lines of its frames."""
        w = close_up(d, self.t); k = w / (2 * r); im = Image.new('1', (200, 200), 1); q = ImageDraw.Draw(im); u = 200 / w; box = np.array([f[0] - r, f[1] - r, f[0] + r, f[1] + r]); line = lambda a, b, n: q.line([tuple(a * u), tuple(b * u)], fill=0, width=max(1, round(n * u)))
        for z in d.get('dims', []):
            _, a, b, *P, (x, y, tw, th) = self.dim_box(z, v, box, k, 8); q.rectangle([x * u, y * u, (x + tw) * u, (y + th) * u], fill=0); line(a, b, 3.1); [line(m, n, 2.6) for m, n in zip(P, (a, b))]; h = min(9 / max(np.hypot(*(b - a)), 1e-6), .4) * (b - a); line(a, a + h, 4); line(b, b - h, 4)
        for z in d.get('frames', []): c, h = R.basis(v)[:2] @ np.array(z['at'], float) - f, np.array(z['size'], float) / 2; a, b = np.array([c[0] - h[0] + r, r - c[1] - h[1]]) * k, np.array([c[0] + h[0] + r, r - c[1] + h[1]]) * k; [line(np.array(m), np.array(n), 3) for m, n in (((a[0], a[1]), (b[0], a[1])), ((b[0], a[1]), (b[0], b[1])), ((b[0], b[1]), (a[0], b[1])), ((a[0], b[1]), (a[0], a[1])))]
        return np.asarray(im)

    def room(self, i, T):
        """The space a part takes: (lowest, highest corner)."""
        k = i, T.tobytes()
        if k not in self.rooms: V = R.move(T, self.parts[i].geo.V); self.rooms[k] = np.r_[V.min(0), V.max(0)]
        return self.rooms[k]

    def fills(self, a, A, b, B, tol=.05):
        """Does part a, placed by A, lie exactly where part b placed by B lies? A cube turned by 90 degrees does."""
        if np.abs(self.room(a, A) - self.room(b, B)).max() > tol: return False
        P, Q = (R.move(T, self.parts[i].geo.V) for i, T in ((a, A), (b, B))); return all(np.abs(Q - p).max(1).min() <= tol for p in P[::max(1, len(P) // 200)])

    def twins(self, s):
        """The same part twice in exactly the same place: one of them was forgotten when the place was typed."""
        groups = {}
        for i, T in s.prior + [x for p in s.puts for x in self.expand(p, p.M)]: groups.setdefault(self.same[i], []).append((i, T))
        for k, L in groups.items():
            Q = np.array([self.room(*x) for x in L])
            for m in range(1, len(L)):
                for j in np.flatnonzero(np.abs(Q[:m] - Q[m]).max(1) < .05):
                    tol = min(.05, max(.25 * min(self.thick(L[j][0]), self.thick(L[m][0])), 1e-6))      # two thin sheets lie on each other, not in each other
                    key = s.model, frozenset((L[j][1].tobytes(), L[m][1].tobytes())), k
                    if key not in self.doubled and self.fills(*L[m], *L[j], tol): self.doubled.add(key); self.errors.append(f'{s.where}: two {k} stand in exactly the same place, {[round(float(v), 2) for v in L[m][1][:3, 3]]}: one of them has a wrong "at"')

    def order(self, s):
        """Can the parts that a step moves in go in one after another, in any order at all? If each is in the way of another, the step cannot be done as drawn."""
        U = [(p, self.draw(self.expand(p, p.M) + [x for q in s.puts if q.carried is not None and q.carried == p.id for x in self.expand(q, q.M)])) for p in s.puts if p.off is not None and p.carried is None]
        U = [(p, u) for p, u in U if not all(g.thin for g, *_ in u)]      # a cable bends round the other
        if len(U) < 2: return
        B = [np.r_[np.min([R.move(T, g.V).min(0) for g, T, _ in u], 0), np.max([R.move(T, g.V).max(0) for g, T, _ in u], 0)] for _, u in U]; stops = set()
        for i, (p, u) in enumerate(U):
            if p.snap: continue
            lo, hi = B[i][:3] + np.minimum(p.off, 0), B[i][3:] + np.maximum(p.off, 0); l = np.linalg.norm(p.off)
            for j, (q, w) in enumerate(U):
                if j != i and (lo < B[j][3:]).all() and (B[j][:3] < hi).all() and self.blocked(u, w, p.off / l, l) > .12: stops.add((i, j))
        left = set(range(len(U)))
        while left:      # the last one to go in is one that can pass all the others
            z = next((i for i in left if not any((i, j) in stops for j in left)), None)
            if z is None: self.warnings.append(f'{s.where}: {", ".join(dict.fromkeys(U[i][0].part or U[i][0].model for i in sorted(left)))} are in each other\'s way: whichever goes in first, another one can no longer follow its arrow. Two steps, another "from", or "snap" if one gives way'); return
            left.remove(z)

    def rigid(self, s):
        """A unit that goes in as one piece ("with") must be arranged as it was when its pieces were taken away."""
        box = lambda a, A, b, B: np.abs(self.room(a, A) - self.room(b, B)).max() <= .2      # two files of the same form may have other corners on their faces
        def marks(i, T):      # letters and painted places: (what it is, does the order of the points count, points)
            g = self.parts[i].geo; paint = self.parts[i].q.get('paint') or []
            return [((m.shape, m.tobytes()), True, R.move(T, np.array([o, o + u * m.shape[1], o + v * m.shape[0]]))) for m, o, u, v, *_ in getattr(g, 'prints', [])] + [(json.dumps({k: v for k, v in z.items() if k != 'color'}, sort_keys=True), False, R.move(T, g.V[np.unique(g.F[g.P == n])])) for n, z in enumerate(paint, 1) if (g.P == n).any()]
        def kept(p, q):      # the same form in the same place on p; what is printed or painted on it, too
            (_, i, A, _), (_, k, C, _) = p.was, q.was; A, C = np.linalg.inv(A) @ C, np.linalg.inv(p.M) @ q.M
            if not (self.fills(k, A, q.part, C, .2) if k == q.part else box(k, A, q.part, C)): return False
            a, b = marks(k, A), marks(q.part, C); near = lambda x, y, order: np.abs(x - y).max() <= .2 if order else np.abs(np.r_[x.min(0) - y.min(0), x.max(0) - y.max(0)]).max() <= .2 and all(np.abs(y - z).max(1).min() <= .2 for z in x[::max(1, len(x) // 100)])
            return all(any(near(x, y, order) for w_, _, y in b if w_ == w) for w, order, x in a if any(w_ == w for w_, *_ in b))      # as a set: 12V on two opposite sides looks the same when it is turned round
        for p in s.puts:
            if p.was and p.leads and p.was[1] != p.part and not box(p.was[1], np.eye(4), p.part, np.eye(4)): self.warnings.append(f'{s.where}: {p.part} has another form than {p.was[1]} had when the unit was taken "away", so the unit seems to change its shape')
            wrong = [q for q in s.puts if p.was and p.id is not None and q.carried == p.id and q.was and q.was[0] == p.was[0] and not kept(p, q)]      # only what was taken away in one and the same step was a unit
            if wrong: self.warnings.append(f'{s.where}: {", ".join(dict.fromkeys(q.part for q in wrong))} comes back in another place, turned or in another form on {p.part} than when the unit was taken "away", so the unit seems to change its shape: work out the new places of all pieces from the same movement')

    def look(self, s):
        """Checks on the pictures of one step or one stage of a white box."""
        E, W = self.errors.append, self.warnings.append; where = s.where; prior = self.draw(s.prior); n = sum(s.parts.values()); at0 = len(prior)
        if n > self.t['max_parts']: W(f'{where}: {n} parts at once; in the sets studied nine of ten steps have at most 7')
        if len(s.parts) > self.t['max_kinds']: W(f'{where}: {len(s.parts)} kinds of parts at once; more than 4 is rare')
        same = sum(p.back for p in s.puts)      # taken apart and put back as it was: nothing the reader has to do
        if same == len(s.puts) and same == sum(z[0] == s.i for z in self.laid.get((s.model, s.i), [])) and not s.q.get('note') and not s.q.get('signs') and not s.q.get('check') and not s.q.get('slide') and not s.q.get('sheet') and not s.turn and all(z.get('unseen') or z.get('away') for z in s.q.get('pose', [])): E(f'{where}: nothing happens')
        if not s.prior and not s.puts:
            for k in ('check', 'sheet', 'wrong', 'slide', 'zoom'):
                if s.q.get(k): E(f'{where}: "{k}", but everything lies aside at this moment ("pose" with "away"), so there is nothing to see')
            if not (s.q.get('signs') or s.q.get('note') or s.q.get('tools')): E(f'{where}: an empty page: everything is taken "away" and nothing says so. Take it away in the step that puts the next thing in place, or give this step a sign')
            return
        self.twins(s); self.order(s); self.rigid(s); final = [self.draw(self.expand(p, p.M)) for p in s.puts]; near = s.near = [0] * len(final)      # near: is the item to be seen in the close-up
        if s.q.get('check'):
            d = s.q['check']; v = tuple(d.get('view', s.view)); f = R.basis(v)[:2] @ np.array(d['focus'], float); r = d.get('radius', 20); deep, ids, *_ = R.project(prior + [x for g in final for x in g], v, 100 / r, (f[0] - r, f[1] - r, f[0] + r, f[1] + r)); deep, ids = deep[:200, :200], ids[:200, :200]; at = at0; s.corner = None; ids[:3] = ids[-3:] = -1; ids[:, :3] = ids[:, -3:] = -1      # its red edge lies on the outermost samples
            if turned(v, s.view):      # the turn sign lies in the corner where it covers least; what it covers does not count as seen
                n = int(200 * 29 / close_up(d, self.t)) + 1; C = [(slice(0, n), slice(200 - n, 200)), (slice(0, n), slice(0, n)), (slice(200 - n, 200), slice(200 - n, 200)), (slice(200 - n, 200), slice(0, n))]; e = r * 29 / close_up(d, self.t); F = [(R.basis(v)[:2] @ np.array(z['at'], float) - f, np.array(z['size'], float) / 2 + e) for z in d.get('frames', [])]
                for z in d.get('dims', []):      # nor on a dimension and its text
                    W_ = close_up(d, self.t); k = W_ / (2 * r); bx = np.array([f[0] - r, f[1] - r, f[0] + r, f[1] + r]); _, a, b, *_, g = self.dim_box(z, v, bx, k, 8); there = lambda q: np.array([q[0] / k - r, r - q[1] / k])
                    F += [(there(a + (b - a) * i / 12), np.full(2, e + 3 / k)) for i in range(13)] + [(there((g[0] + g[2] / 2, g[1] + g[3] / 2)), np.array(g[2:]) / 2 / k + e)]
                mid = lambda i: np.array([-1 if i % 2 else 1, 1 if i < 2 else -1]) * (r - e); hit = lambda i: any((abs(c - mid(i)) < h).all() for c, h in F)      # never on a frame
                own = np.cumsum([at0] + [len(g) for g in final]); lost = lambda i: max([((ids[C[i]] >= a) & (ids[C[i]] < b)).sum() / max(((ids >= a) & (ids < b)).sum(), 1) for a, b in zip(own, own[1:])], default=0)      # the largest share of one new thing: a small pin counts as much as the plate it stands on
                s.corner = min(range(4), key=lambda i: 1e6 * hit(i) + 1e5 * lost(i) + ((ids[C[i]] >= at0).sum() if final else (ids[C[i]] >= 0).sum()) + .001 * (np.abs(np.diff(deep[C[i]], axis=1)) > 100 / r).sum() + .0001 * i)      # and where nothing new lies, the emptiest one
                if hit(s.corner): E(f'{where}: the turn sign has no corner of the "check" picture where it does not cover a frame or a dimension: smaller frames, another "shift", a larger "radius" or a "sheet"')
                ids = ids.copy(); ids[C[s.corner]] = -1
            free = self.uncovered(d, v, f, r)
            for i, g in enumerate(final):
                own_ = (ids >= at) & (ids < at + len(g)); c = own_.sum(); near[i] = c >= 30 and (own_ & free).sum() >= max(30, .3 * c); at += len(g)      # of 200 x 200
                if c >= 30 and not near[i]: W(f'{where}: a dimension or a frame covers {s.puts[i].part or s.puts[i].model} in the "check" picture: move it aside with "shift", or take a larger "radius"')
                if 30 <= c < 80 and max(R.extent(g, v)[2:] - R.extent(g, v)[:2]) < .2 * r: W(f'{where}: {s.puts[i].part or s.puts[i].model} is very small in the "check" picture: use a smaller "radius"')
            work = [k for k, p in zip(near, s.puts) if not p.rests()]      # what only came back as it was is no work
            was_ = Counter() if not s.i else Counter((k, np.round(T, 3).tobytes()) for k, T in self.states(s.model)[s.i - 1] + [x for p in self.models[s.model]['steps'][s.i - 1]['puts'] for x in self.expand(p, p.M)]); moved = [n for n, (k, T) in enumerate(s.prior) if not was_[k, np.round(T, 3).tobytes()]]      # what "pose" has put elsewhere: the close-up may be about that
            if work and not any(work) and not (all(p.back or p.unseen for p in s.puts) and np.isin(ids, moved).sum() >= 30): E(f'{where}: the "check" picture does not show anything this step adds: something is in front of it, a dimension or frame lies on it, or the focus is wrong')
            if not work and (ids >= 0).sum() < 30: E(f'{where}: the "check" picture is empty: the focus is wrong')
            self.measured(s, 'check', prior + [x for g in final for x in g], v, np.array([f[0] - r, f[1] - r, f[0] + r, f[1] + r]), close_up(d, self.t) / (2 * r))
            self.framed(s, 'check', prior + [x for g in final for x in g], v, np.array([f[0] - r, f[1] - r, f[0] + r, f[1] + r]), close_up(d, self.t) / (2 * r))
        if s.q.get('sheet'):
            self.look_sheet(s)
        if any(set(z) & {'at', 'rot', 'matrix'} and not z.get('unseen') for z in s.q.get('pose', [])) and not s.q.get('slide'): W(f'{where}: something stands in another place than before, but no "slide" arrow shows it')
        if s.q.get('wrong'): self.look_wrong(s)
        for q in s.q.get('slide', []):
            if edge_on(q, s.view): E(f'{where}: the "slide" arrow points at the reader, so it is not readable. Turn the view')
        if s.q.get('slide'):
            u, v = R.extent(self.draw(s.prior + [x for p in s.puts for T in (p.shown(), p.M) for x in self.expand(p, T)]), s.view), self.bounds(s); big, all_ = max(u[2:] - u[:2]), max(v[2:] - v[:2]); far = max(away(u, [R.basis(s.view)[:2] @ p for p in course(q)]) for q in s.q['slide'])
            if big < .3 * all_ and (far > big or big * min(self.t['max_scale'], 450 / all_) < 14): E(f'{where}: a "slide" arrow lies so far away that the model gets tiny: look at "at", "by" and "about"')
        groups = [self.draw(self.expand(p, p.shown())) for p in s.puts]; everything = prior + [x for g in groups for x in g]
        if not groups: return
        b = R.extent(everything, s.view); k = 700 / max(b[2] - b[0], b[3] - b[1]); ids = R.project(everything, s.view, k, b, 2)[1]; at = at0; seen = np.bincount(ids[ids >= 0], minlength=len(everything))
        for n_, (p, g, z, c) in enumerate(zip(s.puts, groups, final, near)):
            still = prior + self.still(s, p); mates = prior + [x for i, y in enumerate(final) if i != n_ for x in y]
            e = R.extent(g, s.view); alone = (R.project(g, s.view, k, e, 2)[1] >= 0).sum(); f = seen[at:at + len(g)].sum() / max(alone, 1); what = p.part or p.model
            if max(e[2] - e[0], e[3] - e[1]) * k < 60 or min(e[2] - e[0], e[3] - e[1]) * k < 3 or alone < 30:      # small or thin in the whole picture: look again from close by
                m = max(400 / max(e[2] - e[0], e[3] - e[1], 1e-6), min(3 / max(min(e[2] - e[0], e[3] - e[1]), 1e-6), 1e4 / max(e[2] - e[0], e[3] - e[1], 1e-6))); o = 200 / m; some = every = 0
                for t in (.5,) if m * max(e[2] - e[0], e[3] - e[1]) <= 400.1 else (.1, .3, .5, .7, .9):
                    c0 = e[:2] + t * (e[2:] - e[:2]); q = (max(e[0], c0[0] - o), max(e[1], c0[1] - o), min(e[2], c0[0] + o), min(e[3], c0[1] + o)); z1 = R.project(everything, s.view, m, q, 2)[1]; some += ((z1 >= at) & (z1 < at + len(g))).sum(); every += (R.project(g, s.view, m, q, 2)[1] >= 0).sum()
                f = some / max(every, 1)
            at += len(g)
            if not c and p.carried is None and not p.unseen:
                if f < .08: E(f'{where}: {what} is hidden ({f:.0%} visible). Turn the view, pull it out with "from", or aim a "check" picture at it')
                elif f < .25: W(f'{where}: only {f:.0%} of {what} is visible')
            if p.off is not None:
                l = np.linalg.norm(p.off)
                if p.carried is None and np.linalg.norm(R.basis(s.view)[:2] @ p.off) < .35 * l: E(f'{where}: the arrow of {what} points at the reader, so it is not readable. Turn the view')
                if still and not p.snap:
                    q = self.blocked(z, still, p.off / l, l)
                    if q > .12: W(f'{where}: {what} runs into parts that are already there on its way in ({q:.0%} of its outline). Wrong order or direction? If it snaps in: "snap": true')
            if prior:      # touching something new counts too
                lo, hi = (np.min([R.move(T, g_.V).min(0) for g_, T, _ in z], 0), np.max([R.move(T, g_.V).max(0) for g_, T, _ in z], 0)); gap = min(np.linalg.norm(np.maximum(0, np.maximum(R.move(T, g_.V).min(0) - hi, lo - R.move(T, g_.V).max(0)))) for g_, T, _ in mates)
                if gap > 1: W(f'{where}: {what} touches nothing that is already there (gap {gap:.1f})')

    def still(self, s, p):
        """What the same step puts in place without moving it in: for p this is there already."""
        return [x for q in s.puts if q is not p and q.off is None for x in self.draw(self.expand(q, q.M))]

    def pair(self, s):
        """The two pictures "right" and "wrong", which show both places: (view, scale, box, [items right, items wrong], number of items that are the same)."""
        d = s.q['wrong']; z = s.puts[-1]; v = tuple(d.get('view', s.view)); ride = [k for k in s.puts[:-1] if k.carried is not None and k.carried == z.id]; rest = self.draw(s.prior + [q for k in s.puts[:-1] if not any(k is a for a in ride) for q in self.expand(k, k.M)]); own = [self.draw(self.expand(z, T) + [x for k in ride for x in self.expand(k, T @ np.linalg.inv(z.M) @ k.M)]) for T in (z.M, place_of(d, s.where) if 'matrix' in d or 'at' in d else R.pose(z.M[:3, 3], d.get('rot', (0, 0, 0))))]
        e = [R.extent(o, v) for o in own]; u = np.r_[np.minimum(e[0], e[1])[:2], np.maximum(e[0], e[1])[2:]]; r = max(max((u[2] - u[0]) / 2, (u[3] - u[1]) / 1.6) * 1.2, max(max(q[2] - q[0], q[3] - q[1]) for q in e) * .85); c = (u[0] + u[2]) / 2, (u[1] + u[3]) / 2
        return v, 88 / (2 * r), (c[0] - r, c[1] - r * .8, c[0] + r, c[1] + r * .8), [rest + o for o in own], len(rest)

    def look_wrong(self, s):
        v, sc, box, both, n = self.pair(s); ims = []
        for o, name in zip(both, ('right', 'wrong')):
            if (R.project(o, v, sc * 2, box)[1] >= n).mean() < .003: self.errors.append(f'{s.where}: {s.puts[-1].part or s.puts[-1].model} cannot be seen in the picture "{name}": give "wrong" another "view" or a nearer place')
            ims.append(np.asarray(R.picture(o, v, sc, box, 100).convert('RGBA'), int))
        if (np.abs(ims[0] - ims[1]).max(2) > 40).mean() < .004: self.errors.append(f'{s.where}: the pictures "right" and "wrong" look the same: give "wrong" another "view"')

    @staticmethod
    def blocked(part, prior, d, l):
        """Share of the part's outline, seen along its way in, where something already there stands between start and place."""
        v = (np.degrees(np.arctan2(d[1], d[0])), np.degrees(np.arcsin(np.clip(d[2], -1, 1)))); back = (v[0] + 180, -v[1]); b = R.extent(part, v); k = 220 / max(b[2] - b[0], b[3] - b[1], 1e-6); start = max((R.move(T, s.V) @ R.basis(v)[2]).max() for s, T, *_ in part) + l
        z1, i1, _, _ = R.project(prior, v, k, b, below=start); z2, i2, _, _ = R.project(part, back, k, (-b[2], b[1], -b[0], b[3])); far = -z2[:, ::-1]; own = i2[:, ::-1] >= 0; hit = own & (i1 >= 0) & (z1 > far + .4 * k); return hit.sum() / max(own.sum(), 1)

    def side(self, off):
        """The direction something comes from, in words, for the report."""
        if off is None: return None
        n = [('right', 'left'), ('behind', 'the front'), ('above', 'below')]; m = np.abs(off).max(); return 'from ' + ' and '.join(n[i][int(off[i] < 0)] for i in np.argsort(-np.abs(off)) if abs(off[i]) > .3 * m)


# ---------- drawing ----------
class Paper(Fonts):
    """reportlab with y pointing down, and the signs of the booklet."""
    def __init__(self, book, path):
        from reportlab.pdfgen import canvas
        self.b, self.t = book, book.t; self.c = canvas.Canvas(path, pagesize=(PW, PH), pageCompression=1); self.c.setTitle(book.q['title']); self.c.setCreator('instruction-booklet')
        self.lost = set(); self.f, self.has, self.measure = book.fonts.f, book.fonts.has, book.fonts.measure; self.n = 0; self.silent = False      # silent: a page of a wordless booklet on which no word may stand

    def page(self, background=None):
        if self.n: self.c.showPage()
        self.n += 1; self.rect(0, 0, PW, PH, fill=background or self.t['background'], line=None)

    def rect(self, x, y, w, h, fill=None, line='#000000', lw=.75, r=0):
        c = self.c
        if fill: c.setFillColor(fill)
        if line: c.setStrokeColor(line); c.setLineWidth(lw)
        (c.roundRect(x, PH - y - h, w, h, r, stroke=bool(line), fill=bool(fill)) if r else c.rect(x, PH - y - h, w, h, stroke=bool(line), fill=bool(fill)))

    def circle(self, x, y, r, fill=None, line='#000000', lw=.75):
        if fill: self.c.setFillColor(fill)
        if line: self.c.setStrokeColor(line); self.c.setLineWidth(lw)
        self.c.circle(x, PH - y, r, stroke=bool(line), fill=bool(fill))

    def line(self, pts, col='#000000', lw=1., dash=None):
        c = self.c; c.setStrokeColor(col); c.setLineWidth(lw); c.setDash(*(dash or ([], 0))); p = c.beginPath(); p.moveTo(pts[0][0], PH - pts[0][1])
        for x, y in pts[1:]: p.lineTo(x, PH - y)
        c.drawPath(p); c.setDash()

    def poly(self, pts, fill, line=None, lw=1.):
        c = self.c; c.setFillColor(fill); p = c.beginPath(); p.moveTo(pts[0][0], PH - pts[0][1])
        if line: c.setStrokeColor(line); c.setLineWidth(lw)
        for x, y in pts[1:]: p.lineTo(x, PH - y)
        p.close(); c.drawPath(p, stroke=bool(line), fill=1)

    def text(self, x, y, s, size, col='#000000', font='L', align='l', halo=False, exact=False):
        """y is the base line."""
        if self.silent and not plain(s, self.b.printed): self.b.errors.append(f'page {self.n}: the word "{s}" stands in a wordless booklet')
        s = self.written(s, font, exact); c = self.c; w = self.width(s, font, size, True); x -= {'l': 0, 'c': w / 2, 'r': w}[align]; self.lost |= {z for z in s if not z.isspace() and ord(z) not in self.has[font]}
        if re.search('[\u0590-\u08ff\u0900-\u0dff\ufb1d-\ufdff\ufe70-\ufeff]', s): self.lost.add('right-to-left or joined letters')
        font = self.f[font]
        if halo: c.saveState(); o = c.beginText(x, PH - y); o.setFont(font, size); o.setTextRenderMode(1); c.setStrokeColor('#ffffff'); c.setLineWidth(3); c.setLineJoin(1); o.textOut(s); c.drawText(o); c.restoreState()
        c.setFillColor(col); c.setFont(font, size); o = c.beginText(x, PH - y); o.setFont(font, size); o.setTextRenderMode(0); o.textOut(s); c.drawText(o); return w

    def wrap(self, s, font, size, width):
        out = []; wide = lambda x: self.width(x.rstrip(), font, size) > width
        for line in s.split('\n'):
            out.append('')
            for w in re.findall(r'\S+\s*', line) if ' ' in line or len(line) < 12 else list(line):      # languages without spaces break anywhere
                if out[-1] and wide(out[-1] + w): out.append('')
                while w and wide(w):      # a single word longer than the line
                    n = max([i for i in range(1, len(w)) if not wide(w[:i])] or [1]); out[-1] = w[:n]; out.append(''); w = w[n:]
                out[-1] += w
        return [o.rstrip() for o in out]

    def image(self, im, x, y, dpi=None):
        from reportlab.lib.utils import ImageReader
        w, h = (v * 72 / (dpi or self.t['dpi']) for v in im.size); self.c.drawImage(ImageReader(im), x, PH - y - h, w, h, mask='auto')

    def arrow(self, a, b, col=None, lw=1.6, head=11, wide=3.4, halo=False, edge=False):
        a, b = np.array(a, float), np.array(b, float); d = b - a; l = np.linalg.norm(d)
        if l < 1: return
        d /= l; n = np.array([-d[1], d[0]]); head = min(head, .75 * l); q = b - d * head; pts = [b, q + n * wide - d * 1.5, q + d * 1.2, q - n * wide - d * 1.5]
        if halo: self.line([a, q], '#ffffff', lw + 2); self.poly(pts, '#ffffff', '#ffffff', 2)
        elif edge or not col: self.line([a, q], '#ffffff', lw + 1.2); self.poly(pts, '#ffffff', '#ffffff', 1.2)      # a thin light edge: visible on dark parts too
        self.line([a, q + d * 1.5], col or self.t['green'], lw); self.poly(pts, col or self.t['green'])

    def leader(self, pts):
        """Black line with corners and an arrow head: this thing belongs there."""
        if len(pts) > 2: self.line(pts[:-1], '#ffffff', 3); self.line(pts[:-1], lw=1)
        self.arrow(pts[-2], pts[-1], '#000000', 1, 12, 4.5, True)
        if len(pts) > 2: self.line(pts[:-1], lw=1)

    def fat(self, P, both=False):
        """Thick arrow with a cut tail: move something that is already there. both: it moves to and fro."""
        for g in fat_arrow(P, both): self.poly(g, self.t['green'], '#00401c', .5)

    def badge_size(self, part):
        """Width and height: a circle or square for one or two signs, longer for more."""
        w = max(self.width(part.label, 'L', 8) + 4.5, 12); return (w, w) if part.round and w <= 15 else (w + (3 if part.round else 0), 12)

    def badge(self, x, y, part):
        """Length (round) or size (square) of a part, centred on x, y."""
        w, h = self.badge_size(part)
        (self.circle(x, y, w / 2, '#ffffff', lw=.5) if w == h and part.round else self.rect(x - w / 2, y - h / 2, w, h, '#ffffff', lw=.5, r=6 if part.round else 0)); self.text(x, y + 2.8, part.label, 8, align='c')

    def turn(self, x, y, s=34):
        self.rect(x, y, s, s, '#ffffff', lw=1, r=5); c = self.c; cx, cy = x + s / 2, PH - y - s / 2; r = s * .33; c.setStrokeColor('#000000'); c.setLineWidth(1.3); q = s * .13
        c.arc(cx - r, cy - q, cx + r, cy + q, 200, 250); c.arc(cx - q, cy - r, cx + q, cy + r, -70, 250); y0 = y + s / 2
        self.poly([(cx + r * 1.02, y0 - q * 1.5), (cx + r * .55, y0 + q * .2), (cx + r * 1.2, y0 + q * .6)], '#000000'); self.poly([(cx - q * .1, y0 + r * 1.2), (cx - q * 1.5, y0 + r * .55), (cx + q * .4, y0 + r * .5)], '#000000')

    def loose(self, x, y, r=16):
        """Plus and a part: this one is not in the bag."""
        self.circle(x, y, r, '#ffffff', lw=1.3); s = r * .5; self.poly([(x, y - s), (x + s, y - s / 2), (x + s, y + s / 2), (x, y + s), (x - s, y + s / 2), (x - s, y - s / 2)], '#ffffff', '#000000', 1.1); self.line([(x - s, y - s / 2), (x, y), (x + s, y - s / 2)], lw=1.1); self.line([(x, y), (x, y + s)], lw=1.1)
        a, b, k = x - r * .72, y - r * .72, r * .34; self.line([(a - k, b), (a + k, b)], lw=5.2); self.line([(a, b - k), (a, b + k)], lw=5.2); self.line([(a - k + .9, b), (a + k - .9, b)], '#ffffff', 2.8); self.line([(a, b - k + .9), (a, b + k - .9)], '#ffffff', 2.8)

    def frames(self, frames, view, box, sc, x, y, lw):
        """Frames around what must line up, in a picture whose top left corner is at x, y."""
        B = R.basis(view)[:2]
        for z in frames: c, h = B @ np.array(z['at'], float), np.array(z['size'], float); q = (x + (c[0] - h[0] / 2 - box[0]) * sc, y + (box[3] - c[1] - h[1] / 2) * sc, h[0] * sc, h[1] * sc); self.rect(*q, None, '#ffffff', lw + 1.6); self.rect(*q, None, self.t['red'], lw)

    def dims(self, D, view, box, sc, x, y, size, where, others=()):
        """Dimension lines in a picture whose top left corner is at x, y: two heads, thin lines to what is measured, the text on white."""
        done = list(others); W = (box[2] - box[0]) * sc
        for z in D:
            t, *P, g = self.b.dim_box(z, view, box, sc, size); a, b, u, v = (q + (x, y) for q in P); l = max(np.hypot(*(b - a)), 1e-6); g = np.array(g) + (x, y, 0, 0); tw, th = g[2:]
            for q, w in ((u, a), (v, b)):
                if np.hypot(*(q - w)) > 1: self.line([q, w + (w - q) / np.hypot(*(w - q)) * 4], '#ffffff', 2.6); self.line([q, w + (w - q) / np.hypot(*(w - q)) * 4], lw=.7)
            m = (a + b) / 2; head = min(9, .4 * l)
            for q, w in ((m, b), (m, a)): self.arrow(q, w, '#000000', 1.1, head, 3, True)
            c = g[:2] + g[2:] / 2
            if tw > W - 6: self.b.errors.append(f'{where}: the text of a dimension is wider than its picture')
            if any(g[0] < q[0] + q[2] and q[0] < g[0] + tw and g[1] < q[1] + q[3] and q[1] < g[1] + th for q in done): self.b.warnings.append(f'{where}: the text "{t}" of a dimension lies on another text: move it with "shift"')
            done.append(g); self.rect(*g, '#ffffff', lw=.6, r=2); self.text(c[0], c[1] + size * .36, t, size, font='B', align='c')
        return done[len(others):]

    def sign(self, name, x, y, r=7):
        """Small picture for a step sign, centred on x, y. Shapes of our own."""
        k = r / 7; L = lambda q, col='#000000', w=1.2: self.line([(x + a * k, y + b * k) for a, b in q], col, w * k); P = lambda q, col='#000000': self.poly([(x + a * k, y + b * k) for a, b in q], col); red, green = self.t['red'], self.t['green']
        if name in ('power_off', 'power_on'):
            self.rect(x - 3.5 * k, y - 2 * k, 7 * k, 5 * k, '#000000', None); L([(-1.8, -2), (-1.8, -5.5)], w=1.5); L([(1.8, -2), (1.8, -5.5)], w=1.5); L([(0, 3), (0, 6.5)], w=1.5)
            if name == 'power_off': L([(-6, 5.5), (6, -5.5)], '#ffffff', 3.2); L([(-6, 5.5), (6, -5.5)], red, 1.8)
            else: L([(2, 4), (4, 6), (7, 1.5)], green, 1.8)
        elif name == 'wait': self.circle(x, y, 6 * k, '#ffffff', lw=1.2 * k); L([(0, 0), (0, -4)]); L([(0, 0), (3, 1.6)])
        elif name == 'glue':      # a glue bottle held at a slant, with a white drop: a blue drop alone was taken for water or oil
            B = lambda q, col: self.poly([(x + (-3.4 + v * .669 + u * .743) * k, y + (1.6 - u * .669 + v * .743) * k) for u, v in q], col, '#000000', .8 * k)      # u: along the bottle from its tip, v: across
            B([(3.6, -1.2), (5, -2.7), (11.4, -2.7), (12, -2.1), (12, 2.1), (11.4, 2.7), (5, 2.7), (3.6, 1.2)], '#ffffff'); B([(6, -2.7), (10.4, -2.7), (10.4, 2.7), (6, 2.7)], '#2f7fd0'); B([(0, -.45), (3.6, -1.2), (3.6, 1.2), (0, .45)], '#e8731a')
            self.poly([(x + a * k, y + b * k) for a, b in [(-4.4, 2.05), (-5.55, 3.94), (-5.9, 4.9), (-5.46, 5.96), (-4.4, 6.4), (-3.34, 5.96), (-2.9, 4.9), (-3.25, 3.94)]], '#ffffff', '#000000', .8 * k)
        elif name == 'tape': self.rect(x - 1.5 * k, y + 2.9 * k, 8 * k, 2.6 * k, '#e0a02c', lw=.8 * k); self.circle(x - 1.5 * k, y, 5.5 * k, '#e0a02c', lw=1 * k); self.circle(x - 1.5 * k, y, 2.6 * k, '#ffffff', lw=1 * k)
        elif name == 'hand': self.circle(x, y, 3 * k, '#ffffff', lw=1.3 * k); L([(-3, 0), (-6.5, -3.5), (-6.5, 1.5), (-2.6, 1.6)]); L([(3, 0), (6.5, -3.5), (6.5, 1.5), (2.6, 1.6)])
        elif name in ('tight', 'loose'):
            g = 0 if name == 'tight' else 3; self.rect(x - 4 * k, y - (4 + g) * k, 8 * k, 3 * k, '#000000', None); L([(0, -1 - g), (0, 6)], w=2.2); L([(-6.5, .2), (-2, .2)], '#6b6e72', 1.8); L([(2, .2), (6.5, .2)], '#6b6e72', 1.8)
        elif name == 'measure':
            self.rect(x - 6.5 * k, y - 3 * k, 13 * k, 6 * k, '#f2cd37', lw=.8 * k)
            for i in range(6): L([(-5 + 2 * i, -3), (-5 + 2 * i, 0 if i % 2 else 1.2)], w=.8)
        elif name == 'cut': P([(-6.5, -3), (6.5, -3), (6.5, .5)] + [(6.5 - i * 1.3, 3.2 if i % 2 else .8) for i in range(1, 11)] + [(-6.5, .5)], '#6b6e72')
        elif name == 'drill': P([(-2, -6.5), (2, -6.5), (2, 3), (0, 6.5), (-2, 3)], '#6b6e72'); [L([(-2, -3 + 3 * i), (2, -5 + 3 * i)], '#ffffff', 1) for i in range(3)]
        elif name == 'file': P([(-6.5, 3.5), (4, -5), (6.5, -2.5), (-4, 6)], '#6b6e72'); [L([(-4 + 2.4 * i, 1.8 - 2 * i), (-2 + 2.4 * i, 4 - 2 * i)], '#ffffff', .9) for i in range(4)]
        elif name == 'heat': [L([(-4 + 4 * i, 5.5), (-5.2 + 4 * i, 2.5), (-2.8 + 4 * i, -1), (-4 + 4 * i, -5)], red, 1.5) for i in range(3)]
        elif name == 'one_way': self.circle(x, y, 6.3 * k, '#ffffff', red, 1.5 * k); L([(3, 3), (3, -1), (1, -3), (-1, -3), (-3, -1), (-3, 1)], w=1.3); P([(-5, .6), (-1, .6), (-3, 3.8)]); L([(-4.4, 4.4), (4.4, -4.4)], red, 1.5)
        elif name == 'test': self.rect(x - 5.5 * k, y - 5.5 * k, 11 * k, 11 * k, '#ffffff', lw=1 * k); L([(-3, .5), (-.7, 3), (3.5, -3)], green, 1.9)
        elif name == 'type': self.rect(x - 6.5 * k, y - 5.5 * k, 13 * k, 11 * k, '#26282a', None, r=1.5 * k); L([(-4, -2.5), (-1.5, 0), (-4, 2.5)], '#ffffff', 1.3); L([(.5, 2.8), (4, 2.8)], '#ffffff', 1.3)
        elif name == 'click': self.rect(x - 6.5 * k, y - .5 * k, 6 * k, 5 * k, '#6b6e72', None); self.rect(x + .8 * k, y - .5 * k, 5.7 * k, 5 * k, '#ffffff', lw=1.1 * k); L([(-1.5, 2), (3.2, 2)], w=1.6); [L([(a, -2.4), (b, -5.8)], green, 1.5) for a, b in ((-2.2, -4.4), (.2, .2), (2.6, 4.8))]
        elif name == 'wear': self.circle(x - 3.3 * k, y, 2.9 * k, '#ffffff', lw=1.3 * k); self.circle(x + 3.3 * k, y, 2.9 * k, '#ffffff', lw=1.3 * k); L([(-6.2, -.5), (-7, -3)]); L([(6.2, -.5), (7, -3)])

    def book(self, x, y, s=24):
        """Open book: the last pages have words about this step."""
        a = s / 24; self.poly([(x, y + 4 * a), (x + 12 * a, y + 7 * a), (x + 24 * a, y + 4 * a), (x + 24 * a, y + 19 * a), (x + 12 * a, y + 22 * a), (x, y + 19 * a)], '#ffffff', '#000000', 1.2 * a); self.line([(x + 12 * a, y + 7 * a), (x + 12 * a, y + 22 * a)], lw=1.2 * a)
        for i in range(3): self.line([(x + 3 * a, y + (8.4 + 3.4 * i) * a), (x + 9.5 * a, y + (10 + 3.4 * i) * a)], lw=.8 * a); self.line([(x + 14.5 * a, y + (10 + 3.4 * i) * a), (x + 21 * a, y + (8.4 + 3.4 * i) * a)], lw=.8 * a)

    def tool(self, name, x, y, r=10):
        """Picture of a tool, centred on x, y. Shapes of our own."""
        k = r / 7; L = lambda q, col='#26282a', w=1.4: self.line([(x + a * k, y + b * k) for a, b in q], col, w * k); P = lambda q, col='#6b6e72', line='#26282a': self.poly([(x + a * k, y + b * k) for a, b in q], col, line, .6 * k); O = lambda a, b, s, fill='#ffffff', w=1.2: self.circle(x + a * k, y + b * k, s * k, fill, '#26282a', w * k); grip = '#c4281c'
        if name in ('tape', 'glue', 'drill', 'file'): self.sign(name, x, y, r)
        elif name == 'ruler': self.sign('measure', x, y, r)
        elif name == 'hex_key': L([(-5.5, -5), (-5.5, 2.5), (-4, 4.5), (-2, 5), (6.5, 5)], w=2.4)
        elif name == 'screwdriver': P([(-6.5, 3.6), (-3.6, 6.5), (.8, 2), (-2, -.8)], grip); L([(-.6, .6), (5, -5)], w=1.8); P([(4.2, -5.6), (5.6, -4.2), (7, -7)])
        elif name in ('cutters', 'pliers'):
            for m in (1, -1): L([(-1.2 * m, -.5), (3 * m, 2), (3.4 * m, 6.5)], grip, 2.4)
            if name == 'cutters': [P([(0, .4), (3.2 * m, -2.2), (2.6 * m, -4.6), (0, -6.8)], '#a9a3a0') for m in (1, -1)]; L([(0, -6.6), (0, -1.6)], w=.9)
            else: [P([(.3 * m, .4), (2.6 * m, -1.6), (1.3 * m, -7), (.3 * m, -7)], '#a9a3a0') for m in (1, -1)]
            O(0, -.4, 1.2)
        elif name == 'saw': L([(-3, 1.8), (-3, -4), (6.5, -4), (6.5, 1.8)], w=1.5); P([(-3, 1.2), (6.5, 1.2), (6.5, 2.4)] + [(6.5 - .95 * i, 3.6 if i % 2 else 2.4) for i in range(1, 11)], '#a9a3a0'); P([(-7, -4.4), (-3.4, -4.4), (-3.4, 2.4), (-6, 3.6)], grip)
        elif name == 'caliper': P([(-7, -4), (7, -4), (7, -1.6), (-4.6, -1.6), (-4.6, 5.5), (-7, 2.4)], '#a9a3a0'); P([(-1, -5), (3.6, -5), (3.6, -.4), (1.4, -.4), (1.4, 2.4), (-1, 5.5)]); [L([(4.4 + i, -4), (4.4 + i, -2.8)], w=.5) for i in range(3)]
        elif name == 'square': P([(-6, -6.5), (-3, -6.5), (-3, 3), (6.5, 3), (6.5, 6), (-6, 6)], '#a9a3a0'); [L([(-1 + 2 * i, 3), (-1 + 2 * i, 4.4)], w=.6) for i in range(4)]
        elif name == 'scale': O(0, -5.8, 1.2); P([(-2.8, -4.5), (2.8, -4.5), (2.8, 2.2), (-2.8, 2.2)], '#f2cd37'); [L([(-1.6, -3.2 + 1.3 * i), (1, -3.2 + 1.3 * i)], w=.6) for i in range(4)]; L([(0, 2.2), (0, 3.8), (1.7, 4.6), (1.5, 6.3), (-.3, 6.8), (-1.7, 5.8)], w=1.2)
        elif name == 'knife': P([(-7, 4.2), (-4.8, 6.4), (2, -.4), (-.2, -2.6)], grip); P([(-.2, -2.6), (2, -.4), (6.6, -7)], '#d9d9d9')
        elif name == 'iron': P([(-7, 4.6), (-4.6, 7), (-.4, 2.8), (-2.8, .4)], grip); L([(-1.6, 1.6), (3.4, -3.4)], '#6b6e72', 2.2); L([(3.2, -3.2), (6, -6)], '#e0a02c', 1.2); L([(.5, -7), (-.3, -5.4), (1, -4.2), (.2, -2.8)], self.t['red'], .9)
        elif name == 'brush': L([(6.5, -6.5), (.8, -.8)], '#a5753a', 2); P([(1.6, -1.6), (-1, -1.6), (-6.5, 6.5), (1.6, 1)], '#2f7fd0')
        elif name == 'wrench': L([(-4.5, 4.5), (3, -3)], '#6b6e72', 3); P([(1, -4), (3.4, -7), (4.6, -4.6), (7, -3.4), (4, -1)], '#6b6e72'); O(-4.6, 4.6, 2.2)
        elif name == 'hammer': L([(0, -3), (0, 7)], '#a5753a', 2.2); P([(-5.5, -6.5), (5.5, -6.5), (5.5, -2.8), (-5.5, -2.8)])
        elif name == 'pen': P([(-4, 6), (-6, 4), (4, -6), (6, -4)], '#f2cd37'); P([(-4, 6), (-6, 4), (-7, 7)], '#26282a')
        elif name == 'computer': P([(-5, -5), (5, -5), (5, 2.4), (-5, 2.4)], '#dfe9f2'); P([(-7, 5), (7, 5), (5, 2.4), (-5, 2.4)])

    def gear(self, name, x, y, r=10):
        """What to wear; "care": a warning sign, if there is no picture for it."""
        k = r / 7; L = lambda q, w=1.3: self.line([(x + a * k, y + b * k) for a, b in q], '#000000', w * k); P = lambda q, col='#ffffff', line='#000000', w=1.1: self.poly([(x + a * k, y + b * k) for a, b in q], col, line, w * k)
        if name == 'eyes': self.sign('wear', x, y, r)
        elif name == 'gloves': P([(-3.4, 6.5), (-3.4, 1.6), (-6.3, -1.4), (-5, -2.8), (-3.2, -1.4), (-3.2, -5.6), (-1.6, -5.6), (-1.5, -6.7), (.2, -6.7), (.3, -5.9), (1.9, -5.9), (2, -4.6), (3.6, -4.6), (3.6, 6.5)], '#f2cd37'); L([(-3.4, 3.6), (3.6, 3.6)]); [L([(a, -5.4), (a, -1.6)], .8) for a in (-1.5, .25, 1.95)]
        elif name == 'mask': L([(-4.4, -2), (-7, -3.6)]); L([(4.4, -2), (7, -3.6)]); L([(-4.2, 2.4), (-7, 2.6)]); L([(4.2, 2.4), (7, 2.6)]); P([(-4.6, -2.4), (0, -4.6), (4.6, -2.4), (4.4, 2.6), (0, 5.4), (-4.4, 2.6)]); L([(-3, -.4), (3, -.4)], .8); L([(-3, 1.6), (3, 1.6)], .8)
        else: P([(0, -6), (6.6, 5.5), (-6.6, 5.5)], '#ffffff', self.t['red'], 1.5); L([(0, -2.2), (0, 1.8)], 1.6); L([(0, 3.2), (0, 4.3)], 1.6)

    def verdict(self, x, y, ok, s=16):
        self.rect(x, y, s, s, '#ffffff', lw=1, r=3); k = s / 16
        if ok: self.line([(x + 3 * k, y + 8.5 * k), (x + 6.5 * k, y + 12 * k), (x + 13 * k, y + 4 * k)], self.t['green'], 2.4 * k)
        else: self.line([(x + 4 * k, y + 4 * k), (x + 12 * k, y + 12 * k)], self.t['red'], 2.4 * k); self.line([(x + 12 * k, y + 4 * k), (x + 4 * k, y + 12 * k)], self.t['red'], 2.4 * k)

    def footer(self, done=None):
        left = self.n % 2 == 0; self.text(M if left else PW - M, PH - 14.5, str(self.n), 10, align='l' if left else 'r')
        if done is None: return
        e = max(35, M + self.width(str(self.n), 'L', 10) + 10); x0, x1 = (e, PW + 5) if left else (-5, PW - e); y = PH - 17.8; self.line([(x0, y), (x1, y)], self.t['bar'], 6); full = 2 * (PW - e); at = done * full + e - (0 if left else PW)       # the bar runs across the open double page
        if at > x0: self.line([(x0, y), (min(at, x1), y)], self.t['bar_done'], 6)
        if x0 <= at <= x1: s = 8.5; h = [(at + s * np.cos(a), y + s * np.sin(a)) for a in np.arange(6) * np.pi / 3]; self.poly(h, self.t['bar_done'], self.t['background'], 1.5); self.circle(at, y, 3.4, self.t['background'], None)


class Dry:
    """Stands in for the paper while a header is only measured."""
    def __init__(self, paper): self.width, self.wrap, self.badge_size = paper.width, paper.wrap, paper.badge_size
    def __getattr__(self, name): return lambda *a, **k: None


CROSS = 1e5      # cost of a box whose line runs through another box


class Layout:
    def __init__(self, book, out, only=None):
        self.b, self.p, self.t = book, Paper(book, out), book.t; self.only = only; self.icons = {}; self.tags = []; self.known = {}; self.new = np.zeros((1, 1), bool); self.final = False; self.rings = []; self.under = np.full((int(PH) + 1, int(PW) + 1), -1); self.colours = []

    # ----- one picture on the page -----
    def cap(self, s):
        it = self.b.draw(self.b.items(s.model)) or self.b.draw(s.prior + [x for p in s.puts for x in self.b.expand(p, p.M)])      # nothing left at the end is an error, but the page can be drawn
        if not it: return self.t['max_scale']
        size = max(R.extent(it, s.view)[2:] - R.extent(it, s.view)[:2]); return max(self.t['max_scale'], min(2 * self.t['max_scale'], .3 * PW / size))

    def fit(self, items, view, w, h, cap):
        b = R.extent(items, view); return self.scale(b, w, h, cap), b

    scale = staticmethod(fit_scale)

    def put(self, items, view, s, b, x, y, **kw):
        """Draws with the top left corner of box b at x, y; returns the function world point -> page point."""
        if isinstance(self.p, Dry): return
        dpi = self.t['dpi']; k = R.PAD * 72 / dpi; self.p.image(R.picture(items, view, s, b, dpi, **kw), x - k, y - k); return lambda q: ((R.basis(view)[0] @ q - b[0]) * s + x, (b[3] - R.basis(view)[1] @ q) * s + y)

    def icon(self, part, scale):
        k = (part.id, round(scale, 3))
        if k not in self.icons:
            it = [(part.geo, part.rot, part.color)]; b = R.extent(it, part.view); self.icons[k] = (R.picture(it, part.view, scale, b, 220, rim=.55, line=.35), (b[2] - b[0]) * scale, (b[3] - b[1]) * scale)
        return self.icons[k]

    def tile(self, part, big=1.):
        b = R.extent([(part.geo, part.rot, part.color)], part.view); w, h = b[2] - b[0], b[3] - b[1]; s = min(self.t['icon_scale'] * big, 118 * big / w, 46 * big / h); s = max(s, 13 / max(w, h)); return s, w * s, h * s

    def beside(self, part): return self.p.badge_size(part)[0] - 1 if part.label else 0

    def rows(self, parts, width, big=1.):
        """Packs the part pictures into rows; small ones first within a row, like the model booklet."""
        t = [(self.b.parts[k], n, *self.tile(self.b.parts[k], big)) for k, n in parts.items()]; out = [[]]; x = 0
        for q in sorted(t, key=lambda q: q[4]):
            w = max(q[3], 14) + 16 + self.beside(q[0])
            if out[-1] and x + w > width: out.append([]); x = 0
            out[-1].append(q); x += w
        return [r for r in out if r]

    def box_size(self, parts, cw, ch):
        """Parts box: as in the model booklet if it fits, else wider, else with smaller pictures."""
        for width, big in ((158, 1.), (240, 1.), (cw, 1.), (cw, .75), (cw, .55), (cw, .4)):
            width = min(width, cw); rows = self.rows(parts, width, big); h = sum(max(q[4] for q in r) + 25 for r in rows) + 5
            if h <= .45 * ch: break
        return width, h, rows

    def tiles(self, rows, x, y, width=None, size=8):
        for r in rows:
            h = max(q[4] for q in r); used = sum(max(q[3], 14) + 16 + self.beside(q[0]) for q in r); a = x + 9 + (max(0, (width - used) / 2) if width else 0)
            for part, n, s, w, ph in r:
                if not isinstance(self.p, Dry): im, _, _ = self.icon(part, s); k = R.PAD * 72 / 220; self.p.image(im, a - k, y + 8 + h - ph - k, 220)
                if part.label: self.p.badge(a + w + self.beside(part) / 2 - 1, y + 11 + h - ph, part)
                self.p.text(a, y + h + 19, f'{n}x', size); a += max(w, 14) + 16 + self.beside(part)
            y += h + 25
        return y

    def rulers(self, s, cw):
        """The parts of a step that are shown in real size on its page, as in the second model booklet: all of them, else the smallest ones. What is too long for the cell stays on the first pages."""
        z = [(self.b.parts[k], lying(self.b.parts[k])) for k in s.parts if ruled(self.b.parts[k]) and k not in getattr(s, 'ruled_before', ())]; z = [q for q in z if q[1][3] + self.beside(q[0]) + 46 < .62 * cw]; small = sorted(range(len(z)), key=lambda i: (z[i][1][4], z[i][1][3])); return [[('ruler', [z[i] for i in sorted(small[:n])])] for n in range(len(z), 0, -1)]

    # ----- one step -----
    def shown(self, s): return self.b.draw(s.prior + [x for p in s.puts for x in self.b.expand(p, p.shown())])

    def bounds(self, s): return self.b.bounds(s)

    def head(self, s, w, h):
        """Height of everything above the picture on the left."""
        return M + 64 * (s.first + len({q.model for q in s.joins})) + (self.box_size(s.parts, w, h)[1] + 6 if s.parts else 0) + 28

    def cell_scale(self, s, w, h):
        e = self.bounds(s); hd = self.head(s, w, h); m = self.cap(s); a = self.scale(e, w, h - hd - 6, m); b = self.scale(e, w - 172, h - M, m); extra = .72 if s.boxes or s.q.get('check') or s.q.get('wrong') else 1; return max(a, b) * extra

    def cells(self, k):
        w, h = PW - 2 * M, FOOT; c = (w - 28) / 2; m = FOOT / 2
        return {1: [(M, 0, w, h)], 2: [(M, 0, c, h), (M + c + 28, 0, c, h)], 4: [(M, 0, c, m), (M, m, c, m), (M + c + 28, 0, c, m), (M + c + 28, m, c, m)]}[k]

    def pack(self):
        """How many steps share a page: as many as stay readable. Small models share, big ones get the page."""
        S = self.b.steps; i = 0; pages = []
        while i < len(S):
            k = 1
            for n in (4, 2):
                g = S[i:i + n]
                if len(g) < n and not (n == 4 and len(g) == 3) or n > self.t['per_page'] or any(x.q.get('per_page', 9) < n for x in g) or any(x.section or x.q.get('table') for x in g[1:]) or any(x.q.get('sheet') for x in g[:-1]) or any(x.q.get('zoom') for x in g) or len({x.model for x in g}) > 1: continue
                ok = True
                for x, c in zip(g, self.cells(n)):
                    full = self.cell_scale(x, PW - 2 * M, FOOT); part = self.cell_scale(x, c[2], c[3]); small = min([max(R.extent(self.b.draw(self.b.expand(p, p.M)), x.view)[2:] - R.extent(self.b.draw(self.b.expand(p, p.M)), x.view)[:2]) for p in x.puts] or [99])
                    forced = x.q.get('per_page') == n
                    if x.boxes or any(x.q.get(k) for k in ('check', 'wrong', 'slide', 'signs', 'note', 'tools')) or any(p.off is not None for p in x.puts):
                        o = self.compose(x, c)
                        if o.bad or o.short: ok = False
                    if not forced and (part < .62 * full or small * part < min(16, .9 * small * full) or n == 4 and (x.boxes or x.q.get('check') or x.q.get('wrong') or x.q.get('note'))): ok = False
                if ok: k = n; break
            pages.append(S[i:i + k]); i += k
        return pages

    def ladder(self, s, m): return m if s >= m else m * .9 ** np.ceil(np.log(s / m) / np.log(.9) - 1e-6)      # few sizes, so that a model does not grow and shrink from page to page

    def header(self, s, cell, taken):
        """White boxes, parts box, number, tools, turn sign and note, from the top left corner down. Returns the height reached; fills `taken` with [x, y, w, h]."""
        b, p, t = self.b, self.p, self.t; x0, y0, cw, ch = cell; y = y0 + M
        def unit(m, n, y, ghost):
            """White box with a picture of a sub-assembly: faint = this is what will be made, full colour = take the finished one."""
            v = tuple(b.models[m].get('view', s.view)); it = b.draw(b.items(m)); sc, e = self.fit(it, v, 118, 44, 9); w = max((e[2] - e[0]) * sc + 16 + (36 if n > 1 or not ghost else 0), 70); p.rect(x0, y, w, 56, '#ffffff'); self.put(it, v, sc, e, x0 + 8, y + 28 - (e[3] - e[1]) * sc / 2, ghost=ghost, line=.35, rim=.45)
            if n > 1 or not ghost: p.text(x0 + w - 6, y + 48, f'{n}x', 20 if ghost else 14, align='r')
            taken.append((x0, y, w, 56)); return y + 64
        if s.first: y = unit(s.model, s.total, y, .62)
        for m in dict.fromkeys(q.model for q in s.joins): y = unit(m, s.subs[m], y, 0.)
        if s.parts:
            w, h, rows = self.box_size(s.parts, cw, ch); p.rect(x0, y, w, h, t['background']); self.tiles(rows, x0, y); taken.append((x0, y, w, h))
            if any(b.parts[k].loose for k in s.parts): x = min(x0 + w + 4, x0 + cw - 16); p.loose(x, y + h / 2 + 6, 15); taken.append((x - 16, y + h / 2 - 12, 32, 36))
            y += h + 6
        base = y + 20; y += 28; quiet = b.quiet; over = bool(s.q.get('zoom')); n = p.width(str(s.n), 'L', 26); p.text(x0, base, str(s.n), 26, halo=over); taken.append((x0, base - 20, max(46, n), 22)); left = cx = x0 + max(40, n + 10); row = base
        for q in () if quiet else s.q.get('tools', []):
            w = p.width(q, 'L', 9) + 14
            if cx + w > x0 + cw and cx > left: cx = left; row += 20
            p.rect(cx, row - 15, w, 16, '#ffffff', lw=.5, r=8); p.text(cx + 7, row - 3.8, q, 9); taken.append((cx, row - 15, w, 16)); cx += w + 6
        for q in () if quiet else s.q.get('signs', []):      # what a picture of the parts cannot say: power, waiting, glue, no way back
            word = b.words['sign_' + q['sign']]; typed = q['sign'] == 'type'; G = (gear(q['text']) or ['care']) if q['sign'] == 'wear' else []; more = 20 * max(len(G) - 1, 0)
            L = [(z, 9, False) for z in ([word] if typed else p.wrap(f'{word} {q["text"]}' if q.get('text') else word.rstrip(':'), 'L', 9, min(cw, 330) - 30 - more))] + ([(z, 10, True) for z in self.typed(s, q['text'], cw - 30)] if typed else [])      # a command stands below its word, letter for letter
            w = max(p.width(z, 'L', k, e) for z, k, e in L) + 28 + more; h = 18 + 11 * (len(L) - 1)
            if cx + w > x0 + cw and cx > left: cx = left; row += 22
            if cx + w > x0 + cw and cx > x0: cx = left = x0; row += 22
            red = q['sign'] in RED_SIGNS; p.rect(cx, row - 16, w, h, '#ffffff', t['red'] if red else '#000000', 1.4 if red else .6, 4); [p.gear(g, cx + 12 + 20 * i, row - 7, 7) for i, g in enumerate(G)] if G else p.sign(q['sign'], cx + 12, row - 7)
            for i, (z, k, e) in enumerate(L): p.text(cx + 23 + more, row - 3.8 + 11 * i, z, k, exact=e)
            taken.append((cx, row - 16, w, h)); row += h - 18; cx += w + 6
        if quiet: return self.tiles_of(s, x0, cw, left, base - 21, y, taken)
        if s.turn:
            if cx + 30 > x0 + cw: cx = left; row += 34
            elif row > base: row += 8      # clear of the row above
            p.turn(cx, row - 24, 30); taken.append((cx, row - 24, 30, 30))
        y = max(y, row + 10)
        if s.q.get('note'):
            for l in p.wrap(s.q['note'], 'L', 9, min(cw, 230) - 4): p.text(x0, y + 9, l, 9, halo=over); taken.append((x0, y, p.width(l, 'L', 9), 12)); y += 12
            y += 4
        return y

    def tool(self, name, x, y, r):
        """The picture of a tool, about 2 r wide, centred on x, y. False if there is none."""
        k = self.b.tool(name)
        if not k: return False
        if k[0] == 'icon': self.p.tool(k[1], x, y, r); return True
        q = self.b.parts[k[1]]; im, w, h = self.icon(q, min(2.2 * r / max(self.tile(q, 1.)[1:]) * self.tile(q, 1.)[0], 3.)); self.p.image(im, x - w / 2 - R.PAD * 72 / 220, y - h / 2 - R.PAD * 72 / 220, 220); return True

    def typed(self, s, text, room):
        """The lines of a command, each blank kept. One that is too long is broken, and that is said."""
        p = self.p; out = []; m = f'{s.where}: a line of the command {text!r} is too long for the page and goes on in the next line: the reader may take it for two. Give the step the whole page ("per_page": 1) or put the command into a file'
        for l in re.sub(r'\r\n?', '\n', text).expandtabs(4).removesuffix('\n').split('\n'):      # an empty line at the end can be part of it
            while p.width(l, 'L', 10, True) > room:
                n = max([i for i in range(1, len(l)) if p.width(l[:i], 'L', 10, True) <= room] or [1]); k = l.rfind(' ', 1, n) + 1; n = k if l[:k].strip() else n; out.append(l[:n]); l = l[n:]; isinstance(p, Dry) or m in self.b.warnings or self.b.warnings.append(m)
            out.append(l)
        return out

    def tiles_of(self, s, x0, cw, left, top, y, taken):
        """Wordless booklet: tools, signs, turn sign and book in white tiles beside the step number. A number may stand in them, no word."""
        b, p, t = self.b, self.p, self.t; cx, row, tall, H = left, top, 0, 28
        def tile(w, h, line='#000000', lw=.6, frame=True):
            nonlocal cx, row, tall
            if cx + w > x0 + cw and cx > x0: row = max(row + tall + 4, y if row == top else 0); cx, tall = x0, 0
            if frame: p.rect(cx, row, w, h, '#ffffff', line, lw, 4)
            a = cx; taken.append((cx, row, w, h)); cx += w + 5; tall = max(tall, h); return a, row
        for q in s.q.get('tools', []):
            if b.tool(q): z = b.tool(q)[2]; a, c = tile(H + (p.width(z, 'L', 10) + 5 if z else 0), H); self.tool(q, a + 14, c + 14, 10); z and p.text(a + H, c + 17.6, z, 10)
        for q in s.q.get('signs', []):
            typed = q['sign'] == 'type'; z = q.get('text', '') if typed else b.say(q.get('text', ''), q['sign'] in SPANS); z = z if typed or plain(z, b.printed) else ''; L = self.typed(s, z, cw - H - 8) if typed else [l for l in p.wrap(z, 'L', 10, min(cw, 330) - H - 8) if l]; red = q['sign'] in RED_SIGNS; h = max(H, 12 * len(L) + 8); G = (gear(q['text']) or ['care']) if q['sign'] == 'wear' else []; more = H * max(len(G) - 1, 0); a, c = tile(H + more + (max(p.width(l, 'L', 10, typed) for l in L) + 6 if L else 0), h, t['red'] if red else '#000000', 1.6 if red else .6); [p.gear(g, a + 14 + H * i, c + h / 2, 10) for i, g in enumerate(G)] if G else p.sign(q['sign'], a + 14, c + h / 2, 10); a += more; keep = p.silent
            p.silent = False      # looked at as a whole above (a line may begin with the unit). What is typed stands there letter for letter
            for i, l in enumerate(L): p.text(a + H, c + h / 2 + 3.6 + 12 * (i - (len(L) - 1) / 2), l, 10, exact=typed)
            p.silent = keep
        if s.turn: a, c = tile(30, 30, frame=False); p.turn(a, c, 30)
        if s.n in b.told or any(n == s.n for n, _ in b.late): a, c = tile(26, 26, frame=False); p.book(a + 1, c + 1)
        return max(y, row + tall + 6 if tall else y)

    def marks(self, s):
        """Numbers of the items that get the green outline."""
        hl = self.t['highlight']; out = []; i = len(s.prior)
        for q in s.puts:
            n = len(self.b.expand(q, q.M))
            if q.highlight if q.highlight is not None else hl is True or hl == 'auto' and q.off is None and q.part and s.prior: out += range(i, i + n)
            i += n
        return out

    def compose(self, s, cell):
        """Where everything of a step goes in this cell. The result holds what is wrong with it in `bad`, so that packing can try another cell first."""
        b, t = self.b, self.t; x0, y0, cw, ch = cell; o = Step(); o.taken = taken = []; o.bad = bad = []; o.bottom = bottom = y0 + ch - 4; real, self.p = self.p, Dry(self.p); y = self.header(s, cell, taken); self.p = real      # only measured here
        if y > bottom or any(q[0] + q[2] > x0 + cw + 1 for q in taken): bad.append('parts box, tools and note are too large for the page: split the step or shorten the text')
        items = o.items = self.shown(s); e = self.bounds(s)
        if not items: o.e = None; o.short = False; o.plan = (0, []); return o      # only signs and text
        W, H = max(e[2] - e[0], 1e-6), max(e[3] - e[1], 1e-6); want = [('sub', m) for m in s.boxes] + [(k, s.q[k]) for k in ('check', 'wrong') if s.q.get(k)]; zoom = s.q.get('zoom'); o.plan = (0, []); rule = self.rulers(s, cw)
        right = max(q[0] + q[2] for q in taken); left = [(x0, y, cw, bottom - y), (right + 10, y0 + M, x0 + cw - right - 10, bottom - y0 - M)]; top = self.cap(s); fits = [min(top, q[2] / W, q[3] / H) if q[2] > 20 and q[3] > 20 else 0 for q in left]
        if s.last: w = self.p.width(f'{s.total}x', 'L', 40); o.times = (x0 + cw - 6 - w, bottom - 38, w + 4, 34); taken.append(o.times)
        if max(fits) <= 0: bad.append('no room for the picture: split the step'); o.e = None; o.short = True; return o
        k = int(fits[1] > fits[0] * 1.12); area = left[k]; sc = self.ladder(fits[k], top)
        if zoom:      # a part of a large model, cut off by the edge of the page
            B = R.basis(s.view)[:2]; new = [x for q in s.puts if not q.rests() for T in (q.shown(), q.M) for x in b.expand(q, T)]; u = R.extent(b.draw(new), s.view) if new else e; ways = [course(q) @ B.T for q in s.q.get('slide', [])] if new else []; u = np.r_[np.min([u[:2]] + [w.min(0) for w in ways], axis=0), np.max([u[2:]] + [w.max(0) for w in ways], axis=0)]; f = np.array([(u[0] + u[2]) / 2, (u[1] + u[3]) / 2]); big = min(sc * zoom, t['max_scale'] * 1.4)
            if 'focus' in s.q:
                f = B @ np.array(s.q['focus'], float)
                if not (e[0] <= f[0] <= e[2] and e[1] <= f[1] <= e[3]): bad.append('"focus" lies outside the model'); f = np.clip(f, e[:2], e[2:])
            else: big = min(big, .92 * area[2] / max(u[2] - u[0], 1e-6), .92 * area[3] / max(u[3] - u[1], 1e-6))
            sc = max(sc, big); lx, rx = (0 if x0 <= M + 1 else x0 - 13), (PW if x0 + cw > PW - M - 1 else x0 + cw + 13); c0 = (area[0] + area[2] / 2, area[1] + area[3] / 2)
            e = np.array([max(e[0], f[0] - (c0[0] - lx) / sc), max(e[1], f[1] - (bottom - c0[1]) / sc), min(e[2], f[0] + (rx - c0[0]) / sc), min(e[3], f[1] + (c0[1] - y0) / sc)]); px, py = c0[0] - (f[0] - e[0]) * sc, c0[1] - (e[3] - f[1]) * sc; lines = self.signs(s, items, e, sc) if want or rule else []; Q = [q for x in rule + [[]] for q in [self.place(want + x, s, items, e, sc, px, py, cell, taken, bottom, lines)] if q is not None]; plan = next((q for q in Q if q[0] < CROSS), Q[0] if Q else None)
        else:
            full = sc; spare = None
            for i, extra in [(0, x) for x in rule] + [(i, []) for i in range(9)]:      # shrink until the boxes find room beside the model. The rulers are only added where there is room: the model never shrinks for them
                if spare and i > 4: break
                sc = full * .9 ** i; w, h = W * sc, H * sc; best = None; ask = want + extra; lines = self.signs(s, items, e, sc) if ask else []
                for fx, fy in (((.5, .5), (0, .5), (1, .5), (.5, 1), (0, 1), (1, 1)) if want else ((.5, .5),)):
                    px, py = area[0] + (area[2] - w) * fx, area[1] + (area[3] - h) * fy; q = self.place(ask, s, items, e, sc, px, py, cell, taken, bottom, lines)
                    if q is not None and (best is None or q[0] < best[0][0]): best = (q, px, py)
                if best and best[0][0] >= CROSS: spare = spare or (*best, sc); best = None      # a red or black line runs through another box: only if nothing else fits
                if best: plan, px, py = best; break
            else: best = None
            if not best: plan, px, py, sc = spare or (None, px, py, sc)
        if plan is None: bad.append('no room for the boxes; ' + ('a smaller "width" of the "check" picture, a "sheet" instead of it, or ' if s.q.get('check') else '') + ('split the step' if cw > PW * .8 else 'give it a page of its own ("per_page": 1) or split it')); px, py = (area[0], area[1]) if not zoom else (px, py)
        else:
            o.plan = plan
            if plan[0] >= CROSS and self.final: b.warnings.append(f'{s.where}: the line of a box runs through another box: split the step, or aim the "check" picture elsewhere')
        L = [R.basis(s.view)[:2] @ (v - u) for q in s.puts for u, v in self.ways(q, s)], [np.array([length(course(q) @ R.basis(s.view)[:2].T) * (14 / 26 if q.get('both') else 1), 0]) for q in s.q.get('slide', [])]; o.short = any(np.hypot(*v) * sc < n for l, n in zip(L, (9, 14)) for v in l) or any(cramped(q, s.view, sc) for q in s.q.get('slide', []))      # an arrow that would be too short: fewer steps on the page make it longer
        o.e, o.sc, o.px, o.py = e, sc, px, py; return o

    def signs(self, s, items, e, sc):
        """Lines that no box may cover, for a picture whose top left corner is at 0, 0: [(from, to, width)]."""
        B = R.basis(s.view); f = lambda v: np.array([(B[0] @ v - e[0]) * sc, (e[3] - B[1] @ v) * sc]); out = [(f(u), f(v), 9) for q in s.puts for u, v in self.ways(q, s)] + [(f(u), f(v), 18) for q in s.q.get('slide', []) for c in [course(q)] for u, v in zip(c, c[1:])]
        for q in s.joins:
            tip = self.edge_of(items, s, e, sc, 0, 0, q) if q.off is None else None
            if tip: out.append((np.array([tip[0] - PW, tip[1]]), np.array(tip), 10))
        return out

    def step(self, s, cell):
        b, p, t = self.b, self.p, self.t; x0, y0, cw, ch = cell; self.final = True; o = self.compose(s, cell); self.final = False; b.errors += [f'{s.where}: {x}' for x in o.bad]
        if o.e is None: self.header(s, cell, []); return
        items, e, sc, px, py, plan, bottom = o.items, o.e, o.sc, o.px, o.py, o.plan, o.bottom; page = self.put(items, s.view, sc, e, px, py, mark=self.marks(s)); self.sizes(s, sc, items, e); self.cover_new(s, items, e, sc, px, py); times = self.free_corner(o, cell, plan[1]) if s.last else None; [p.rect(q[0] - 3, q[1] - 2, q[2] + 6, q[3] + 4, t['background'], None) for q in o.taken if s.q.get('zoom')]; self.header(s, cell, []); self.tags = o.taken + [q[2][:4] for q in plan[1]]; self.under_text(s, o.taken, page)
        self.keep_free(s, items, e, sc, px, py); self.tags += [(x - 4, y - 4, 8, 8) for kind, _, r, T in plan[1] if kind == 'sub' for z in T for u, v in zip(self.way(r[:4], z), self.way(r[:4], z)[1:]) for x, y in np.linspace(u, v, int(np.hypot(v[0] - u[0], v[1] - u[1]) / 5) + 2)]
        self.tags += [(x - 4, y - 4, 8, 8) for kind, _, r, T in plan[1] if kind == 'check' for x, y in self.line_of(kind, r[:4], T)]; self.rings = [q[:3] for kind, _, _, T in plan[1] if kind == 'check' for q in T]
        for q in s.puts: self.arrows(q, s, page)
        near = (max(x0 - 12, 1), y0 + 1, min(x0 + cw + 12, PW - 1) - max(x0 - 12, 1), min(y0 + ch, FOOT) - y0 - 1)      # a label of this step never strays into its neighbour
        for q in s.puts: self.label(q, s, page, near)
        for q in s.q.get('slide', []):
            u = [page(a) for a in course(q)]; p.fat(u, q.get('both')); self.on_page(s, 'the "slide" arrow', *u)
            if cramped(q, s.view, sc): b.errors.append(f'{s.where}: the turning "slide" arrow is too small on paper, its line covers itself: a point further from the axis, a smaller "turn", "zoom", or a "sheet" with a small "radius"')
            elif length(u) < (26 if q.get('both') else 14): b.errors.append(f'{s.where}: the "slide" arrow is too short to be seen: a longer "by", a larger "turn" or a point further from the axis')
        for kind, data, rect, ways in plan[1]:
            self.inset(kind, data, rect, ways, s)
            if kind == 'ruler': s.ruled = [q.id for q, _ in data]
            if kind == 'check': self.on_page(s, 'the circle of the "check" picture', ways[0][:2])
        for q in s.joins:
            if q.off is None:
                tip = self.edge_of(items, s, e, sc, px, py, q)
                if tip: p.leader([(0 if x0 <= M + 1 else x0 - 10, tip[1]), tip])
                else: b.warnings.append(f'{s.where}: nothing of {q.model} is visible here, so no arrow points at it and only the close-up shows its place. Another "view" is better')
        if s.last: p.text(times[0] + times[2] - 2, times[1] + 32, f'{s.total}x', 40, align='r')

    def on_page(self, s, what, *points):
        if any(not (0 <= x <= PW and 0 <= y <= PH - 20) for x, y in points): self.b.errors.append(f'{s.where}: {what} leaves the page: use a shorter one, less "zoom" or another "focus"')

    def cover_new(self, s, items, e, sc, px, py):
        """Remembers where on the page the new things show, so that no label is laid on them."""
        ids = self.ids(items, s.view, e, sc); y, x = np.nonzero(ids >= 0); a, c = (x + px).astype(int), (y + py).astype(int); ok = (a >= 0) & (c >= 0) & (a < int(PW)) & (c < int(PH)); self.under = np.full((int(PH) + 1, int(PW) + 1), -1); self.under[c[ok], a[ok]] = ids[y[ok], x[ok]]; self.colours = [z[2] for z in items]; y, x = np.nonzero(ids >= len(s.prior)); own = ids[y, x]; x, y = (x + px).astype(int), (y + py).astype(int); ok = (x >= 0) & (y >= 0) & (x < int(PW)) & (y < int(PH)); self.new = np.zeros((int(PH) + 1, int(PW) + 1), bool); self.new[y[ok], x[ok]] = True; self.own = np.full(self.new.shape, -1); self.own[y[ok], x[ok]] = own[ok]

    def free_corner(self, o, cell, boxes):
        """The "2x" of a unit stands at the lower right. Where something new lies there it moves to another corner that is free."""
        x0, y0, cw, ch = cell; q = o.times; busy = [z for z in o.taken if z is not q] + [z[2][:4] for z in boxes]; hit = lambda c: (self.new[max(0, int(c[1])):int(c[1] + c[3]) + 1, max(0, int(c[0])):int(c[0] + c[2]) + 1]).sum()
        if hit(q): q = min([q] + [c for c in ((x0 + 4, q[1], *q[2:]), (q[0], y0 + M, *q[2:])) if not any(c[0] < z[0] + z[2] + 4 and z[0] < c[0] + c[2] + 4 and c[1] < z[1] + z[3] + 4 and z[1] < c[1] + c[3] + 4 for z in busy)], key=hit)
        o.taken[:] = [q if z is o.times else z for z in o.taken]; return q

    def under_text(self, s, taken, page):
        """Does the parts box, a sign or the text lie on something new, on the place it goes to, or on an arrow?"""
        at = len(s.prior); lid = np.zeros(self.own.shape, bool); more = 'another "focus" or less "zoom"' if s.q.get('zoom') else 'another "view", a shorter note, or a page of its own ("per_page": 1)'; b = self.b
        for q in taken: lid[max(0, int(q[1])):int(q[1] + q[3]) + 1, max(0, int(q[0])):int(q[0] + q[2]) + 1] = True
        def under(P): P = np.array([(x, y) for x, y in P if 0 <= x < PW and 0 <= y < PH], int).reshape(-1, 2); return lid[P[:, 1], P[:, 0]].mean() if len(P) else 0
        for q in s.puts:
            n = len(b.expand(q, q.M)); m = (self.own >= at) & (self.own < at + n); at += n; hid = (m & lid).sum() / max(m.sum(), 1); name = q.part or q.model
            if q.rests(): continue
            if hid > .15: (b.errors if hid > .6 else b.warnings).append(f'{s.where}: {hid:.0%} of {name} lies under the parts box, the signs or the text: {more}')
            if q.off is None or q.carried is not None: continue
            V = np.concatenate([R.move(T, g.V) for g, T, _ in b.draw(b.expand(q, q.M))]); goal = under([page(z) for z in V[::max(1, len(V) // 400)]])
            if goal > .15: (b.errors if goal > .6 else b.warnings).append(f'{s.where}: {goal:.0%} of the place where {name} goes lies under the parts box, the signs or the text: {more}')
            elif any(under(np.linspace(page(u), page(v), 40)) > .25 for u, v in self.ways(q, s)): b.warnings.append(f'{s.where}: an arrow of {name} runs under the parts box, the signs or the text: {more}')
        for q in s.q.get('slide', []):
            u = [page(a) for a in course(q)]; hid = under([z for a, c in zip(u, u[1:]) for z in np.linspace(a, c, 30)])
            if hid > .15: (b.errors if hid > .6 else b.warnings).append(f'{s.where}: {hid:.0%} of a "slide" arrow lies on the parts box, the signs or the text: {more}')

    def sizes(self, s, sc, items=None, e=None):
        """Is each new thing large enough on paper and, in a zoomed picture, inside it? What the close-up shows is excused."""
        at = len(s.prior); zoom = s.q.get('zoom')
        for q, near in zip(s.puts, getattr(s, 'near', None) or [False] * len(s.puts)):
            g = self.b.draw(self.b.expand(q, q.shown())); u = R.extent(g, s.view); a = at; at += len(g); name = q.part or q.model; w, h = u[2] - u[0], u[3] - u[1]
            if near or q.rests(): continue
            if max(w, h) * sc < 6: self.b.warnings.append(f'{s.where}: {name} is drawn smaller than 6 points: use "zoom", a "check" picture or, in a white box, "how": "pages"')
            if not zoom: continue
            k = min(2000 / max(w, h, 1e-6), max(300 / max(w, h, 1e-6), 4 / max(min(w, h), 1e-6))); m = self.ids(items, s.view, u, k); y, x = np.nonzero((m >= a) & (m < at)); x, y = u[0] + (x + .5) / k, u[3] - (y + .5) / k      # only the surroundings of this item, however large the model is
            if len(x): seen = ((x > e[0]) & (x < e[2]) & (y > e[1]) & (y < e[3])).mean()
            else: seen = max(0, min(u[2], e[2]) - max(u[0], e[0])) / max(w, 1e-9) * max(0, min(u[3], e[3]) - max(u[1], e[1]) + 1e-9) / max(h, 1e-9)
            if seen < .25: self.b.errors.append(f'{s.where}: the zoomed picture cuts off {name}: less "zoom" or another "focus"')
            elif seen < .75: self.b.warnings.append(f'{s.where}: the zoomed picture shows only {seen:.0%} of {name}')

    def ids(self, items, view, e, sc):
        return R.project(items, view, sc, e)[1]

    def edge_of(self, items, s, e, sc, px, py, q):
        """Where a line that comes from the left first meets q, or None if nothing of q is visible."""
        n = len(s.prior)
        for r in s.puts:
            m = len(self.b.expand(r, r.M))
            if r is q: break
            n += m
        ids = self.ids(items, s.view, e, sc); own = (ids >= n) & (ids < n + m); rows = np.flatnonzero(own.any(1))
        if len(rows): r = rows[len(rows) // 2]; return px + np.flatnonzero(own[r])[0] - 1, py + r

    # ----- boxes -----
    def inset_size(self, kind, d, s):
        b = self.b
        if kind == 'sub':
            Z = b.stages(d); n = len(Z); each = [(self.shown(z), z) for z in Z]; e = [self.bounds(z) for z in Z]; S = b.box_scale(d)
            w = sum((q[2] - q[0]) * S + 26 for q in e) + 4; h = max((q[3] - q[1]) * S for q in e) + 24 + (12 if n > 1 else 0) + (16 if s.subs[d] > 1 else 0); return max(w, 64), h, (each, e, S)
        if kind == 'check':
            r = d.get('radius', 20); w = h = close_up(d, self.t); return w, h, None
        if kind == 'ruler': return max(z[3] + self.beside(q) for q, z in d) + 46, sum(max(z[4], 12) + 7 for _, z in d) + 7, None
        return 196, 92, None

    def place(self, want, s, items, e, sc, px, py, cell, taken, bottom, lines=()):
        """Finds room for each box: free of the model and of other boxes, near its target, with a line that is short and does not cross other boxes."""
        if not want: return 0, []
        x0, y0, cw, _ = cell; g = 4.; ids = self.ids(items, s.view, e, sc / g); ny, nx = int((bottom - y0) / g) + 1, int(cw / g) + 1; full = np.zeros((ny, nx), bool); ox, oy = (px - x0) / g, (py - y0) / g; yy, xx = np.nonzero(ids >= 0); a, c = (yy + oy).astype(int), (xx + ox).astype(int); ok = (a >= 0) & (a < ny) & (c >= 0) & (c < nx); full[a[ok], c[ok]] = True
        lines = [(x + px - w / 2, y + py - w / 2, w, w) for u, v, w in lines for x, y in np.linspace(u, v, int(np.hypot(*(v - u)) / 5) + 2)]; lines = [q for q in lines if x0 - 20 < q[0] < x0 + cw + 20 and y0 - 20 < q[1] < bottom + 20]
        for q in taken + lines: full[max(0, int((q[1] - y0) / g) - 1):int((q[1] + q[3] - y0) / g) + 2, max(0, int((q[0] - x0) / g) - 1):int((q[0] + q[2] - x0) / g) + 2] = True
        out = []; cost = 0; B = R.basis(s.view); spot = lambda v: np.array([(B[0] @ v - e[0]) * sc + px, (e[3] - B[1] @ v) * sc + py])
        for kind, d in want:
            w, h, data = self.inset_size(kind, d, s); targets = []
            if kind == 'sub':
                for q in s.puts:
                    if q.model == d: c0 = R.extent(self.b.draw(self.b.expand(q, q.shown())), s.view); targets.append((((c0[0] + c0[2]) / 2 - e[0]) * sc + px, (e[3] - (c0[1] + c0[3]) / 2) * sc + py, (c0[2] - c0[0]) * sc / 2, (c0[3] - c0[1]) * sc / 2))
            elif kind == 'check': c0 = spot(np.array(d['focus'], float)); r = d.get('radius', 20) * sc; targets.append((*c0, r, r))
            I = np.pad(np.cumsum(np.cumsum(full, 0), 1), ((1, 0), (1, 0))); W, H = int(np.ceil(w / g)) + 2, int(np.ceil(h / g)) + 2
            if W >= nx or H >= ny: return None
            S = I[H:, W:] - I[:-H, W:] - I[H:, :-W] + I[:-H, :-W]; free = np.argwhere(S == 0)
            if not len(free): return None
            cx, cy = x0 + free[:, 1] * g + g + w / 2, y0 + free[:, 0] * g + g + h / 2; D = np.zeros(len(free))
            for tx, ty, rx, ry in targets: D += np.maximum(0, np.abs(cx - tx) - w / 2) + np.maximum(0, np.abs(cy - ty) - h / 2) + 40 * ((np.abs(cx - tx) > w / 2 - 12) & (np.abs(cy - ty) > h / 2 - 12)) + 60 * ((np.abs(cx - tx) < w / 2 + rx * .5 + 14) & (np.abs(cy - ty) < h / 2 + ry * .5 + 14))
            if kind == 'ruler':      # always in a lower corner, so that it is found without looking for it
                low = bottom - cy - h / 2; D = np.where(low < 3 * g, np.minimum(cx - w / 2 - x0, x0 + cw - cx - w / 2) + low, 1e9)
                if D.min() > 6 * g: return None
            j = int(np.argmin(D)); T = taken + [q[2][:4] for q in out]
            if targets:      # the nearest place whose line to the target runs through nothing
                near = np.argsort(D, kind='stable'); near = near[::max(1, len(near) // 300)] if len(near) > 300 else near; j = next((i for i in near if not self.crosses(kind, (x0 + free[i, 1] * g + g, y0 + free[i, 0] * g + g, w, h), targets, T)), None)
                if j is None: j = int(np.argmin(D)); cost += CROSS
            cost += D[j]; x, y = x0 + free[j, 1] * g + g, y0 + free[j, 0] * g + g
            for a, c in self.line_of(kind, (x, y, w, h), targets):      # no later box on this line
                a, c = int((c - y0) / g), int((a - x0) / g)
                if 0 <= a < ny and 0 <= c < nx: full[max(0, a - 1):a + 2, max(0, c - 1):c + 2] = True
            full[free[j, 0]:free[j, 0] + H, free[j, 1]:free[j, 1] + W] = True; out.append((kind, d, (x, y, w, h, data), targets))
        return cost, out

    def line_of(self, kind, r, targets):
        """Points along the lines from box r to its targets, every 4 points."""
        out = []
        for t in targets:
            if kind == 'sub': W = self.way(r, t)
            else: c, m = np.array(t[:2]), np.array([r[0] + r[2] / 2, r[1] + r[3] / 2]); u = (m - c) / max(np.linalg.norm(m - c), 1); W = [c + u * t[2], m]
            for u, v in zip(W, W[1:]): out += [q for q in np.linspace(u, v, int(np.hypot(v[0] - u[0], v[1] - u[1]) / 4) + 2) if not (r[0] < q[0] < r[0] + r[2] and r[1] < q[1] < r[1] + r[3])]
        return out

    def crosses(self, kind, r, targets, boxes):
        """Does a line from box r to its targets run through one of these boxes?"""
        P = np.array(self.line_of(kind, r, targets) or [(-1e9, -1e9)]); return any(((P[:, 0] > q[0]) & (P[:, 0] < q[0] + q[2]) & (P[:, 1] > q[1]) & (P[:, 1] < q[1] + q[3])).any() for q in boxes)

    def way(self, r, t):
        """Line from box r to target t = (x, y, half width, half height): straight if possible, else with one corner."""
        x, y, w, h = r; tx, ty, rx, ry = t; ax, ay = np.clip(tx, x + 12, x + w - 12), np.clip(ty, y + 12, y + h - 12); rx, ry = rx * .8, ry * .8
        if abs(tx - ax) < 1: down = ty > y + h; return [(tx, y + h if down else y), (tx, ty - ry if down else ty + ry)]
        if abs(ty - ay) < 1: rightward = tx > x + w; return [(x + w if rightward else x, ty), (tx - rx if rightward else tx + rx, ty)]
        side = x + w if tx > x + w else x; end = ty - ry if ty > ay else ty + ry; return [(side, ay), (tx, ay), (tx, end)]

    def inset(self, kind, d, rect, targets, s):
        b, p, t = self.b, self.p, self.t; x, y, w, h, data = rect
        if kind == 'sub':
            for q in targets: p.leader(self.way((x, y, w, h), q))
            p.rect(x, y, w, h, '#ffffff'); each, E, S = data; a = x + 4; n = len(each); top = y + 12 + (12 if n > 1 else 0); room = max((e[3] - e[1]) * S for e in E); old = self.tags, self.rings; self.tags, self.rings = [], []
            for i, ((it, z), e) in enumerate(zip(each, E), 1):
                ew, eh = (e[2] - e[0]) * S, (e[3] - e[1]) * S; page = self.put(it, z.view, S, e, a + 13, top + (room - eh) / 2, line=.45, rim=.65, mark=self.marks(z), mark_width=1.1)
                if n > 1: p.text(a + 3, y + 17, str(i), 16); self.tags.append((a + 3, y + 4, 10, 14))
                self.cover_new(z, it, e, S, a + 13, top + (room - eh) / 2); self.sizes(z, S)
                self.keep_free(z, it, e, S, a + 13, top + (room - eh) / 2)
                for q in z.puts: self.arrows(q, z, page)
                for q in z.puts: self.label(q, z, page, (x, y, w, h))
                a += ew + 26
            self.tags, self.rings = old
            if s.subs[d] > 1: p.text(x + w - 6, y + h - 6, f'{s.subs[d]}x', 16, align='r')
        elif kind == 'check':
            cx, cy, r, _ = targets[0]; u = np.array([x + w / 2 - cx, y + h / 2 - cy]); u /= max(np.linalg.norm(u), 1); p.line([(cx + u[0] * r, cy + u[1] * r), (x + w / 2, y + h / 2)], t['red'], 2.2); p.circle(cx, cy, r, None, t['red'], 2.2); v = tuple(d.get('view', s.view)); f = R.basis(v)[:2] @ np.array(d['focus'], float); R_ = d.get('radius', 20); sc = w / (2 * R_)
            p.rect(x, y, w, h, '#ffffff', None); after = b.draw(s.prior + [q for z in s.puts for q in b.expand(z, z.M)]); box = np.array([f[0] - R_, f[1] - R_ * h / w, f[0] + R_, f[1] + R_ * h / w]); im = R.picture(after, v, sc, box, t['dpi']); im = im.crop((R.PAD, R.PAD, im.width - R.PAD, im.height - R.PAD)); p.image(im, x, y); p.rect(x, y, w, h, None, t['red'], 2.2)
            if turned(v, s.view): c = getattr(s, 'corner', None) or 0; s.corner = c; p.turn(x + 5 if c % 2 else x + w - 27, y + h - 27 if c > 1 else y + 5, 22)
            p.frames(d.get('frames', []), v, box, sc, x, y, 1.4); N = p.dims(d.get('dims', []), v, box, sc, x, y, 8, f'{s.where}, "check"', [(x + 5 if s.corner % 2 else x + w - 27, y + h - 27 if s.corner > 1 else y + 5, 22, 22)] if turned(v, s.view) else ()); self.hides(f'{s.where}, "check"', [(f'the text "{z["text"]}"', q) for z, q in zip(d.get('dims', []), N)], 0, d.get('frames', []), v, box, sc, x, y)
        elif kind == 'ruler':
            p.rect(x, y, w, h, '#ffffff'); a = y + 7
            for q, (it, v, e, pw, ph) in d:
                self.put(it, v, 72 / 25.4, e, x + 7, a + (max(ph, 12) - ph) / 2); a += max(ph, 12) + 7
                if q.label: p.badge(x + 11 + pw + self.beside(q) / 2, a - 7 - max(ph, 12) / 2, q)
            p.text(x + w - 6, y + h / 2 + 5, '1:1', 14, align='r')
        else:      # right and wrong side by side: the last thing this step adds, once as planned and once as in "wrong"
            p.rect(x, y, w, h, '#ffffff', t['red'], 2.2); v, sc, box, both, _ = b.pair(s)
            for i, o in enumerate(both): im = R.picture(o, v, sc, box, t['dpi']); im = im.crop((R.PAD, R.PAD, im.width - R.PAD, im.height - R.PAD)); p.image(im, x + 6 + i * 96, y + 4); p.verdict(x + 8 + i * 96, y + h - 21, i == 0)

    def meets(self, final, prior, d, far):
        """Up to two lines along d on which the part meets what is there: [(point on the leading side of the part, height of the opening above it)].
        Looks along the way in: the seam is where the part and something that reaches above its leading side lie next to each other."""
        v = (np.degrees(np.arctan2(-d[1], -d[0])), np.degrees(np.arcsin(np.clip(-d[2], -1, 1)))); b = R.extent(final, v); k = 160 / max(b[2] - b[0], b[3] - b[1], 1e-6); g = 3; box = (b[0] - g / k, b[1] - g / k, b[2] + g / k, b[3] + g / k)
        start = max((R.move(T, g_.V) @ -d).max() for g_, T, _ in final) + far; z1 = R.project(prior, v, k, box, below=start)[0]; z2, own, _, _ = R.project(final, (v[0] + 180, -v[1]), k, (-box[2], box[1], -box[0], box[3])); far, own = -z2[:, ::-1], own[:, ::-1] >= 0; h, w = own.shape; low = np.where(own, far, 1e30); wide = own.copy()
        for _ in range(g):
            for ax in (0, 1):
                for m in (1, -1): wide |= np.roll(wide, m, ax); low = np.minimum(low, np.roll(low, m, ax))
        seam = wide & (z1 > low - .6 * k) & (z1 > -1e29); y, x = np.nonzero(seam)
        if len(y) < 12: return []
        P = np.c_[x, y].astype(float); c = P.mean(0); u = np.linalg.svd(P[:4000] - c, full_matrices=False)[2][0]; t = (P - c) @ u; groups = [t < 0, t >= 0] if np.ptp(t) > 60 else [np.ones(len(t), bool)]; B = R.basis(v); out = []
        for m in groups:
            if m.sum() < 6: continue
            q = P[m]; j = np.argmin(((q - q.mean(0)) ** 2).sum(1)); px, py = q[j].astype(int); out.append((B[0] * (box[0] + (px + .5) / k) + B[1] * (box[3] - (py + .5) / k) + B[2] * low[py, px] / k, max(0., float(z1[py, px] - low[py, px]) / k)))
        return out

    def ways(self, q, s):
        """The arrows of an item, in model coordinates: [(leading side of the part as drawn, opening it goes into)]."""
        if q.off is None or q.carried is not None: return []
        if (id(s), id(q)) in self.known: return self.known[id(s), id(q)]
        own = self.b.draw(self.b.expand(q, q.shown())); V = np.concatenate([R.move(T, g.V) for g, T, _ in own]); pairs = []; far = np.linalg.norm(q.off); d = -q.off / far; prior = self.b.draw(s.prior) + self.b.still(s, q); a = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); k = np.cross(d, a); across = max(np.ptp(V @ a), np.ptp(V @ k))
        if not q.arrows and across > 24 and prior:
            for low, up in self.meets(self.b.draw(self.b.expand(q, q.M)), prior, d, far): pairs.append((low - d * far, low - d * min(up, far)))
        if not pairs:
            for c in [q.shown() @ np.r_[np.array(z, float), 1] for z in q.arrows] if q.arrows else [np.r_[(V.min(0) + V.max(0)) / 2, 1]]:
                c = c[:3]; l = V @ d; near = np.linalg.norm((V - c) - np.outer((V - c) @ d, d), axis=1); r = max(near.min() * 1.5, .25 * np.ptp(V, axis=0).max()) if q.arrows else 1e9; tail = c + d * ((l[near <= r].max() if (near <= r).any() else l.max()) - c @ d); rad = min(across * .55, 4 if q.arrows else 1e9); hit = far
                if prior:
                    ring = lambda r: np.array([R.first_hit(prior, tail + (a * np.cos(w) + k * np.sin(w)) * r - d * .01, d, far * 1.5) for w in np.arange(12) * np.pi / 6]); both = lambda h: np.sort(np.maximum(h[:6], h[6:]))
                    h = ring(rad); hit = min(far, R.first_hit(prior, tail - d * .01, d, far * 1.5), np.sort(h)[2], both(h)[0]); seat = hit < far - .3      # it meets something before its end is in place: a head on a plate, a pin at its hole. One wall beside it is not enough
                    for r in rad + np.linspace(.1, 1, 10) * (rad + 2):      # else, or in a counterbore: the nearest rim around it, or a groove just wider than it
                        h = ring(r); m = np.sort(h); rim = m[9] if m[9] - m[0] < .3 else both(h)[1] if not seat and r < 1.35 * rad + .5 else 1e30
                        if rim < hit - .05: hit = rim; break
                pairs.append((tail, tail + d * max(hit, 0)))
        self.known[id(s), id(q)] = pairs; return pairs

    def keep_free(self, s, items, e, sc, px, py):
        """No label may lie on any arrow of the step."""
        self.tags += [(x + px - w / 2, y + py - w / 2, w, w) for u, v, w in self.signs(s, items, e, sc) for x, y in np.linspace(u, v, int(np.hypot(*(v - u)) / 5) + 2)]

    def arrows(self, q, s, page):
        """Thin green arrow from a part that is drawn beside its place to the opening it goes into."""
        pairs = self.ways(q, s); name = q.part or q.model; self.points(q, s, pairs); col = self.arrow_colour(q, s, [(page(t), page(e)) for t, e in pairs])
        for t, e in pairs:
            u, v = page(t), page(e); l = np.hypot(u[0] - v[0], u[1] - v[1])
            if l < 9: (self.b.errors if l < 3 else self.b.warnings).append(f'{s.where}: the arrow of {name} is {"too short to be seen" if l < 3 else "shorter than 9 points"}: the part already reaches the opening. Use a longer "from"')
            self.on_page(s, f'the arrow of {name}', u, v); self.p.arrow(u, v, col, edge=True)

    def points(self, q, s, pairs):
        """Does the eye see the arrow start at its part and end where it goes in? The arrow is drawn over everything, so a head in front of a wall seems to point at the wall."""
        if not pairs: return
        b = self.b; name = q.part or q.model; rest = s.prior + [x for r in s.puts if r is not q and not (r.carried is not None and r.carried == q.id) for x in b.expand(r, r.shown())]; it = b.draw(rest); B = R.basis(s.view); near = dict(zip(map(id, s.puts), getattr(s, 'near', None) or ())); size = max(np.ptp(R.extent(it, s.view)[[0, 2]]), np.ptp(R.extent(it, s.view)[[1, 3]])) if it else 0
        for _, e in pairs if it and not near.get(id(q)) else ():
            c = B[:2] @ e; z, ids, *_ = R.project(it, s.view, 6, (c[0] - .6, c[1] - .6, c[0] + .6, c[1] + .6)); front = z / 6 - B[2] @ e > max(6, .05 * size)
            if front.mean() > .9: b.warnings.append(f'{s.where}: the arrow of {name} seems to end on {rest[np.bincount(ids[front]).argmax()][0]}, which stands {float(np.median(z[front]) / 6 - B[2] @ e):.0f} mm in front of the place it goes to: another "view", "arrows" at a point that is seen, or a "check"'); break
        if q.arrows:
            V = np.concatenate([R.move(T, g.V) for g, T, _ in b.draw(b.expand(q, q.shown()))]); d = -q.off / np.linalg.norm(q.off); a = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); A = np.c_[a, np.cross(d, a)]; Q = V @ A; n = np.linspace(0, 2 * np.pi, 360, endpoint=False); n = np.array([np.cos(n), np.sin(n)])
            far = (Q @ n).max(0); w = [((q.shown() @ np.r_[np.array(z, float), 1])[:3] @ A @ n - far).max() for z in q.arrows]      # how far outside a band stretched round the part, seen along its way: the middle of a ring or a fork is inside
            if max(w) > max(1, .05 * np.ptp(Q, axis=0).max()): b.warnings.append(f'{s.where}: an arrow of {name} runs {max(w):.0f} mm beside the part: "arrows" are points of the part itself, in its own coordinates')

    def arrow_colour(self, q, s, lines):
        """Green, or the second colour if the part itself or most of what lies under the arrows has nearly that green. All arrows of an item look the same."""
        g = colour(self.t['green'], ''); under = [self.under[int(y), int(x)] for u, v in lines for x, y in np.linspace(u, v, 40) if 0 <= x < PW and 0 <= y < PH]; under = [i for i in under if i >= 0]; own = [colour(c, '') for _, _, c in self.b.draw(self.b.expand(q, q.M))]
        return self.t['second'] if np.mean([alike(c, g) for c in own]) >= .5 or under and np.mean([alike(colour(self.colours[i], ''), g) for i in under]) >= .5 else None

    def label(self, q, s, page, room=None):
        if q.part and self.b.parts[q.part].label and q.named():
            i = len(s.prior) + next(sum(len(self.b.expand(z, z.M)) for z in s.puts[:k]) for k, z in enumerate(s.puts) if z is q); y, x = np.nonzero(self.own == i)
            if q.back and not len(x): q.mute = True; return
            V = np.concatenate([R.move(T, g.V) for g, T, _ in self.b.draw(self.b.expand(q, q.shown()))]); self.tag(self.b.parts[q.part], np.array([page(z) for z in V[::max(1, len(V) // 1500)]]), None if q.off is None else np.array(page(-q.off)) - np.array(page(np.zeros(3))), room, s, np.c_[x, y] + .5)

    def tag(self, part, W, way, room, s, seen):
        """Label of a part beside its picture: at the end that points away from the arrow if that is free, else at the nearest free side, never on something new. Equal labels close together share one. seen: points on the page where the part is visible; W: all its points, for a part of which nothing is."""
        w, h = self.p.badge_size(part); W = seen if len(seen) > 3 else W; c = (W.min(0) + W.max(0)) / 2; dirs = [np.array((np.cos(a), -np.sin(a))) for a in np.radians((0, 90, 180, 270, 45, 135, 315, 225, 22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5))]
        if way is not None and np.linalg.norm(way) > 1e-6: way = -way / np.linalg.norm(way); dirs = [way] + sorted(dirs, key=lambda v: -v @ way)
        x0, y0, x1, y1 = (room[0] + 1, room[1] + 1, room[0] + room[2] - 1, room[1] + room[3] - 1) if room else (2, 2, PW - 2, FOOT)
        def free(r): return not (r[0] < x0 or r[1] < y0 or r[0] + w > x1 or r[1] + h > y1 or self.new[int(r[1]):int(r[1] + h) + 2, int(r[0]):int(r[0] + w) + 2].any() or any(r[0] < q[0] + q[2] and q[0] < r[0] + w and r[1] < q[1] + q[3] and q[1] < r[1] + h for q in self.tags) or any(np.hypot(max(0, r[0] - a, a - r[0] - w), max(0, r[1] - c, c - r[1] - h)) < k + 1.5 and np.hypot(max(abs(r[0] - a), abs(r[0] + w - a)), max(abs(r[1] - c), abs(r[1] + h - c))) > k - 1.5 for a, c, k in self.rings))      # not on a red circle either
        def join(r):
            """The line from a label to a point where its part is visible, or None if it would cross another label or an arrow."""
            on = lambda m: seen[np.argmin(((seen - m) ** 2).sum(1))]; m = np.array([r[0] + w / 2, r[1] + h / 2]); v = on(m); v = on(v + (seen.mean(0) - v) * .3); L = np.linspace(m, v, int(np.hypot(*(v - m)) / 2) + 2)
            return None if any(((L[:, 0] > q[0]) & (L[:, 0] < q[0] + q[2]) & (L[:, 1] > q[1]) & (L[:, 1] < q[1] + q[3])).any() for q in self.tags) else (m, v)
        away = lambda r: np.hypot(np.maximum(0, np.maximum(r[0] - seen[:, 0], seen[:, 0] - r[0] - w)), np.maximum(0, np.maximum(r[1] - seen[:, 1], seen[:, 1] - r[1] - h))).min() if len(seen) else 0
        def spots():
            for gap in (3, 9, 16, 26):
                for v in dirs: x, y = c + v * (((W - c) @ v).max() + gap + abs(v[0]) * w / 2 + abs(v[1]) * h / 2); yield (x - w / 2, y - h / 2, w, h), None
            if not len(seen): return
            G = np.array([(x, y) for x in np.arange(seen[:, 0].min() - 36 - w, seen[:, 0].max() + 37, 1.5) for y in np.arange(seen[:, 1].min() - 36 - h, seen[:, 1].max() + 37, 1.5) if x >= x0 and y >= y0 and x + w <= x1 and y + h <= y1] or [(-1e4, -1e4)]); Z = seen[::max(1, len(seen) // 400)]; far = np.concatenate([np.hypot(np.maximum(0, np.maximum(q[:, None, 0] - Z[None, :, 0], Z[None, :, 0] - q[:, None, 0] - w)), np.maximum(0, np.maximum(q[:, None, 1] - Z[None, :, 1], Z[None, :, 1] - q[:, None, 1] - h))).min(1) for q in np.array_split(G, len(G) // 500 + 1)])      # then any place close to the part, with a thin line that ends in a dot on it
            for i in np.argsort(far, kind='stable'):
                if far[i] > 36: return
                if not free((*G[i], w, h)): continue
                z = join((*G[i], w, h))
                if z: yield (*G[i], w, h), z
        for r, line in spots():
            if free(r):
                if not line and away(r) > 14:      # so far off that it could belong to something else
                    line = join(r)
                    if not line: continue
                if line: u, v = line; self.p.line([tuple(u), tuple(v)], lw=.7); self.p.circle(*v, 1.5, '#000000', '#ffffff', .4); self.tags += [(x - 2, y - 2, 4, 4) for x, y in np.linspace(u, v, int(np.hypot(*(v - u)) / 4) + 2)]
                self.p.badge(r[0] + w / 2, r[1] + h / 2, part); self.tags.append((*r, part.label)); return
        if not any(len(q) > 4 and q[4] == part.label and np.hypot(q[0] - c[0], q[1] - c[1]) < 60 for q in self.tags): self.b.warnings.append(f'{s.where}: no free place for the label {part.label} of {part.id}: only the parts box shows it')

    # ----- pages around the steps -----
    def whole(self, xs, view, x, y, w, h, **kw):
        it = self.b.draw(xs)
        if not it: return      # an error says so
        s, e = self.fit(it, view, w, h, 3); self.put(it, view, s, e, x + (w - (e[2] - e[0]) * s) / 2, y + (h - (e[3] - e[1]) * s) / 2, **kw)

    def cover(self):
        b, p = self.b, self.p; v = tuple(b.q.get('final_view', b.models[b.main].get('view', R.VIEW))); p.page('#ffffff'); self.whole(b.items(b.main), v, 40, 120, PW - 80, PH - 160); p.text(36, 62, b.q['title'], min(34, 34 * (PW - 72) / p.width(b.q['title'], 'B', 34)), font='B')
        if b.q.get('subtitle'): p.text(37, 86, b.q['subtitle'], min(13, 13 * (PW - 72) / p.width(b.q['subtitle'], 'L', 13)))

    def before(self):
        b, p, W = self.b, self.p, self.b.words; rulers = [x for x in b.parts.values() if ruled(x) and x.id not in b.listed]; tools, safety, unknown = b.q.get('tools', []), b.q.get('safety', []), b.q.get('open', []); ready = b.q.get('ready', []); used_up = b.q.get('consumables', []); quiet = b.quiet; used = {}
        if self.t['legend']:      # which signs the reader will meet
            L = [b.parts[k] for k in b.labelled()]; S, Q = b.steps + b.box_stages(), [z for z in b.parts.values() if z.id not in b.listed]; hl = self.t['highlight']; used = dict(push=any(z.off is not None for x in S for z in x.puts), new=any(z.highlight or z.highlight is None and (hl is True or hl == 'auto' and z.off is None and z.part and x.prior) for x in S for z in x.puts), place=any(x.boxes for x in S) or any(z.off is None for x in S for z in x.joins),
                slide=any(x.q.get('slide') or (x.q.get('sheet') or {}).get('moves') for x in S), turn=any(x.turn or any(turned(tuple(x.q[k].get('view', x.view)), x.view) for k in ('check', 'sheet') if x.q.get(k)) for x in S), look=any(x.q.get('check') for x in S), twice=any(n > 1 for x in S for n in x.subs.values()), loose=any(z.loose for z in Q), length=any(z.round for z in L), side=any(not z.round for z in L), preview=any(x.i == 0 and x.model != b.main and x in b.steps for x in S), sheet=any(x.q.get('sheet') for x in S), bar=len(b.steps) > 1)
            more = []      # wordless: the framed signs have no word beside them in the steps
            if quiet:
                F = [z for x in S for z in x.q.get('signs', [])]; G = {g for z in F if z['sign'] == 'wear' for g in gear(z['text']) or ['care']}; more = [(lambda a, c, k=k: p.sign(k, a + 14, c - 2, 10), f'sign_{k}') for k in SIGNS if k != 'wear' and any(z['sign'] == k for z in F)] + [(lambda a, c, k=k: p.gear(k, a + 14, c - 2, 10), 'sign_wear') for k in ('eyes', 'gloves', 'mask', 'care') if k in G] + [(lambda a, c: p.book(a + 2, c - 15), 'book')] * bool(b.told or b.late) + [(lambda a, c: (p.verdict(a, c - 11, False), p.arrow((a + 19, c - 3), (a + 36, c - 3), '#000000', 1.2, 7, 2.4)), 'back')] * any('back' in (x.q.get('sheet') or {}) for x in S); used.update({k: True for _, k in more})
            if not any(used.values()): used = {}
        if not (rulers or tools or safety or unknown or ready or used_up or used): return
        p.page(); y = 20 if quiet else 70; low = PH - 24
        quiet or p.text(M, 40, W['before'], 26)
        def turn_over(y, need):      # what does not fit any more goes to the next page; nothing leaves a page in silence
            if y + need <= low: return y
            if y > 20 and not (y == 70 and need > low - 20): p.footer(); p.page(); y = 20
            if y + need > low: b.errors.append(f'"{W["before"]}": something is taller than a page: shorten it')
            return y
        def lines(y, L, lh, head, back, put):      # a box with a heading; it goes over as a whole if a page can hold it, else in pieces
            if y + 34 + lh * len(L) > low and (34 + lh * len(L) <= low - 20 or y + 34 + 3 * lh > low): p.footer(); p.page(); y = 20
            while L:
                n = int((low - y - 34) // lh); now, L = L[:n], L[n:]; p.rect(M, y, PW - 2 * M, 26 + lh * len(now), back, '#000000', 1.2); p.text(M + 12, y + 17, head, 12, font='B')
                for k, z in enumerate(now): put(z, y + 33 + lh * k)
                y += 34 + lh * len(now)
                if L: p.footer(); p.page(); y = 20
            return y
        for l in safety:
            q = p.wrap(l, 'L', 12, PW - 90); h = 15 * len(q) + 14; y = turn_over(y, h); p.rect(M, y, PW - 2 * M, h, '#ffffff', self.t['red'], 2.2); p.poly([(M + 20, y + h / 2 - 9), (M + 31, y + h / 2 + 9), (M + 9, y + h / 2 + 9)], '#ffffff', self.t['red'], 1.8); p.text(M + 20, y + h / 2 + 7, '!', 12, self.t['red'], 'B', 'c')
            for i, z in enumerate(q): p.text(M + 42, y + 19 + 15 * i, z, 12)
            y += h + 8
        if ready: y = lines(y, [(i, z) for l in ready for i, z in enumerate(p.wrap(l, 'L', 11, PW - 2 * M - 44))], 15, W['ready'], '#ffffff', lambda q, c: (q[0] or p.rect(M + 13, c - 8, 9, 9, '#ffffff', lw=.9), p.text(M + 29, c, q[1], 11)))
        if unknown: y = lines(y, [z for l in unknown for z in p.wrap('?  ' + l, 'L', 11, PW - 2 * M - 24)], 14, W['open'], '#fff6d6', lambda z, c: p.text(M + 12, c, z, 11))      # never drawn as if it were known
        if quiet and tools + used_up:      # pictures with their sizes; a name only where there is no picture
            x = M; y = turn_over(y, 52); tall = 44
            for n in tools + used_up:
                k = b.tool(n); L = [l for l in p.wrap(k[2] if k else n, 'L', 12, PW - 2 * M - 60) if l]; a = 44 if k else 8; w = a + (max(p.width(l, 'L', 12) for l in L) + 8 if L else 0); h = max(44, 15 * len(L) + 14)
                if x > M and (x + w > PW - M or h > tall): x = M; y += tall + 6; tall = 44
                if x == M: y = turn_over(y, h + 8)
                tall = max(tall, h); p.rect(x, y, w, h, '#ffffff', lw=.6, r=5); self.tool(n, x + 22, y + h / 2, 16)
                for i, l in enumerate(L): p.text(x + a, y + h / 2 + 4 + 15 * (i - (len(L) - 1) / 2), l, 12)
                x += w + 8
                if not b.tool(n): b.warnings.append(f'the tool or consumable {n!r} has no picture that says all of its name, so the name is printed: give it one under "icons"')
            y += tall + 14
        for head, names in () if quiet else (('tools', tools), ('consumables', used_up)):
            if not names: continue
            y = turn_over(y, 30); p.text(M, y + 22, W[head], 16); a = x = M + max(p.width(W[k], 'L', 16) for k, q in (('tools', tools), ('consumables', used_up)) if q) + 20
            for l in (z for n in names for z in p.wrap(n, 'L', 12, PW - M - a)):
                w = p.width(l, 'L', 12)
                if x > a and x + w > PW - M: x = a; y = turn_over(y + 17, 30)
                p.text(x, y + 22, l, 12); x += w + 12
            y += 30 if head == 'tools' and used_up else 42
        if rulers:      # printed at 100 %, a part laid on its picture must cover it
            k = 72 / 25.4; rows = []; x = 1e9; named = lambda q: size_in(q.name)[0] if quiet and size_in(q.name)[1] else q.name
            for q in rulers:
                z = lying(q); name = named(q); tw = max(z[3] + self.beside(q), p.width(name, 'L', 8)) + 23
                if x + tw > PW - M: rows.append([]); x = M + 6
                rows[-1].append((q, z, x)); x += tw
            tall = [max(z[4] for _, z, _ in R_) + 34 for R_ in rows]; y = turn_over(y, 34 + tall[0]); p.text(M, y + 18, '1:1' if quiet else W['ruler'], 16); y += 34
            for R_, t_ in zip(rows, tall):
                y = turn_over(y, t_)
                for q, (it, v, e, w, h), x in R_:
                    name = named(q); self.put(it, v, k, e, x, y); p.text(x, y + h + 12, name, 8)
                    if q.label:
                        b_ = self.beside(q)
                        if x + w + 5 + b_ < PW - 4: p.badge(x + w + 4 + b_ / 2, y + h / 2, q)
                        else: p.badge(x + p.width(name, 'L', 8) + 5 + b_ / 2, y + h + 9, q)      # a very long screw: the label goes below
                y += t_
            y = turn_over(y + 6, 20) if y + 26 > low else y; y += 8 if y == 20 else 0; p.line([(M + 6, y), (M + 6 + 100 * k, y)], lw=.75)
            for i in range(0, 101, 5): p.line([(M + 6 + i * k, y), (M + 6 + i * k, y - (7 if i % 10 == 0 else 4))], lw=.6)
            for i in range(0, 101, 20): p.text(M + 6 + i * k, y + 11, str(i) + (' mm' if i == 100 else ''), 8, align='c')
            y += 24
        if self.t['legend']:
            if used:      # no heading over nothing
                y = turn_over(y, 14 + 46 * ((sum(map(bool, used.values())) + len(more) - len({k for _, k in more}) + 3) // 4)); p.text(M, y + 20, W['signs'], 16); y += 44; g = self.t['green']; n = 0; t2 = self.t['second']; two = any(alike(z.rgb, colour(g, '')) for z in Q)
                for f, w in ((lambda a, c: (p.arrow((a, c - 12), (a + 26, c + 6)), two and p.arrow((a + 8, c - 16), (a + 34, c + 2), t2, edge=True)), 'push'), (lambda a, c: p.circle(a + 13, c - 2, 8, None, g, 2), 'new'), (lambda a, c: p.leader([(a, c - 10), (a + 22, c - 10), (a + 22, c + 9)]), 'place'), (lambda a, c: p.fat([(a, c - 3), (a + 30, c - 3)]), 'slide'), (lambda a, c: p.turn(a, c - 17, 28), 'turn'),
                             (lambda a, c: (p.circle(a + 8, c, 7, None, self.t['red'], 2), p.line([(a + 14, c - 4), (a + 20, c - 8)], self.t['red'], 2), p.rect(a + 18, c - 18, 15, 13, '#ffffff', self.t['red'], 2)), 'look'), (lambda a, c: p.text(a, c + 5, '2x', 20), 'twice'), (lambda a, c: p.loose(a + 16, c - 1, 13), 'loose'), (lambda a, c: (p.circle(a + 7, c - 2, 6, '#ffffff', lw=.5), p.text(a + 7, c + .8, '16', 8, align='c')), 'length'), (lambda a, c: (p.rect(a + 1, c - 8, 12, 12, '#ffffff', lw=.5), p.text(a + 7, c + .8, 'L', 8, align='c')), 'side'), (lambda a, c: (p.rect(a, c - 14, 32, 22, '#ffffff', lw=.75), p.poly([(a + 6, c + 1), (a + 16, c - 9), (a + 26, c - 5), (a + 16, c + 4)], '#d9d9d9', '#a5a5a5', .6)), 'preview'), (lambda a, c: p.verdict(a + 4, c - 14, True, 20), 'sheet'), (lambda a, c: (p.line([(a, c - 3), (a + 34, c - 3)], self.t['bar'], 5), p.line([(a, c - 3), (a + 16, c - 3)], self.t['bar_done'], 5), p.circle(a + 17, c - 3, 5.5, self.t['bar_done'], None)), 'bar'), *more):
                    if not used[w]: continue
                    a, c = M + 8 + 186 * (n % 4), y + 46 * (n // 4); f(a, c); p.text(a + 42, c + 3, W[w].rstrip(':') if w.startswith('sign_') else W[w], 9); n += 1
                y += 46 * ((n + 3) // 4) - 32
        p.footer()

    def table(self, z, done=None):
        """A page (or more) with rows: what to print, to cut, to connect, what to do if something fails."""
        b, p = self.b, self.p; n = len(z['columns']); z = dict(z, title=z.get('title', '')); keep = p.silent
        if keep:      # wordless and already looked at as a whole: only the wording of limits changes
            f = lambda c: b.say(c) if isinstance(c, str) else dict(c, text=b.say(c['text'])) if c.get('text') else c; z = dict(z, title=b.say(z['title']), columns=[*map(f, z['columns'])], rows=[[*map(f, q)] for q in z['rows']]); p.silent = False
        n = len(z['columns']); u = np.array(z.get('widths', [1] * n), float); W = u / u.sum() * (PW - 2 * M); X = M + np.r_[0, np.cumsum(W)]; size = 10; lh = 13; first = True; y = 1e9
        def cells(q):
            out = []; h = 0
            for c, w in zip(q, W):
                if isinstance(c, dict) and 'part' in c:
                    g = b.parts[c['part']]; it = [(g.geo, R.pose(rot=c['rot']) if 'rot' in c else g.rot, g.color)]; v = tuple(c.get('view', g.view)); e = R.extent(it, v); sc = min((w - 14) / (e[2] - e[0]), 58 / (e[3] - e[1]), 3.); txt = p.wrap(c['text'], 'L', size, w - 10) if c.get('text') else []; k = (e[3] - e[1]) * sc
                    out.append((it, v, e, sc, k, txt)); h = max(h, k + 6 + lh * len(txt))
                else:
                    a = 18 if isinstance(c, dict) else 0; txt = p.wrap(c['text'] if a and c.get('text') else '' if a else c, 'L', size, w - 10 - a); out.append((c['color'] if a else None, txt)); h = max(h, lh * len(txt))
            return out, h + 10
        title = min(22, 22 * (PW - 2 * M) / max(p.width(z['title'], 'L', 22), 1)); note = p.wrap(z['note'], 'L', 10, PW - 2 * M) if z.get('note') else []
        if title < 12: b.errors.append(f'table {short(z["title"])}: the title is too long for one line')
        if len(note) > 12: b.errors.append(f'table {short(z["title"])}: its "note" has {len(note)} lines, at most 12: put the rest into rows'); note = note[:12]
        head = lambda: p.text(M, 38, z['title'], title) and 50 if z['title'] else 14      # where the table begins
        for q in z['rows']:
            C, h = cells(q)
            if h > FOOT - 110: b.errors.append(f'table {z["title"]!r}: a row is too tall for a page: shorten it'); h = FOOT - 110
            if y + h > FOOT:
                if not first: p.footer(done)
                p.page(); y = head()
                if first and note:
                    for l in note: p.text(M, y + 10, l, 10); y += 13
                    y += 6
                    if y + 20 + h > FOOT: p.footer(done); p.page(); y = head()      # a very tall first row
                for x, w, c in zip(X, W, z['columns']):
                    if p.width(c, 'B', size) > w - 8: b.warnings.append(f'table {z["title"]!r}: the heading {c!r} is wider than its column: give "widths"')
                    p.text(x + 5, y + 14, c, size, font='B')
                y += 20; p.line([(M, y), (PW - M, y)], lw=1.2); first = False
            p.rect(M, y, PW - 2 * M, h, '#ffffff', None); p.line([(M, y + h), (PW - M, y + h)], '#a9a3a0', .5)
            for x, w, c in zip(X, W, C):
                if len(c) == 6: it, v, e, sc, k, txt = c; self.put(it, v, sc, e, x + 5, y + 5); t0 = y + k + 6
                else:
                    if c[0]: p.rect(x + 5, y + 6, 13, 10, c[0], lw=.5); x += 18
                    txt = c[1]; t0 = y
                for i, l in enumerate(txt): p.text(x + 5, t0 + 15 + lh * i, l, size)
            y += h
        p.footer(done); p.silent = keep

    def opener(self, s, done):
        """Start of a section: its number, what it will become, and the parts to lay out."""
        b, p = self.b, self.p; S = b.steps; i = S.index(s); j = next((k for k in range(i + 1, len(S)) if S[k].section), len(S)); c = Counter(); q = s.section; title = str(q['title'])
        for x in S[i:j]:
            for k, n in x.parts.items(): c[k] += n * x.total
        p.page(); p.circle(150, 178, 118, '#eeedeb', self.t['bar_done'], 1.5); z = min(110, 110 * 200 / p.width(title, 'B', 110)); p.text(150, 178 + .35 * z, title, z, font='B', align='c')
        if q.get('name') and not b.quiet: p.text(150, 324, q['name'], min(14, 14 * 270 / max(p.width(q['name'], 'L', 14), 1)), align='c')
        low = 350
        L = p.wrap(str(q['text']), 'L', 10, 240) if q.get('text') and not b.quiet else []
        if len(L) > 5: b.errors.append(f'section {title}: its "text" is too long: at most five lines')
        for z in L[:5]: p.text(150, low - 6, z, 10, align='c'); low += 14
        end = [x for x in S[i:j] if x.model == b.main]
        if end: xs = end[-1].prior + [y for z in end[-1].puts for y in b.expand(z, z.M)]; self.whole(xs, end[-1].view, 30, low, 240, FOOT - 15 - low)
        parts = OrderedDict((k, c[k]) for k in b.parts if c[k]); big = 2.6
        while True:
            rows = self.rows(parts, 420, big); h = sum(max(z[4] for z in r) + 25 for r in rows)
            if h < FOOT - 40 or big < .4: break
            big *= .88
        if h > FOOT - M: b.errors.append(f'section {title}: its parts do not fit on the opener page: make two sections of it')
        p.rect(300, M, PW - 300 - M, FOOT - M, '#ffffff', self.t['bar_done'], 1.5, 18); self.tiles(rows, 306, M + 12 + max(0, (FOOT - 40 - h) / 2)); p.footer(done)

    def sheet(self, s, done):
        """A page to compare with: what is built so far, straight on, with frames around what must line up and arrows for what must move."""
        b, p, t = self.b, self.p, self.t; d = s.q['sheet']
        if not b.compared(s): return      # an error says so
        if b.quiet:
            told = d.get('note') or d.get('fail'); d = {k: z for k, z in d.items() if k not in ('note', 'fail')}
            if d.get('tags'): d['tags'] = [dict(z, text=b.say(z['text'])) for z in d['tags']]
        it, v, e, sc = b.sheet_view(s); p.page(); p.verdict(M, M, True, 26); real = d.get('real'); L = p.wrap(str(d.get('note') or b.words['lay' if real else 'compare']), 'L', 13, PW - 2 * M - (300 if real else 90))
        if len(L) > 2 and not b.quiet: b.errors.append(f'{s.where}: the "note" of the "sheet" is longer than two lines')
        if b.quiet:      # tick: go on. Cross, arrow, number: back to that step
            L = []; a = M + 38
            if 'back' in d: p.verdict(a + 10, M, False, 26); p.arrow((a + 42, M + 13), (a + 72, M + 13), '#000000', 1.6); p.text(a + 78, M + 22, str(d['back']), 26); a += 88 + p.width(str(d['back']), 'L', 26)
            if told: p.book(a + 8, M)
        for i, z in enumerate(L[:2]): p.text(M + 38, M + (18 if len(L) == 1 else 10) + 16 * i, z, 13)
        if turned(v, s.view): p.turn(PW - M - 30, M - 3, 30)
        if real:      # a bar of 50 mm shows whether the printer kept the size
            a, c = PW - M - 40 - 50 * REAL, M + 10; p.text(a - 10, c + 6, '1:1', 18, align='r'); p.line([(a, c), (a + 50 * REAL, c)], '#000000', 1.2); [p.line([(q, c - 5), (q, c + 5)], '#000000', 1.2) for q in (a, a + 50 * REAL)]; p.text(a + 25 * REAL, c + 15, '50 mm', 10, align='c')
        if d.get('fail'):
            F = p.wrap(b.words['fail'] + ' ' + d['fail'], 'L', 11, PW - 2 * M - 46)
            if len(F) > 2: b.errors.append(f'{s.where}: "fail" of the "sheet" is longer than two lines: put it into a "table"')
            for i, z in enumerate(F[:2]): p.text(M + 38, FOOT + 1 - 13 * (len(F[:2]) - 1 - i), z, 11, t['red'])
        if real: sc *= min(1, *(np.array([PW - 2 * M, FOOT - 56 - (32 if d.get('fail') else 0)]) / ((e[2:] - e[:2]) * sc)))      # too large for the page: an error says so, the picture only has to be possible
        w, h = (e[2:] - e[:2]) * sc; x, y = (PW - w) / 2, 52 + (FOOT - 56 - (32 if d.get('fail') else 0) - h) / 2; p.rect(x, y, w, h, '#ffffff', None); im = R.picture(it, v, sc, e, t['dpi']); p.image(im.crop((R.PAD, R.PAD, im.width - R.PAD, im.height - R.PAD)), x, y); p.rect(x, y, w, h, None, t['red'], 3); p.frames(d.get('frames', []), v, e, sc, x, y, 2.2)
        for q, u in b.sheet_arrows(s, v, e, sc): p.fat(u + (x, y), q.get('both'))
        for z in d.get('tags', []): q = R.basis(v)[:2] @ np.array(z['at'], float); tw = max(p.width(z['text'], 'B', 10) + 8, 16); a, c = x + (q[0] - e[0]) * sc, y + (e[3] - q[1]) * sc; a = min(max(a, x + tw / 2 + 4), x + w - tw / 2 - 4); p.rect(a - tw / 2, c - 8, tw, 16, '#ffffff', lw=.8, r=3); p.text(a, c + 3.6, z['text'], 10, font='B', align='c')
        T = []; u = R.extent(it, v); u = np.array([x + (u[0] - e[0]) * sc, y + (e[3] - u[3]) * sc, x + (u[2] - e[0]) * sc, y + (e[3] - u[1]) * sc])
        for z in d.get('tags', []):
            q = R.basis(v)[:2] @ np.array(z['at'], float); tw = max(p.width(z['text'], 'B', 10) + 8, 16); a, c = min(max(x + (q[0] - e[0]) * sc, x + tw / 2 + 4), x + w - tw / 2 - 4), y + (e[3] - q[1]) * sc; o = max(0, min(u[2], a + tw / 2) - max(u[0], a - tw / 2)) * max(0, min(u[3], c + 8) - max(u[1], c - 8)) / max((u[2] - u[0]) * (u[3] - u[1]), 1)
            if tw > w - 8: b.errors.append(f'{s.where}, "sheet": the tag "{z["text"]}" is wider than its picture: a shorter text')
            elif o > .3: b.warnings.append(f'{s.where}, "sheet": the tag "{z["text"]}" covers {o:.0%} of the unit: a shorter text, or an "at" beside the part')
            T.append((a - tw / 2, c - 8, tw, 16))
        N = p.dims(d.get('dims', []), v, e, sc, x, y, 11, f'{s.where}, "sheet"', T); self.hides(f'{s.where}, "sheet"', [*[(f'the tag "{z["text"]}"', q) for z, q in zip(d.get('tags', []), T)], *[(f'the text "{z["text"]}"', q) for z, q in zip(d.get('dims', []), N)]], len(T), d.get('frames', []), v, e, sc, x, y, [(u + (x, y), q.get('both')) for q, u in b.sheet_arrows(s, v, e, sc)]); s.sheet = p.n; p.footer(done)

    def hides(self, where, texts, tags, frames, v, box, sc, x, y, arrows=()):
        """White texts are opaque: none may lie on another tag, on what a frame shows, or on a thick arrow. arrows: [(points, has it two heads?)]; texts: [(name, rectangle)], the first `tags` of them name tags."""
        E, W = self.b.errors.append, self.b.warnings.append; B = R.basis(v)[:2]; cut = lambda a, b: max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])); area = lambda q: max(q[2] * q[3], 1e-6)
        for i, (n, q) in enumerate(texts[:tags]):
            for m, o in texts[:i]:
                c = cut(q, o) / min(area(q), area(o))
                if c > .05: (E if c > .25 else W)(f'{where}: {n} lies on {m}: move the "at" of one of them aside')
        for i, z in enumerate(frames, 1):
            c, h = B @ np.array(z['at'], float), np.array(z['size'], float) / 2; f = (x + (c[0] - h[0] - box[0]) * sc, y + (box[3] - c[1] - h[1]) * sc, 2 * h[0] * sc, 2 * h[1] * sc); im = np.zeros((40, 40), bool)
            for _, q in texts: u = [int(np.clip((q[0] - f[0]) / f[2] * 40, 0, 40)), int(np.clip((q[1] - f[1]) / f[3] * 40, 0, 40)), int(np.ceil(np.clip((q[0] + q[2] - f[0]) / f[2] * 40, 0, 40))), int(np.ceil(np.clip((q[1] + q[3] - f[1]) / f[3] * 40, 0, 40)))]; im[u[1]:u[3], u[0]:u[2]] = True
            if im.mean() > .15: (E if im.mean() > .4 else W)(f'{where}: texts cover {im.mean():.0%} of frame {i}: move the "at" of the tag, or the dimension with "shift", beside it')
        for a, both in arrows:
            l = length(a); h = min(11, (.35 if both else .5) * l); s = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]; on = lambda at: np.stack([np.interp(at, s, a[:, 0]), np.interp(at, s, a[:, 1])], 1)
            for tip in [on(np.linspace(l - h, l, 12))] + ([on(np.linspace(0, h, 12))] if both else []):      # the head alone says which way: it must stay free
                c = np.mean([any(q[0] <= u <= q[0] + q[2] and q[1] <= w <= q[1] + q[3] for _, q in texts) for u, w in tip])
                if c > .15: (E if c > .4 else W)(f'{where}: a text covers {c:.0%} of the head of a thick arrow, so the direction is lost: move the text ("shift", or the "at" of the tag) or the arrow aside')
            P = np.concatenate([np.linspace(u, w, 30) for u, w in zip(a, a[1:])]); c = np.mean([any(q[0] <= u <= q[0] + q[2] and q[1] <= w <= q[1] + q[3] for _, q in texts) for u, w in P])
            if c > .15: (E if c > .4 else W)(f'{where}: a text covers {c:.0%} of a thick arrow: move the text ("shift", or the "at" of the tag) or the arrow aside')

    def end(self):
        b, p = self.b, self.p; p.page(); self.whole(b.items(b.main), tuple(b.q.get('final_view', b.models[b.main].get('view', R.VIEW))), 40, 30, PW - 80, PH - 80); p.footer(1.)
        total = b.total(); keys = sorted(total, key=lambda k: (b.parts[k].color, max(b.parts[k].geo.size)))
        def spread(big):
            """Columns from top to bottom: [(page, x, y, part id, scale, width, height)]."""
            out = []; n, x, y, wide = 0, M, 56, 0
            for k in keys:
                q = b.parts[k]; s, w, h = self.tile(q, big); ref = str(q.q.get('ref', '')); tw = max(w + self.beside(q) + 2, p.width(q.name, 'L', 7), p.width(ref, 'L', 7), 30); need = h + (36 if ref else 28)
                if y + need > PH - 34 and y > 56: y = 56; x += wide + 18; wide = 0
                if x + tw > PW - M and x > M: n, x, y, wide = n + 1, M, 56, 0
                out.append((n, x, y, k, s, w, h)); wide = max(wide, tw); y += need
            return out
        if not keys: return      # nothing to look for: only things that belong to another part
        big = 2.2; tiles = spread(big)
        while tiles[-1][0] and big > .8: big *= .9; tiles = spread(big)
        now = -1
        for n, x, y, k, s, w, h in tiles:
            if n != now:
                if n: p.footer()
                now = n; p.page(); b.quiet or p.text(M, 36, b.words['parts'], 26)
            q = b.parts[k]; im, _, _ = self.icon(q, s); d = R.PAD * 72 / 220; p.image(im, x - d, y - d, 220); p.text(x, y + h + 10, f'{total[k]}x', 8, font='B'); p.text(x, y + h + 18, q.name, 7)
            if q.label: p.badge(x + w + self.beside(q) / 2, y + 5, q)
            if 'ref' in q.q: p.text(x, y + h + 26, str(q.q['ref']), 7)
        p.footer()

    def spoken(self):
        """Wordless booklet, last pages: what no picture says, with the number of its step."""
        b, p = self.b, self.p; y = 1e9
        for n, T in sorted(b.told.items()):
            L = [l for z in T for l in p.wrap(z, 'L', 11, PW - 2 * M - 60)]
            while L:
                if y + 24 > FOOT:
                    if y < 1e9: p.footer()
                    p.page(); p.book(M, M - 4, 32); y = 56
                k = max(1, int((FOOT - y - 8) // 14)); now, L = L[:k], L[k:]; p.text(M + 44, y + 13, str(n), 14, font='B', align='r')
                for i, l in enumerate(now): p.text(M + 60, y + 12 + 14 * i, l, 11)
                y += 14 * len(now) + 8; p.line([(M, y - 2), (PW - M, y - 2)], '#a9a3a0', .5)
        if y < 1e9: p.footer()
        for n, z in b.late: b.steps[n - 1].table_page = p.n + 1; self.table(dict(z, title=f'{n}: {z.get("title", "")}'.rstrip(' :')))

    def run(self):
        b, p = self.b, self.p; n = len(b.steps); pages = self.pack(); where = {}; only = self.only
        if not only:
            self.cover(); self.before()
            for z in b.tables:
                if z.get('place', 'front') == 'front': self.table(z)
        for g in pages:
            if only and not any(only[0] <= s.n <= only[1] for s in g): continue
            done = (g[-1].n - (0 if g[-1].n == n else .5)) / n
            p.silent = b.quiet; late = [z for _, z in b.late]      # tables that go to the last pages
            if g[0].section and not only: self.opener(g[0], (g[0].n - 1) / n)
            for x in g:
                if x.q.get('table') and not any(x.q['table'] is z for z in late): x.table_page = p.n + 1; self.table(x.q['table'], (g[0].n - 1) / n)
            p.page(); C = self.cells(4 if len(g) == 3 else len(g))
            if len(g) > 1: x = C[-1][0] - 14; p.line([(x, M), (x, FOOT)], lw=.75)
            for i, (s, c) in enumerate(zip(g, C)):
                s.ruled_before = {k for x in g[:i] for k in getattr(x, 'ruled', ())}; self.step(s, c); where[s.n] = p.n
            p.footer(done)
            if g[-1].q.get('sheet'): self.sheet(g[-1], done)
            p.silent = False
        if not only:
            self.end(); self.spoken()
            for z in b.tables:
                if z.get('place') == 'back': self.table(z)
        if p.lost: b.errors.append(f'these letters cannot be written: {" ".join(sorted(p.lost))}. Give "theme" a "font" and "font_bold" that have them; Arabic, Hebrew and Indian scripts are not possible')
        p.c.save(); return where


def same_file(a, b):
    """Two names of one file, also through a link."""
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b)) or os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b)


def pictures(pdf, folder, kind, inputs=()):
    """Every page as a picture: p001.jpg, or part001.jpg for a trial run. Pictures of an earlier run are removed first, so that old and new pages never lie together.
    made.json lists them with their checksums: a picture that is not listed, or has been changed since, is not touched."""
    import hashlib, pypdfium2
    os.makedirs(folder, exist_ok=True); note = os.path.join(folder, 'made.json'); name = kind or 'p'; mark = 'pictures made by booklet.py'; inside = lambda f: os.path.join(folder, f); stop = 'Nothing was overwritten and no page picture written: give "--pages" another folder'
    if any(same_file(note, f) for f in inputs): raise Plan(f'{note} is an input of this booklet, but the list of the page pictures would get this name. {stop}')
    try: made = json.load(open(note, encoding='utf-8')) if os.path.exists(note) else {mark: {}}
    except (OSError, ValueError): made = None
    if not isinstance(made, dict) or set(made) != {mark} or not isinstance(made[mark], dict): raise Plan(f'{note} comes from another program or from an older version of this one. {stop}, or remove the old pages first')
    made = made[mark]; now = lambda f: hashlib.sha256(open(inside(f), 'rb').read()).hexdigest() if os.path.isfile(inside(f)) else 'no file'; d = pypdfium2.PdfDocument(pdf); names = [f'{name}{i + 1:03d}.jpg' for i in range(len(d))]; old = [f for f in made if re.fullmatch(name + r'\d{3,}\.jpg', f)]
    clash = [f for f in dict.fromkeys(names + old) if os.path.lexists(inside(f)) and (made.get(f) != now(f) or any(same_file(inside(f), x) for x in inputs))]
    if clash: d.close(); raise Plan(f'{folder} already holds {", ".join(clash[:3])}, which this tool has not made there or which has been changed since. {stop}')
    for f in old:
        if os.path.lexists(inside(f)): os.remove(inside(f))
        del made[f]
    for i, f in enumerate(names): d[i].render(scale=1200 / PW).to_pil().convert('RGB').save(inside(f), quality=88); made[f] = now(f)
    d.close(); json.dump({mark: made}, open(note, 'w', encoding='utf-8'), indent=1); return [f for f in sorted(os.listdir(folder)) if re.fullmatch(name + r'\d{3,}\.jpg', f) and f not in names]


def main():
    for f in (sys.stdout, sys.stderr): f.reconfigure(encoding='utf-8')
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('plan'); a.add_argument('--check', action='store_true'); a.add_argument('--steps'); a.add_argument('--pages'); o = a.parse_args(); t = time.time()
    try: b = Book(o.plan)
    except (Plan, OSError, ValueError, LookupError) as e: sys.exit(f'plan: {type(e).__name__ if not isinstance(e, Plan) else ""} {e}')
    b.check(); out = os.path.join(b.base, b.q.get('out', 'booklet.pdf')); where = {}; only = None; kind = 'check' if o.check else ''
    if o.steps:
        q = re.fullmatch(r'(\d+)(?:-(\d+))?', o.steps); only = (int(q[1]), int(q[2] or q[1])) if q else (1, 0)
        if not 1 <= only[0] <= only[1] or only[0] > len(b.steps): sys.exit(f'--steps {o.steps}: give a step or a range within 1-{len(b.steps)}')
        if not o.check: out = re.sub(r'(?i)\.pdf$', '', out) + '.part.pdf'; kind = 'part'
    report = os.path.join(b.base, f'report.{kind}.json' if kind else 'report.json'); mine = [o.plan] + [os.path.join(b.base, x[k]) for p in b.q['parts'].values() for x in [p, *(p.get('paint') or [])] if isinstance(x, dict) for k in ('mesh',) if isinstance(x.get(k), str)] + [os.path.join(b.base, b.t[k]) for k in ('font', 'font_bold')]
    if not re.search(r'(?i)\.pdf$', b.q.get('out', 'booklet.pdf')): sys.exit(f'plan: "out" is the name of the booklet and must end in .pdf, not {b.q["out"]!r}')
    for f in [report] + ([] if o.check else [out]):
        if any(same_file(f, x) for x in mine): sys.exit(f'plan: {f} is an input of this booklet and would be overwritten: give the plan another name, or "out" another file')
    if not o.check and same_file(out, report): sys.exit(f'plan: "out" is the file of the report: {out}')
    if not o.check:
        where = Layout(b, out, only).run(); alien = []
        try: alien = pictures(out, o.pages, kind, mine + [out, report]) if o.pages else []
        except Plan as e: b.errors.append(str(e))
        if alien: b.warnings.append(f'{o.pages} also holds page pictures of unknown origin: {", ".join(alien[:5])}. Do not give them to the reader')
    at = lambda T: {'at': [round(float(v), 3) for v in T[:3, 3]], **({} if np.allclose(T[:3, :3], np.eye(3), atol=1e-6) else {'turned': [[round(float(v), 4) + 0. for v in r] for r in T[:3, :3]]})}
    def change(z, p, old, i, T): return dict({'id': z['id'], 'part' if p.part else 'model': old[2] or p.model}, **({'away': True} if z.get('away') else {'from': at(old[3]), 'to': at(T)} if not np.array_equal(old[3], T) else {}), **({'as': i} if i != old[2] else {}), **({'unseen': True} if z.get('unseen') else {}))
    def item(p): return dict({'part' if p.part else 'model': p.part or p.model, **({'id': p.id} if p.id is not None else {}), **at(p.M), 'comes': b.side(p.off)}, **({'again': True} if p.again else {}), **({'unseen': True} if p.unseen else {}), **({'with': p.carried} if p.carried is not None else {}), **({'label': b.parts[p.part].label} if p.part and p.named() and b.parts[p.part].label else {}))
    rep = dict(steps=[dict(n=s.n, page=where.get(s.n), model=s.model, step=s.i + 1, make=s.total, per_parent=s.times, parts=s.parts, adds=[item(p) for p in s.puts], **({'poses': [change(*z) for z in b.moved[s.model, s.i]]} if (s.model, s.i) in b.moved else {}), boxes={m: dict(times=s.subs[m], stages=[[item(p) for p in z.puts] for z in b.inner[m]]) for m in s.boxes}, turn=bool(s.turn), view=s.view, **{k: s.q[k] for k in ('note', 'tools', 'signs', 'table', 'check', 'sheet', 'wrong', 'slide') if s.q.get(k)}, **({'table_page': s.table_page} if getattr(s, 'table_page', None) else {}), **({'sheet_page': s.sheet} if getattr(s, 'sheet', None) else {}), **({'in_frames': s.inside} if getattr(s, 'inside', None) else {}), **({'real_size': s.ruled} if getattr(s, 'ruled', None) else {})) for s in b.steps], parts=b.total(), **({'words_at_the_end': {**{n: T for n, T in b.told.items()}, **{f'{n} table': z.get('title', '') for n, z in b.late}}} if b.quiet else {}), errors=b.errors, warnings=b.warnings)
    json.dump(rep, open(report, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)      # a trial run leaves the report of the whole booklet alone
    for k in ('errors', 'warnings'):
        rep[k] = list(OrderedDict.fromkeys(rep[k]))
        for m in rep[k]: print(k[:-1].upper(), m)
    if b.quiet: k = len(set(b.told) | {n for n, _ in b.late}); print(f'wordless: {len(b.steps) - k} of {len(b.steps)} steps need no words' + (f', {k} have words on the last pages' if k else ''))
    print(f'{len(b.steps)} steps, {sum(rep["parts"].values())} parts, {len(b.errors)} errors, {len(b.warnings)} warnings, {time.time() - t:.0f} s' + ('' if o.check else f', {out}')); sys.exit(bool(b.errors))


if __name__ == '__main__': main()
