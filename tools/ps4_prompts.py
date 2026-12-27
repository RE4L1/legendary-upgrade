"""Build the PlayStation 4 button prompts mod from the stock game files and the PS4 art (GameBanana 761435: the DualShock 4
HUD download, or the earlier art-only download; only the 7 art files are read).

usage: python -I ps4_prompts.py <game folder> <PS4 art mod folder> <output layer folder>

The PS4 version keeps its prompts in folders of their own next to the PS3 ones (trc/buttonsps4/ps4buttons.tga is its
real path). This mod does the same on PC, so the PS3 files the PC game already has stay untouched:
  - PS4 copies of every PS3 prompt file under buttonsps4/, classicpadtutops4/, buttons_pack_ps4_001 and the
    <name>_ps4[2d].act tutorial bubbles; paths renamed ps3 -> ps4 (same length) and their path ids recomputed;
  - PS4 copies of the 50 PlayStation tutorial texts that name buttonsps3 actors (ubiart-loc, id + 4000: stock ids end
    at 6484, All Exclusive Characters Added uses 6490-8006), pointing at buttonsps4;
  - atlascontainer.ckd with a tile layout for the PS4 icon sheet (without one the game draws the whole sheet): the PS3
    layout, with the L1/R1 windows fitted to the PS4 art (88 rows; the PS3 strips are 85.5 and cut its rounded bottom);
  - the Xbox prompt files pointed at the PS4 files (the PS4 build's own tile numbers; Options drawn 1.2x as on PS4),
    as DualShock 3 HUD points them at the PS3 files. Off = the game's own Xbox prompts.
  - L2 for LT: the sheet's unused Share tile (7) holds an L2 trigger drawn from the R2 one (mirrored, "L" from the L1
    icon, same font, size and colour; ps4_l2.patch = the re-encoded DXT3 blocks of that tile in all 10 mip levels,
    for the art download's sheet, checked by hash), and the Xbox LT prompt points at it, as RT points at R2.
Checked 2026-12-25: converted back to PS3 names, the 135 Xbox files are byte-identical to the PS4 Button Prompts mod's.
"""
import os, re, sys, json, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stock import Stock
from rcp_library import path_crc, LOC8, LOC_LANG, hist_file, parse_hist_key, norm

GAME, ART, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
B = 'cache/itf_cooked/pc/'
T = 'world/common/ui/trc/'
TEXT_SHIFT = 4000
TOKENS = [(b'buttonsps3', b'buttonsps4'), (b'classicpadtutops3', b'classicpadtutops4'), (b'buttons_pack_ps3', b'buttons_pack_ps4'),
          (b'ps3_buttons', b'ps4_buttons'), (b'ps3_longbuttons', b'ps4_longbuttons'), (b'ps3buttons', b'ps4buttons')]
TXT = re.compile(rb'\x00\x00\x00\x04Text\x00\x00(..)', re.S)
TILE = re.compile(rb'\xff\xff\xff\xff\xff\xff\xff\xff(....)\x3f\x80\x00\x00\x3f\x80\x00\x00', re.S)
st = Stock(GAME)
ART_FILES = os.path.join(ART, 'files', 'added_files', 'Bundle_PC.ipk', *B.strip('/').split('/'))


def stock(p): return st.read(B + p + '.ckd')


def add_l2(sheet):
    """the art download's PS4 sheet with L2 in the Share tile (tile 7): ps4_l2.patch, made for exactly that file"""
    import hashlib
    pt = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ps4_l2.patch'), 'rb').read()
    assert pt[:4] == b'RLP1' and hashlib.sha256(sheet).digest() == pt[4:36], 'PS4 sheet differs from the one ps4_l2.patch is for'
    d = bytearray(sheet); n = struct.unpack_from('<I', pt, 68)[0]; o = 72
    for _ in range(n):
        at = struct.unpack_from('<I', pt, o)[0]; d[at:at + 16] = pt[o + 4:o + 20]; o += 20
    assert hashlib.sha256(d).digest() == pt[36:68]
    return bytes(d)


ART_NAMES = {'appear.anm', 'disappear.anm', 'stand.anm', 'classicpadtutops3_a1.pbk', 'classicpadtutops3_a1.tga',
             'classicpadtutops3_squeleton.skl', 'ps3buttons.tga'}   # the 7 PS4 art files (PS3 names)


