"""Turn the patched GameBanana mods into one Rayman Control Panel mod each, plus a small compatibility mod.

usage: python -I split_mods.py <src root> <output folder>

<src root> holds the patched mods in sub-folders named below (and _pc_originals for the byte-wise merge).
<output folder>/<mod id>/ gets metadata.jsonc, files/added_files/..., ubiart-loc/ and thumbnail.png where the mod
has them; <output folder>/pack.json lists the ids, highest priority first. Applied in that order (Rayman Control
Panel's Mod Loader or rcp_library.py) the game gets exactly the files of the earlier single merged pack.

Changes made here (the same ones the merged pack made):
  * 4 Fixes & Improvements 2.0 files left out (see EXCLUDE);
  * 2 textures a mod puts into Bundle_PC.ipk go to persistentLoading_PC.ipk, where PC loads them;
  * Switch-cooked animation files get the PC version byte;
  * costumeteensy_rosebonbon: Fixes & Improvements 2.0 and All Exclusive Characters Added edit different bytes of it;
    the compatibility mod holds the file with both edits (merged byte by byte against the stock file).
After this, build.py runs fix_texture_stats.py and fix_mipmaps.py on every mod folder.
"""
import os, sys, shutil, json, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcp_library import read_jsonc

SRC, OUT = sys.argv[1], sys.argv[2]
if os.path.exists(OUT): sys.exit(f'output exists: {OUT}')

GB = 'https://gamebanana.com/mods/'
# (folder, id, name, author, version, GameBanana mod, what was changed locally)  -- lowest priority first
LAYERS = [
    ('ps4', 'RLMergedPack.PS4Assets', 'Uncompressed PS4 Assets', 'icup321', '1.0.0', 490773,
     'PC header versions and platform tag for textures and sounds; 49 PS4-only sounds that never load and 2 sounds '
     'that are different edits from the PC versions removed.'),
    ('fa132', 'RLMergedPack.FixedAssets', 'Fixes & Improvements 1.3.2 (Fixed Assets)', 'Michu0204', '1.3.2', 483956,
     'Used as downloaded. Below Fixes & Improvements 2.0, so only the files 2.0 does not cover are used.'),
    ('fai', 'RLMergedPack.FixesImprovements', 'Fixes & Improvements 2.0.0 Alpha 5', 'Michu0204', '1.9.4', 483956,
     '2 lower-resolution textures left out; corrected texture header '
     'statistics and completed mipmap chains.'),
    ('aeca', 'RLMergedPack.ExclusiveCharacters', 'All Exclusive Characters Added [Switch Lightning]', 'raypro', '1.2.1', 656436,
     'PC version byte for 82 animation packs, PC headers for 4 Splinter Ray textures, Ray Vaas and Far Glob name ids, '
     'Avelina unlock condition, corrected texture header statistics, costume bone sets as on Switch (Ray Plumber\'s '
     'wings, Glob Plumber\'s piece swaps), teleport trails as on Switch.'),
    ('title', 'RLMergedPack.TitleScreen', 'Definitive Edition title screen (with subtext)', 'Blaster 3800', '1.0.0', 532904,
     'PC version numbers for the Switch-cooked logo animations and skeleton.'),
    # made for PC (no overlap with the mods above); None = used as downloaded
    ('music', 'RLMergedPack.SwitchMusicStele', 'Uncompressed Music + HD Rayman Stele (Switch/PS4)',
     'Ubisoft (console build), converted to PC', '1.0.0', 761425, None),
    # button prompts, both installed off (the overlay's Button prompts switch turns one on)
    ('ds3', 'RLMergedPack.DualShock3HUD', 'DualShock 3 HUD', 'icup321', '1.0.0', 34283, None),
    # built by tools/ps4_prompts.py from the stock game files and the PS4 art download (no download of its own)
    ('ps4prompts', 'RLMergedPack.PS4Prompts', 'DualShock 4 HUD',
     'L2MZ', '1.0.0', 761435, 'GENERATED'),
]
GENERATED_DESC = (
    'Swaps out the Xbox 360\'s button prompts with the PS4 controller\'s DualShock 4 button prompts in the HUD and '
    'tutorials, from the PS4 version: DualShock 4 button icons, PlayStation sticks '
    'and d-pad, the PlayStation tutorial bubbles and texts, and the DualShock 4 tutorial pad. As on the PS4 version, '
    'the PS4 files sit in folders of their own next to the PS3 ones the PC game already has (buttonsps4, '
    'classicpadtutops4), and the Xbox prompt files point at them. Off = the game\'s own Xbox prompts. '
    'Legends Enhanced\'s Options tab (Button prompts) turns it on and off.\n\nPart of Legendary Upgrade (Rayman Legends '
    'mod pack): built on your PC from your game\'s own files and the PS4 button art of GameBanana mod 761435.')
