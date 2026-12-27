"""Build the Nintendo Switch button prompts mods from the stock PC game and a Switch romfs dump.

usage: python switch_prompts.py <PC game folder> <Switch romfs folder> <output mod folder> [pro|handheld]
  pro:      Switch Pro Controller HUD (icons in trc/buttonsswitchpro, Pro Controller tutorial pad switch_propadtuto)
  handheld: Switch Handheld HUD (icons in trc/buttonsswitch, Switch console tutorial pad switch_handheldtuto)
Both have the same icons and texts; only one prompt mod should be on at a time.

The Switch version keeps its prompts in folders of its own (trc/buttonsswitch, switch_*tuto) next to the PC's Xbox and
PS3 ones. These mods do the same on PC, so nothing the game already has is changed except the Xbox prompt files, which
are pointed at the Switch files (as the PS4 and DualShock 3 prompt mods do):
  - the icon folder: the Switch icon sheet (switchbuttons.tga, converted to PC DDS), its templates and the "default"
    (Pro Controller / Joy-Con pair / handheld) actors the Switch tutorial texts name; atlascontainer.ckd gets the
    sheet's 18-tile layout (the Switch's own) plus L and R cut to their art (drawn as tall as the PS L1/R1);
    "-/+" (Start, one 243x168 picture) gets a template of its shape;
  - the tutorial pad (texture, sprite bank, skeleton, animations);
  - <name>_switch_default[2d].act tutorial bubbles with the Switch tutorial texts (ubiart-loc, Switch id + SHIFT);
  - the Xbox files pointed at them by position, as on Switch: A->B, B->A, X->Y, Y->X, LB->L, RB->R, LT->ZL, RT->ZR,
    Start->-/+; the Xbox tutorial pad -> the Switch pad; the Xbox tutorial bubbles -> the Switch ones.
Sticks and d-pad keep the PC's own (Xbox) stick art: the Switch's stick sprite bank is laid out differently.

Format notes (Switch engine -> PC engine), each checked on a control pair (a file both versions have):
  .anm: version byte 0x24 -> 0x22, engine stamp and skeleton signature in the footer;
  .skl: the PC Xbox pad's layout, bone ids relabelled by bone (skl_port);  .pbk: same layout as a PC file (Pro pad: the
  Xbox pad's; handheld: the PS3 stick bank's), version and internal ids from the PC file (as for the DS4 pad);
  .act/.tpl: built from PC files (the pad's: the PS3 pad's, renamed);
  textures: NVN block-linear -> DDS (port-tools/tex.py), TEX header version 0x0D and cook tag from a PC texture.
"""
import os, re, sys, json, struct, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from stock import Stock
from rcp_library import path_crc, LOC_LANG
import ipk

GAME, NX, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
MODE = sys.argv[4] if len(sys.argv) > 4 else 'pro'           # pro: Pro Controller | handheld: Switch console
assert MODE in ('pro', 'handheld'), MODE
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'port-tools'))
import tex

B, BN = 'cache/itf_cooked/pc/', 'cache/itf_cooked/nn/'
T = 'world/common/ui/trc/'
NSW = T + 'buttonsswitch/'          # the Switch's folder
SW = T + ('buttonsswitchpro/' if MODE == 'pro' else 'buttonsswitch/')     # this mod's icon folder
NPADN = 'switch_propadtuto' if MODE == 'pro' else 'switch_handheldtuto'   # the Switch's tutorial pad
PADN = sys.argv[5] if len(sys.argv) > 5 else NPADN                       # this mod's name for it
NPAD, PAD, XPAD = 'world/common/ui/%s/' % NPADN, 'world/common/ui/%s/' % PADN, 'world/common/ui/classicpadtutoxbox/'
# PC/Switch control pair with the pad's sprite bank layout: the Xbox pad's for the Pro pad (same template), the PS3 stick
# bank's for the handheld pad (same 10 pieces, same layout)
PBK_CTL = ('world/common/ui/classicpadtutoxbox/animation/classicpadtutoxbox_a1.pbk' if MODE == 'pro'
           else 'world/common/ui/buttons/animation/buttons_pack_ps3_001.pbk')
