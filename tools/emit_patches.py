"""Describe a built pack as "download files + small diffs", so a player's PC can rebuild it without Python
(the DLL does it: download the pinned archives, extract, apply the diffs, check every hash).

usage: python -I emit_patches.py emit  <pack folder> <work x folder> <game folder> <out folder>
       python -I emit_patches.py check <out folder> <work x folder> <game folder> <pack folder>
       python -I emit_patches.py tsv   <out folder>        (pack_manifest.tsv again from pack_manifest.json)

emit writes <out>/pack_manifest.json and <out>/pack_patches.bin. check rebuilds every pack file from the manifest the
way the DLL does and compares it with <pack folder> byte for byte.

pack_manifest.json:
  {"format": 1, "archives": [{layer, mod, file, name, size, sha}],          the pinned GameBanana downloads
   "patches": {"size": <inflated size>, "sha": <sha256 of the inflated blob>},
   "files": [{"path": <path in the pack folder>, "size": n, "sha": hex,
              "from": ["l", layer, <path in the extracted archive>] | ["s", <IPK path of a stock game file>] | null,
              "patch": [offset, length] | null}]}                             offset/length in the inflated blob
  from + no patch: the file is the source as is.  from + patch: the source with the patch.  no from: the patch is
  the whole file (kind 0).
pack_patches.bin: zlib stream of the concatenated patch records. A record starts with one byte:
  0 = whole file: the bytes follow.
  1 = same size as the source: repeated u32 offset, u32 length, bytes (little-endian), to the end of the record.
  2 = ops: repeated u8 op; op 0 = u32 source offset, u32 length (copy from the source); op 1 = u32 length, bytes.
Every rebuilt file is checked against its size and SHA-256.

pack_manifest.tsv: the same for version.dll (components.c), one record per line, fields separated by tabs, UTF-8:
  A <layer> <mod id> <file id> <file name> <size> <sha256>                        a download
  P <inflated size> <sha256 of the inflated blob> <size of pack_patches.bin>
  F <path> <size> <sha256> <l|s|-> <layer|-> <source path|-> <patch offset|-> <patch length|->
"""
import hashlib, json, os, struct, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stock import Stock

B = 'cache/itf_cooked/pc/'
STOCK_PREFIX = 'cache/itf_cooked/'


def sha(b): return hashlib.sha256(b).hexdigest()


def walk(root):
    out = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f); out[os.path.relpath(p, root).replace('\\', '/')] = p
    return out


def inner_key(rel):
    """'Mod/files/added_files/Bundle_PC.ipk/cache/x' -> 'cache/x' (archive folder dropped, lower case)"""
    parts = rel.split('/')
    if 'added_files' in parts:
        i = parts.index('added_files'); rest = parts[i + 2:] if len(parts) > i + 2 and parts[i + 1].lower().endswith('.ipk') else parts[i + 1:]
        return '/'.join(rest).lower()
    return None


def in_mod(rel):
    """path inside the mod folder: 'Mod/metadata.jsonc' -> 'metadata.jsonc'"""
    return rel.split('/', 1)[1].lower() if '/' in rel else rel.lower()


# ---------------------------------------------------------------- diffs
def diff_same_size(src, dst):
    out = bytearray(b'\x01'); i = 0; n = len(dst)
    while i < n:
        if src[i] == dst[i]: i += 1; continue
        j = i
        while j < n and (src[j] != dst[j] or src[j:j + 8] != dst[j:j + 8]): j += 1   # runs closer than 8 merge
        out += struct.pack('<II', i, j - i) + dst[i:j]; i = j
    return bytes(out)


def diff_ops(src, dst, blk=32):
    idx = {}
    for o in range(0, len(src) - blk + 1, 16): idx.setdefault(src[o:o + blk], o)
    out = bytearray(b'\x02'); lit = bytearray(); i = 0; n = len(dst)

    def flush():
        if lit: out.extend(b'\x01' + struct.pack('<I', len(lit)) + lit); lit.clear()
    while i < n:
        o = idx.get(dst[i:i + blk]) if i + blk <= n else None
        if o is None:
            # look for an unaligned source position: try the aligned block starting up to 15 bytes later in dst
            lit.append(dst[i]); i += 1; continue
        a, b = o, i
        while a > 0 and lit and src[a - 1] == lit[-1]: a -= 1; b -= 1; lit.pop()
        e = 0
        while b + e < n and a + e < len(src) and src[a + e] == dst[b + e]: e += 1
        flush(); out.extend(b'\x00' + struct.pack('<II', a, e)); i = b + e
    flush()
    return bytes(out)


def apply_patch(src, rec):
    k = rec[0]; o = 1
    if k == 0: return rec[1:]
    if k == 1:
        d = bytearray(src)
        while o < len(rec):
            off, ln = struct.unpack_from('<II', rec, o); o += 8; d[off:off + ln] = rec[o:o + ln]; o += ln
        return bytes(d)
    if k == 2:
        d = bytearray()
        while o < len(rec):
            op = rec[o]; o += 1
            if op == 0: a, ln = struct.unpack_from('<II', rec, o); o += 8; d += src[a:a + ln]
            else: ln = struct.unpack_from('<I', rec, o)[0]; o += 4; d += rec[o:o + ln]; o += ln
        return bytes(d)
    raise ValueError(f'patch kind {k}')