OFF_BY_DEFAULT = ['RLMergedPack.DualShock3HUD', 'RLMergedPack.PS4Prompts']
COMPAT_ID = 'RLMergedPack.Compatibility'
COMPAT_NEEDS = ['RLMergedPack.FixesImprovements', 'RLMergedPack.ExclusiveCharacters']
ARCH = {'bundle_pc.ipk': 'Bundle_PC.ipk', 'persistentloading_pc.ipk': 'persistentLoading_PC.ipk'}
SKIP_NAMES = {'desktop.ini', 'thumbs.db'}
EXCLUDE = {
    # (Alpha 5 removed the broken lum-cage backlight and the stray Babel Tower scene that Alpha 3 had)
    # F&I 2.0 (Alpha 3 and 5) swaps in the Switch build's half-resolution copy (1024x1024); stock PC is 2048x2048
    ('fai', 'cache/itf_cooked/pc/world/ocean/hangar/background/decoprops/mecapilar_atlas.tga.ckd'),
    # F&I 2.0 (Alpha 3 and 5) shrinks this flat-colour texture to 16x32; stock is 512x1024 and looks identical
    ('fai', 'cache/itf_cooked/pc/world/common/breakable/flyingprisonercage/animation/flyingprisonercage_b3_back.tga.ckd'),
}
# Alpha 3 put 2 textures in Bundle_PC.ipk that the game reads from persistentLoading_PC.ipk; Alpha 5 places them there
MOVE_TO_PERSISTENT = []
ROSE = ('Bundle_PC.ipk', 'cache/itf_cooked/pc/world/home/actor/costumes/components/costumeteensy_rosebonbon.tpl.ckd')
ARCHIVES_JSON = [{'id': 'UBIART_IPK', 'path': 'Bundle_PC.ipk'}, {'id': 'UBIART_IPK', 'path': 'persistentLoading_PC.ipk'}]


def three_way(base, a, b):
    """Apply edits base->a onto b; refuse if any edit region overlaps an edit base->b."""
    sb = difflib.SequenceMatcher(None, base, b, autojunk=False)
    bmap = [None] * (len(base) + 1); bedit = [False] * (len(base) + 1)
    for t, i1, i2, j1, j2 in sb.get_opcodes():
        for k in range(i1, i2 + (1 if t == 'equal' else 0)):
            if t == 'equal' and k < len(base) + 1: bmap[k] = j1 + (k - i1)
        if t != 'equal':
            for k in range(max(0, i1 - 1), min(len(base), i2 + 1)): bedit[k] = True
    out = bytearray(b)
    sa = difflib.SequenceMatcher(None, base, a, autojunk=False)
    for t, i1, i2, j1, j2 in reversed(sa.get_opcodes()):
        if t == 'equal': continue
        if any(bedit[max(0, i1 - 1):i2 + 1]) or bmap[i1] is None or (i2 > i1 and bmap[i2 - 1] is None):
            raise RuntimeError('overlapping edits')
        s = bmap[i1]; e = bmap[i2 - 1] + 1 if i2 > i1 else s
        out[s:e] = a[j1:j2]
    return bytes(out)


def layer_files(layer):
    files = {}
    root = os.path.join(SRC, layer, 'files', 'added_files')
    for arch in os.listdir(root):
        a = ARCH.get(arch.lower())
        if not a: sys.exit(f'{layer}: unexpected archive folder {arch}')
        for dp, _, fs in os.walk(os.path.join(root, arch)):
            for f in fs:
                if f.lower() in SKIP_NAMES: continue
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, os.path.join(root, arch)).replace('\\', '/').lower()
                if (layer, rel) in EXCLUDE: print(f'  {layer}: left out {rel}'); continue
                files[(a, rel)] = p
    for rel in MOVE_TO_PERSISTENT:
        kb, kp = ('Bundle_PC.ipk', rel), ('persistentLoading_PC.ipk', rel)
        if kb in files and kp not in files: files[kp] = files.pop(kb); print(f'  {layer}: to persistentLoading {rel}')
    return files


def write_file(dst, data=None, src=None):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if data is None: data = open(src, 'rb').read()
    # Switch-cooked animation files: PC version byte. The layouts are identical: verified on the files both builds
    # share (pbk: 1,291 packs; anm: 2,418 differ only in version + timestamp; skl: only version + object ids).
    for ext, sw, pcv in (('.pbk.ckd', 0x12, 0x10), ('.anm.ckd', 0x24, 0x22), ('.skl.ckd', 0x11, 0x0F)):
        if dst.lower().endswith(ext) and data[:3] == b'\0\0\0' and len(data) > 3 and data[3] == sw:
            data = data[:3] + bytes([pcv]) + data[4:]; print('  version fixed:', os.path.basename(dst))
    open(dst, 'wb').write(data)


