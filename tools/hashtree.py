"""Hash every file in a folder, or check a folder against a hash list.

usage: python -I hashtree.py write <folder> <list file>
       python -I hashtree.py check <folder> <list file>
List format: '<sha256>  <relative/path>' per line, sorted by path.
"""
import os, sys, hashlib

mode, root, lst = sys.argv[1:4]

def scan(root):
    out = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f); h = hashlib.sha256()
            with open(p, 'rb') as fh:
                for b in iter(lambda: fh.read(1 << 20), b''): h.update(b)
            out[os.path.relpath(p, root).replace(os.sep, '/')] = h.hexdigest()
    return out

have = scan(root)
if mode == 'write':
    with open(lst, 'w', encoding='utf-8', newline='\n') as fh:
        for k in sorted(have): fh.write(f'{have[k]}  {k}\n')
    print(len(have), 'files hashed'); sys.exit(0)

want = {}
for line in open(lst, encoding='utf-8'):
    if line.strip():
        h, k = line.rstrip('\n').split('  ', 1); want[k] = h
missing = sorted(set(want) - set(have)); extra = sorted(set(have) - set(want))
bad = sorted(k for k in set(want) & set(have) if want[k] != have[k])
for k in missing: print('MISSING ', k)
for k in extra: print('EXTRA   ', k)
for k in bad: print('MISMATCH', k)
print(f'{len(want)} expected, {len(have)} built: {len(missing)} missing, {len(extra)} extra, {len(bad)} mismatched')
sys.exit(1 if missing or extra or bad else 0)
