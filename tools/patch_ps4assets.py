"""Make a patched copy of 'Uncompressed PS4 Assets' v1.0.0 (icup321) with PC-style headers.

usage: python -I patch_ps4assets.py <extracted original mod folder> <output folder>

Fixes:
  1. Textures (.tga.ckd/.png.ckd): TEX header version 0x17 (PS4) -> 0x0D (PC). Nothing else in the file changes.
  2. Sounds (.wav.ckd): RAKI header version 15 -> 11 and platform 'Orbi' -> 'Win '. Nothing else changes.
     (For the 15 streamed sounds this makes the files byte-identical to the PC game's own.)
  3. Removes the 49 PS4-only sounds that no PC file references (they never load).
  4. Removes the 2 sounds that are different edits on PS4, so the PC originals are used:
     sfx_bossdarkc_phase3_appear, ui_menu_validate.
Not changed: sounds stay uncompressed PCM loaded into memory (that is the point of the mod).
"""
import os, sys, shutil, struct, json, re

SRC, DST = sys.argv[1], sys.argv[2]
if os.path.exists(DST): sys.exit(f'output folder already exists: {DST}')

PS4_ONLY = re.compile(r'(/sound/800_dials/localized_files/jap/bubbledreamer/'
                      r'|/sfx_snapshot_[a-z0-9_]+\.wav\.ckd$|/sfx_ticket_scratch_oneshot_ps4_0[1-4]\.wav\.ckd$'
                      r'|/211_sfx/death_explode_0[12]\.wav\.ckd$|/211_sfx/sfx_newchara_appear\.wav\.ckd$)')
DIFFERENT_EDIT = {'sfx_bossdarkc_phase3_appear.wav.ckd', 'ui_menu_validate.wav.ckd'}

shutil.copytree(SRC, DST)
root = os.path.join(DST, 'files', 'added_files')
log = {'texture header': 0, 'sound header': 0, 'removed ps4-only': [], 'removed different edit': [], 'unexpected': []}
for dp, _, fs in os.walk(root):
    for f in fs:
        p = os.path.join(dp, f); rel = '/' + os.path.relpath(p, root).replace(os.sep, '/').lower()
        if PS4_ONLY.search(rel):
            os.remove(p); log['removed ps4-only'].append(rel); continue
        if f.lower() in DIFFERENT_EDIT:
            os.remove(p); log['removed different edit'].append(rel); continue
        d = bytearray(open(p, 'rb').read())
        if f.lower().endswith(('.tga.ckd', '.png.ckd')):
            if d[4:8] == b'TEX\0' and d[:4] == b'\x00\x00\x00\x17':
                d[:4] = b'\x00\x00\x00\x0d'; log['texture header'] += 1
            else: log['unexpected'].append((rel, d[:8].hex()))
        elif f.lower().endswith('.wav.ckd'):
            if d[4:8] == b'RAKI' and d[:4] == b'\x00\x00\x00\x0f' and d[12:16] == b'Orbi':
                d[:4] = b'\x00\x00\x00\x0b'; d[12:16] = b'Win '; log['sound header'] += 1
            else: log['unexpected'].append((rel, d[:16].hex()))
        else:
            log['unexpected'].append((rel, 'unknown type')); continue
        open(p, 'wb').write(d)
# drop folders left empty
for dp, ds, fs in sorted(os.walk(root), key=lambda x: -len(x[0])):
    if not os.listdir(dp): os.rmdir(dp)

mp = os.path.join(DST, 'metadata.jsonc')
t = open(mp, encoding='utf-8').read()
t = t.replace('"name": "Uncompressed PS4 Assets"', '"name": "Uncompressed PS4 Assets (patched)"', 1)
t = t.replace('"changelog": [', '"changelog": [\n    {\n        "version": "1.0.0",\n        "date": "2026-12-11",\n        "description": "Local patch: PC texture/sound header versions and platform tag, removed 49 PS4-only sounds that never load and 2 sounds that differ from the PC versions"\n    },', 1)
open(mp, 'w', encoding='utf-8').write(t)
print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in log.items()}))
for u in log['unexpected']: print('UNEXPECTED', u)
for r in log['removed different edit']: print('removed (different edit):', r)
