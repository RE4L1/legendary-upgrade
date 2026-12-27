"""Decode UbiArt PC textures (TEX + DDS: DXT1/3/5 or 32-bit) and compare two of them pixel-wise.

usage (as module): from texcompare import decode, compare
"""
import struct

def _c565(c):
    return ((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31

def _color_block(b, o, dxt1):
    c0, c1, bits = struct.unpack_from('<HHI', b, o)
    p0, p1 = _c565(c0), _c565(c1)
    if c0 > c1 or not dxt1:
        pal = [p0, p1, tuple((2 * x + y) // 3 for x, y in zip(p0, p1)), tuple((x + 2 * y) // 3 for x, y in zip(p0, p1))]
    else:
        pal = [p0, p1, tuple((x + y) // 2 for x, y in zip(p0, p1)), (0, 0, 0)]
    return [pal[(bits >> (2 * i)) & 3] for i in range(16)]

def _alpha5(b, o):
    a0, a1 = b[o], b[o + 1]
    bits = int.from_bytes(b[o + 2:o + 8], 'little')
    if a0 > a1: pal = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
    else: pal = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
    return [pal[(bits >> (3 * i)) & 7] for i in range(16)]

def decode(d, step=1):
    """Return (w, h, pixels) of mip 0 as a dict {(x, y): (r, g, b, a)} sampled every `step` 4x4 blocks."""
    assert d[4:8] == b'TEX\0' and d[0x34:0x38] == b'DDS ', 'not a PC DDS texture'
    D = 0x34
    h, w = struct.unpack_from('<II', d, D + 12)
    flags = struct.unpack_from('<I', d, D + 80)[0]; cc = d[D + 84:D + 88]
    data = d[D + 128:]
    px = {}
    if flags & 4:
        bs = 8 if cc == b'DXT1' else 16
        bw, bh = (w + 3) // 4, (h + 3) // 4
        for by in range(0, bh, step):
            for bx in range(0, bw, step):
                o = (by * bw + bx) * bs
                if cc == b'DXT1':
                    cols = _color_block(data, o, True); al = [255] * 16
                elif cc == b'DXT3':
                    cols = _color_block(data, o + 8, False)
                    al = [((data[o + i // 2] >> (4 * (i % 2))) & 15) * 17 for i in range(16)]
                else:
                    al = _alpha5(data, o); cols = _color_block(data, o + 8, False)
                for i in range(16):
                    px[(bx * 4 + i % 4, by * 4 + i // 4)] = cols[i] + (al[i],)
    else:
        bits = struct.unpack_from('<I', d, D + 88)[0]
        masks = struct.unpack_from('<IIII', d, D + 92)
        bpp = bits // 8
        def ch(v, m):
            if not m: return 255
            s = (m & -m).bit_length() - 1
            return ((v & m) >> s) * 255 // (m >> s)
        for y in range(0, h, 4 * step):
            for x in range(0, w, 4 * step):
                for i in range(16):
                    xx, yy = x + i % 4, y + i // 4
                    if xx >= w or yy >= h: continue
                    v = int.from_bytes(data[(yy * w + xx) * bpp:(yy * w + xx) * bpp + bpp], 'little')
                    px[(xx, yy)] = (ch(v, masks[0]), ch(v, masks[1]), ch(v, masks[2]), ch(v, masks[3]))
    return w, h, px

def compare(a, b, step=2):
    """Mean absolute RGB difference (0-255) over pixels visible in either image, sampled on a common normalised grid."""
    wa, ha, pa = decode(a, step); wb, hb, pb = decode(b, step)
    tot = n = 0; big = 0
    for (x, y), ca in pa.items():
        xb, yb = x * wb // wa, y * hb // ha
        cb = pb.get((xb - xb % 4 + x % 4, yb - yb % 4 + y % 4)) or pb.get((xb, yb))
        if cb is None: continue
        if ca[3] < 16 and cb[3] < 16: continue  # both transparent
        diff = (abs(ca[0] - cb[0]) + abs(ca[1] - cb[1]) + abs(ca[2] - cb[2])) / 3
        diff = max(diff, abs(ca[3] - cb[3]))
        tot += diff; n += 1; big += diff > 40
    return (tot / n if n else 0.0), (big / n if n else 0.0), n
