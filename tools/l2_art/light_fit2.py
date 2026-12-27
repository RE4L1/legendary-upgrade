"""Light of the DS4 sheet's shoulder buttons, v2: each button is a smooth raised surface (its outline softly blurred into a
height map, so corners round off naturally), lit by one round light; fitted to R2, L1 and R1 together."""
import sys, json
import numpy as np
from PIL import Image
S = sys.argv[1]
sheet = np.array(Image.open(S + '/ps4buttons.png').convert('RGBA')).astype(np.float64)

def gblur(a, s):
    r = max(1, int(np.ceil(3 * s))); k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum()
    a = np.pad(a, r, mode='constant')
    a = np.apply_along_axis(lambda v: np.convolve(v, k, 'same'), 0, a)
    a = np.apply_along_axis(lambda v: np.convolve(v, k, 'same'), 1, a)
    return a[r:-r, r:-r]

def normals(alpha, sig, gam, A):
    al = alpha / 255.0
    h = np.clip(gblur(al, sig), 0, 1) ** gam                       # height: 0 outside, 1 on the flat face
    gy, gx = np.gradient(h); nx, ny = -A * gx, A * gy               # y up
    nn = np.sqrt(nx * nx + ny * ny + 1); return nx / nn, ny / nn, 1 / nn

NS = 32; k = np.arange(NS) + 0.5; DR = np.sqrt(k / NS); DT = k * np.pi * (3 - np.sqrt(5))
DISC = np.stack([DR * np.cos(DT), DR * np.sin(DT)], 1)

def light(nx, ny, nz, az, el, rad):
    az, el = np.radians(az), np.radians(el); L0 = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    u = np.cross(L0, [0, 0, 1.0]); u /= np.linalg.norm(u); v = np.cross(L0, u); tr = np.tan(np.radians(rad)); acc = 0
    for a, b in DISC:
        L = L0 + tr * (a * u + b * v); L /= np.linalg.norm(L); acc = acc + np.maximum(0, nx * L[0] + ny * L[1] + nz * L[2])
    return acc / NS

def render(par, alpha):
    sig, gam, A, az, el, rad, amb, kd = par
    nx, ny, nz = normals(alpha, sig, gam, A); return amb + kd * light(nx, ny, nz, az, el, rad)

TILES = {'R2': (331, 331, 512, 512), 'L1': (331, 195, 512, 315), 'R1': (331, 25, 512, 145)}
data = {}
for nm, (x0, y0, x1, y1) in TILES.items():
    r = sheet[y0:y1, x0:x1]; lum = r[..., :3].mean(-1); op = r[..., 3] > 250
    inner = gblur((r[..., 3] > 127).astype(float), 1.0) > 0.999   # crude interior
    # exclude the letters: bright pixels well inside the outline
    al = (r[..., 3] > 127).astype(float); deep = gblur(al, 6.0) > 0.97
    m = op & ~(deep & (lum > 60))
    data[nm] = (r[..., 3], lum, m)

def loss(p):
    sig, gam, A, az, el, rad, amb, kd = p
    if not (1 < sig < 15 and 0.2 < gam < 6 and 1 < A < 400 and 0 < el < 89 and 0 <= rad < 60): return 1e9
    return np.mean(np.concatenate([(render(p, a) - lum)[m] ** 2 for a, lum, m in data.values()]))

def nelder_mead(f, x0, step, iters):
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

old = json.load(open(S + '/light.json'))['par']                 # v1: az, el, radius as a start
rng = np.random.default_rng(2); cands = []
for t in range(24):
    x0 = [rng.uniform(2, 9), rng.uniform(0.4, 3), rng.uniform(10, 150), old[3] + rng.uniform(-25, 25), rng.uniform(3, 40),
          rng.uniform(5, 30), rng.uniform(0, 15), rng.uniform(80, 250)]
    cands.append((loss(x0), x0))
cands.sort(key=lambda t: t[0])
fits = [nelder_mead(loss, x, [1.5, 0.4, 20, 10, 6, 6, 3, 30], 500) for _, x in cands[:4]]
p, l = min(fits, key=lambda t: t[1]); p, l = nelder_mead(loss, p, [0.5, 0.15, 8, 3, 2, 3, 1, 10], 1200)
sig, gam, A, az, el, rad, amb, kd = p
print('light: from %.0f deg, %.0f deg above the surface, %.0f deg radius;  surface: outline blurred %.1f px, curve %.2f, height %.0f' % (az % 360, el, rad, sig, gam, A))
for nm, (a, lum, m) in data.items():
    e = np.abs(render(p, a) - lum)[m]; print('  %s: mean error %.1f, 90th pct %.1f (0-255)' % (nm, e.mean(), np.percentile(e, 90)))
json.dump({'par': list(map(float, p))}, open(S + '/light2.json', 'w'))