def art(p):
    """a PS4 art file: at the PS3 path (the art-only download) or at the PS4 path (the DualShock 4 HUD download,
    whose files already have the PS4 names; renaming them again changes nothing). Only the 7 art files are taken:
    the HUD download holds the whole PS4 set, the rest is built from the stock files here."""
    if p.rsplit('/', 1)[-1] not in ART_NAMES: return None
    for q in (p, ps4ify(p.encode()).decode()):
        f = os.path.join(ART_FILES, *(q + '.ckd').split('/'))
        if os.path.exists(f): return open(f, 'rb').read()
    return None


def ps4ify(s):
    for a, b in TOKENS: s = s.replace(a, b)
    return s


def triples(d):
    """(offset of the id, path) of every serialized path: u32 len, dir/, u32 len, name, u32 id (= path_crc of the path)"""
    out = []; ok = re.compile(rb'[A-Za-z0-9_./]+\Z')
    for o in range(len(d) - 12):
        n1 = struct.unpack_from('>I', d, o)[0]
        if not 1 < n1 < 200 or o + 4 + n1 + 8 > len(d): continue
        dr = d[o + 4:o + 4 + n1]
        if not dr.endswith(b'/') or not ok.match(dr): continue
        q = o + 4 + n1; n2 = struct.unpack_from('>I', d, q)[0]
        if not 0 < n2 < 200 or q + 4 + n2 + 4 > len(d): continue
        nm = d[q + 4:q + 4 + n2]
        if not ok.match(nm): continue
        p = (dr + nm).decode(); at = q + 4 + n2
        if struct.unpack_from('>I', d, at)[0] == path_crc(p): out.append((at, p))
    return out


def repath_all(d):
    """ps3 -> ps4 in every path, each changed path's id recomputed (also the ids .anm files keep before a path)"""
    old = triples(d); new = bytearray(ps4ify(d))
    chg = {}
    for at, p in old:
        q = ps4ify(p.encode()).decode()
        if q != p: struct.pack_into('>I', new, at, path_crc(q)); chg[path_crc(p)] = path_crc(q)
    for i, j in chg.items():
        for m in re.finditer(re.escape(struct.pack('>I', i)), bytes(new)):
            assert any(at > m.start() for at, _ in old), f'id {i:#x} on its own with no path after it'
            struct.pack_into('>I', new, m.start(), j)
    new = bytes(new)
    assert len(triples(new)) == len(old), 'a path lost its id'
    for i in chg: assert struct.pack('>I', i) not in new and struct.pack('<I', i) not in new, f'id {i:#x} left'
    return new


def ser(path):
    d, n = path.rsplit('/', 1); d += '/'
    return struct.pack('>I', len(d)) + d.encode() + struct.pack('>I', len(n)) + n.encode() + struct.pack('>I', path_crc(path))


def repath(data, old, new):
    o, n = ser(old), ser(new)
    assert o in data, (old, 'not found')
    return data.replace(o, n)


def set_tile(data, t):
    m = list(TILE.finditer(data))[-1]
    return data[:m.start(1)] + struct.pack('>I', t) + data[m.end(1):]


def stock_loc8():
    """the game's own localisation.loc8 (with a mod library: the original kept in its file history)"""
    lib = os.path.join(GAME, '.rcp_mods'); hp = os.path.join(lib, 'file_history.json')
    if os.path.exists(hp):
        h = json.load(open(hp, encoding='utf-8-sig'))
        for k in h.get('replaced_files') or []:
            loc, inner = parse_hist_key(k)
            if not loc and norm(inner) == norm(LOC8): return open(hist_file(os.path.join(lib, 'file_history'), '', inner), 'rb').read()
    return open(os.path.join(GAME, LOC8), 'rb').read()


def atlas_parse(d):
    """atlascontainer.ckd: u32 0, u32 n, n entries sorted by texture path id: u32 id, u32 0xc, u32 tiles,
    tiles x {u32 key, u32 points, points x (f32, f32)}, u32 meshes, meshes x {u32 key, u32, u32 len + name,
    u32 points, points x (f32, f32), u32 tris, tris x 3 u32}"""
    u = lambda o: struct.unpack_from('>I', d, o)[0]
    z, n = struct.unpack_from('>II', d, 0); o = 8; ents = []
    for _ in range(n):
        s = o; nt = u(o + 8); o += 12
        for _ in range(nt): o += 8 + 8 * u(o + 4)
        m = u(o); o += 4
        for _ in range(m):
            o += 8; o += 4 + u(o); o += 4 + 8 * u(o); o += 4 + 12 * u(o)
        ents.append((u(s), d[s:o]))
    assert o == len(d), 'atlascontainer.ckd: unexpected layout'
    assert struct.pack('>II', z, n) + b''.join(e for _, e in ents) == d
    return z, ents