def orig_meta(layer):
    p = os.path.join(SRC, layer, 'metadata.jsonc')
    try: return read_jsonc(p) if os.path.exists(p) else {}
    except Exception: return {}


def metadata(mid, name, author, version, website, description, changelog):
    return json.dumps({
        'id': mid, 'games': ['RaymanLegends_Win32'], 'format': 1, 'min_app_version': '14.3.0',
        'name': name, 'description': description, 'author': author, 'website': website, 'version': version,
        'changelog': changelog, 'archives': ARCHIVES_JSON}, indent=4, ensure_ascii=False) + '\n'


os.makedirs(OUT)
pack = []
sources = {}       # mod id -> layer folder (tag_pack.py compares each mod with that download)
rose_src = {}
for layer, mid, name, author, version, gb, patched in LAYERS:
    files = layer_files(layer)
    dst_root = os.path.join(OUT, mid)
    for (a, rel), p in sorted(files.items()):
        write_file(os.path.join(dst_root, 'files', 'added_files', a, *rel.split('/')), src=p)
    if (ROSE in files): rose_src[layer] = files[ROSE]
    loc = os.path.join(SRC, layer, 'ubiart-loc')
    if os.path.isdir(loc): shutil.copytree(loc, os.path.join(dst_root, 'ubiart-loc'))
    if os.path.exists(os.path.join(SRC, layer, 'thumbnail.png')):
        shutil.copyfile(os.path.join(SRC, layer, 'thumbnail.png'), os.path.join(dst_root, 'thumbnail.png'))
    om = orig_meta(layer)
    desc = (om.get('description') or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    if patched == 'GENERATED': desc = GENERATED_DESC
    else: desc = (desc + '\n\n' if desc else '') + (
        f'Part of Legendary Upgrade (Rayman Legends mod pack), downloaded from GameBanana ({GB}{gb}) and patched for the PC version: '
        f'{patched}' if patched else
        f'Part of Legendary Upgrade (Rayman Legends mod pack), downloaded from GameBanana ({GB}{gb}) and used as downloaded.')
    log = [{'version': version, 'date': '2026-12-22',
            'description': 'Legendary Upgrade: installed as its own mod (before: part of one merged mod)'}]
    log += [c for c in om.get('changelog', []) if isinstance(c, dict)][:20]
    open(os.path.join(dst_root, 'metadata.jsonc'), 'w', encoding='utf-8').write(
        metadata(mid, name, author, version, f'{GB}{gb}', desc, log))
    pack.append(mid)
    if patched != 'GENERATED': sources[mid] = layer      # tag_pack.py compares it with its download
    print(f'{mid}: {len(files)} files')

# compatibility mod: costumeteensy_rosebonbon with the edits of both F&I 2.0 and AECA
if set(rose_src) != {'fai', 'aeca'}: sys.exit(f'rosebonbon precondition failed: {sorted(rose_src)}')
base = open(os.path.join(SRC, '_pc_originals', *ROSE[1].split('/')), 'rb').read()
merged = three_way(base, open(rose_src['fai'], 'rb').read(), open(rose_src['aeca'], 'rb').read())
write_file(os.path.join(OUT, COMPAT_ID, 'files', 'added_files', ROSE[0], *ROSE[1].split('/')), data=merged)
open(os.path.join(OUT, COMPAT_ID, 'metadata.jsonc'), 'w', encoding='utf-8').write(metadata(
    COMPAT_ID, 'Legendary Upgrade compatibility (F&I 2.0 + All Exclusive Characters)', 'Legendary Upgrade', '1.0.0',
    'https://github.com/RE4L1/legends-enhanced',
    'Fixes & Improvements 2.0 and All Exclusive Characters Added both change costumeteensy_rosebonbon (different bytes). '
    'This mod holds the file with both changes. It is only needed while both of those mods are on: if you turn either '
    'of them off, turn this one off too (the Legends Enhanced overlay\'s Mods tab does that by itself).',
    [{'version': '1.0.0', 'date': '2026-12-22', 'description': 'First version'}]))
# only used while both are on (rcp_library.py and the Mods tab read this; Rayman Control Panel ignores the file)
open(os.path.join(OUT, COMPAT_ID, 'requires.txt'), 'w', encoding='utf-8').write('\n'.join(COMPAT_NEEDS) + '\n')
pack.append(COMPAT_ID)

json.dump({'name': 'Legendary Upgrade', 'version': '1.12.0',
           'mods': list(reversed(pack)),                     # highest priority first, as in mods.json
           'requires': {COMPAT_ID: COMPAT_NEEDS},
           'off_by_default': OFF_BY_DEFAULT,           # installed turned off (rcp_library.py install)
           'sources': sources},
          open(os.path.join(OUT, 'pack.json'), 'w', encoding='utf-8'), indent=2)
print('mods (highest priority first):', ', '.join(reversed(pack)))