def best_diff(src, dst):
    if len(src) == len(dst):
        p = diff_same_size(src, dst)
        if len(p) < len(dst) // 2: return p
    p = diff_ops(src, dst)
    return p


# ---------------------------------------------------------------- emit
def emit(pack, x, game, out):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import build
    st = Stock(game)
    layers = sorted(os.listdir(x))
    lfiles = {}                     # (layer, rel) -> path
    by_sha, by_inner, by_inmod = {}, {}, {}
    for l in layers:
        for rel, p in walk(os.path.join(x, l)).items():
            lfiles[(l, rel)] = p
            by_sha.setdefault(sha(open(p, 'rb').read()), (l, rel))
            k = inner_key('x/' + rel)
            if k: by_inner.setdefault(k, []).append((l, rel))
            by_inmod.setdefault(rel.lower(), []).append((l, rel))
    files, blob = [], bytearray()
    stats = {'copy': 0, 'diff_layer': 0, 'diff_stock': 0, 'whole': 0}
    for rel, p in sorted(walk(pack).items()):
        data = open(p, 'rb').read(); h = sha(data)
        ent = {'path': rel, 'size': len(data), 'sha': h, 'from': None, 'patch': None}
        if h in by_sha:
            l, r = by_sha[h]; ent['from'] = ['l', l, r]; stats['copy'] += 1; files.append(ent); continue
        cands = []
        k = inner_key(rel)
        if k:
            cands += [('l', l, r) for l, r in by_inner.get(k, [])]
            for sk in (k, k.replace('ps4', 'ps3')):
                if sk.startswith(STOCK_PREFIX) and sk in st: cands.append(('s', sk))
        else:
            cands += [('l', l, r) for l, r in by_inmod.get(in_mod(rel), [])]
        best = (b'\x00' + data, None)
        for c in cands:
            src = open(lfiles[(c[1], c[2])], 'rb').read() if c[0] == 'l' else st.read(c[1])
            d = best_diff(src, data)
            assert apply_patch(src, d) == data, (rel, c)
            if len(d) < len(best[0]): best = (d, list(c))
        rec, frm = best
        ent['from'] = frm; ent['patch'] = [len(blob), len(rec)]; blob += rec
        stats['whole' if frm is None else ('diff_layer' if frm[0] == 'l' else 'diff_stock')] += 1
        files.append(ent)
    os.makedirs(out, exist_ok=True)
    z = zlib.compress(bytes(blob), 9)
    open(os.path.join(out, 'pack_patches.bin'), 'wb').write(z)
    man = {'format': 1,
           'archives': [{k: m[k] for k in ('layer', 'mod', 'file', 'name', 'size', 'sha')} for m in build.MODS],
           'patches': {'size': len(blob), 'sha': sha(bytes(blob))}, 'files': files}
    with open(os.path.join(out, 'pack_manifest.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(man, f, indent=0, separators=(',', ':'))
    write_tsv(out)
    print(f'{len(files)} files: {stats}; patches {len(blob) / 2**20:.2f} MB, {len(z) / 2**20:.2f} MB compressed')


def write_tsv(out):
    man = json.load(open(os.path.join(out, 'pack_manifest.json'), encoding='utf-8'))
    zsize = os.path.getsize(os.path.join(out, 'pack_patches.bin'))
    lines = ['\t'.join(['A', a['layer'], str(a['mod']), str(a['file']), a['name'], str(a['size']), a['sha']]) for a in man['archives']]
    lines.append('\t'.join(['P', str(man['patches']['size']), man['patches']['sha'], str(zsize)]))
    for e in man['files']:
        f, p = e['from'], e['patch']
        src = ['-', '-', '-'] if f is None else (['l', f[1], f[2]] if f[0] == 'l' else ['s', '-', f[1]])
        if any('\t' in x or '\n' in x for x in [e['path']] + src): sys.exit('tab or newline in a path: ' + e['path'])
        lines.append('\t'.join(['F', e['path'], str(e['size']), e['sha']] + src + ([str(p[0]), str(p[1])] if p else ['-', '-'])))
    open(os.path.join(out, 'pack_manifest.tsv'), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')


# ---------------------------------------------------------------- check (what the DLL does)
def check(out, x, game, pack):
    man = json.load(open(os.path.join(out, 'pack_manifest.json'), encoding='utf-8'))
    blob = zlib.decompress(open(os.path.join(out, 'pack_patches.bin'), 'rb').read())
    assert len(blob) == man['patches']['size'] and sha(blob) == man['patches']['sha']
    st = Stock(game); bad = 0
    for e in man['files']:
        f = e['from']
        src = None if f is None else (open(os.path.join(x, f[1], *f[2].split('/')), 'rb').read() if f[0] == 'l' else st.read(f[1]))
        data = src if e['patch'] is None else apply_patch(src or b'', blob[e['patch'][0]:e['patch'][0] + e['patch'][1]])
        ok = len(data) == e['size'] and sha(data) == e['sha'] and data == open(os.path.join(pack, *e['path'].split('/')), 'rb').read()
        if not ok: bad += 1; print('MISMATCH', e['path'])
    n = len(man['files']); print(f'{n - bad} of {n} files rebuilt exactly')
    return bad == 0


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'emit': emit(*sys.argv[2:6])
    elif cmd == 'check': sys.exit(0 if check(*sys.argv[2:6]) else 1)
    elif cmd == 'tsv': write_tsv(sys.argv[2])
    else: print(__doc__); sys.exit(2)
