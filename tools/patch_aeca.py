"""Make a patched copy of 'All Exclusive Characters Added [SL]' v1.2.1 that fixes the issues found by the static tests.

usage: python -I patch_aeca.py <extracted original mod folder> <output folder> <game folder>
       (game folder: the PC game, stock or modded through a mod library; fix 8 reads 6 stock trail files from it)

Fixes:
  1. Animation packs (.pbk.ckd) with Switch version 0x12 -> PC version 0x10 (layout is identical; only the version differs).
  2. Ray Splinter textures with a Switch TEX header -> PC header (version 0x0D, PC DXT5 cook tag 3129e667).
  3. (Removed: the Dark Teensy header size is correct. The header width/height is the size the pixel counts refer to,
     and 8% of stock textures declare a larger size than their DDS image. Run fix_texture_stats.py afterwards instead.)
  4. gameconfig: Ray Vaas / Far Glob name-table entries 0xFFFFFFFF -> text ids 6490 / 6492 (as on Switch).
  5. gameconfig: Avelina's unlock rule used another costume's condition id -> Switch value 0x8116DA18.
  6. Rayman costume bone sets: the mod gave four costumes the default bone-set id 0x0E28F0A1. Back to the Switch values
     (all defined in PC's rayman_template1.skl): Ray Plumber 0xCC507965 (without it his cap wings are not drawn while
     floating), Splinter Ray 0xBFE58365, Funky Ray 0xA3C50130; Ray of Persia has none on Switch (flag 0, id 0xFFFFFFFF).
  7. aeca_actor_patches.json: exact byte replacements (each must match once) taken from the Switch files:
     Glob Plumber (globox_luigi) got another costume's piece-swap list -> his own 16-entry list with bone set
     0xE7CAF546; his duck form's empty list -> his one entry; bone-set switch off (as on Switch) for Globox Splinter
     Cell, his duck and Moskito forms, and Ray of Persia's duck and Moskito forms.
  8. aeca_trails.json: teleport trails as on Switch. 6 Switch-only trails (Ray Plumber, Assassin Ray, Funky Ray,
     Splinter Ray, Glob Plumber, Avelina) are each a stock trail with other colours: built as the stock PC trail with
     the Switch colour bytes (method checked on the 21 trails both versions have: 380 of 380 rebuilt exactly). 9 actors
     point to their Switch trail (the other 3 trails exist on PC: Ray Vaas, Far Glob, Ray of Persia).
"""
import os, sys, shutil, struct, re

SRC, DST, GAME = sys.argv[1], sys.argv[2], sys.argv[3]
if os.path.exists(DST):
    sys.exit(f'output folder already exists: {DST}')
shutil.copytree(SRC, DST)
ROOT = os.path.join(DST, 'files', 'added_files', 'Bundle_PC.ipk', 'cache', 'itf_cooked', 'pc')
log = []
u32 = lambda d, o: struct.unpack_from('>I', d, o)[0]

def rw(path, fn):
    d = bytearray(open(path, 'rb').read())
    if fn(d) is not False:
        open(path, 'wb').write(d)

# 1 + 2 + 3
for dp, _, fs in os.walk(ROOT):
    for f in fs:
        p = os.path.join(dp, f)
        if f.endswith('.pbk.ckd'):
            def fix(d):
                if d[3] != 0x12: return False
                d[3] = 0x10; log.append(f'pbk version 0x12->0x10: {f}')
            rw(p, fix)
        elif f.endswith('.tga.ckd'):
            def fix(d):
                changed = False
                if d[4:8] != b'TEX\0' or d[0x34:0x38] != b'DDS ': return False
                if d[:4] == b'\x00\x00\x00\x17':
                    d[:4] = b'\x00\x00\x00\x0d'; changed = True
                    if d[0x28:0x2C] == bytes.fromhex('a9aab4d1'):
                        d[0x28:0x2C] = bytes.fromhex('3129e667')
                    log.append(f'texture header Switch->PC: {f}')
                return changed or False
            rw(p, fix)

