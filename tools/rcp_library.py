"""Rayman Control Panel mod library for Rayman Legends PC: add mods to it and apply it the way Rayman Control Panel 14
does, so its Mod Loader (and the Mods tab of the Legends Enhanced overlay) lists every mod and can turn it off again.

usage: python -I rcp_library.py install   <game folder> <pack folder>      add/update the pack's mods, then apply
       python -I rcp_library.py apply     <game folder> [--pending <file>]  apply the library (pending: on/off changes)
       python -I rcp_library.py check     <game folder>                     exit 0 if the game files match, 3 if not
       python -I rcp_library.py list      <game folder>
       python -I rcp_library.py uninstall <game folder> [--all]             remove the pack's mods (--all: every mod)
       python -I rcp_library.py remove    <game folder> <mod id>...         remove these mods (their folders too)
       python -I rcp_library.py recover   <game folder>                     finish an apply that was cut off

The library is <game>\\.rcp_mods (hidden), as Rayman Control Panel keeps it:
  library.json        {"format": 0}
  mods.json           {"mods": {"<id>": {"id", "install_info": {source, version, size, date, data}, "enabled"}}}
                      in priority order: the first mod wins when two change the same file
  mods\\<id>\\          the mod: metadata.jsonc, files\\added_files\\<archive>\\<path>, files\\removed_files.txt, ubiart-loc\\
  file_history.json   {"added_files": [...], "replaced_files": [...], "removed_files": [...]}: what the applied mods
                      changed; keys "<archive>:UBIART_IPK:<path>" or "<loose path>"
  file_history\\       the original of every replaced or removed file (uncompressed), same paths as the keys

Applying = put back everything in file_history, then apply the enabled mods. Files inside an IPK are rewritten in a
new copy of the IPK (replaced files are stored uncompressed, new files appended) and secure_fat.gf gets the new
paths, as Rayman Control Panel does it. ubiart-loc texts go into EngineData\\Localisation\\localisation.loc8 (output
checked byte for byte against Rayman Control Panel's). Everything is written next to its target first (*.rlnew) and
moved into place in one commit step, recorded in rlpack_commit.json: an apply that was cut off is finished by
'recover' (run before anything else).
"""
import os, sys, json, struct, shutil, zlib, re, hashlib, datetime

PACK_PREFIX = 'RLMergedPack.'                 # ids of the mods this pack installs
OLD_PACK_IDS = {'RaymanLegends.MergedPack.Local'}   # the earlier single-mod merged pack: turned off, not removed
LIB = '.rcp_mods'
LOC8 = 'EngineData\\Localisation\\localisation.loc8'
LOC_LANG = {0: 'en-US', 1: 'fr-FR', 3: 'de-DE', 4: 'es-ES', 5: 'it-IT', 10: 'pl-PL', 11: 'ru-RU', 12: 'nl-NL',
            13: 'da-DK', 14: 'nb-NO', 15: 'sv-SE', 16: 'fi-FI', 17: 'pt-BR'}   # language number in the loc8 file
NEW_TS = 0x01D9_0000_0000_0000               # timestamp for files new to an IPK
M32 = 0xFFFFFFFF
SUPPORTED_MODULES = {'files', 'ubiart-loc'}
KNOWN_MODULES = SUPPORTED_MODULES | {'deltas', 'bakesale-resources', '30th-dos-music'}


class Fail(Exception):
    pass


def say(*a):
    print(*a, flush=True)


def norm(p):
    return p.replace('\\', '/').lower().strip('/')


# ---------------------------------------------------------------- IPK / secure_fat.gf
def _mix(a, b, c):
    a = (a - b - c) & M32; a ^= c >> 13; b = (b - c - a) & M32; b ^= (a << 8) & M32; c = (c - a - b) & M32; c ^= b >> 13
    a = (a - b - c) & M32; a ^= c >> 12; b = (b - c - a) & M32; b ^= (a << 16) & M32; c = (c - a - b) & M32; c ^= b >> 5
    a = (a - b - c) & M32; a ^= c >> 3; b = (b - c - a) & M32; b ^= (a << 10) & M32; c = (c - a - b) & M32; c ^= b >> 15
    return a, b, c


def path_crc(path):
    """Jenkins lookup2 of the upper-case path, seed 0 (the IPK and secure_fat.gf key)."""
    k = path.upper().encode(); a = b = 0x9E3779B9; c = 0; i = 0; n = len(k)
    while n - i >= 12:
        a = (a + int.from_bytes(k[i:i + 4], 'little')) & M32; b = (b + int.from_bytes(k[i + 4:i + 8], 'little')) & M32
        c = (c + int.from_bytes(k[i + 8:i + 12], 'little')) & M32; a, b, c = _mix(a, b, c); i += 12
    t = k[i:] + bytes(12); c = (c + n) & M32
    a = (a + int.from_bytes(t[0:4], 'little')) & M32; b = (b + int.from_bytes(t[4:8], 'little')) & M32
    c = (c + (int.from_bytes(t[8:11], 'little') << 8)) & M32
    return _mix(a, b, c)[2]


