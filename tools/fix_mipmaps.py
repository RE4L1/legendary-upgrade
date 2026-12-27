"""Complete truncated mipmap chains in an RCP mod folder (in place).

usage: python -I fix_mipmaps.py <mod folder> <PC game folder> <port-tools folder>

Only touches a texture when (a) the stock texture it replaces has more mip levels, and (b) the missing levels
are all 4x4 or smaller (one DXT block each). Each added level is a single-colour block holding the image's
average colour/alpha (for a 1-2 pixel level that is exactly a box filter of the whole image).
DDS mip count and the TEX header size fields (0x0C, 0x18) are updated; image data of existing levels is untouched.
"""
import os, sys, struct, zlib
sys.stdout.reconfigure(encoding='utf-8')
MOD, GAME, TOOLS = sys.argv[1:4]
sys.path.insert(0, TOOLS); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ipk import read_ipk
from texcompare import decode

from stock import Stock
stock = Stock(GAME)            # the stock files, also with mods applied through a Rayman Control Panel library
srd = stock.read

def c565(r, g, b): return ((r * 31 + 127) // 255) << 11 | ((g * 63 + 127) // 255) << 5 | ((b * 31 + 127) // 255)
def block(fmt, r, g, b, a):
    c = c565(r, g, b)
    if fmt == b'DXT1':
        if a < 128: return struct.pack('<HHI', 0, 0, 0xFFFFFFFF)   # c0 <= c1, index 3 = transparent
        return struct.pack('<HHI', c, c, 0)
    col = struct.pack('<HHI', c, c, 0)
    if fmt == b'DXT3':
        n = a >> 4; return bytes([n | n << 4] * 8) + col
    return bytes([a, a]) + bytes(6) + col                            # DXT5: alpha0 = alpha1 = a, indices 0

fixed = 0
add = os.path.join(MOD, 'files', 'added_files')
for arch in os.listdir(add):
    for dp, _, fs in os.walk(os.path.join(add, arch)):
        for f in fs:
            if not f.lower().endswith(('.tga.ckd', '.png.ckd')): continue
            p = os.path.join(dp, f); k = os.path.relpath(p, os.path.join(add, arch)).replace(os.sep, '/').lower()
            if k not in stock: continue
            d = bytearray(open(p, 'rb').read()); D = 0x34
            if d[D:D + 4] != b'DDS ' or not struct.unpack_from('<I', d, D + 80)[0] & 4: continue
            fmt = bytes(d[D + 84:D + 88])
            if fmt not in (b'DXT1', b'DXT3', b'DXT5'): continue
            h, w = struct.unpack_from('<II', d, D + 12); mips = max(1, struct.unpack_from('<I', d, D + 28)[0])
            s = srd(k); smips = max(1, struct.unpack_from('<I', s, D + 28)[0]) if s[D:D + 4] == b'DDS ' else 1
            full = max(w, h).bit_length()
            target = min(full, max(mips, smips))
            if mips >= target: continue
            missing = [(max(1, w >> i), max(1, h >> i)) for i in range(mips, target)]
            if any(mw > 4 or mh > 4 for mw, mh in missing): continue
            bs = 8 if fmt == b'DXT1' else 16
            have = sum(((max(1, w >> i) + 3) // 4) * ((max(1, h >> i) + 3) // 4) * bs for i in range(mips))
            if len(d) - D - 128 != have: continue   # unexpected trailing data: leave alone
            _, _, px = decode(bytes(d), 2)
            n = len(px) or 1
            avg = [round(sum(c[i] for c in px.values()) / n) for i in range(4)]
            d += block(fmt, *avg) * len(missing)
            struct.pack_into('<I', d, D + 28, target)
            struct.pack_into('<I', d, D + 8, struct.unpack_from('<I', d, D + 8)[0] | 0x20000)
            struct.pack_into('<I', d, D + 108, struct.unpack_from('<I', d, D + 108)[0] | 0x400008)
            struct.pack_into('>I', d, 0x0C, len(d) - 0x34); struct.pack_into('>I', d, 0x18, len(d) - 0x34)
            open(p, 'wb').write(d); fixed += 1
            print(f"  {k.replace('cache/itf_cooked/pc/', '')}: mips {mips} -> {target} (added {missing})")
print(fixed, 'textures completed')
