"""Repair texture header pixel statistics in an RCP mod folder (in place).

usage: python -I fix_texture_stats.py <mod folder> <PC game folder> <port-tools folder> [--revert-dims name1,name2]

Background (from the PC executable, function 0x00451D10): the TEX header stores
  0x10/0x12  width/height the statistics refer to (often the original art size, larger than the DDS image)
  0x20       number of fully opaque pixels      at that size
  0x24       number of fully transparent pixels at that size
and the game turns them into ratios = count / (width*height). In all 5,045 stock textures both ratios are <= 1.

Repairs, only for textures whose ratios exceed 1:
  * If the stock texture has the same counts and the same DDS size, the mod only rewrote width/height:
    the stock width/height are restored.
  * Otherwise the two counts are recomputed from the texture's own image, scaled to the header width/height.
  --revert-dims: restore width/height from a reference file for the named files first (see --ref).
"""
import os, sys, struct, zlib, argparse
sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser()
ap.add_argument('mod'); ap.add_argument('game'); ap.add_argument('tools')
ap.add_argument('--revert-dims', default='')
ap.add_argument('--ref', default='', help='folder holding original copies of the --revert-dims files')
a = ap.parse_args()
sys.path.insert(0, a.tools); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ipk import read_ipk
from texcompare import decode

from stock import Stock
stock = Stock(a.game)          # the stock files, also with mods applied through a Rayman Control Panel library
stock_read = stock.read

refs = {}
if a.ref:
    for dp, _, fs in os.walk(a.ref):
        for f in fs: refs[f.lower()] = os.path.join(dp, f)
revert = {x.strip().lower() for x in a.revert_dims.split(',') if x.strip()}

def ratios(d):
    w, h, dd = struct.unpack_from('>HHH', d, 0x10); n = w * h * dd
    c20, c24 = struct.unpack_from('>II', d, 0x20)
    return (c20 / n, c24 / n) if n else (0, 0)

fixed = []
add = os.path.join(a.mod, 'files', 'added_files')
for arch in os.listdir(add):
    for dp, _, fs in os.walk(os.path.join(add, arch)):
        for f in fs:
            if not f.lower().endswith(('.tga.ckd', '.png.ckd')): continue
            p = os.path.join(dp, f); rel = os.path.relpath(p, os.path.join(add, arch)).replace(os.sep, '/').lower()
            d = bytearray(open(p, 'rb').read())
            if d[4:8] != b'TEX\0' or d[0x34:0x38] != b'DDS ': continue
            if f.lower() in revert:
                o = open(refs[f.lower()], 'rb').read()
                if o[0x34:] == d[0x34:] or o[0x34 + 12:0x34 + 20] == d[0x34 + 12:0x34 + 20]:
                    old = struct.unpack_from('>HH', d, 0x10); d[0x10:0x14] = o[0x10:0x14]
                    fixed.append((rel, f'width/height {old} -> {struct.unpack_from(">HH", d, 0x10)} (reverted to original)'))
            ra, rb = ratios(d)
            if ra <= 1.0001 and rb <= 1.0001:
                if f.lower() in revert: open(p, 'wb').write(d)
                continue
            if rel in stock:
                s = stock_read(rel)
                if s[0x20:0x28] == d[0x20:0x28] and s[0x34 + 12:0x34 + 20] == d[0x34 + 12:0x34 + 20]:
                    old = struct.unpack_from('>HH', d, 0x10); d[0x10:0x14] = s[0x10:0x14]
                    fixed.append((rel, f'width/height {old} -> {struct.unpack_from(">HH", d, 0x10)} (stock size; counts were stock)'))
                    open(p, 'wb').write(d); continue
            w, h, px = decode(bytes(d), 1)
            hw, hh, hd = struct.unpack_from('>HHH', d, 0x10); n = hw * hh * hd
            al = [c[3] for c in px.values()]
            opaque = sum(1 for x in al if x == 255) / len(al); clear = sum(1 for x in al if x == 0) / len(al)
            old = struct.unpack_from('>II', d, 0x20)
            new = (round(opaque * n), round(clear * n))
            if old[0] == 0: new = (0, new[1])  # keep the 'opaque count not stored' convention used by many stock packs
            struct.pack_into('>II', d, 0x20, *new)
            fixed.append((rel, f'pixel counts {old} -> {new} (recomputed from image at {hw}x{hh})'))
            open(p, 'wb').write(d)
print(len(fixed), 'textures repaired')
for r, m in fixed: print(' ', r.replace('cache/itf_cooked/pc/', ''), '|', m)