def read_ipk(path):
    with open(path, 'rb') as f:
        hdr = f.read(0x30)
        if len(hdr) < 0x30: raise Fail(f'{path}: not an IPK')
        magic, ver = struct.unpack_from('>II', hdr)
        if magic != 0x50EC12BA or ver != 5: raise Fail(f'{path}: not a version 5 IPK')
        base, n = struct.unpack_from('>I', hdr, 0x0C)[0], struct.unpack_from('>I', hdr, 0x2C)[0]
        tab = f.read(base - 0x30)
    o = 0; out = []
    for _ in range(n):
        no, size, csize, ts = struct.unpack_from('>IIIQ', tab, o); o += 20
        if no != 1: raise Fail(f'{path}: entry with {no} offsets')
        off = struct.unpack_from('>Q', tab, o)[0]; o += 8
        ld = struct.unpack_from('>I', tab, o)[0]; d = tab[o + 4:o + 4 + ld].decode(); o += 4 + ld
        ln = struct.unpack_from('>I', tab, o)[0]; nm = tab[o + 4:o + 4 + ln].decode(); o += 4 + ln
        crc, flag = struct.unpack_from('>II', tab, o); o += 8
        out.append(dict(size=size, csize=csize, ts=ts, off=off, dir=d, name=nm, crc=crc, flag=flag, src=None))
    return hdr, base, out


def entry_bytes(fh, base, e):
    """The file's uncompressed bytes (IPK entries are raw or zlib)."""
    fh.seek(base + e['off']); d = fh.read(e['csize'] or e['size'])
    return zlib.decompress(d) if e['csize'] else d


def _s32(s):
    b = s.encode(); return struct.pack('>I', len(b)) + b


def write_ipk(hdr, src_path, base, ents, out_path):
    """ents: entries in order; e['src'] None = copy the raw bytes from src_path, else the path of an uncompressed file."""
    off = 0
    for e in ents:
        if e['src'] is not None: e['size'] = os.path.getsize(e['src']); e['csize'] = 0
        e['newoff'] = off; off += e['csize'] or e['size']
    tab = b''.join(struct.pack('>IIIQQ', 1, e['size'], e['csize'], e['ts'], e['newoff']) + _s32(e['dir']) + _s32(e['name'])
                   + struct.pack('>II', e['crc'], e['flag']) for e in ents)
    h = bytearray(hdr); nb = 0x30 + len(tab)
    struct.pack_into('>I', h, 0x0C, nb); struct.pack_into('>I', h, 0x10, len(ents)); struct.pack_into('>I', h, 0x2C, len(ents))
    with open(src_path, 'rb') as fi, open(out_path, 'wb') as fo:
        fo.write(h); fo.write(tab)
        for e in ents:
            if e['src'] is not None:
                with open(e['src'], 'rb') as fs: shutil.copyfileobj(fs, fo, 1 << 20)
            else:
                fi.seek(base + e['off']); left = e['csize'] or e['size']
                while left:
                    b = fi.read(min(left, 1 << 22))
                    if not b: raise Fail(f'{src_path}: truncated')
                    fo.write(b); left -= len(b)


