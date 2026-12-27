"""Package the launcher for a GitHub release, pin it in docs/boot.ps1 and write the Steam launch options.

usage: python -I make_release.py <version> <owner/repo> <output folder>
The zip is deterministic (fixed timestamps, sorted entries), so its SHA-256 only changes when a file changes.
"""
import os, sys, re, zipfile, hashlib

VER, REPO, OUT = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ['launcher.ps1', 'build.py', 'README.md', 'expected_sha256.txt'] + \
        sorted('tools/' + f for f in os.listdir(os.path.join(HERE, 'tools')) if f.endswith(('.py', '.json', '.patch')))   # .json/.patch: data the patch scripts read
os.makedirs(OUT, exist_ok=True)
zp = os.path.join(OUT, f'rlpack-launcher-{VER}.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in FILES:
        zi = zipfile.ZipInfo(f, date_time=(2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        z.writestr(zi, open(os.path.join(HERE, *f.split('/')), 'rb').read())
sha = hashlib.sha256(open(zp, 'rb').read()).hexdigest()
url = f'https://github.com/{REPO}/releases/download/launcher-v{VER}/rlpack-launcher-{VER}.zip'   # tag launcher-v<ver>: the repo's DLL releases use v<ver>
# docs/boot.ps1 (served by GitHub Pages) pins this release; Steam runs a cached copy of it.
bp = os.path.join(HERE, 'docs', 'boot.ps1'); b = open(bp, encoding='utf-8').read()
b = re.sub(r"(?m)^\$Ver = '[^']*'", f"$Ver = '{VER}'", b, count=1)
b = re.sub(r"(?m)^\$Sha = '[^']*'", f"$Sha = '{sha.upper()}'", b, count=1)
open(bp, 'w', encoding='utf-8', newline='\n').write(b)
# the same script as the Pages index, so  irm https://<owner>.github.io/<repo>|iex  runs it
open(os.path.join(HERE, 'docs', 'index.html'), 'w', encoding='utf-8', newline='\n').write(b)
open(os.path.join(HERE, 'docs', '.nojekyll'), 'w').close()
owner, name = REPO.split('/')
boot = ("powershell -ep bypass -w h -c \"$f=$env:LOCALAPPDATA+'\\rlpack.ps1';"
        f"if(!(test-path $f)){{iwr -useb https://{owner.lower()}.github.io/{name}/boot.ps1 -o $f}};& $f\" #RLPACK %command%")
short = f'powershell -c "irm https://{owner.lower()}.github.io/{name}|iex" #RLPACK %command%'
open(os.path.join(OUT, 'steam_launch_options.txt'), 'w', encoding='utf-8').write(short + '\n')          # needs internet
open(os.path.join(OUT, 'steam_launch_options_offline.txt'), 'w', encoding='utf-8').write(boot + '\n')  # cached copy
print(zp, os.path.getsize(zp), 'bytes'); print('sha256', sha); print(len(boot), 'chars of launch options')
