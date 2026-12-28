"""Line-art renderer for assembly pictures: flat colours, dark outlines (light ones on dark parts), orthographic camera.
Pure CPU (numba), so it runs on a server without a screen or GPU and gives the same picture every time. Besides the picture
it returns which part owns each pixel; booklet.py uses that to prove that every new part can be seen.

Camera: view = (azimuth, elevation) in degrees. The camera stands at that azimuth around +Z, X = 0, Y = 90; the front of the model
is -Y, so azimuth -124 looks from the front left. World Z is up."""
import os
import numpy as np
from numba import njit
from PIL import Image, ImageColor, ImageDraw, ImageFont

PAD = 4                    # pixels of margin that picture() adds on every side
VIEW = (-124.0, 35.0)      # measured in LEGO 42146: a beam along X climbs 21 degrees to the right, one along -Y falls 41
CREASE = np.cos(np.radians(32))
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'Poppins-Medium.ttf')      # for what is printed on a part


def basis(view):
    a, e = np.radians(view)
    return np.array([[-np.sin(a), np.cos(a), 0], [-np.sin(e) * np.cos(a), -np.sin(e) * np.sin(a), np.cos(e)],
                     [np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]])      # rows: right, up, toward the viewer


@njit(cache=True)
def _corner_normals(F, fn, area, nv, crease):
    n = len(F); count = np.zeros(nv + 1, np.int64)
    for i in range(n):
        for k in range(3): count[F[i, k] + 1] += 1
    start = np.cumsum(count); fill = start.copy(); at = np.zeros(3 * n, np.int64)
    for i in range(n):
        for k in range(3): v = F[i, k]; at[fill[v]] = i; fill[v] += 1
    out = np.zeros((n, 3, 3), np.float32)
    for i in range(n):
        for k in range(3):
            v = F[i, k]; s = np.zeros(3)
            for j in range(start[v], start[v + 1]):
                f = at[j]
                if fn[i, 0] * fn[f, 0] + fn[i, 1] * fn[f, 1] + fn[i, 2] * fn[f, 2] > crease: s += fn[f] * area[f]
            l = np.sqrt((s * s).sum())
            out[i, k] = (s / l if l > 0 else fn[i]).astype(np.float32)
    return out


@njit(cache=True)
def _raster(P, S, owner, W, H, z, ids, shade, top):
    # Where two parts share a surface, the later one shows: a flush screw head stays visible in its plate.
    for t in range(len(P)):
        x0, y0, z0 = P[t, 0]; x1, y1, z1 = P[t, 1]; x2, y2, z2 = P[t, 2]
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(d) < 1e-9: continue
        for y in range(max(0, int(np.ceil(min(y0, y1, y2) - .5))), min(H - 1, int(np.floor(max(y0, y1, y2) - .5))) + 1):
            for x in range(max(0, int(np.ceil(min(x0, x1, x2) - .5))), min(W - 1, int(np.floor(max(x0, x1, x2) - .5))) + 1):
                px, py = x + .5, y + .5
                b = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / d; c = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / d; a = 1 - b - c
                if a < -1e-7 or b < -1e-7 or c < -1e-7: continue
                q = a * z0 + b * z1 + c * z2
                if q > z[y, x] - .02 and q < top: z[y, x] = q; ids[y, x] = owner[t]; shade[y, x] = a * S[t, 0] + b * S[t, 1] + c * S[t, 2]


@njit(cache=True)
def _lines(E, owner, W, H, z, ids, bias, out):
    """Feature edges that are not behind something. The bias keeps an edge that lies on its own surface."""
    for i in range(len(E)):
        x0, y0, z0 = E[i, 0]; x1, y1, z1 = E[i, 1]; n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1; lo = 0.; hi = 1.
        for a, d, m in ((x0, x1 - x0, W), (y0, y1 - y0, H)):      # only the piece inside the picture
            if abs(d) < 1e-9:
                if a < 0 or a >= m: hi = -1.
            else: p = (0 - a) / d; q = (m - a) / d; lo = max(lo, min(p, q)); hi = min(hi, max(p, q))
        if hi < lo: continue
        for k in range(max(0, int(lo * n) - 1), min(n, int(hi * n) + 1) + 1):
            t = k / n; x = int(x0 + (x1 - x0) * t); y = int(y0 + (y1 - y0) * t); q = z0 + (z1 - z0) * t
            if 0 <= x < W and 0 <= y < H and q >= z[y, x] - bias: out[y, x] = owner[i] + 1