class Fat:
    """secure_fat.gf: bundles, path CRC -> bundle ids, directories, CRC -> (directory id, file name)."""
    def __init__(self, path):
        d = open(path, 'rb').read(); o = 0
        nb = struct.unpack_from('>I', d, o)[0]; o += 4; self.bund = {}
        for _ in range(nb):
            n = struct.unpack_from('>I', d, o + 1)[0]; self.bund[d[o + 5:o + 5 + n].decode().lower()] = d[o]; o += 5 + n
        self.head = d[:o]
        ne = struct.unpack_from('>I', d, o)[0]; o += 4; self.ents = {}
        for _ in range(ne):
            c, n = struct.unpack_from('>II', d, o); self.ents[c] = bytearray(d[o + 8:o + 8 + n]); o += 8 + n
        nd = struct.unpack_from('>I', d, o)[0]; o += 4; self.dirs = {}
        for _ in range(nd):
            n = struct.unpack_from('>I', d, o)[0]; self.dirs[d[o + 4:o + 4 + n].decode()] = struct.unpack_from('>H', d, o + 4 + n)[0]; o += 6 + n
        self.files = {}
        for _ in range(ne):
            c, di, n = struct.unpack_from('>IHI', d, o); self.files[c] = (di, d[o + 10:o + 10 + n]); o += 10 + n
        if o != len(d): raise Fail('secure_fat.gf: unexpected trailing data')

    def bundle_id(self, archive):
        b = os.path.basename(archive).lower()
        b = b[:-7] if b.endswith('_pc.ipk') else b.rsplit('.', 1)[0]
        if b not in self.bund: raise Fail(f'secure_fat.gf has no bundle "{b}"')
        return self.bund[b]

    def add(self, path, bid):
        c = path_crc(path)
        if c in self.ents:
            if bid not in self.ents[c]: self.ents[c].append(bid)
            return
        dr, nm = path.rsplit('/', 1); dr += '/'
        if dr not in self.dirs: self.dirs[dr] = max(self.dirs.values()) + 1
        self.ents[c] = bytearray([bid]); self.files[c] = (self.dirs[dr], nm.encode())

    def remove(self, path, bid):
        """Undo add(): drop the bundle from the path; drop the path, and its directory if nothing else uses it."""
        c = path_crc(path)
        if c not in self.ents or bid not in self.ents[c]: return
        self.ents[c].remove(bid)
        if self.ents[c]: return
        del self.ents[c]; di, _ = self.files.pop(c)
        if not any(x == di for x, _ in self.files.values()):
            for k, v in list(self.dirs.items()):
                if v == di and v == max(self.dirs.values()): del self.dirs[k]   # only ids add() handed out (the highest)

    def save(self, path):
        out = bytearray(self.head) + struct.pack('>I', len(self.ents))
        for c in sorted(self.ents): out += struct.pack('>II', c, len(self.ents[c])) + self.ents[c]
        out += struct.pack('>I', len(self.dirs))
        for s in sorted(self.dirs): out += _s32(s) + struct.pack('>H', self.dirs[s])
        for c in sorted(self.files): di, nm = self.files[c]; out += struct.pack('>IHI', c, di, len(nm)) + nm
        open(path, 'wb').write(out)


# ---------------------------------------------------------------- localisation.loc8
def loc8_patch(data, texts):
    """texts: locale -> {id: utf-8 bytes}. Entries stay sorted by id; the trailer is kept."""
    nl = struct.unpack_from('>I', data, 0)[0]; o = 4; langs = []
    for _ in range(nl):
        lang, n = struct.unpack_from('>II', data, o); o += 8; ents = {}
        for _ in range(n):
            i, ln = struct.unpack_from('>II', data, o); o += 8; ents[i] = data[o:o + ln]; o += ln
        langs.append((lang, ents))
    out = bytearray(struct.pack('>I', nl))
    for lang, ents in langs:
        ents.update(texts.get(LOC_LANG.get(lang, ''), {}))
        out += struct.pack('>II', lang, len(ents))
        for i in sorted(ents): out += struct.pack('>II', i, len(ents[i])) + ents[i]
    return bytes(out + data[o:])


def read_loc_texts(folder):
    t = {}
    for f in sorted(os.listdir(folder)):
        if not f.lower().endswith('.txt') or f.lower() == 'audio.txt': continue
        m = {}
        for line in open(os.path.join(folder, f), encoding='utf-8-sig').read().splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                if k.strip().isdigit(): m[int(k)] = v.replace('\\n', '\n').encode('utf-8')
        t[f[:-4]] = m
    return t


# ---------------------------------------------------------------- mods
def read_jsonc(path):
    s = open(path, encoding='utf-8-sig').read(); out = []; i = 0; n = len(s); ins = False
    while i < n:
        c = s[i]
        if ins:
            out.append(c)
            if c == '\\' and i + 1 < n: out.append(s[i + 1]); i += 2; continue
            if c == '"': ins = False
            i += 1; continue
        if c == '"': ins = True; out.append(c); i += 1; continue
        if s.startswith('//', i): j = s.find('\n', i); i = n if j < 0 else j; continue
        if s.startswith('/*', i): j = s.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        out.append(c); i += 1
    t = re.sub(r',(\s*[}\]])', r'\1', ''.join(out))   # trailing commas, as Json.NET allows
    return json.loads(t, strict=False)


