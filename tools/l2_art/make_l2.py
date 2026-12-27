"""L2 for the DS4 sheet: R2 mirrored, its text replaced by "L" (from L1) + "2" (from R2), placed in tile 7 (Share)."""
import sys
import numpy as np
from PIL import Image

class ndimage:
    @staticmethod
    def label(m):
        lab = np.zeros(m.shape, int); n = 0
        for y0, x0 in zip(*np.where(m)):
            if lab[y0, x0]: continue
            n += 1; st = [(y0, x0)]; lab[y0, x0] = n
            while st:
                y, x = st.pop()
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < m.shape[0] and 0 <= xx < m.shape[1] and m[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n; st.append((yy, xx))
        return lab, n
    @staticmethod
    def binary_dilation(m, iterations=1):
        m = m.copy()
        for _ in range(iterations):
            k = m.copy(); k[1:] |= m[:-1]; k[:-1] |= m[1:]; k[:, 1:] |= m[:, :-1]; k[:, :-1] |= m[:, 1:]; m = k
        return m
S = sys.argv[1]
TIGHT = float(sys.argv[2]) if len(sys.argv) > 2 else 1.6
sheet = np.array(Image.open(S + '/ps4buttons.png').convert('RGBA')).astype(np.float64)

def lum(a): return a[..., :3].mean(-1)

def text_layer(box):
    """(coverage 0..1, inpainted body) for the light text inside an opaque body region box=(x0,y0,x1,y1)"""
    x0, y0, x1, y1 = box; r = sheet[y0:y1, x0:x1].copy(); L = lum(r); op = r[..., 3] > 250
    body = np.median(L[op & (L < 60)]); txt = np.percentile(L[op], 99.7)
    cov = np.clip((L - body - 4) / (txt - body - 4), 0, 1) * op
    # only the letters: inside the body, away from the light rim (connected blobs well inside)
    lab, n = ndimage.label(cov > 0.5); keep = np.zeros_like(cov, bool)
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
        if 38 <= h <= 56 and w <= 50 and len(ys) > 80: keep |= lab == i   # a letter
    keep = ndimage.binary_dilation(keep, iterations=2); cov = cov * keep
    bg = r.copy(); m = keep
    rowf = r.copy(); colf = r.copy()                              # fill the letters from the body, rows and columns
    for y in range(r.shape[0]):
        xs = np.where(~m[y] & op[y])[0]
        if len(xs) and m[y].any():
            for c in range(3): rowf[y, m[y], c] = np.interp(np.where(m[y])[0], xs, r[y, xs, c])
    for x in range(r.shape[1]):
        ys = np.where(~m[:, x] & op[:, x])[0]
        if len(ys) and m[:, x].any():
            for c in range(3): colf[m[:, x], x, c] = np.interp(np.where(m[:, x])[0], ys, r[ys, x, c])
    bg[m, :3] = (rowf[m, :3] + colf[m, :3]) / 2
    return cov, bg, body, txt

def blobs(cov):
    lab, n = ndimage.label(cov > 0.02); out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i); out.append((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1, lab == i, len(ys)))
    for b in out: print('   blob', b[:4], b[5])
    out = sorted(out, key=lambda b: -b[5])[:2]
    return [b[:5] for b in sorted(out, key=lambda b: b[0])]

R2 = (341, 341, 512, 512); L1 = (341, 200, 512, 310)
cr, bgr, bodyr, txtr = text_layer(R2); cl, bgl, _, _ = text_layer(L1)
br = blobs(cr); bl = blobs(cl)
assert len(br) == 2 and len(bl) == 2, (len(br), len(bl))
(rx0, ry0, rx1, ry1, _), (tx0, ty0, tx1, ty1, two_m) = br
(lx0, ly0, lx1, ly1, L_m), (ox0, oy0, ox1, oy1, _) = bl
print('R', (rx0, ry0, rx1, ry1), '2', (tx0, ty0, tx1, ty1), '| L', (lx0, ly0, lx1, ly1), '1', (ox0, oy0, ox1, oy1))
gL = (cl * L_m)[ly0:ly1, lx0:lx1]; g2 = (cr * two_m)[ty0:ty1, tx0:tx1]
gap = tx0 - rx1                                                   # letter -> "2" spacing as in "R2" (1 px; Arial Bold metrics give 0-1 px for "L2")
# new text: "L" then "2", bottoms aligned, centred where "R2" is centred once the shape is mirrored
W = 171; textw = gL.shape[1] + gap + g2.shape[1]
cx = (rx0 + tx1) / 2; cx_m = W - cx                               # mirrored centre
nx0 = int(round(cx_m - textw / 2)); base_y = ty1                  # baseline (bottom) of "2" in R2
tile = bgr[:, ::-1].copy(); tile[..., 3] = sheet[341:512, 341:512, 3][:, ::-1]
# ---- lighting traced from R2: shade = f(distance from the edge, direction the edge faces), measured on R2 as a smooth
# table, checked by re-rendering R2 from its own outline, then rendered on L2's outline (same light, own slopes)
def blur(a, r=2.0):
    k = np.exp(-0.5 * (np.arange(-6, 7) / r) ** 2); k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 6, mode='edge'), k, 'valid'), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, 6, mode='edge'), k, 'valid'), 1, a)