@njit(cache=True)
def _outlines(z, ids, lay, thin, jump, line, rim, slim):
    """Pixels where one part ends in front of another (rim) or where one surface of a part ends in front of a farther one (line).
    The near side owns the line. thin: items such as cables that get only a slim outline, or their colour would drown in it. A bend is no jump: it is judged by the change of slope, not by the slope."""
    H, W = z.shape
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            i = ids[y, x]
            if i < 0: continue
            for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                j = ids[y + dy, x + dx]
                if j != i:
                    if j < 0 or z[y, x] >= z[y + dy, x + dx]: (slim if thin[i] else rim)[y, x] = lay[y, x] + 1
                elif not thin[i] and ids[y - dy, x - dx] == i and z[y, x] - z[y + dy, x + dx] > jump and 2 * z[y, x] - z[y + dy, x + dx] - z[y - dy, x - dx] > jump: line[y, x] = lay[y, x] + 1


@njit(cache=True)
def _printed(z, ids, lay, item, layer, mask, o, u, v, tol):
    """Puts the letters of a mask onto the surface they lie on. o: corner of the mask, u and v: one step along its columns and rows (pixels, depth)."""
    H, W = z.shape; h, w = mask.shape; d = u[0] * v[1] - u[1] * v[0]
    if abs(d) < 1e-9: return
    X = np.array([o[0], o[0] + w * u[0], o[0] + h * v[0], o[0] + w * u[0] + h * v[0]]); Y = np.array([o[1], o[1] + w * u[1], o[1] + h * v[1], o[1] + w * u[1] + h * v[1]])
    for y in range(max(0, int(Y.min())), min(H, int(Y.max()) + 1)):
        for x in range(max(0, int(X.min())), min(W, int(X.max()) + 1)):
            if ids[y, x] != item: continue
            p = x + .5 - o[0]; q = y + .5 - o[1]; a = (p * v[1] - q * v[0]) / d; b = (q * u[0] - p * u[1]) / d
            if 0 <= a < w and 0 <= b < h and mask[int(b), int(a)] and abs(o[2] + a * u[2] + b * v[2] - z[y, x]) < tol: lay[y, x] = layer


@njit(cache=True)
def _thicken(mask, r, out):
    H, W = mask.shape; k = int(np.ceil(r))
    for y in range(H):
        for x in range(W):
            m = mask[y, x]
            if m:
                for b in range(-k, k + 1):
                    for a in range(-k, k + 1):
                        if a * a + b * b <= r * r + .1 and 0 <= y + b < H and 0 <= x + a < W: out[y + b, x + a] = m


@njit(cache=True)
def _resolve(lay, shade, drawn, contour, C, ink, ghost, mc, ss):
    """Colour and average ss x ss samples into one pixel, without a full-size colour picture in memory."""
    H, W = lay.shape[0] // ss, lay.shape[1] // ss; out = np.zeros((H, W, 4), np.uint8); n = ss * ss
    for y in range(H):
        for x in range(W):
            r = g = b = 0.; a = 0
            for j in range(y * ss, y * ss + ss):
                for i in range(x * ss, x * ss + ss):
                    if contour[j, i]: r += mc[0]; g += mc[1]; b += mc[2]; a += 1; continue
                    if drawn[j, i]: k = drawn[j, i] - 1; p, q, s = ink[k, 0], ink[k, 1], ink[k, 2]
                    elif lay[j, i] >= 0: k = lay[j, i]; f = shade[j, i]; p, q, s = C[k, 0] * f, C[k, 1] * f, C[k, 2] * f
                    else: continue
                    r += 255 - (255 - p) * (1 - ghost); g += 255 - (255 - q) * (1 - ghost); b += 255 - (255 - s) * (1 - ghost); a += 1
            if a: out[y, x, 0] = int(r / a + .5); out[y, x, 1] = int(g / a + .5); out[y, x, 2] = int(b / a + .5); out[y, x, 3] = int(255 * a / n + .5)
    return out


@njit(cache=True)
def _first_hit(T, o, d, far):
    best = far
    for i in range(len(T)):
        a = T[i, 0]; e1 = T[i, 1] - a; e2 = T[i, 2] - a
        p = np.array([d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]]); det = (e1 * p).sum()
        if abs(det) < 1e-12: continue
        s = o - a; u = (s * p).sum() / det
        if u < 0 or u > 1: continue
        q = np.array([s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]]); v = (d * q).sum() / det
        if v < 0 or u + v > 1: continue
        t = (e2 * q).sum() / det
        if 0 <= t < best: best = t
    return best