SHIFT = 6000
TXT = re.compile(rb'\x00\x00\x00\x04Text\x00\x00(..)', re.S)
TILE = re.compile(rb'\xff\xff\xff\xff\xff\xff\xff\xff(....)\x3f\x80\x00\x00\x3f\x80\x00\x00', re.S)
st = Stock(GAME)

nxf = {}
for a in ('bundle_nn.ipk', 'persistentloading_nn.ipk'):
    r = ipk.read_ipk(os.path.join(NX, a)); h = open(os.path.join(NX, a), 'rb')
    for f in r['files']: nxf.setdefault(f['path'], (h, r['base'], f))


def nx(p):
    h, b, f = nxf[BN + p + '.ckd']; h.seek(b + f['off']); d = h.read(f['csize'] or f['size'])
    return zlib.decompress(d) if f['csize'] else d


def pc(p): return st.read(B + p + '.ckd')


def loc(d):
    nl = struct.unpack_from('>I', d, 0)[0]; o = 4; L = {}
    for _ in range(nl):
        lang, n = struct.unpack_from('>II', d, o); o += 8; e = {}
        for _ in range(n):
            i, ln = struct.unpack_from('>II', d, o); o += 8; e[i] = d[o:o + ln]; o += ln
        L[lang] = e
    return L


def tid(d):
    m = TXT.search(d); return struct.unpack('>H', m.group(1))[0] if m else None


def set_tid(d, i):
    m = TXT.search(d); return d[:m.start(1)] + struct.pack('>H', i) + d[m.end(1):]


def triples(d):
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
        if struct.unpack_from('>I', d, at)[0] == path_crc(p): out.append((o, at + 4, p))
    return out


def ser(path):
    d, n = path.rsplit('/', 1); d += '/'
    return struct.pack('>I', len(d)) + d.encode() + struct.pack('>I', len(n)) + n.encode() + struct.pack('>I', path_crc(path))


def repath_map(d, fn):
    """rewrite every serialized path p as fn(p) (lengths may change), and the ids the file keeps of it elsewhere"""
    tr = triples(d); out = bytearray(); last = 0; chg = {}
    for s, e, p in tr:
        q = fn(p); out += d[last:s] + ser(q); last = e
        if q != p: chg[path_crc(p)] = path_crc(q)
    out = bytes(out + d[last:])
    for i, j in chg.items():
        out = out.replace(struct.pack('>I', i), struct.pack('>I', j))
    assert len(triples(out)) == len(tr), 'a path lost its id'
    return out


def port_ids(pc_x, nx_x, nx_new):
    """nx_new (same layout as nx_x) in PC form: every byte where the PC and Switch versions of the control file differ
    (version, internal ids) comes from the PC control file"""
    assert len(pc_x) == len(nx_x) == len(nx_new), (len(pc_x), len(nx_x), len(nx_new))
    return bytes(p if p != x else n for p, x, n in zip(pc_x, nx_x, nx_new))


def skl_port(pc_x, nx_x, nx_new):
    """.skl: like port_ids, but the bone ids are relabelled by bone, not by position: bone k's own id sits at 192 + 17k
    (10 bones); every other id is a reference to a bone (parent), which a skeleton may point elsewhere than the
    control's (the Switch Pro pad hangs bone 6 on bone 2, the Xbox pad on bone 1). PC ids = the PC control's for that bone."""
    assert len(pc_x) == len(nx_x) == len(nx_new) and struct.unpack_from('>I', nx_x, 4)[0] == 10
    own = lambda d, k: d[192 + 17 * k:196 + 17 * k]
    for k in range(10): assert struct.unpack('>I', own(pc_x, k))[0] - struct.unpack('>I', own(pc_x, 0))[0] == 0x30 * k
    xmap = {own(nx_x, k): own(pc_x, k) for k in range(10)}; nmap = {own(nx_new, k): own(pc_x, k) for k in range(10)}
    out = bytearray(port_ids(pc_x, nx_x, nx_new))
    for o in range(len(nx_x) - 3):
        w = nx_x[o:o + 4]
        if w in xmap and pc_x[o:o + 4] == xmap[w]:                   # a bone id (own or reference) in the control
            v = nx_new[o:o + 4]; assert v in nmap, (o, v.hex()); out[o:o + 4] = nmap[v]
    return bytes(out)