def geometry(alpha):
    """signed distance to the edge (px, + inside, sub-pixel from coverage) and the outward edge direction"""
    al = alpha / 255.0; inside = al >= 0.5
    pad = np.pad(inside, 1)
    bd = inside & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    by, bx = np.where(bd); yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    d2 = np.full(alpha.shape, 1e9)
    for i in range(0, len(by), 256):
        d2 = np.minimum(d2, ((yy[..., None] - by[i:i+256]) ** 2 + (xx[..., None] - bx[i:i+256]) ** 2).min(-1))
    dist = np.where(inside, np.sqrt(d2) + 0.5, -np.sqrt(d2) + 0.5)
    edge = (al > 0) & (al < 1); dist[edge] = al[edge] - 0.5           # coverage gives the edge pixels' distance
    g = blur(al, 2.5); gy, gx = np.gradient(g)
    ang = np.arctan2(gy, -gx)                                          # outward normal (screen y down -> up positive)
    return dist, ang

O = bgr.copy(); O[..., 3] = sheet[341:512, 341:512, 3]
od, oa = geometry(O[..., 3]); K = 16.0
DB = np.arange(-1.0, K + 0.01, 0.5); AB = np.radians(np.arange(-180, 181, 6))
tab = np.zeros((len(DB), len(AB), 3)); wt = np.zeros((len(DB), len(AB)))
m = (O[..., 3] > 0) & (od < K + 0.5)
for y, x in zip(*np.where(m)):                                         # splat R2's colours into the (d, angle) table
    fd = np.interp(od[y, x], DB, np.arange(len(DB))); fa = (oa[y, x] + np.pi) / np.radians(6)
    i0, j0 = int(np.floor(fd)), int(np.floor(fa)); u, v = fd - i0, fa - j0
    for di, wu in ((0, 1 - u), (1, u)):
        for dj, wv in ((0, 1 - v), (1, v)):
            i, j = min(i0 + di, len(DB) - 1), (j0 + dj) % (len(AB) - 1)
            tab[i, j] += wu * wv * O[y, x, :3]; wt[i, j] += wu * wv
have = wt > 0.3
tab[have] /= wt[have][:, None]
for i in range(len(DB)):                                               # fill missing directions around the circle
    js = np.where(have[i, :-1])[0]
    if len(js):
        for c in range(3):
            tab[i, :-1, c] = np.interp(np.arange(len(AB) - 1), np.concatenate([js - (len(AB) - 1), js, js + (len(AB) - 1)]),
                                       np.tile(tab[i, js, c], 3))
tab[:, -1] = tab[:, 0]
for _ in range(2):                                                     # light smoothing across directions
    tab[:, :-1] = (np.roll(tab[:, :-1], 1, 1) + 2 * tab[:, :-1] + np.roll(tab[:, :-1], -1, 1)) / 4; tab[:, -1] = tab[:, 0]
body = np.median(O[(od > K + 2) & (O[..., 3] > 250)][:, :3], 0)

def render(alpha, interior, tight=1.0):
    d, an = geometry(alpha); out = interior.copy()
    if tight != 1.0:                    # tighter corner: past the highlight's peak (40 deg) the light falls off faster
        deg = np.degrees(an); deg = np.where((deg > 40) & (deg < 180), np.minimum(40 + (deg - 40) * tight, 179.9), deg); an = np.radians(deg)
    for y, x in zip(*np.where((alpha > 0) & (d < K))):
        fd = np.interp(d[y, x], DB, np.arange(len(DB))); fa = (an[y, x] + np.pi) / np.radians(6)
        i0, j0 = int(np.floor(fd)), int(np.floor(fa)); u, v = fd - i0, fa - j0
        c = np.zeros(3)
        for di, wu in ((0, 1 - u), (1, u)):
            for dj, wv in ((0, 1 - v), (1, v)):
                c += wu * wv * tab[min(i0 + di, len(DB) - 1), (j0 + dj) % (len(AB) - 1)]
        t = np.clip((K - d[y, x]) / 3.0, 0, 1)                        # fade into the interior over the last 3 px
        out[y, x, :3] = c * t + interior[y, x, :3] * (1 - t)
    out[..., 3] = alpha
    return out