def png_stored(w, h, rgba):
    """PNG with uncompressed (stored) deflate blocks: the same bytes on every Python / zlib version, so the pack's
    hash list holds for every player's build"""
    import zlib
    raw = b''.join(b'\0' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    z = bytearray(b'\x78\x01')
    for i in range(0, len(raw), 65535):
        blk = raw[i:i + 65535]; last = i + 65535 >= len(raw)
        z += bytes([1 if last else 0]) + struct.pack('<HH', len(blk), len(blk) ^ 0xFFFF) + blk
    z += struct.pack('>I', zlib.adler32(raw))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', bytes(z)) + chunk(b'IEND', b''))


def main():
    base, on = {}, {}
    # ---- texts: every PS text that names a buttonsps3 actor gets a PS4 copy naming buttonsps4
    d = stock_loc8(); nl = struct.unpack_from('>I', d, 0)[0]; o = 4; L = {}
    for _ in range(nl):
        lang, n = struct.unpack_from('>II', d, o); o += 8; e = {}
        for _ in range(n):
            i, ln = struct.unpack_from('>II', d, o); o += 8; e[i] = d[o:o + ln]; o += ln
        L[lang] = e
    assert set(L) <= set(LOC_LANG), sorted(L)
    ps_ids = sorted({i for e in L.values() for i, v in e.items() if b'buttonsps3/' in v.lower()})
    assert len(ps_ids) == 50 and max(ps_ids) + TEXT_SHIFT < 65536, ps_ids
    texts = {}
    for lang, e in L.items():
        assert not any(i + TEXT_SHIFT in e for i in ps_ids)
        texts[LOC_LANG[lang]] = {i + TEXT_SHIFT: re.sub(rb'(?i)buttonsps3/', b'buttonsps4/', e[i]) for i in ps_ids if i in e}

    def ps4_text(x):
        x = bytearray(x)
        for t in TXT.finditer(bytes(x)):
            i = struct.unpack('>H', t.group(1))[0]
            if i in ps_ids: struct.pack_into('>H', x, t.start(1), i + TEXT_SHIFT)
        return bytes(x)
    # ---- PS4 copies of the PS3 set (art from the PS4 build where it differs)
    ps3 = sorted(k[len(B):-4] for k in st.ents if re.search(r'trc/buttonsps3/|classicpadtutops3/|buttons_pack_ps3', k))
    assert len(ps3) == 38, len(ps3)
    assert os.path.isdir(ART_FILES), f'PS4 art not found: {ART_FILES}'
    n_art = 0
    for p in ps3:
        a = art(p); n_art += a is not None
        if a is not None and p.endswith('/ps3buttons.tga'): a = add_l2(a)
        base[ps4ify(p.encode()).decode()] = repath_all(ps4_text(a or stock(p)))
    assert n_art == 7, f'{n_art} of the 7 PS4 art files found in {ART}'
    # ---- tile layout of the PS4 icon sheet
    z, ents = atlas_parse(stock('atlascontainer'))
    i3 = path_crc(T + 'buttonsps3/textures/ps3buttons.tga'); i4 = path_crc(T + 'buttonsps4/textures/ps4buttons.tga')
    e3 = dict(ents)[i3]; assert i4 not in dict(ents)
    e4 = bytearray(struct.pack('>I', i4) + e3[4:])
    WIN = {2: (336, 48, 512, 136), 5: (336, 215, 512, 303)}      # R1, L1 on the 512x512 PS4 sheet
    o = 12
    for _ in range(struct.unpack_from('>I', e4, 8)[0]):
        k, n = struct.unpack_from('>II', e4, o); o += 8
        if k in WIN:
            u0, v0, u1, v1 = struct.unpack_from('>4f', e4, o)
            assert abs((u1 - u0) / (v1 - v0) - 176 / 88) < 0.01      # same shape as the PS3 strip
            struct.pack_into('>4f', e4, o, *(c / 512 for c in WIN[k]))
        o += 8 * n
    ents = sorted(ents + [(i4, bytes(e4))])
    base['atlascontainer'] = struct.pack('>II', z, len(ents)) + b''.join(e for _, e in ents)
    # ---- PS4 tutorial bubbles
    nb = 0
    for k in sorted(st.ents):
        m = re.match(re.escape(B) + r'(world/common/ui/maintuto/commontuto/.+)_ps3(2d)?\.act\.ckd$', k)
        if not m: continue
        base[m.group(1) + '_ps4' + (m.group(2) or '') + '.act'] = repath_all(ps4_text(st.read(k))); nb += 1
    assert nb == 90, nb
    # ---- the Xbox files -> PS4 files
    FACE = {'a': ('ps4_buttons', 1), 'b': ('ps4_buttons', 4), 'x': ('ps4_buttons', 3), 'y': ('ps4_buttons', 0),
            'lb': ('ps4_longbuttons', 5), 'rb': ('ps4_longbuttons', 2), 'start': ('ps4_buttons', 6), 'rt': ('ps4_buttons', 8),
            'lt': ('ps4_buttons', 7)}   # 7: the Share tile, holding L2 (add_l2)
    for b, (tpl, tile) in FACE.items():
        for s3 in ('', '3d'):
            p = T + 'buttons360/%s_button%s.act' % (b, s3); x = stock(p)
            x = repath(x, T + 'buttons360/component/360_buttons%s.tpl' % s3, T + 'buttonsps4/component/%s%s.tpl' % (tpl, s3))
            x = set_tile(x, tile)
            if b == 'start' and s3 == '':
                assert struct.unpack_from('>ff', x, 8) == (1.0, 1.0); x = x[:8] + struct.pack('>ff', 1.2, 1.2) + x[16:]
            on[p] = x
    for k in sorted(st.ents):
        if k.startswith(B + T + 'buttons360/') and re.search(r'/(joyleft|joyright|dpad)_', k):
            x = st.read(k)
            if b'buttons_pack_xbox_001' not in x: continue
            for e in ('.pbk', '_0.tga'):
                x = repath(x, 'world/common/ui/buttons/animation/buttons_pack_xbox_001' + e, 'world/common/ui/buttons/animation/buttons_pack_ps4_001' + e)
            on[k[len(B):-4]] = x
    for v in ('', '2d', '_swim', '_swim2d'):
        p = 'world/common/ui/classicpadtutoxbox/classicpadtutoxbox%s.act' % v; x = stock(p)
        c = 'world/common/ui/classicpadtutoxbox/components/'; i = x.index(c.encode()) + len(c)
        n = struct.unpack_from('>I', x, i)[0]; nm = x[i + 4:i + 4 + n].decode()
        x = repath(x, c + nm, 'world/common/ui/classicpadtutops4/components/' + nm.replace('classicpadtutoxbox', 'classicpadtutops4'))
        t = TXT.search(stock('world/common/ui/classicpadtutops3/classicpadtutops3%s.act' % v)); y = TXT.search(x)
        on[p] = ps4_text(x[:y.start(1)] + t.group(1) + x[y.end(1):])
    for k in sorted(st.ents):
        m = re.match(re.escape(B) + r'(world/common/ui/maintuto/commontuto/.+)_xbox(2d)?\.act\.ckd$', k)
        if m and m.group(1) + '_ps4' + (m.group(2) or '') + '.act' in base:
            on[k[len(B):-4]] = base[m.group(1) + '_ps4' + (m.group(2) or '') + '.act']
    assert len(on) == 137, len(on)
    # ---- every actor a PS4 text names exists
    have = {k[len(B):-4] for k in st.ents} | set(base)
    for e in texts.values():
        for v in e.values():
            for a in re.findall(rb'\[actor:([^\]]+)\]', v): assert a.decode().lower() in have, a
    # ---- write the layer (files/added_files/Bundle_PC.ipk/..., ubiart-loc/)
    files = dict(base); files.update(on)
    for p, x in files.items():
        f = os.path.join(OUT, 'files', 'added_files', 'Bundle_PC.ipk', *(B + p + '.ckd').split('/'))
        os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'wb').write(x)
    loc = os.path.join(OUT, 'ubiart-loc'); os.makedirs(loc, exist_ok=True)
    for lang, e in sorted(texts.items()):
        open(os.path.join(loc, lang + '.txt'), 'w', encoding='utf-8', newline='\n').write(
            ''.join(f'{i}={v.decode("utf-8").replace(chr(10), chr(92) + "n")}\n' for i, v in sorted(e.items())))
    # the mod's icon in Rayman Control Panel: the PS4 button sheet, as DualShock 3 HUD's icon is the PS3 sheet
    from texcompare import decode
    w, h, px = decode(files[T + 'buttonsps4/textures/ps4buttons.tga'])
    open(os.path.join(OUT, 'thumbnail.png'), 'wb').write(png_stored(w, h, b''.join(bytes(px[(x, y)]) for y in range(h) for x in range(w))))
    print(f'PS4 prompts: {len(files)} files ({len(base)} PS4 files incl. {nb} tutorial bubbles, {len(on)} Xbox files '
          f'pointed at them), {len(ps_ids)} texts x {len(texts)} languages')


if __name__ == '__main__':
    main()
