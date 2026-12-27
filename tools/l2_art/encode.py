"""Re-encode the L2 tile region of ps4buttons.tga.ckd (DXT3, 10 mips); every other block stays byte-identical."""
import sys, struct, hashlib
import numpy as np
from PIL import Image
sys.path.insert(0, r'G:\Rayman Work\modpack_rebuild\tools')
from texcompare import decode
S = sys.argv[1]
SRC = r'G:\Rayman Work\gamebanana_uploads\RL_DS4_Prompts_ArtOnly\files\added_files\Bundle_PC.ipk\cache\itf_cooked\pc\world\common\ui\trc\buttonsps3\textures\ps3buttons.tga.ckd'
d = bytearray(open(SRC, 'rb').read()); D0 = 52 + 128
new = np.array(Image.open(S + '/ps4buttons_l2.png').convert('RGBA')).astype(np.float64)
old = np.array(Image.open(S + '/ps4buttons.png').convert('RGBA')).astype(np.float64)

def c565(c): c = np.clip(np.round(c), 0, 255); return (int(c[0]) * 31 + 127) // 255 << 11 | (int(c[1]) * 63 + 127) // 255 << 5 | (int(c[2]) * 31 + 127) // 255
def u565(v): r, g, b = v >> 11 & 31, v >> 5 & 63, v & 31; return np.array([r * 255 / 31, g * 255 / 63, b * 255 / 31])

def dec_block(b):
    a = int.from_bytes(b[:8], 'little'); al = np.array([(a >> (4 * i) & 15) * 17 for i in range(16)], float)
    c0, c1, idx = struct.unpack_from('<HHI', b, 8); p0, p1 = u565(c0), u565(c1)
    pal = [p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3]
    rgb = np.array([pal[idx >> (2 * i) & 3] for i in range(16)])
    return np.concatenate([rgb, al[:, None]], 1)

def enc_block(px):                      # px: 16x4 float
    a = np.clip(np.round(px[:, 3] / 17), 0, 15).astype(int); ab = sum(int(a[i]) << (4 * i) for i in range(16)).to_bytes(8, 'little')
    w = np.maximum(px[:, 3], 1) / 255.0; rgb = px[:, :3]
    best = None
    mean = (rgb * w[:, None]).sum(0) / w.sum(); X = rgb - mean
    ax = np.linalg.svd(X * np.sqrt(w)[:, None], full_matrices=False)[2][0] if np.ptp(rgb, 0).max() > 0 else np.array([1., 1, 1]) / 3 ** .5
    t = X @ ax; cands = [(mean + t.min() * ax, mean + t.max() * ax)]
    for _ in range(3):                  # least-squares refinement of the end points
        e0, e1 = cands[-1]; c0, c1 = c565(e0), c565(e1); p0, p1 = u565(c0), u565(c1)
        pal = np.array([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3]); idx = ((rgb[:, None] - pal[None]) ** 2).sum(-1).argmin(1)
        f = np.array([0, 1, 1 / 3, 2 / 3])[idx]; A = np.stack([1 - f, f], 1) * np.sqrt(w)[:, None]
        sol = np.linalg.lstsq(A, rgb * np.sqrt(w)[:, None], rcond=None)[0]; cands.append((sol[0], sol[1]))
    for e0, e1 in cands:
        c0, c1 = c565(e0), c565(e1)
        if c0 < c1: c0, c1 = c1, c0
        if c0 == c1: c1 = max(c0 - 1, 0) if c0 else 1; c0, c1 = max(c0, c1), min(c0, c1)
        p0, p1 = u565(c0), u565(c1); pal = np.array([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3])
        dist = ((rgb[:, None] - pal[None]) ** 2).sum(-1); idx = dist.argmin(1); err = (dist.min(1) * w).sum()
        if best is None or err < best[0]: best = (err, c0, c1, idx)
    _, c0, c1, idx = best
    def err_of(c0, c1):                 # 4-colour mode needs c0 > c1
        if c0 <= c1: return None
        p0, p1 = u565(c0), u565(c1); pal = np.array([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3])
        dist = ((rgb[:, None] - pal[None]) ** 2).sum(-1); return (dist.min(1) * w).sum(), dist.argmin(1)
    def fields(c): return [c >> 11 & 31, c >> 5 & 63, c & 31]
    def pack(f): return f[0] << 11 | f[1] << 5 | f[2]
    cur = err_of(c0, c1); cur_e = cur[0] if cur else 1e18
    improved = True
    while improved:                     # coordinate descent: nudge one channel of one end point by 1 while it helps
        improved = False
        for which in (0, 1):
            for ch, top in ((0, 31), (1, 63), (2, 31)):
                for step in (-1, 1):
                    f = fields(c0 if which == 0 else c1); f[ch] += step
                    if not 0 <= f[ch] <= top: continue
                    n0, n1 = (pack(f), c1) if which == 0 else (c0, pack(f))
                    r = err_of(n0, n1)
                    if r and r[0] < cur_e - 1e-9: c0, c1, cur_e, idx, improved = n0, n1, r[0], r[1], True
    return ab + struct.pack('<HHI', c0, c1, sum(int(idx[i]) << (2 * i) for i in range(16)))

def mips(img):
    out = [img]
    while out[-1].shape[0] > 1:
        a = out[-1]; out.append((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4)
    return out
mo, mn = mips(old), mips(new)
off = D0; patch = []; worst = 0
for lv in range(10):
    s = 512 >> lv; nb = max(1, s // 4)
    for by in range(nb):
        for bx in range(nb):
            o = off + (by * nb + bx) * 16
            if s >= 4:
                a, b = mo[lv][by*4:by*4+4, bx*4:bx*4+4], mn[lv][by*4:by*4+4, bx*4:bx*4+4]
                pa = mn[lv][by*4:by*4+4, bx*4:bx*4+4].reshape(16, 4)
            else:
                a, b = mo[lv], mn[lv]; pa = np.resize(mn[lv].reshape(-1, 4), (16, 4))
            if np.abs(a - b).max() < 0.5: continue                       # untouched: keep the original bytes
            blk = enc_block(pa); patch.append((o, blk)); d[o:o+16] = blk
            worst = max(worst, np.abs(dec_block(blk)[:, :3] - pa[:, :3]).max())
    off += nb * nb * 16
assert off == len(d), (off, len(d))
print(len(patch), 'blocks re-encoded; worst colour error', round(worst, 1))
open(S + '/ps4buttons_l2.tga.ckd', 'wb').write(d)
src_sha = hashlib.sha256(open(SRC, 'rb').read()).hexdigest(); out_sha = hashlib.sha256(d).hexdigest()
with open(S + '/ps4buttons_l2.patch', 'wb') as f:
    f.write(b'RLP1' + bytes.fromhex(src_sha) + bytes.fromhex(out_sha) + struct.pack('<I', len(patch)))
    for o, blk in patch: f.write(struct.pack('<I', o) + blk)
print('src', src_sha[:16], 'out', out_sha[:16])
w, h, px = decode(bytes(d)); im = Image.new('RGBA', (w, h)); im.putdata([tuple(px[(x, y)]) for y in range(h) for x in range(w)])
bg = Image.new('RGBA', (w, h), (60, 70, 90, 255)); bg.alpha_composite(im); bg.convert('RGB').save(S + '/encoded_bg.png')