for dd in (1.0, 3.0, 6.0):
    i = int(np.searchsorted(DB, dd)); print('d=%.0f' % dd, ' '.join('%d:%d' % (round(np.degrees(AB[j])), tab[i, j].mean()) for j in range(0, len(AB) - 1, 3)))
chk = render(O[..., 3], O)                                             # check: R2 from its own outline
mm = O[..., 3] > 128
print('re-rendered R2 vs real R2: mean diff %.2f, 99th pct %.1f (0-255)' % (np.abs(chk[mm, :3] - O[mm, :3]).mean(), np.percentile(np.abs(chk[mm, :3] - O[mm, :3]), 99)))
Image.fromarray(np.clip(chk, 0, 255).astype(np.uint8), 'RGBA').save(S + '/r2_rerender.png')
mir = bgr[:, ::-1].copy(); mir[..., 3] = sheet[341:512, 341:512, 3][:, ::-1]
flat = np.zeros_like(mir); flat[..., :3] = body                    # the inside: R2's flat body colour, nothing left of "R2"
# the light fitted to R2, L1 and R1 (light_fit2.py: smooth rounded surface, one round light): L2's own surface lit by it
import json
_src = open(S + '/light_fit2.py').read(); _g = {'np': np, 'Image': Image, 'sys': sys}
exec(_src[_src.index('def gblur'):_src.index('TILES =')], _g)
LP = json.load(open(S + '/light2.json'))['par']
flat_model = LP[6] + LP[7] * _g['light'](np.array([0.0]), np.array([0.0]), np.array([1.0]), LP[3], LP[4], LP[5])[0]
def light_render(alpha):
    big = np.zeros((alpha.shape[0] + 20, alpha.shape[1] + 20)); big[10:-10, 10:-10] = alpha   # room for the blur
    c = _g['render'](LP, big)[10:-10, 10:-10] + (body.mean() - flat_model)
    out = np.zeros(alpha.shape + (4,)); out[..., :3] = np.clip(c, 0, 255)[..., None]; out[..., 3] = alpha
    return out
chk2 = light_render(O[..., 3]); mm = O[..., 3] > 250
Image.fromarray(np.clip(chk2, 0, 255).astype(np.uint8), 'RGBA').save(S + '/r2_lightmodel.png')
tile = light_render(mir[..., 3])
print('body colour', body)
cov = np.zeros((W, W))
lb = ry1                                                          # "L" on the bottom line of the "R" it replaces
cov[lb - gL.shape[0]:lb, nx0:nx0 + gL.shape[1]] = np.maximum(cov[lb - gL.shape[0]:lb, nx0:nx0 + gL.shape[1]], gL)
x2 = nx0 + gL.shape[1] + gap
cov[base_y - g2.shape[0]:base_y, x2:x2 + g2.shape[1]] = np.maximum(cov[base_y - g2.shape[0]:base_y, x2:x2 + g2.shape[1]], g2)
tc = sheet[341:512, 341:512][cr > 0.97][:, :3].mean(0)            # the letters' colour in R2
for c in range(3): tile[..., c] = tile[..., c] * (1 - cov) + tc[c] * cov
print('gap', gap, 'text width', textw, 'colour', tc.round(1), 'L', gL.shape, '2', g2.shape)
# tile 7's window (170.5..341, 341..512) vs R2's (341..512, 328.2..499.2): mirrored about the window, 12.8 px lower
out = sheet.copy(); out[341:512, 171:341] = 0
sh = 13                                                           # R2's art sits 12.8 px lower in tile 7's window
src = tile[0:W - sh]                                              # rows that land inside the sheet
win = np.zeros((W, W, 4)); win[sh:W] = src
# R2 window x 341..512 -> mirrored about its centre = tile 7 x 170.5..341: column j of the R2 window -> 170 + j
out[341:512, 170:341] = np.where(win[:, 0:171, 3:4] > 0, win[:, 0:171], out[341:512, 170:341])
lost = tile[W - sh:, :, 3].sum(); print('alpha cut off at the bottom:', lost)
Image.fromarray(np.clip(out.round(), 0, 255).astype(np.uint8), 'RGBA').save(S + '/ps4buttons_l2.png')
bg = Image.new('RGBA', (512, 512), (60, 70, 90, 255)); bg.alpha_composite(Image.open(S + '/ps4buttons_l2.png')); bg.convert('RGB').save(S + '/ps4buttons_l2_bg.png')
