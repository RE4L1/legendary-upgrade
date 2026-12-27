"""Estimate the light of the DS4 sheet's shoulder buttons: bevelled shapes lit by a round light of some direction and
size, fitted to R2, L1 and R1 together (luminance of opaque edge pixels)."""
import sys, json
import numpy as np
from PIL import Image
S = sys.argv[1]
sheet = np.array(Image.open(S + '/ps4buttons.png').convert('RGBA')).astype(np.float64)

def blur(a, r):
    k = np.exp(-0.5 * (np.arange(-6, 7) / r) ** 2); k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 6, mode='edge'), k, 'valid'), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, 6, mode='edge'), k, 'valid'), 1, a)

def geometry(alpha):
    """inner distance to the edge (px, sub-pixel from coverage) and the outward edge direction (x right, y up)"""
    al = alpha / 255.0; inside = al >= 0.5; pad = np.pad(inside, 1)
    bd = inside & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    by, bx = np.where(bd); yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]; d2 = np.full(alpha.shape, 1e9)
    for i in range(0, len(by), 256):
        d2 = np.minimum(d2, ((yy[..., None] - by[i:i+256]) ** 2 + (xx[..., None] - bx[i:i+256]) ** 2).min(-1))
    dist = np.where(inside, np.sqrt(d2) + 0.5, -np.sqrt(d2) + 0.5)
    e = (al > 0) & (al < 1); dist[e] = al[e] - 0.5
    g = blur(al, 2.0); gy, gx = np.gradient(g); n = np.hypot(gx, gy) + 1e-9
    return dist, -gx / n, gy / n                                    # outward: against the coverage gradient; y up

# fixed sample directions inside a unit disc (golden spiral): the round light's area
NS = 32; k = np.arange(NS) + 0.5; DR = np.sqrt(k / NS); DT = k * np.pi * (3 - np.sqrt(5))
DISC = np.stack([DR * np.cos(DT), DR * np.sin(DT)], 1)

def shade(par, d, ex, ey):
    A, B, P, az, el, rad, amb, kd = par
    t = np.clip((B - d) / B, 0, 1); s = A * t ** P                    # bevel slope: steep at the edge, flat inside
    nx, ny, nz = s * ex, s * ey, np.ones_like(s); nn = np.sqrt(nx * nx + ny * ny + 1); nx, ny, nz = nx / nn, ny / nn, nz / nn
    az, el = np.radians(az), np.radians(el); L0 = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    u = np.cross(L0, [0, 0, 1.0]); u = u / (np.linalg.norm(u) + 1e-12) if np.linalg.norm(u) > 1e-6 else np.array([1.0, 0, 0]); v = np.cross(L0, u)
    tr = np.tan(np.radians(rad)); acc = 0
    for a, b in DISC:                                               # average over the light's disc
        L = L0 + tr * (a * u + b * v); L = L / np.linalg.norm(L)
        acc = acc + np.maximum(0, nx * L[0] + ny * L[1] + nz * L[2])
    return amb + kd * acc / NS

TILES = {'R2': (341, 341, 512, 512), 'L1': (341, 200, 512, 310), 'R1': (341, 30, 512, 140)}
data = {}
for nm, (x0, y0, x1, y1) in TILES.items():
    r = sheet[y0:y1, x0:x1]; d, ex, ey = geometry(r[..., 3]); lum = r[..., :3].mean(-1)
    m = (r[..., 3] > 250) & (d < 12)                                # opaque edge band (letters are further in)
    data[nm] = (d[m], ex[m], ey[m], lum[m], (d, ex, ey, r))
D = np.concatenate([v[0] for v in data.values()]); EX = np.concatenate([v[1] for v in data.values()])
EY = np.concatenate([v[2] for v in data.values()]); Y = np.concatenate([v[3] for v in data.values()])
body = np.median(np.concatenate([v[4][3][(v[4][0] > 20) & (v[4][3][..., 3] > 250)][:, :3].mean(-1) for v in data.values()]))

def loss(p):
    if not (0.1 < p[0] < 20 and 2 < p[1] < 30 and 0.2 < p[2] < 4 and 0 < p[4] < 89 and 0 <= p[5] < 60): return 1e9
    return np.mean((shade(p, D, EX, EY) - Y) ** 2)

def nelder_mead(f, x0, step, iters=1500):
    n = len(x0); pts = [np.array(x0, float)] + [np.array(x0, float) + np.eye(n)[i] * step[i] for i in range(n)]
    vals = [f(p) for p in pts]
    for _ in range(iters):
        o = np.argsort(vals); pts = [pts[i] for i in o]; vals = [vals[i] for i in o]
        c = np.mean(pts[:-1], 0); xr = c + (c - pts[-1]); fr = f(xr)
        if fr < vals[0]:
            xe = c + 2 * (c - pts[-1]); fe = f(xe); pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]: pts[-1], vals[-1] = xr, fr
        else:
            xc = c + 0.5 * (pts[-1] - c); fc = f(xc)
            if fc < vals[-1]: pts[-1], vals[-1] = xc, fc
            else:
                pts = [pts[0]] + [pts[0] + 0.5 * (p - pts[0]) for p in pts[1:]]; vals = [vals[0]] + [f(p) for p in pts[1:]]
    i = int(np.argmin(vals)); return pts[i], vals[i]

rng = np.random.default_rng(1); best = None
for trial in range(40):                                             # random starts, then refine the best few
    x0 = [rng.uniform(1, 8), rng.uniform(5, 18), rng.uniform(0.5, 2.5), rng.uniform(-180, 180), rng.uniform(15, 75),
          rng.uniform(2, 35), body * rng.uniform(0.3, 1.0), rng.uniform(20, 200)]
    l = loss(x0)
    if best is None or l < best[1]: best = (x0, l)
starts = [best[0]]
for _ in range(6): starts.append([best[0][0], best[0][1], best[0][2], rng.uniform(-180, 180), rng.uniform(15, 75), rng.uniform(2, 35), best[0][6], best[0][7]])
fits = [nelder_mead(loss, x, [1, 3, 0.4, 30, 10, 8, 5, 30]) for x in starts]
p, l = min(fits, key=lambda t: t[1]); p, l = nelder_mead(loss, p, [0.5, 1, 0.2, 5, 5, 4, 2, 10], 2500)
A, B, P, az, el, rad, amb, kd = p
print('light: from %.0f deg (0 = right, 90 = up), %.0f deg above the surface, round, %.0f deg radius (soft size)' % (az % 360, el, rad))
print('bevel: %.1f px wide, slope %.2f at the edge, curve %.2f;  ambient %.1f, light %.1f, flat body %.1f (sheet %.1f)' % (B, A, P, amb, kd, shade(p, np.array([99.0]), np.array([1.0]), np.array([0.0]))[0], body))
for nm, v in data.items():
    e = shade(p, v[0], v[1], v[2]) - v[3]; print('  %s: mean error %.1f, 90th pct %.1f (0-255)' % (nm, np.abs(e).mean(), np.percentile(np.abs(e), 90)))
json.dump({'par': list(map(float, p))}, open(S + '/light.json', 'w'))