class Shape:
    """One part's geometry in its own coordinates: triangles, smooth corner normals and the edges worth drawing."""

    def __init__(self, V, F):
        V = np.asarray(V, float); F = np.asarray(F, np.int64); tol = max(np.ptp(V, axis=0).max(), 1e-9) * 1e-6
        _, first, back = np.unique(np.round(V / tol).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        V = V[first]; F = back.reshape(-1)[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        c = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); l = np.linalg.norm(c, axis=1); ok = l > 0; F, c, l = F[ok], c[ok], l[ok]
        if not len(F): raise ValueError('a part without any surface, or far too thin for its length')
        fn = c / l[:, None]
        self.V, self.F, self.N = V, F, _corner_normals(F, fn, l, len(V), CREASE)
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); f = np.tile(np.arange(len(F)), 3); o = np.lexsort((e[:, 1], e[:, 0])); e, f = e[o], f[o]
        new = np.r_[True, (e[1:] != e[:-1]).any(1)]; s = np.flatnonzero(new); n = np.diff(np.r_[s, len(e)]); two = n == 2
        keep = ~two; keep[two] = (fn[f[s[two]]] * fn[f[s[two] + 1]]).sum(1) < CREASE
        self.E = e[s[keep]]; self.lo, self.hi = V.min(0), V.max(0); self.P = np.zeros(len(self.F), np.int32); self.Q = np.zeros(len(self.E), np.int32); self.extra, self.prints = [], []; self.thin = False; self.T = None

    @property
    def size(self): return self.hi - self.lo

    def changed(self, scale=1., mirror=None):
        """The same part in another size, or the opposite-hand part (mirror: 'x', 'y' or 'z')."""
        V, F = self.V * float(scale), self.F
        if mirror: V[:, 'xyz'.index(mirror)] *= -1; F = F[:, ::-1]
        return Shape(V, F)

    def painted(self, bodies=(), prints=()):
        """The same part in several colours. bodies: [(Shape, colour)], what is added to it in the same coordinates; prints: [(text, middle of the text, direction of reading,
        direction of its upper side, height of the capitals, colour, align)], letters on its surface."""
        s = Shape.__new__(Shape); A = [self] + [b for b, _ in bodies]; n = np.cumsum([0] + [len(b.V) for b in A]); s.V = np.concatenate([b.V for b in A]); s.N = np.concatenate([b.N for b in A])
        s.F, s.E = (np.concatenate([getattr(b, k) + a for b, a in zip(A, n)]) for k in 'FE'); s.P, s.Q = (np.concatenate([np.full(len(getattr(b, k)), i, np.int32) for i, b in enumerate(A)]) for k in 'FE')
        s.lo, s.hi = s.V.min(0), s.V.max(0); s.extra = [c for _, c in bodies]; s.prints = []; s.thin = False; s.T = None
        for text, at, u, v, size, c, align in prints:
            f = ImageFont.truetype(FONT, 96); none = bytes(f.getmask('\uffff')); lack = [c for c in text if not c.isspace() and bytes(f.getmask(c)) == none]
            if lack: raise ValueError(f'"print": the typeface has no letter {lack[0]!r}')
            cap = -f.getbbox('H', anchor='ls')[1]; l, t, r, b = f.getbbox(text, anchor='ls'); im = Image.new('L', (r - l + 2, b - t + 2)); ImageDraw.Draw(im).text((1 - l, 1 - t), text, 255, f, anchor='ls')
            k = size / cap; w = im.width * k; u, v, at = np.array(u, float), np.array(v, float), np.array(at, float)
            s.prints.append((np.asarray(im) > 127, at - u * w * dict(left=0, center=.5, right=1)[align] + v * (size / 2 + (-cap - t + 1) * k), u * k, -v * k, len(s.extra) + 1, size)); s.extra.append(c)
        return s


def _stl(path):
    raw = open(path, 'rb').read(); n = int.from_bytes(raw[80:84], 'little') if len(raw) > 84 else -1
    if len(raw) == 84 + 50 * n:
        V = np.frombuffer(raw, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)['v'].reshape(-1, 3)
    else:
        V = np.array([l.split()[1:4] for l in raw.decode('ascii', 'ignore').splitlines() if l.strip().startswith('vertex')], float)
    if not len(V): raise ValueError(f'{path}: no triangles')
    return V, np.arange(len(V)).reshape(-1, 3)


