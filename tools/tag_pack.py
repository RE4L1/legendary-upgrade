"""Tag every mod of the pack with the pack it belongs to, and mark the ones that differ from their GameBanana download.

usage: python -I tag_pack.py <pack folder> <download root>

Every mod folder gets pack.txt ("<pack name> <version>"): the overlay's Mods tab lists these mods under one Modpack
heading while they are as installed (Rayman Control Panel ignores the file). <download root>/<layer>/ is each
archive as extracted (build.py's work\\x). A mod whose files differ from its download in any way (a file patched,
left out, added or moved to another archive) gets " (modified)" after its name, so Rayman Control Panel and the Mods
tab both show it; the build log says what kind of changes. The pack's own compatibility mod has no download.
"""
import os, sys, json, hashlib

PACK, X = sys.argv[1], sys.argv[2]
SKIP = {'desktop.ini', 'thumbs.db'}


def tree(root):
    out = {}
    for sub in ('files/added_files', 'ubiart-loc'):
        base = os.path.join(root, *sub.split('/'))
        for dp, _, fs in os.walk(base):
            for f in fs:
                if f.lower() in SKIP: continue
                p = os.path.join(dp, f)
                k = sub + '/' + os.path.relpath(p, base).replace('\\', '/').lower()
                out[k] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    return out


pj = os.path.join(PACK, 'pack.json'); pack = json.load(open(pj, encoding='utf-8'))
label = f'{pack["name"]} {pack["version"]}'
for mid in pack['mods']:
    d = os.path.join(PACK, mid)
    open(os.path.join(d, 'pack.txt'), 'w', encoding='utf-8').write(label + '\n')
    layer = pack.get('sources', {}).get(mid)
    if not layer: continue                       # the pack's own compatibility mod
    a, b = tree(d), tree(os.path.join(X, layer))
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    inner = lambda k: k.split('/', 3)[3] if k.startswith('files/added_files/') else k      # path without the archive
    ai = {inner(k): v for k, v in a.items()}; bi = {inner(k): v for k, v in b.items()}
    kinds = {}
    for k in changed:
        if k in a and k in b: kind = 'content changed'
        elif inner(k) in ai and inner(k) in bi and ai[inner(k)] == bi[inner(k)]: kind = 'moved to another archive'
        elif k in a: kind = 'added' if inner(k) not in bi else 'changed and moved'
        else: kind = 'left out' if inner(k) not in ai else None
        if kind: kinds[kind] = kinds.get(kind, 0) + 1
    print(f'{mid}: {len(changed)} paths differ from the download: ' + (', '.join(f'{n} {k}' for k, n in kinds.items()) or 'none'))
    if not changed: continue
    mp = os.path.join(d, 'metadata.jsonc'); meta = json.load(open(mp, encoding='utf-8'))
    if not meta['name'].endswith(' (modified)'): meta['name'] += ' (modified)'
    open(mp, 'w', encoding='utf-8').write(json.dumps(meta, indent=4, ensure_ascii=False) + '\n')