class Mod:
    def __init__(self, folder):
        self.dir = folder
        p = os.path.join(folder, 'metadata.jsonc')
        if not os.path.exists(p): raise Fail(f'{folder}: no metadata.jsonc')
        self.meta = read_jsonc(p)
        self.id = self.meta['id']
        if int(self.meta.get('format', 0)) > 1: raise Fail(f'{self.id}: mod format {self.meta["format"]} is newer than supported')
        self.archives = [a['path'] for a in self.meta.get('archives', []) if a.get('id') == 'UBIART_IPK']
        mods = {d.lower() for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d))}
        bad = (mods & KNOWN_MODULES) - SUPPORTED_MODULES
        if bad: raise Fail(f'{self.id} uses {", ".join(sorted(bad))}: apply it with Rayman Control Panel instead')

    def requires(self):
        """requires.txt (this pack's own convention): ids that must be on for this mod to be applied."""
        p = os.path.join(self.dir, 'requires.txt')
        return [l.strip() for l in open(p, encoding='utf-8-sig').read().splitlines() if l.strip()] if os.path.exists(p) else []

    def split(self, rel):
        """'Bundle_PC.ipk/cache/x' -> ('Bundle_PC.ipk', 'cache/x'); loose files -> ('', path)."""
        r = rel.replace('\\', '/').strip('/'); rl = r.lower()
        for a in self.archives:
            an = norm(a)
            if rl.startswith(an + '/'): return a.replace('/', '\\'), r[len(an) + 1:]
        return '', r

    def changes(self):
        adds, removes = {}, {}
        root = os.path.join(self.dir, 'files', 'added_files')
        if os.path.isdir(root):
            for dp, _, fs in os.walk(root):
                for f in fs:
                    src = os.path.join(dp, f); loc, inner = self.split(os.path.relpath(src, root))
                    adds[fkey(loc, inner)] = (loc, inner, src)
        rf = os.path.join(self.dir, 'files', 'removed_files.txt')
        if os.path.exists(rf):
            for line in open(rf, encoding='utf-8-sig').read().splitlines():
                if line.strip():
                    loc, inner = self.split(line.strip()); removes[fkey(loc, inner)] = (loc, inner)
        loc = os.path.join(self.dir, 'ubiart-loc')
        texts = read_loc_texts(loc) if os.path.isdir(loc) else {}
        return adds, removes, texts


def fkey(loc, inner):
    return (norm(loc), norm(inner))


def hist_key(loc, inner):
    i = inner.replace('/', '\\')
    return f'{loc}:UBIART_IPK:{i}' if loc else i


def parse_hist_key(k):
    parts = k.split(':', 2)
    if len(parts) == 3: return parts[0], parts[2]
    return '', k


def hist_file(root, loc, inner):
    return os.path.join(root, *(loc.replace('\\', '/').split('/') if loc else []), *inner.replace('\\', '/').split('/'))


def tree_size(folder):
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(folder) for f in fs)


def newest_mtime(folder):
    return max((int(os.path.getmtime(os.path.join(dp, f))) for dp, _, fs in os.walk(folder) for f in fs), default=0)


def now_iso():
    return datetime.datetime.now().astimezone().isoformat()


def link_or_copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try: os.link(src, dst)
    except OSError: shutil.copyfile(src, dst)


def set_hidden(path):
    if os.name == 'nt':
        import ctypes
        a = ctypes.windll.kernel32.GetFileAttributesW(path)
        if a != -1 and a != 0xFFFFFFFF: ctypes.windll.kernel32.SetFileAttributesW(path, a | 0x2)


def free_bytes(path):
    return shutil.disk_usage(path).free