def anm_port(d, pc_ctl):
    """Switch .anm -> PC: version byte 0x24 -> 0x22; the last 16 bytes are u32 0, engine stamp, skeleton signature,
    u32 count: stamp and signature from the PC file of the same skeleton (the ported skeleton keeps the PC ids)"""
    assert d[3] == 0x24 and d[-12:-8] == bytes.fromhex('01d2b856'), d[:4].hex()
    assert pc_ctl[3] == 0x22 and pc_ctl[-12:-8] == bytes.fromhex('01ce8224')
    return d[:3] + b'\x22' + d[4:-12] + pc_ctl[-12:-4] + d[-4:]


def tex_port(nxd, pc_like):
    d, info = tex.convert(nxd); d = bytearray(d)
    d[0x28:0x2C] = pc_like[0x28:0x2C]
    struct.pack_into('>I', d, 0x0C, len(d) - 0x34); struct.pack_into('>I', d, 0x18, len(d) - 0x34)
    return bytes(d), info


def atlas_parse(d):
    u = lambda o: struct.unpack_from('>I', d, o)[0]
    z, n = struct.unpack_from('>II', d, 0); o = 8; ents = []
    for _ in range(n):
        s = o; nt = u(o + 8); o += 12
        for _ in range(nt): o += 8 + 8 * u(o + 4)
        m = u(o); o += 4
        for _ in range(m):
            o += 8; o += 4 + u(o); o += 4 + 8 * u(o); o += 4 + 12 * u(o)
        ents.append((u(s), d[s:o]))
    assert o == len(d)
    return z, ents