def load(path):
    """STL is read here; STEP needs cadquery; every other format needs trimesh."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.stl': V, F = _stl(path)
    elif ext in ('.step', '.stp'):
        import cadquery as cq
        v, F = cq.importers.importStep(path).combine().val().tessellate(.08, .25); V = [p.toTuple() for p in v]
    else:
        import trimesh
        m = trimesh.load(path, force='mesh'); V, F = m.vertices, m.faces
    return Shape(np.array(V, float), np.asarray(F))


def _spin(profile, n=40, sides=None):
    """Turns (radius, z) points about Z. sides: a polygon (6 = hexagon, radius = corner) instead of a circle."""
    n = sides or n; t = np.arange(n) * 2 * np.pi / n; p = np.array(profile, float); m = len(p)
    V = np.array([[r * np.cos(a), r * np.sin(a), z] for a in t for r, z in p]); F = []
    for i in range(n):
        for j in range(m):
            k = (j + 1) % m; a, b, c, d = i * m + j, i * m + k, (i + 1) % n * m + k, (i + 1) % n * m + j; F += [(a, d, c), (a, c, b)]
    return V, np.array(F)


def _join(*parts):
    V, F, n = [], [], 0
    for v, f in parts: V.append(v); F.append(f + n); n += len(v)
    return Shape(np.concatenate(V), np.concatenate(F))


def _box(lo, hi):
    return np.array([(i, j, k) for i in (lo[0], hi[0]) for j in (lo[1], hi[1]) for k in (lo[2], hi[2])], float), np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])


def make(q):
    """Stand-ins for bought hardware that has no model. Sizes in mm, after the ISO series; the axis is Z.
    screw: underside of the head at z = 0, shank down (countersunk: top of the head at z = 0; tip point: wood screw). nut, washer, rod, tube, insert, box: stand on z = 0."""
    kind = q['type']; d = float(q.get('d', 0)); L = float(q.get('length', 0))
    if kind == 'screw':
        head = q.get('head', 'socket'); s = d / 2; c = min(.35 * d, L / 4); r_ = .92 * d; shank = [(0, -L), (.02 * d, -L), (s, -L + min(1.3 * d, .5 * L))] if q.get('tip') == 'point' else [(0, -L), (s - c / 2, -L), (s, -L + c)]; h = {'socket': d, 'button': .55 * d, 'hex': .7 * d, 'countersunk': 0}[head]
        cross = _join(*[_box((-a, -b, z - .07 * d), (a, b, z)) for z in [0 if head == 'countersunk' else h] for a, b in ((.48 * d, .1 * d), (.1 * d, .48 * d))]) if q.get('drive') == 'cross' else None      # the head ends a little below the cross, so that both stay within the size that was asked for
        k = {2: 1.5, 2.5: 2, 3: 2.5, 4: 3, 5: 4, 6: 5, 8: 6}.get(d, .8 * d) / np.sqrt(3); deep = .5 * d
        if cross: g = h - .05 * d; rim = [(s, -.5 * d), (.93 * d, g), (0, g)] if head == 'countersunk' else [(s, 0), (r_, 0), (r_ * .95, h * .7), (r_ * .6, g), (0, g)]; return _join(_spin(shank + rim), (cross.V, cross.F))
        if head == 'countersunk': return _join(_spin(shank + [(s, -.5 * d), (.93 * d, 0), (k, 0), (k, -.4 * d), (0, -.4 * d)]))
        r = .92 * d
        if head == 'hex': return _join(_spin(shank + [(s, 0), (0, 0)]), _spin([(0, 0), (1.04 * d, 0), (1.04 * d, h), (0, h)], sides=6))
        top = [(r, 0), (r, h * .92), (r * .95, h)] if head == 'socket' else [(.95 * d, 0), (.85 * d, h * .6), (.5 * d, h)]
        return _join(_spin(shank + [(s, 0)] + top + [(k * 1.02, h), (k * 1.02, h - deep), (0, h - deep)]), _spin([(k * 1.02, h), (k * .98, h), (k * .98, h - deep), (k * 1.02, h - deep)], sides=6))
    if kind == 'nut': w = float(q.get('across', {2: 4, 2.5: 5, 3: 5.5, 4: 7, 5: 8, 6: 10, 8: 13}.get(d, 1.8 * d))) / np.sqrt(3); h = float(q.get('height', .8 * d)); s = d / 2; return _nut(w, s, h)
    if kind == 'washer': o = float(q.get('outer', 2.2 * d)) / 2; h = float(q.get('height', .17 * d)); return _join(_spin([(d / 2 * 1.06, 0), (o, 0), (o, h), (d / 2 * 1.06, h)]))
    if kind == 'tube': i = float(q['inner']) / 2; return _join(_spin([(i, 0), (d / 2, 0), (d / 2, L), (i, L)]))
    if kind == 'insert':      # heat-set insert: two knurled bands and a groove
        o = float(q.get('outer', d + 1.4)) / 2; g = o - .12 * d; i = d / 2; return _join(_spin([(i, 0), (g, 0), (g, .08 * L), (o, .12 * L), (o, .45 * L), (g, .5 * L), (g, .6 * L), (o, .65 * L), (o, L), (i, L)]))
    if kind == 'rod': return _join(_spin([(0, 0), (d / 2, 0), (d / 2, L), (0, L)]))
    if kind == 'box':
        return _join(_box((0, 0, 0), q['size']))
    raise ValueError(f'unknown hardware type {kind!r}')


def _nut(w, s, h, n=36):
    """Hexagon outside (corner radius w), round hole inside (radius s)."""
    t = np.arange(n) * 2 * np.pi / n; R = w * np.cos(np.pi / 6) / np.cos((t % (np.pi / 3)) - np.pi / 6)
    V = np.array([[r[i] * np.cos(t[i]), r[i] * np.sin(t[i]), z] for i in range(n) for r, z in ((R, 0), (R, h), (np.full(n, s), h), (np.full(n, s), 0))]); F = []
    for i in range(n):
        for j in range(4): a, b, c, d = i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) % n * 4 + (j + 1) % 4, (i + 1) % n * 4 + j; F += [(a, d, c), (a, c, b)]
    return Shape(V, np.array(F))


def pose(at=(0, 0, 0), rot=(0, 0, 0)):
    """4 x 4 matrix: turn about X, then Y, then Z (fixed axes, degrees), then move."""
    a, b, c = np.radians(rot); M = np.eye(4)
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); Y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]]); M[:3, :3] = Z @ Y @ X; M[:3, 3] = at; return M


def move(M, V): return V @ M[:3, :3].T + M[:3, 3]


def extent(items, view):
    """(left, bottom, right, top) of the items in the picture plane, in model units."""
    B = basis(view)[:2]; q = [move(M, s.V) @ B.T for s, M, *_ in items]; return np.r_[np.min([p.min(0) for p in q], 0), np.max([p.max(0) for p in q], 0)]


def first_hit(items, origin, direction, far):
    best = far; o, d = np.asarray(origin, float), np.asarray(direction, float)
    for s, M, *_ in items:      # the ray is turned into the part's own coordinates; most parts are out because it misses their bounding box
        p, q = (o - M[:3, 3]) @ M[:3, :3], d @ M[:3, :3]; lo, hi = 0., best + 1e-6
        for i in range(3):
            if abs(q[i]) < 1e-12:
                if not s.lo[i] - 1e-6 <= p[i] <= s.hi[i] + 1e-6: hi = -1.
            else: u, v = (s.lo[i] - 1e-6 - p[i]) / q[i], (s.hi[i] + 1e-6 - p[i]) / q[i]; lo, hi = max(lo, min(u, v)), min(hi, max(u, v))
        if hi < lo: continue
        if s.T is None: s.T = s.V[s.F]
        best = _first_hit(s.T, p, q, best)
    return best


def project(items, view, k, box, pad=0, below=1e30):
    """Depth, owner and brightness of every pixel. k: pixels per model unit. Also returns the feature edges in pixels.
    below: leaves out every surface that is nearer to the viewer than this depth (model units)."""
    z, lay, own, shade, edges = _layers(items, view, k, box, pad, below); return z, own[lay], shade, [e for e, _ in edges]


def _layers(items, view, k, box, pad=0, below=1e30):
    """A layer is one colour of one item. Returns the depth, the layer of every pixel (-1: none), the item of every layer (and -1 at the end), brightness, and [(edges, their layers)]."""
    W, H = int(np.ceil((box[2] - box[0]) * k)) + 2 * pad, int(np.ceil((box[3] - box[1]) * k)) + 2 * pad
    if W * H > 60e6: raise ValueError(f'picture of {W} x {H} samples: lower dpi or scale')
    B = basis(view); z = np.full((H, W), -1e30, np.float32); lay = np.full((H, W), -1, np.int32); shade = np.zeros((H, W), np.float32); edges = []; own = []; L = np.array([-.35, .80, .49]); L /= np.linalg.norm(L)
    for i, (s, M, *_) in enumerate(items):
        q = move(M, s.V) @ B.T; q = np.c_[(q[:, 0] - box[0]) * k + pad, (box[3] - q[:, 1]) * k + pad, q[:, 2] * k]; n = s.N @ (B @ M[:3, :3]).T
        S = (.82 + .18 * np.clip(n @ L, 0, 1) ** .8).astype(np.float32); _raster(q[s.F], S, s.P + np.int32(len(own)), W, H, z, lay, shade, below * k); edges.append((q[s.E], s.Q + np.int32(len(own)))); own += [i] * (1 + len(s.extra))
    return z, lay, np.array(own + [-1], np.int32), shade, edges


def picture(items, view, scale, box, dpi=200, ss=2, line=.5, rim=.75, ghost=0., mark=(), mark_colour='#009948', mark_width=1.5):
    """items: [(Shape, 4x4 matrix, colour)]; scale: points per model unit; box: (left, bottom, right, top) in the picture plane, model units.
    Returns an RGBA picture that is PAD pixels larger than the box on every side (lines are drawn there). `mark`: indexes that get a coloured
    contour. `ghost` 0..1 fades to white."""
    u = dpi / 72 * ss; pad = PAD * ss; k = scale * u; z, lay, own, shade, edges = _layers(items, view, k, box, pad); H, W = z.shape; H -= H % ss; W -= W % ss; z, lay, shade = z[:H, :W], lay[:H, :W], shade[:H, :W]; ids = own[lay]
    fine, outer, slim, drawn, contour = (np.zeros((H, W), np.int16) for _ in range(5)); thin = np.array([s.thin for s, *_ in items] + [False])
    for (e, l), (s, *_) in zip(edges, items):
        if len(e) and not s.thin: _lines(e, l, W, H, z, ids, 2.5 * ss, fine)
    B = basis(view); first = 0
    for i, (s, M, *_) in enumerate(items):
        for mask, o, a, b, l, size in s.prints:
            if size * k < 4.5 * ss or (B[2] @ M[:3, :3] @ np.cross(a, -b)) <= 0: continue      # too small to read, or on the far side
            f = lambda q, t: (lambda c: np.array([(c[0] - t * box[0]) * k + t * pad, (t * box[3] - c[1]) * k + t * pad, c[2] * k]))(B @ (M[:3, :3] @ q + t * M[:3, 3])); _printed(z, ids, lay, i, first + l, mask, f(o, 1), f(a, 0), f(b, 0), .6 * k + 1)
        first += 1 + len(s.extra)
    _outlines(z, ids, lay, thin, 4. * ss, fine, outer, slim); _thicken(slim, .15 * u, drawn); _thicken(fine, line * u / 2, drawn); _thicken(outer, rim * u / 2, drawn)
    C = np.array([ImageColor.getrgb(c)[:3] for it in items for c in (it[2], *it[0].extra)], np.float32); dark = C @ np.array([.299, .587, .114], np.float32) < 75; ink = np.where(dark[:, None], 178, 0).repeat(3, 1).astype(np.float32)
    if len(mark):
        a = np.isin(ids, list(mark)); e = np.zeros((H, W), np.int16); e[1:-1, 1:-1] = a[1:-1, 1:-1] & ~(a[:-2, 1:-1] & a[2:, 1:-1] & a[1:-1, :-2] & a[1:-1, 2:]); _thicken(e, mark_width * u, contour); contour[a] = 0
    return Image.fromarray(_resolve(lay, shade, drawn, contour, C, ink, float(ghost), np.array(ImageColor.getrgb(mark_colour)[:3], np.float32), ss), 'RGBA')


if __name__ == '__main__':      # python render.py part.stl out.png [azimuth elevation colour]: look at one part
    import sys
    s = load(sys.argv[1]); v = tuple(map(float, sys.argv[3:5])) or VIEW; it = [(s, np.eye(4), sys.argv[5] if len(sys.argv) > 5 else '#ffd500')]; b = extent(it, v)
    picture(it, v, 400 / max(b[2] - b[0], b[3] - b[1]), b, dpi=144).save(sys.argv[2]); print('size', s.size.round(2), 'triangles', len(s.F))