# ---------------------------------------------------------------- library
class Library:
    def __init__(self, game):
        self.game = os.path.abspath(game)
        self.root = os.path.join(self.game, LIB)
        self.mods_dir = os.path.join(self.root, 'mods')
        self.hist_dir = os.path.join(self.root, 'file_history')
        self.journal = os.path.join(self.root, 'rlpack_commit.json')

    def exists(self):
        return os.path.exists(os.path.join(self.root, 'mods.json'))

    def create(self):
        os.makedirs(self.mods_dir, exist_ok=True); set_hidden(self.root)
        lj = os.path.join(self.root, 'library.json')
        if not os.path.exists(lj): json.dump({'format': 0}, open(lj, 'w', encoding='utf-8'), indent=2)
        if not os.path.exists(os.path.join(self.root, 'mods.json')): self.save_manifest({}, os.path.join(self.root, 'mods.json'))

    def check_format(self):
        lj = os.path.join(self.root, 'library.json')
        if os.path.exists(lj) and int(json.load(open(lj, encoding='utf-8-sig')).get('format', 0)) > 0:
            raise Fail('the mod library was made by a newer Rayman Control Panel: use that to change mods')

    def manifest(self):
        p = os.path.join(self.root, 'mods.json')
        if not os.path.exists(p): return {}
        return json.load(open(p, encoding='utf-8-sig')).get('mods', {})

    @staticmethod
    def save_manifest(mods, path):
        with open(path, 'w', encoding='utf-8') as f: json.dump({'mods': mods}, f, indent=2, ensure_ascii=False)

    def history(self):
        p = os.path.join(self.root, 'file_history.json')
        h = json.load(open(p, encoding='utf-8-sig')) if os.path.exists(p) else {}
        return {k: list(h.get(k) or []) for k in ('added_files', 'replaced_files', 'removed_files')}

    # ---- commit / recover
    def recover(self):
        if not os.path.exists(self.journal): return False
        j = json.load(open(self.journal, encoding='utf-8'))
        say('finishing an earlier apply that was cut off')
        self._commit(j)
        return True

    def _commit(self, j):
        for tmp, dst in j['replace']:
            if os.path.exists(tmp): os.replace(tmp, dst)
        for p in j['delete']:
            if os.path.exists(p): os.remove(p)
        new, old = self.hist_dir + '.rlnew', self.hist_dir + '.rlold'
        if os.path.isdir(new):
            if os.path.isdir(self.hist_dir): os.replace(self.hist_dir, old)
            os.replace(new, self.hist_dir)
        if os.path.isdir(old): shutil.rmtree(old)
        for name in ('file_history.json', 'mods.json'):
            if os.path.exists(os.path.join(self.root, name + '.rlnew')):
                os.replace(os.path.join(self.root, name + '.rlnew'), os.path.join(self.root, name))
        for d in j.get('remove_mods', []):
            if os.path.isdir(d): shutil.rmtree(d)
        os.remove(self.journal)

    def _clean_stale(self):
        for p in (self.hist_dir + '.rlnew', self.hist_dir + '.rlold'):
            if os.path.isdir(p): shutil.rmtree(p)
        for name in ('file_history.json', 'mods.json'):
            p = os.path.join(self.root, name + '.rlnew')
            if os.path.exists(p): os.remove(p)

    # ---- the target state
    def target(self, manifest):
        enabled = [mid for mid, e in manifest.items() if e.get('enabled', True)]
        loaded = {mid: Mod(os.path.join(self.mods_dir, mid)) for mid in enabled}
        for _ in range(len(enabled)):            # a mod whose required mods are off is left out (and so on)
            enabled = [mid for mid in enabled if all(r in enabled for r in loaded[mid].requires())]
        adds, removes, texts = {}, {}, {}
        for mid in reversed(enabled):            # lowest priority first: a higher mod replaces its files
            m = loaded[mid]
            a, r, t = m.changes()
            for k, v in r.items(): adds.pop(k, None); removes[k] = v
            for k, v in a.items(): removes.pop(k, None); adds[k] = v
            for loc, m2 in t.items(): texts.setdefault(loc, {}).update(m2)
        if texts:
            k = fkey('', LOC8)
            if k in adds or k in removes: raise Fail('a mod replaces localisation.loc8 and another adds texts to it')
        return enabled, adds, removes, texts

    def plan(self, manifest):
        """Everything apply() needs; also tells whether the game files already match."""
        enabled, adds, removes, texts = self.target(manifest)
        h = self.history()
        old = {}   # fkey -> (kind, loc, inner)
        for kind in ('added_files', 'replaced_files', 'removed_files'):
            for k in h[kind]:
                loc, inner = parse_hist_key(k); old[fkey(loc, inner)] = (kind, loc, inner)
        locs = {loc for _, loc, _ in old.values() if loc} | {v[0] for v in adds.values() if v[0]} | {v[0] for v in removes.values() if v[0]}
        return dict(enabled=enabled, adds=adds, removes=removes, texts=texts, old=old, locs=sorted(locs, key=str.lower))

    def apply(self, manifest, new_manifest_text=None, remove_mods=(), force=False):
        self.check_format(); self._clean_stale()
        p = self.plan(manifest)
        adds, removes, texts, old = p['adds'], p['removes'], p['texts'], p['old']
        say(f'mods on: {len(p["enabled"])} ({", ".join(p["enabled"]) or "none"})')
        stage = self.hist_dir + '.rlnew'; os.makedirs(stage)
        new_hist = {'added_files': [], 'replaced_files': [], 'removed_files': []}
        journal = {'replace': [], 'delete': [], 'remove_mods': [os.path.join(self.mods_dir, m) for m in remove_mods]}

        def keep_original(loc, inner, data=None, src=None):
            dst = hist_file(stage, loc, inner)
            if src is not None: link_or_copy(src, dst)
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, 'wb').write(data)

        def old_hist_path(k):
            _, loc, inner = old[k]; return hist_file(self.hist_dir, loc, inner)

        fat = None; fat_changed = False
        fat_path = os.path.join(self.game, 'secure_fat.gf')

        # ---- archives
        for loc in p['locs']:
            path = os.path.join(self.game, loc)
            if not os.path.exists(path): raise Fail(f'{loc} not found in the game folder')
            hdr, base, cur = read_ipk(path)
            my_old = {k: v for k, v in old.items() if k[0] == norm(loc)}
            my_adds = {k: v for k, v in adds.items() if k[0] == norm(loc)}
            my_rem = {k: v for k, v in removes.items() if k[0] == norm(loc)}
            with open(path, 'rb') as fh:
                # the original archive: history put back
                orig, omap = [], {}
                for e in cur:
                    k = (norm(loc), (e['dir'] + e['name']).lower())
                    kind = my_old.get(k, (None,))[0]
                    if kind == 'added_files': continue
                    if kind == 'replaced_files': e['src'] = old_hist_path(k)
                    orig.append(e); omap[k] = e
                for k, (kind, l2, inner) in my_old.items():
                    if kind == 'removed_files' and k not in omap:
                        d, n = ('/' + inner.replace('\\', '/')).rsplit('/', 1)
                        e = dict(size=0, csize=0, ts=NEW_TS, off=0, dir=d.lstrip('/') + '/', name=n, crc=path_crc(inner.replace('\\', '/')),
                                 flag=2, src=old_hist_path(k))
                        orig.append(e); omap[k] = e
                # unchanged since the last apply? (same keys, every mod file already in place)
                same = not force and set(my_old) == set(my_adds) | set(my_rem) and all(
                    my_old[k][0] == ('replaced_files' if k in omap and my_old[k][0] != 'added_files' else 'added_files') for k in my_adds) \
                    and all(my_old[k][0] == 'removed_files' for k in my_rem)
                if same:
                    curmap = {(norm(loc), (e['dir'] + e['name']).lower()): e for e in cur}
                    for k, (_, inner, src) in my_adds.items():
                        e = curmap.get(k)
                        if not e or e['csize'] or e['size'] != os.path.getsize(src): same = False; break
                    if same:
                        for k, (_, inner, src) in my_adds.items():
                            if entry_bytes(fh, base, curmap[k]) != open(src, 'rb').read(): same = False; break
                if same:
                    say(f'{loc}: unchanged ({len(my_adds)} mod files)')
                    for k, (kind, l2, inner) in my_old.items():
                        new_hist[kind].append(hist_key(loc, inner))
                        if kind != 'added_files': keep_original(loc, inner, src=old_hist_path(k))
                    continue
                # the new archive
                ents = list(orig); new_files = []
                for k, (l2, inner, src) in sorted(my_adds.items()):
                    if k in omap:
                        e = omap[k]
                        if e['src'] is not None: keep_original(loc, inner, src=e['src'])
                        else: keep_original(loc, inner, data=entry_bytes(fh, base, e))
                        e['src'] = src; new_hist['replaced_files'].append(hist_key(loc, inner))
                    else:
                        d, n = ('/' + inner).rsplit('/', 1)
                        e = dict(size=0, csize=0, ts=NEW_TS, off=0, dir=d.lstrip('/') + '/', name=n, crc=path_crc(inner), flag=2, src=src)
                        ents.append(e); omap[k] = e; new_files.append(inner)
                        new_hist['added_files'].append(hist_key(loc, inner))
                drop = set()
                for k, (l2, inner) in my_rem.items():
                    if k in omap and k not in my_adds:
                        e = omap[k]
                        if e['src'] is not None: keep_original(loc, inner, src=e['src'])
                        else: keep_original(loc, inner, data=entry_bytes(fh, base, e))
                        drop.add(id(e)); new_hist['removed_files'].append(hist_key(loc, inner))
                ents = [e for e in ents if id(e) not in drop]
                need = sum(os.path.getsize(e['src']) if e['src'] else (e['csize'] or e['size']) for e in ents) + (64 << 20)
                if free_bytes(self.game) < need:
                    raise Fail(f'not enough free space on the game drive: {loc} needs {need >> 20} MB more')
                say(f'{loc}: writing ({len(my_adds)} mod files, {len(new_files)} new)')
                tmp = path + '.rlnew'
                write_ipk(hdr, path, base, ents, tmp)
                journal['replace'].append([tmp, path])
            # secure_fat.gf: paths that only the mods add
            if fat is None: fat = Fat(fat_path)
            bid = fat.bundle_id(loc)
            for k, (kind, l2, inner) in my_old.items():
                if kind == 'added_files': fat.remove(inner.replace('\\', '/').lower(), bid); fat_changed = True
            for inner in new_files: fat.add(inner.lower(), bid); fat_changed = True
        if fat_changed:
            fat.save(fat_path + '.rlnew'); journal['replace'].append([fat_path + '.rlnew', fat_path])

        # ---- loose files (localisation texts included)
        loose = {k for k, v in old.items() if not v[1]} | {k for k, v in adds.items() if not v[0]} | {k for k in removes if not k[0]}
        if texts: loose.add(fkey('', LOC8))
        for k in sorted(loose):
            if k in old: inner = old[k][2]
            elif k in adds: inner = adds[k][1]
            elif k in removes: inner = removes[k][1]
            else: inner = LOC8
            dst = os.path.join(self.game, *inner.replace('\\', '/').split('/'))
            kind = old.get(k, (None,))[0]
            if kind in ('replaced_files', 'removed_files'): orig_src, exists = old_hist_path(k), True
            elif kind == 'added_files': orig_src, exists = None, False
            else: orig_src, exists = (dst if os.path.exists(dst) else None), os.path.exists(dst)
            if k in adds:
                if exists: keep_original('', inner, src=orig_src); new_hist['replaced_files'].append(hist_key('', inner))
                else: new_hist['added_files'].append(hist_key('', inner))
                shutil.copyfile(adds[k][2], dst + '.rlnew'); journal['replace'].append([dst + '.rlnew', dst])
            elif k in removes and exists:
                keep_original('', inner, src=orig_src); new_hist['removed_files'].append(hist_key('', inner))
                journal['delete'].append(dst)
            elif k == fkey('', LOC8) and texts:
                if not exists: raise Fail('localisation.loc8 not found')
                base_data = open(orig_src, 'rb').read()
                keep_original('', inner, data=base_data); new_hist['replaced_files'].append(hist_key('', inner))
                open(dst + '.rlnew', 'wb').write(loc8_patch(base_data, texts)); journal['replace'].append([dst + '.rlnew', dst])
            elif kind in ('replaced_files', 'removed_files'):         # nothing changes it any more: the original back
                shutil.copyfile(orig_src, dst + '.rlnew'); journal['replace'].append([dst + '.rlnew', dst])
            elif kind == 'added_files' and os.path.exists(dst):
                journal['delete'].append(dst)

        with open(os.path.join(self.root, 'file_history.json.rlnew'), 'w', encoding='utf-8') as f:
            json.dump(new_hist, f, indent=2)
        if new_manifest_text is not None:
            open(os.path.join(self.root, 'mods.json.rlnew'), 'w', encoding='utf-8').write(new_manifest_text)
        with open(self.journal, 'w', encoding='utf-8') as f: json.dump(journal, f)
        self._commit(journal)
        say(f'applied: {len(new_hist["replaced_files"])} replaced, {len(new_hist["added_files"])} added, '
            f'{len(new_hist["removed_files"])} removed')

    def check(self):
        """True if the game files look like the applied library (sizes of every mod file; texts exactly)."""
        if os.path.exists(self.journal): return False
        p = self.plan(self.manifest()); old = p['old']
        want = {}
        for k, (loc, inner, src) in p['adds'].items(): want[k] = 'replaced_files' if old.get(k, ('',))[0] == 'replaced_files' else 'added_files'
        for k in p['removes']: want[k] = 'removed_files'
        if p['texts']: want[fkey('', LOC8)] = 'replaced_files'
        if {k: v[0] for k, v in old.items()} != want: return False
        for loc in p['locs']:
            path = os.path.join(self.game, loc)
            if not os.path.exists(path): return False
            _, _, cur = read_ipk(path)
            curmap = {(norm(loc), (e['dir'] + e['name']).lower()): e for e in cur}
            for k, (l2, inner, src) in p['adds'].items():
                if k[0] != norm(loc): continue
                e = curmap.get(k)
                if not e or e['csize'] or e['size'] != os.path.getsize(src): return False
            for k in p['removes']:
                if k[0] == norm(loc) and k in curmap: return False
        for k, (loc, inner, src) in p['adds'].items():
            if not loc:
                d = os.path.join(self.game, inner)
                if not os.path.exists(d) or os.path.getsize(d) != os.path.getsize(src): return False
        if p['texts']:
            o = hist_file(self.hist_dir, '', LOC8); d = os.path.join(self.game, LOC8)
            if not os.path.exists(o) or not os.path.exists(d): return False
            if loc8_patch(open(o, 'rb').read(), p['texts']) != open(d, 'rb').read(): return False
        return True