def png_stored(w, h, rgba):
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
    from texcompare import decode
    base, on = {}, {}
    NL = loc(open(os.path.join(NX, 'enginedata', 'localisation', 'localisation.loc8'), 'rb').read())
    need = {}      # Switch text id -> new PC id

    # ---- the icon sheet, its tile layout and templates
    sheet, info = tex_port(nx(NSW + 'textures/switchbuttons.tga'), pc(T + 'buttonsps3/textures/ps3buttons.tga'))
    assert (info['w'], info['h']) == (1024, 512)
    base[SW + 'textures/switchbuttons.tga'] = sheet
    w, h, px = decode(sheet)
    zx, ents = atlas_parse(pc('atlascontainer')); E = dict(ents)
    _, nents = atlas_parse(nx('atlascontainer')); ne = dict(nents)[path_crc(NSW + 'textures/switchbuttons.tga')]
    nt = struct.unpack_from('>I', ne, 8)[0]; assert nt == 18
    tiles = []; o = 12
    for _ in range(nt):
        k, n = struct.unpack_from('>II', ne, o); assert n == 2; tiles.append((k, ne[o + 8:o + 24])); o += 8 + 8 * n
    # L and R (tiles 8, 2) sit small in their square tiles: two more tiles cut exactly around their art (every pixel with
    # any alpha), the same size for both, drawn by a template of that shape as tall as the PS L1/R1 (no crop, no stretch)
    def bbox(x0, y0, x1, y1):
        xs = [x for x in range(x0, x1) if any(px[(x, y)][3] for y in range(y0, y1))]
        ys = [y for y in range(y0, y1) if any(px[(x, y)][3] for x in range(x0, x1))]
        return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1
    bb = {2: bbox(341, 1, 510, 170), 8: bbox(341, 171, 510, 340)}
    LW = max(b[2] - b[0] for b in bb.values()); LH = max(b[3] - b[1] for b in bb.values())
    LONG = {}
    for k, t in ((2, 18), (8, 19)):
        x0, y0, x1, y1 = bb[k]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        tiles.append((t, struct.pack('>4f', (cx - LW / 2) / 1024, (cy - LH / 2) / 512, (cx + LW / 2) / 1024, (cy + LH / 2) / 512)))
        LONG[k] = t
    i_sw = path_crc(SW + 'textures/switchbuttons.tga'); assert i_sw not in E
    entry = struct.pack('>III', i_sw, 0xc, len(tiles)) + b''.join(struct.pack('>II', k, 2) + v for k, v in tiles) + struct.pack('>I', 0)
    ents = sorted(ents + [(i_sw, entry)])
    base['atlascontainer'] = struct.pack('>II', zx, len(ents)) + b''.join(e for _, e in ents)
    for s3 in ('', '3d'):
        x = pc(T + 'buttonsps3/component/ps3_buttons%s.tpl' % s3)
        x = repath_map(x, lambda p: SW + 'textures/switchbuttons.tga' if p == T + 'buttonsps3/textures/ps3buttons.tga' else p)
        base[SW + 'component/switch_buttons%s.tpl' % s3] = x
        # "-/+" (tile 12, 243x168): the same template with a quad of the tile's shape, so it isn't squeezed
        qw, qh = struct.unpack_from('>ff', x, len(x) - 16); assert qw == qh and qw in (1.0, 64.0), (qw, qh)   # quad size (2D px / 3D units)
        base[SW + 'component/switch_widebuttons%s.tpl' % s3] = x[:-16] + struct.pack('>f', qw * 243 / 168) + x[-12:]
        base[SW + 'component/switch_longbuttons%s.tpl' % s3] = x[:-16] + struct.pack('>f', qw * LW / LH) + x[-12:]

    def button(tile, s3, scale=None):
        tpl = 'switch_widebuttons' if tile == 12 else 'switch_longbuttons' if tile in LONG else 'switch_buttons'
        tile = LONG.get(tile, tile); x = pc(T + 'buttons360/a_button%s.act' % s3)
        x = repath_map(x, lambda p: SW + 'component/%s%s.tpl' % (tpl, s3) if 'buttons360/component/' in p else p)
        m = list(TILE.finditer(x))[-1]; x = x[:m.start(1)] + struct.pack('>I', tile) + x[m.end(1):]
        if scale: assert struct.unpack_from('>ff', x, 8) == (1.0, 1.0); x = x[:8] + struct.pack('>ff', scale, scale) + x[16:]
        return x
    # Switch actors (the Switch texts name these); tiles from the Switch's own actors
    SWT = {'x': 0, 'b': 1, 'r': 2, 'y': 6, 'a': 7, 'l': 8, 'zl': 13, 'zr': 14}
    for k in sorted(nxf):
        m = re.match(re.escape(BN + NSW) + r'act/default/(\w+?)_button(3d)?\.act\.ckd$', k)
        if m:
            d = nx(k[len(BN):-4]); t = struct.unpack('>I', list(TILE.finditer(d))[-1].group(1))[0]
            assert SWT[m.group(1)] == t, (m.group(1), t)
    for b, t in SWT.items():
        for s3 in ('', '3d'): base[SW + 'act/default/%s_button%s.act' % (b, s3)] = button(t, s3)
    for k in sorted(st.ents):
        m = re.match(re.escape(B + T) + r'buttons360/(joyleft_\w+)\.act\.ckd$', k)
        if m: base[SW + 'act/default/%s.act' % m.group(1)] = st.read(k)
    # Xbox -> Switch by position, as the Switch texts map them
    # Menus and the HUD use the Xbox prompt files (the game's text icon config points there); the Switch shows its single
    # Joy-Con icons there: four dots, the one to press lit (tiles 3 top, 4 bottom, 9 left, 10 right). Bumpers, triggers
    # and -/+ keep their pictures. Tutorials name the Switch letter actors directly (below), as on the Switch.
    FACE = {'a': 4, 'b': 10, 'x': 9, 'y': 3, 'lb': 8, 'rb': 2, 'lt': 13, 'rt': 14, 'start': 12}
    for b, t in FACE.items():
        for s3 in ('', '3d'): on[T + 'buttons360/%s_button%s.act' % (b, s3)] = button(t, s3)

    # ---- the Pro Controller tutorial pad (Switch art and animations, PC file forms)
    # Template and actors: the PC PS3 pad's, renamed (the Switch built its pads on the PS3 pad's template). Tested in game:
    # the Pro pad (same-length name) and the handheld pad (2 letters longer) both draw; a renamed copy of the PC Xbox
    # pad's template did not draw.
    N = lambda f: PAD + 'animation/' + f
    NN = lambda f: NPAD + 'animation/' + f
    X = lambda f: XPAD + 'animation/' + f
    padtex, info = tex_port(nx(NN(NPADN + '_a1.tga')), pc(X('classicpadtutoxbox_a1.tga')))
    base[N(PADN + '_a1.tga')] = padtex
    for f, ctl_p, fn in ((PADN + '_a1.pbk', PBK_CTL, port_ids), (PADN + '_squeleton.skl', X('classicpadtutoxbox_squeleton.skl'), skl_port)):
        ctl = fn(pc(ctl_p), nx(ctl_p), nx(ctl_p)); assert ctl == pc(ctl_p), f + ': control port differs'
        base[N(f)] = fn(pc(ctl_p), nx(ctl_p), nx(NN(f.replace(PADN, NPADN))))
    for a in ('appear', 'disappear', 'stand'):
        ctl = anm_port(nx(X(a + '.anm')), pc(X(a + '.anm')))
        if len(ctl) == len(pc(X(a + '.anm'))): assert ctl == pc(X(a + '.anm')), a + ': control port differs'
        d = anm_port(nx(NN(a + '.anm')), pc(X(a + '.anm')))      # skeleton signature as in the ported .skl
        base[N(a + '.anm')] = d if PADN == NPADN else repath_map(d, lambda q: q.replace(NPAD, PAD).replace(NPADN, PADN))
    P3 = 'world/common/ui/classicpadtutops3/'

    def from_ps3(d):
        if len(PADN) == len('classicpadtutops3'):            # same length: byte for byte
            old = triples(d); new = bytearray(d.replace(b'classicpadtutops3', PADN.encode())); chg = {}
            for s0, e0, q in old:
                r = q.replace('classicpadtutops3', PADN)
                if r != q: struct.pack_into('>I', new, e0 - 4, path_crc(r)); chg[path_crc(q)] = path_crc(r)
            new = bytes(new)
            for i, j in chg.items(): new = new.replace(struct.pack('>I', i), struct.pack('>I', j))
            assert len(new) == len(d) and len(triples(new)) == len(old)
        else:
            new = repath_map(d, lambda q: q.replace('classicpadtutops3', PADN))
        assert b'classicpadtutops3' not in new
        return new
    for s in ('', '2d'):
        base[PAD + 'components/%s%s.tpl' % (PADN, s)] = from_ps3(pc(P3 + 'components/classicpadtutops3%s.tpl' % s))
    for v in ('', '2d', '_swim', '_swim2d'):
        t = tid(nx(NPAD + '%s%s.act' % (NPADN, v))); need[t] = t + SHIFT
        base[PAD + '%s%s.act' % (PADN, v)] = set_tid(from_ps3(pc(P3 + 'classicpadtutops3%s.act' % v)), t + SHIFT)
        x = repath_map(pc(XPAD + 'classicpadtutoxbox%s.act' % v), lambda p: p.replace(XPAD + 'components/classicpadtutoxbox', PAD + 'components/' + PADN))
        on[XPAD + 'classicpadtutoxbox%s.act' % v] = set_tid(x, t + SHIFT)

    # ---- tutorial bubbles: <name>_switch_default[2d].act with the Switch texts
    nb = 0
    for k in sorted(nxf):
        m = re.match(re.escape(BN) + r'(world/common/ui/maintuto/commontuto/.+)_switch_default(2d)?\.act\.ckd$', k)
        if not m: continue
        xb = m.group(1) + '_xbox' + (m.group(2) or '') + '.act'
        assert B + xb + '.ckd' in st.ents, xb
        x = pc(xb); t = tid(nx(k[len(BN):-4]))
        if t is not None: need[t] = t + SHIFT; x = set_tid(x, t + SHIFT)
        else: assert tid(x) is None, xb
        p = m.group(1) + '_switch_default' + (m.group(2) or '') + '.act'
        base[p] = x; on[xb] = x; nb += 1
    assert nb == 88, nb

    # ---- texts
    PCL = loc(open(os.path.join(GAME, 'EngineData', 'Localisation', 'localisation.loc8'), 'rb').read())
    taken = set().union(*[set(e) for e in PCL.values()]) | set(range(6485, 8007)) | set(range(9802, 10485))
    assert not taken & set(need.values()) and max(need.values()) < 65536
    have = {k[len(B):-4] for k in st.ents} | set(base)
    texts = {}
    for lang, e in NL.items():
        if lang not in LOC_LANG: continue
        out = {}
        for i, j in need.items():
            if i not in e: continue
            v = re.sub(rb'\[actor:([^\]]+)\]', lambda m: b'[actor:' + m.group(1).lower().replace(NSW.encode(), SW.encode()) + b']', e[i])
            for a in re.findall(rb'\[actor:([^\]]+)\]', v): assert a.decode() in have, (i, a)
            out[j] = v
        texts[LOC_LANG[lang]] = out
    # the stock texts outside the tutorial bubbles that name Xbox actors directly ("Press A to jump", ...): Switch letters
    LET = {'a': 'b', 'b': 'a', 'x': 'y', 'y': 'x', 'lb': 'l', 'rb': 'r', 'lt': 'zl', 'rt': 'zr'}
    def sw_letters(v):
        def f(m):
            n, d3 = m.group(1).decode().lower(), (m.group(2) or b"").decode()
            if n.startswith(('joyleft', 'joyright', 'dpad')): return (SW + 'act/default/%s%s.act' % (n, d3)).encode() if n.startswith('joyleft') else m.group(0)
            b = n[:-len('_button')]; assert b in LET, n
            return (SW + 'act/default/%s_button%s.act' % (LET[b], d3)).encode()
        return re.sub(rb'(?i)world/common/ui/trc/buttons360/([a-z_]+?)(3d)?\.act', f, v)
    replaced = {tid(st.read(k)) for k in st.ents if re.search(r'commontuto/.+_xbox(2d)?\.act\.ckd$', k)
                or re.search(r'classicpadtutoxbox/classicpadtutoxbox.*\.act\.ckd$', k)}
    n_over = 0
    for lang, e in PCL.items():
        if lang not in LOC_LANG: continue
        for i, v in e.items():
            if i not in replaced and b'buttons360/' in v.lower():
                nv = sw_letters(v)
                for a in re.findall(rb"\[actor:([^\]]+)\]", nv): assert a.decode().lower() in have, (i, a)
                texts.setdefault(LOC_LANG[lang], {})[i] = nv; n_over += 1
    assert n_over == 8 * len(LOC_LANG), n_over
    assert set(texts) == set(LOC_LANG.values()), sorted(texts)
    assert len(texts['en-US']) == len(need) + 8, (len(texts['en-US']), len(need))

    # ---- write
    files = dict(base); files.update(on)
    for p, x in files.items():
        f = os.path.join(OUT, 'files', 'added_files', 'Bundle_PC.ipk', *(B + p + '.ckd').split('/'))
        os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'wb').write(x)
    lp = os.path.join(OUT, 'ubiart-loc'); os.makedirs(lp, exist_ok=True)
    for lang, e in sorted(texts.items()):
        open(os.path.join(lp, lang + '.txt'), 'w', encoding='utf-8', newline='\n').write(
            ''.join(f'{i}={v.decode("utf-8").replace(chr(10), chr(92) + "n")}\n' for i, v in sorted(e.items())))
    open(os.path.join(OUT, 'thumbnail.png'), 'wb').write(png_stored(w, h, b''.join(bytes(px[(x, y)]) for y in range(h) for x in range(w))))
    print(f'Switch prompts: {len(files)} files ({len(base)} Switch files incl. {nb} tutorial bubbles, {len(on)} Xbox files '
          f'pointed at them), {len(need)} texts x {len(texts)} languages; L/R windows {LW}x{LH}')


if __name__ == '__main__':
    main()