# 4 + 5
gc = os.path.join(ROOT, 'enginedata', 'gameconfig', 'gameconfig.isg.ckd')
def fixgc(d):
    for crc, tid, who in (('33cea0b6', 6490, 'Ray Vaas'), ('7e67e849', 6492, 'Far Glob')):
        pat = bytes.fromhex('0000000c' + crc + 'ffffffff')
        n = d.count(pat)
        if n != 1: sys.exit(f'expected one name entry for {who}, found {n}')
        i = d.find(pat); struct.pack_into('>I', d, i + 8, tid)
        log.append(f'gameconfig: {who} name id 0xffffffff -> {tid}')
    # Avelina (costumebarbaraassassin) crc from the costume list
    CD = b'world/home/actor/costumes/'
    crc = None
    for m in re.finditer(re.escape(struct.pack('>I', len(CD)) + CD), d):
        n = u32(d, m.start() + 4 + len(CD))
        if d[m.start() + 8 + len(CD):m.start() + 8 + len(CD) + n] == b'costumebarbaraassassin.act':
            crc = bytes(d[m.start() - 4:m.start()])
    if crc is None: sys.exit('Avelina costume entry not found')
    pat = b'\x00\x00\x00\x1c' + crc + bytes.fromhex('00000003000000003c8ad93700000004')
    n = d.count(pat)
    if n != 1: sys.exit(f'expected one Avelina unlock rule, found {n}')
    i = d.find(pat); d[i + 16:i + 20] = bytes.fromhex('8116da18')
    log.append('gameconfig: Avelina unlock condition 0x3c8ad937 -> 0x8116da18')
rw(gc, fixgc)

# 6
BONESET = bytes.fromhex('ffffffff000000000e28f0a1ffffffff00000001a08ca422')   # the id sits at +8
for act, bid, flag in (('rayman_mario.act', 'cc507965', None), ('rayman_splinter.act', 'bfe58365', None),
                       ('rayman_bonusappli.act', 'a3c50130', None), ('rayman_pop.act', 'ffffffff', 0)):
    def fixbs(d, act=act, bid=bid, flag=flag):
        n = d.count(BONESET)
        if n != 1: sys.exit(f'expected one bone-set id in {act}, found {n}')
        i = d.find(BONESET); d[i + 8:i + 12] = bytes.fromhex(bid)
        if flag is not None:              # the bone-set switch flag 20 bytes before (Switch: off for Ray Pop)
            if u32(d, i - 20) != 1: sys.exit(f'unexpected bone-set flag in {act}')
            struct.pack_into('>I', d, i - 20, flag)
        log.append(f'{act}: bone-set id 0x0e28f0a1 -> 0x{bid}' + ('' if flag is None else f', flag 1 -> {flag}'))
    rw(os.path.join(ROOT, 'world', 'common', 'playablecharacter', 'rayman', act + '.ckd'), fixbs)

# 7
import json
for q in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aeca_actor_patches.json'))):
    def fixq(d, q=q):
        old, new = bytes.fromhex(q['old']), bytes.fromhex(q['new'])
        n = d.count(old)
        if n != 1: sys.exit(f"expected one match in {q['file']}, found {n}")
        i = d.find(old); d[i:i + len(old)] = new
        log.append(f"{os.path.basename(q['file'])}: {q['what']}")
    rw(os.path.join(ROOT, *q['file'].split('/')) + '.ckd', fixq)

# 8
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stock import Stock
TRL = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aeca_trails.json')))
st = Stock(GAME)
for q in TRL['trails']:
    d = bytearray(st.read('cache/itf_cooked/pc/' + q['base'] + '.ckd'))
    if len(d) != 8749: sys.exit(f"unexpected stock trail {q['base']}")
    for o, b in q['bytes']: d[o] = int(b, 16)
    out = os.path.join(ROOT, *q['file'].split('/')) + '.ckd'
    if os.path.exists(out): sys.exit(f'already in the mod: {out}')
    os.makedirs(os.path.dirname(out), exist_ok=True); open(out, 'wb').write(d)
    log.append(f"new {os.path.basename(q['file'])}: stock {os.path.basename(q['base'])} with Switch colours")
for q in TRL['actors']:
    def fixt(d, q=q):
        old, new = bytes.fromhex(q['old']), bytes.fromhex(q['new'])
        n = d.count(old)
        if n != 1: sys.exit(f"expected one trail in {q['file']}, found {n}")
        i = d.find(old); d[i:i + len(old)] = new
        log.append(f"{os.path.basename(q['file'])}: {q['what']}")
    rw(os.path.join(ROOT, *q['file'].split('/')) + '.ckd', fixt)

# metadata
mp = os.path.join(DST, 'metadata.jsonc')
t = open(mp, encoding='utf-8').read()
t = t.replace('"name": "All Exclusive Characters Added [SL]"', '"name": "All Exclusive Characters Added [SL] (patched)"', 1)
t = t.replace('"changelog": [', '"changelog": [\n\t\t{\n            "version": "1.2.1",\n            "date": "2026-11-26",\n            "description": "Local patch: PC versions for 82 Switch animation packs, PC headers for 4 Ray Splinter textures, Ray Vaas/Far Glob name ids, Avelina unlock condition, corrected pixel statistics in 32 texture headers, costume bone sets as on Switch for 11 character files (wings for Ray Plumber, piece swaps for Glob Plumber), teleport trails as on Switch (6 added)"\n\t\t},\n', 1)
open(mp, 'w', encoding='utf-8').write(t)

print(len(log), 'changes')
for l in log: print(' ', l)
