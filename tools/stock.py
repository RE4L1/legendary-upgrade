"""The stock game files, also when mods are applied through a Rayman Control Panel mod library (<game>\\.rcp_mods):
files the mods replaced or removed are read from the library's file_history, files they added are left out.

    st = Stock(game);  'cache/itf_cooked/pc/x.ckd' in st;  st.read('cache/itf_cooked/pc/x.ckd') -> uncompressed bytes
Keys are lower-case paths inside the IPKs (the last archive wins, Bundle_PC.ipk then persistentLoading_PC.ipk).
"""
import os, json, zlib
from rcp_library import read_ipk, parse_hist_key, hist_file, norm

ARCHIVES = ('Bundle_PC.ipk', 'persistentLoading_PC.ipk')


class Stock:
    def __init__(self, game):
        self.ents = {}; self.handles = {}
        lib = os.path.join(game, '.rcp_mods'); hp = os.path.join(lib, 'file_history.json')
        h = json.load(open(hp, encoding='utf-8-sig')) if os.path.exists(hp) else {}
        orig, added = {}, set()
        for kind in ('replaced_files', 'removed_files', 'added_files'):
            for k in h.get(kind) or []:
                loc, inner = parse_hist_key(k)
                if not loc: continue
                key = (norm(loc), norm(inner))
                if kind == 'added_files': added.add(key)
                else: orig[key] = hist_file(os.path.join(lib, 'file_history'), loc, inner)
        self.modded = bool(orig or added)
        for arch in ARCHIVES:
            p = os.path.join(game, arch); _, base, ents = read_ipk(p); self.handles[arch] = open(p, 'rb')
            for e in ents:
                k = (e['dir'] + e['name']).lower(); key = (arch.lower(), k)
                if key in added: continue
                self.ents[k] = ('file', orig[key]) if key in orig else ('ipk', arch, base, e)
            for (a, k), f in orig.items():
                if a == arch.lower() and k not in self.ents: self.ents[k] = ('file', f)

    def __contains__(self, k):
        return k in self.ents

    def read(self, k):
        x = self.ents[k]
        if x[0] == 'file': return open(x[1], 'rb').read()
        _, arch, base, e = x; h = self.handles[arch]; h.seek(base + e['off']); d = h.read(e['csize'] or e['size'])
        return zlib.decompress(d) if e['csize'] else d