def manifest_text(mods):
    return json.dumps({'mods': mods}, indent=2, ensure_ascii=False)


def read_pending(path):
    """Lines '<mod id>=0|1' (the overlay's Mods tab). '*=0' turns every mod off."""
    out = {}
    for line in open(path, encoding='utf-8-sig').read().splitlines():
        if '=' in line:
            k, v = line.rsplit('=', 1); out[k.strip()] = v.strip() not in ('0', 'off', 'false')
    return out


def cmd_install(lib, pack):
    pj = json.load(open(os.path.join(pack, 'pack.json'), encoding='utf-8'))
    order = pj['mods']                                            # highest priority first
    off_default = set(pj.get('off_by_default', []))              # new to the library: added turned off
    lib.create(); lib.check_format()
    mods = lib.manifest()
    for mid in order:
        src = os.path.join(pack, mid); m = Mod(src)
        if m.id != mid: raise Fail(f'{src}: id {m.id} does not match its folder')
    remove = [mid for mid in mods if mid.startswith(PACK_PREFIX) and mid not in order]
    for mid in remove: say(f'removing {mid} (no longer part of the pack)'); del mods[mid]
    for mid in OLD_PACK_IDS:
        if mods.get(mid, {}).get('enabled'):
            mods[mid]['enabled'] = False; say(f'turned off {mid}: the same mods are now installed one by one')
    staged = []
    for mid in order:
        src = os.path.join(pack, mid); dst = os.path.join(lib.mods_dir, mid)
        ver = Mod(src).meta.get('version')
        if os.path.isdir(dst) and mid in mods and tree_listing(dst) == tree_listing(src):
            continue
        say(f'adding {mid} {ver}')
        tmp = dst + '.rlnew'
        if os.path.isdir(tmp): shutil.rmtree(tmp)
        shutil.copytree(src, tmp)
        staged.append((tmp, dst))
        info = {'source': None, 'version': ver, 'size': tree_size(src), 'date': now_iso(), 'data': None}
        if mid in mods: mods[mid]['install_info'] = info
        else: mods[mid] = {'id': mid, 'install_info': info, 'enabled': mid not in off_default}
    # new mods go below the ones already in the library (those keep priority), in the pack's own order
    ours = [m for m in order if m in mods]
    first = next((i for i, k in enumerate(mods) if k in ours), None)
    others = [k for k in mods if k not in ours]
    if first is None: new_order = others + ours
    else:
        before = [k for k in list(mods)[:first] if k not in ours]
        new_order = before + ours + [k for k in others if k not in before]
    mods = {k: mods[k] for k in new_order}
    for tmp, dst in staged:
        old = dst + '.rlold'
        if os.path.isdir(dst): os.replace(dst, old)
        os.replace(tmp, dst)
        if os.path.isdir(old): shutil.rmtree(old)
    # newest file time of each pack mod as installed: the overlay's Mods tab shows a mod changed later as "(modified)"
    # (with the size Rayman Control Panel keeps in install_info, which catches the rest)
    stamps = {mid: newest_mtime(os.path.join(lib.mods_dir, mid)) for mid in order}
    with open(os.path.join(lib.root, 'rlpack.json'), 'w', encoding='utf-8') as f:
        json.dump({'mods': stamps}, f, indent=2)
    lib.apply(mods, manifest_text(mods), remove_mods=remove)


