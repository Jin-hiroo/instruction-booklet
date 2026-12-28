"""Prepares an existing booklet (PDF) for reading: every page as a picture, plus what the PDF itself says about each page.

    python study.py booklet.pdf OUT                 -> OUT/pNNN.jpg and OUT/pages.json (texts with font, size, colour, place; filled boxes; pictures)
    python study.py --check OUT readings/*.jsonl    -> are all pages read, once each, and do the step numbers agree with the PDF's own text?

--step-size N: letter size of the step numbers in points (LEGO 42146: 26). Needs pypdfium2 and pillow.
--known 8,12: pages whose difference you have looked at and can explain; every other difference makes the check fail. Coordinates: points, from the top left."""
import argparse, ctypes, glob, json, os, re
from multiprocessing import Pool


def pages(job):
    import pypdfium2 as p, pypdfium2.raw as r
    src, out, nums = job; d = p.PdfDocument(src); res = []; C = lambda: [ctypes.c_uint() for _ in range(4)]
    for i in nums:
        pg = d[i]; W, H = pg.get_size(); pg.render(scale=1200 / W).to_pil().convert('RGB').save(os.path.join(out, f'p{i + 1:03d}.jpg'), quality=88); tp = pg.get_textpage(); runs = []; paths = []; pics = []
        for c in range(tp.count_chars()):
            u = r.FPDFText_GetUnicode(tp, c)
            if u in (0, 10, 13) or 0xD800 <= u < 0xE000: continue
            buf = ctypes.create_string_buffer(200); r.FPDFText_GetFontInfo(tp, c, buf, 200, ctypes.byref(ctypes.c_int())); k = C(); r.FPDFText_GetFillColor(tp, c, *k); m = r.FS_MATRIX(); r.FPDFText_GetMatrix(tp, c, m); fs = round(r.FPDFText_GetFontSize(tp, c) * abs(m.d or m.b), 1)
            x0, y0, x1, y1 = tp.get_charbox(c); box = [round(v, 1) for v in (x0, H - y1, x1, H - y0)]; key = (buf.value.decode('latin1'), fs, tuple(v.value for v in k[:3])); q = runs[-1] if runs else None
            if q and q['key'] == key and abs(q['box'][3] - box[3]) < fs * .5 and -fs < box[0] - q['box'][2] < fs * .6: q['text'] += chr(u); b = q['box']; q['box'] = [min(b[0], box[0]), min(b[1], box[1]), max(b[2], box[2]), max(b[3], box[3])]
            else: runs.append(dict(text=chr(u), key=key, box=box))
        for o in pg.get_objects(max_depth=4):
            try: x0, y0, x1, y1 = o.get_bounds()
            except Exception: continue
            box = [round(v, 1) for v in (x0, H - y1, x1, H - y0)]
            if o.type == 3: pics.append(box)
            elif o.type == 2 and max(x1 - x0, y1 - y0) > 25:
                k = C(); r.FPDFPageObj_GetFillColor(o, *k); s = C(); r.FPDFPageObj_GetStrokeColor(o, *s); w = ctypes.c_float(); r.FPDFPageObj_GetStrokeWidth(o, w); f, t = ctypes.c_int(), ctypes.c_int(); r.FPDFPath_GetDrawMode(o, f, t); paths.append(dict(box=box, fill=[v.value for v in k[:3]] if f.value else None, stroke=[v.value for v in s[:3]] if t.value else None, width=round(w.value, 2)))
        res.append(dict(page=i + 1, size=[round(W, 2), round(H, 2)], text=[dict(text=q['text'], font=q['key'][0], size=q['key'][1], colour=q['key'][2], box=q['box']) for q in runs if q['text'].strip()], boxes=paths, pictures=pics))
    return res


def check(out, files, size, known=()):
    P = {q['page']: q for q in json.load(open(os.path.join(out, 'pages.json'), encoding='utf-8'))}; R = {}; bad = 0
    for f in files:
        for n, l in enumerate(open(f, encoding='utf-8'), 1):
            if not l.strip(): continue
            try:
                q = json.loads(l); p = q['page']
                if type(p) is not int: raise ValueError(f'page {p!r} is no number')
            except (ValueError, KeyError, TypeError) as e: print(f'{f} line {n}: {e}'); bad += 1; continue
            if p not in P: print(f'{f} line {n}: the booklet has no page {p}'); bad += 1; continue
            if not isinstance(q.get('steps', []), list) or any(type(x) is not int for x in q.get('steps', [])) or len(set(q.get('steps', []))) < len(q.get('steps', [])): print(f'page {p}: "steps" must be a list of different whole numbers'); bad += 1; q['steps'] = []
            if p in R: print(f'page {p} was read twice'); bad += 1
            R[p] = q
    miss = sorted(set(P) - set(R)); same = n = 0
    if miss: print('not read:', miss); bad += 1
    for p, q in R.items():
        t = sorted({int(x['text']) for x in P[p]['text'] if abs(x['size'] - size) < .1 and re.fullmatch(r'\s*\d+\s*', x['text'])}); s = sorted(set(q.get('steps', [])))
        if t or s:
            n += 1; same += t == s
            if t != s: print(f'page {p}: the PDF says steps {t}, the reader {s}' + (' (looked at)' if p in known else '')); bad += p not in known
    for p, q in R.items():      # the numbers of a page rise in the order in which it is read
        z = q.get('steps', [])
        if z != sorted(z): print(f'page {p}: the reader gives the steps in the order {z}' + (' (looked at)' if p in known else '')); bad += p not in known
    print(f'{len(R)} of {len(P)} pages read; step numbers agree on {same} of {n} pages'); return bad


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('--check', action='store_true'); a.add_argument('--step-size', type=float, default=26); a.add_argument('--known', default=''); a.add_argument('paths', nargs='+'); o = a.parse_args()
    if o.check: raise SystemExit(bool(check(o.paths[0], [f for p in o.paths[1:] for f in sorted(glob.glob(p))], o.step_size, {int(x) for x in o.known.split(',') if x})))
    import pypdfium2
    src, out = o.paths; os.makedirs(out, exist_ok=True); n = len(pypdfium2.PdfDocument(src)); k = min(4, n)
    with Pool(k) as pool: res = sorted(sum(pool.map(pages, [(src, out, list(range(j, n, k))) for j in range(k)]), []), key=lambda q: q['page'])
    json.dump(res, open(os.path.join(out, 'pages.json'), 'w', encoding='utf-8')); print(f'{n} pages, {out}')