def tree_listing(folder):
    out = []
    for dp, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(dp, f); out.append((os.path.relpath(p, folder).lower(), os.path.getsize(p)))
    h = hashlib.sha256(open(os.path.join(folder, 'metadata.jsonc'), 'rb').read()).hexdigest()
    return sorted(out), h


def cmd_list(lib):
    for mid, e in lib.manifest().items():
        try: m = Mod(os.path.join(lib.mods_dir, mid)); meta, req = m.meta, m.requires()
        except Exception as ex: meta, req = {'name': f'(unreadable: {ex})'}, []
        say(f'{"on " if e.get("enabled", True) else "off"}  {mid}  {meta.get("version", "")}  {meta.get("name", "")}'
            + (f'  (needs {", ".join(req)})' if req else ''))


def main(argv):
    if len(argv) < 2: say(__doc__); return 2
    cmd, game = argv[0], argv[1]
    lib = Library(game)
    if not os.path.exists(os.path.join(lib.game, 'Rayman Legends.exe')) and not os.environ.get('RLPACK_ANY_GAME'):
        raise Fail(f'{game} is not a Rayman Legends folder')
    if cmd != 'list': lib.recover()
    if cmd == 'recover': return 0
    if cmd == 'install': cmd_install(lib, argv[2]); return 0
    if not lib.exists():
        if cmd in ('check', 'list'): say('no mod library'); return 0 if cmd == 'list' else 3
        if cmd == 'apply' and '--pending' in argv:
            pf = argv[argv.index('--pending') + 1]
            if os.path.exists(pf): os.remove(pf)
        say('no mod library: nothing to do'); return 0
    if cmd == 'list': cmd_list(lib); return 0
    if cmd == 'check':
        ok = lib.check(); say('game files match the mod library' if ok else 'game files differ from the mod library'); return 0 if ok else 3
    if cmd == 'apply':
        mods = lib.manifest(); text = None
        pf = argv[argv.index('--pending') + 1] if '--pending' in argv else None
        if pf and os.path.exists(pf):
            want = read_pending(pf)
            for mid in mods:
                if '*' in want: mods[mid]['enabled'] = want['*']
                if mid in want: mods[mid]['enabled'] = want[mid]
            text = manifest_text(mods)
        lib.apply(mods, text, force='--force' in argv)
        if pf and os.path.exists(pf): os.remove(pf)
        return 0
    if cmd == 'uninstall':
        mods = lib.manifest()
        gone = [m for m in mods if '--all' in argv or m.startswith(PACK_PREFIX)]
        for m in gone: del mods[m]
        lib.apply(mods, manifest_text(mods), remove_mods=gone)
        say(f'removed {len(gone)} mods'); return 0
    if cmd == 'remove':
        mods = lib.manifest(); gone = [m for m in argv[2:] if m in mods]
        missing = [m for m in argv[2:] if m not in mods]
        if missing: raise Fail(f'not in the mod library: {", ".join(missing)}')
        for m in gone: del mods[m]
        lib.apply(mods, manifest_text(mods), remove_mods=gone)
        say(f'removed {", ".join(gone)}'); return 0
    say(__doc__); return 2


if __name__ == '__main__':
    try: sys.exit(main(sys.argv[1:]))
    except Fail as e:
        say(f'ERROR: {e}'); sys.exit(1)
