"""Build Legendary Upgrade (a Rayman Legends mod pack, GameBanana mods only) from the original mod downloads.

usage: python build.py [--game DIR] [--out DIR] [--cache DIR] [--seven-zip PATH] [--archive] [--keep-work]
                       [--collection ID] [--patches DIR]

Downloads the GameBanana files below by file ID, checks each against a pinned SHA-256, extracts each into its own
empty folder, applies the local patches, writes one Rayman Control Panel mod per GameBanana mod (plus a small
compatibility mod) and checks every output file against expected_sha256.txt. tools/rcp_library.py installs the result
into the game's mod library.

Needs Python 3.8+ (standard library only) and 7-Zip for the .7z downloads (7z, 7zz, 7za or 7zr on PATH, the usual
Windows install folders, or --seven-zip). Runs on Windows, Linux and macOS.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, time, urllib.request, uuid, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, 'tools')
UA = 'rl-modpack-rebuild'

# GameBanana files: layer, mod id, file id, file name, size, SHA-256 (MD5 matches GameBanana's own checksum)
MODS = [
    dict(layer='ps4', mod=490773, file=1123887, name='uncompressed_ps4_assets.7z', size=546105062,
         sha='140a9fe89e8620897cc0ec2e894596fef142fa00284bd334af0ac11f9e43a921', title='Uncompressed PS4 Assets 1.0.0 (icup321)'),
    dict(layer='fa132', mod=483956, file=1239740, name='fa132.zip', size=13770270,
         sha='d42cc749c4325c9b83aef5d41f3c97be6ee5ee0280703d2e2cb0d6f631060aa2', title='Fixes & Improvements 1.3.2 (Michu0204)'),
    dict(layer='fai', mod=483956, file=1946642, name='fai200_alpha5_194_.7z', size=71184389,
         sha='9ac80d973dd999493e2378f6af0d94f7b5a80a0e076c050c9ee4f7e3b94de38b', title='Fixes & Improvements 2.0.0 Alpha 5 (Michu0204)'),
    # Button prompts: DualShock 3 HUD (PS3 icons) and the pack's own PlayStation 4 prompts mod (tools/ps4_prompts.py,
    # from the stock files and the PS4 art below) are both installed off; Legends Enhanced's Button prompts switch
    # turns one of them on (Xbox = both off). Both point the Xbox prompt files elsewhere, so only one can be on.
    dict(layer='ds3', mod=34283, file=1123044, name='raymanlegendsgamefilesdualshock3.7z', size=78480,
         sha='1086ad8cb76a8fe6f0e6f403867dd5633b910e50f8b4d8f773020e60045c2fab', title='DualShock 3 HUD 1.0.0 (icup321)'),
    dict(layer='aeca', mod=656436, file=1816499, name='aeca_switch_lightning__8ce13.7z', size=27746882,
         sha='fd316a6a0c75b61fc4ea787e424b48d5d7d757db417f543611467bbd347d64cf', title='All Exclusive Characters Added 1.2.1, Switch Lightning (raypro)'),
    dict(layer='title', mod=532904, file=1250843, name='definitive_edition_titlescreen_withsubtext.zip', size=1272378,
         sha='eb44c5621dcb4e2834cebc303dfc82ff5443d1672b82740cc7adb5a84a791907', title='Definitive Edition title screen, with subtext (Blaster 3800)'),
    dict(layer='music', mod=761425, file=1948416, name='rl_switch_hd_music_and_stele.zip', size=9325810,
         sha='7673a9ddf38aae65b05c6b5795757ca11fab932adeca891b4bb27d2d38e60337', title='Uncompressed Music + HD Rayman Stele 1.0.0 (Switch/PS4)'),
    # DualShock 4 HUD: only its 7 PS4 art files are used; the mod is rebuilt from the stock files (with the L2) by
    # tools/ps4_prompts.py
    dict(layer='ds4art', mod=761435, file=1954137, name='rl_dualshock4_hud.zip', size=550531,
         sha='b21d7df4ed0f7826a99d0a424e9493f122b7f3fce0a5e89352d8817456063888', title='DualShock 4 HUD 1.0.0 (PS4 art)'),
]
# Stock PC archives of Steam v1.3.140380
STOCK = {'Bundle_PC.ipk': 'eb803e7fcf24d4588b7fe9d6fc1f6d290af88630270d75be1a6c506870a55910',
         'persistentLoading_PC.ipk': '84a7796b7db27c62a01e9b3f502fa847ada4a7676282f0c7fd11f98af08bbb27'}
DEFAULT_GAME = r'C:\Program Files (x86)\Steam\steamapps\common\Rayman Legends'


def fail(msg):
    print('ERROR: ' + msg, flush=True); sys.exit(1)


def step(msg):
    print('== ' + msg, flush=True)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
        return json.load(r)


def download(url, dst):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=120) as r, \
            open(dst, 'wb') as f:
        shutil.copyfileobj(r, f, 1 << 20)


def run_py(*args):
    r = subprocess.run([sys.executable, '-I'] + [str(a) for a in args])
    if r.returncode != 0: fail(f'python {os.path.basename(str(args[0]))} failed ({r.returncode})')


def find_7z(given):
    if given: return given if os.path.isfile(given) else None
    for n in ('7z', '7zz', '7za', '7zr'):
        p = shutil.which(n)
        if p: return p
    for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)')):
        if base and os.path.isfile(os.path.join(base, '7-Zip', '7z.exe')): return os.path.join(base, '7-Zip', '7z.exe')
    return None


def check_collection(coll):
    step(f'Checking the Legendary Upgrade collection (gamebanana.com/collections/{coll})')
    try:
        in_coll, page = [], 1
        while True:
            r = get_json(f'https://gamebanana.com/apiv11/Collection/{coll}/Items?_nPage={page}&_nPerpage=50&_t={int(time.time() * 1000)}')
            recs = r.get('_aRecords') or []
            in_coll += [m for m in recs if m.get('_sModelName') == 'Mod']; page += 1
            if len(recs) != 50: break
        pinned = sorted({m['mod'] for m in MODS})
        ids = {int(m['_idRow']) for m in in_coll}
        for m in in_coll:
            if int(m['_idRow']) not in pinned:
                print(f"  WARNING: '{m.get('_sName')}' (mod {m['_idRow']}) is in the collection but not in this build")
        for mid in pinned:
            if mid not in ids: print(f'  WARNING: mod {mid} is in this build but not in the collection'); continue
            files = get_json(f'https://gamebanana.com/apiv11/Mod/{mid}?_csvProperties=_aFiles').get('_aFiles') or []
            used = {m['file'] for m in MODS if m['mod'] == mid}
            used_date = max([int(f['_tsDateAdded']) for f in files if int(f['_idRow']) in used] or [0])
            for f in files:
                if int(f['_tsDateAdded']) > used_date + 86400:   # uploaded a day or more after the pinned file
                    print(f"  note: mod {mid} has a newer file '{f['_sFile']}' (file {f['_idRow']}); this build uses the tested, pinned one")
        print(f'  {len(in_coll)} mods in the collection, {len(pinned)} in this build')
    except Exception as e:
        print(f'  collection not checked (offline or GameBanana unavailable): {e}')


def fetch(cache):
    step('Files used (all from gamebanana.com, fetched by exact file ID):')
    for m in MODS:
        print(f"  {m['name']:<48} {m['size'] / 2**20:7.1f} MB  https://gamebanana.com/dl/{m['file']}  (mod {m['mod']}: {m['title']})")
    print(f"  total {sum(m['size'] for m in MODS) / 2**20:,.0f} MB")
    for m in MODS:
        dst = os.path.join(cache, m['name'])
        if os.path.isfile(dst) and sha256(dst) == m['sha']: print(f"  cached  {m['name']}"); continue
        # confirm the file ID still belongs to this mod and has the expected name/size
        info = get_json(f"https://gamebanana.com/apiv11/File/{m['file']}?_csvProperties=_sFile,_nFilesize,_sDownloadUrl")
        if info.get('_sFile') != m['name'] or int(info.get('_nFilesize') or -1) != m['size']:
            fail(f"GameBanana file {m['file']} is now '{info.get('_sFile')}' ({info.get('_nFilesize')} bytes), expected {m['name']}")
        tmp = dst + '.part'
        for attempt in range(1, 4):   # a transfer can arrive damaged: retry, but never accept a file whose hash differs
            print(f"  download {m['name']}" + (f' (attempt {attempt})' if attempt > 1 else ''), flush=True)
            try: download(f"https://gamebanana.com/dl/{m['file']}", tmp); h = sha256(tmp)
            except Exception as e: h = f'download error: {e}'
            if h == m['sha']: break
            if os.path.exists(tmp): os.remove(tmp)
            if attempt == 3: fail(f"SHA-256 mismatch for {m['name']} after 3 attempts: got {h}, expected {m['sha']}. Aborting.")
            print(f'    hash mismatch ({h}), retrying')
        os.replace(tmp, dst)


def extract(cache, x, seven):
    step('Extracting')
    for m in MODS:
        d = os.path.join(x, m['layer']); os.makedirs(d)
        a = os.path.join(cache, m['name'])
        if m['name'].lower().endswith('.zip'):
            with zipfile.ZipFile(a) as z:
                for i in z.infolist():   # refuse paths that would leave the folder
                    p = os.path.normpath(os.path.join(d, i.filename))
                    if not p.startswith(os.path.normpath(d) + os.sep): fail(f"{m['name']}: unsafe path {i.filename}")
                z.extractall(d)
        else:
            r = subprocess.run([seven, 'x', '-y', '-bso0', '-bsp0', '-o' + d, a])
            if r.returncode != 0: fail(f"7-Zip failed on {m['name']}")
        if not os.path.isdir(os.path.join(d, 'files', 'added_files')): fail(f"{m['name']}: unexpected layout (no files/added_files)")


def main():
    ap = argparse.ArgumentParser(description='Build Legendary Upgrade from the GameBanana downloads.')
    ap.add_argument('--game', default=DEFAULT_GAME, help='Rayman Legends PC v1.3.140380 folder: stock, or modded only through a Rayman Control Panel mod library')
    ap.add_argument('--out', default='RL_Merged_Pack', help='output folder (must not exist yet)')
    ap.add_argument('--cache', default='rl_downloads', help='downloads are kept here and reused if their hash matches')
    ap.add_argument('--seven-zip', default='', help='path to 7z/7zz/7za/7zr')
    ap.add_argument('--archive', action='store_true', help='also write <out>.7z')
    ap.add_argument('--keep-work', action='store_true')
    ap.add_argument('--collection', type=int, default=240656, help='gamebanana.com/collections/<id>')
    ap.add_argument('--patches', default='', help='also write the patch set version.dll installs from (tools/emit_patches.py) to this folder')
    a = ap.parse_args()

    step('Checking prerequisites')
    if sys.version_info < (3, 8): fail('Python 3.8+ required')
    seven = find_7z(a.seven_zip)
    if not seven: fail('7-Zip not found (install it or pass --seven-zip <path to 7z>)')
    game, out, cache = (os.path.abspath(p) for p in (a.game, a.out, a.cache))
    # With mods applied through a Rayman Control Panel library (<game>/.rcp_mods), the stock files are read through
    # its file history (tools/stock.py) and the whole-file check cannot apply; every output file is still checked.
    lib_mods = os.path.isfile(os.path.join(game, '.rcp_mods', 'mods.json'))
    for arch, want in STOCK.items():
        p = os.path.join(game, arch)
        if not os.path.isfile(p): fail(f'{p} not found (--game must be the Rayman Legends PC folder)')
        if not lib_mods and sha256(p) != want:
            fail(f'{arch} is not the stock v1.3.140380 file (a mod is installed?). Restore it (Steam: Verify integrity of game files) or point --game at an unmodified copy.')
    if os.path.exists(out): fail(f'{out} already exists; choose another --out (nothing is overwritten)')
    if a.archive and os.path.exists(out + '.7z'): fail(f'{out}.7z already exists')
    work = os.path.join(tempfile.gettempdir(), 'rl_rebuild_' + uuid.uuid4().hex[:8])
    os.makedirs(cache, exist_ok=True); os.makedirs(work)

    check_collection(a.collection)
    fetch(cache)
    x, src = os.path.join(work, 'x'), os.path.join(work, 'src')
    extract(cache, x, seven)

    step('Patching')
    os.makedirs(src)
    for l in ('fa132', 'fai', 'title', 'music', 'ds3'): shutil.copytree(os.path.join(x, l), os.path.join(src, l))   # used as downloaded
    T = lambda n: os.path.join(TOOLS, n)
    # PlayStation 4 prompts: PS4 files next to the PS3 ones, built from the stock game files and the PS4 art download
    run_py(T('ps4_prompts.py'), game, os.path.join(x, 'ds4art'), os.path.join(src, 'ps4prompts'))
    # Uncompressed PS4 Assets: PC header versions/platform tag; drop 49 PS4-only sounds and 2 differently edited sounds
    run_py(T('patch_ps4assets.py'), os.path.join(x, 'ps4'), os.path.join(src, 'ps4'))
    # All Exclusive Characters Added: version bytes, headers, gameconfig, bone sets, trails ...
    run_py(T('patch_aeca.py'), os.path.join(x, 'aeca'), os.path.join(src, 'aeca'), game)
    # ... and corrected pixel statistics in texture headers
    run_py(T('fix_texture_stats.py'), os.path.join(src, 'aeca'), game, TOOLS,
           '--revert-dims', 'teensy_pack_dark_001_0.tga.ckd,shootermoskitoteen_pack_dark0.tga.ckd', '--ref', os.path.join(x, 'aeca'))
    # stock file for the byte-wise merge of F&I's and AECA's edits to costumeteensy_rosebonbon
    run_py(T('extract_stock.py'), game, src, 'cache/itf_cooked/pc/world/home/actor/costumes/components/costumeteensy_rosebonbon.tpl.ckd')

    step('Writing the mods')
    run_py(T('split_mods.py'), src, out)
    for d in sorted(os.listdir(out)):
        p = os.path.join(out, d)
        if not os.path.isdir(os.path.join(p, 'files', 'added_files')): continue
        run_py(T('fix_texture_stats.py'), p, game, TOOLS)
        run_py(T('fix_mipmaps.py'), p, game, TOOLS)
    # pack.txt for the Mods tab's Modpack heading; logs how each mod differs from its download
    run_py(T('tag_pack.py'), out, x)

    step('Verifying against expected_sha256.txt')
    ok = subprocess.run([sys.executable, '-I', T('hashtree.py'), 'check', out, os.path.join(HERE, 'expected_sha256.txt')]).returncode == 0
    if a.patches and ok:
        step(f'Writing the patch set to {a.patches}')
        run_py(T('emit_patches.py'), 'emit', out, x, game, os.path.abspath(a.patches))
        run_py(T('emit_patches.py'), 'check', os.path.abspath(a.patches), x, game, out)
    if a.archive and ok:
        step(f'Writing {out}.7z')
        if subprocess.run([seven, 'a', '-t7z', '-mx=7', '-bso0', '-bsp0', out + '.7z', '*'], cwd=out).returncode != 0:
            fail('7-Zip archive failed')
    if a.keep_work: print('work folder kept: ' + work)
    else: shutil.rmtree(work, ignore_errors=True)
    if not ok: fail('output does not match the expected hashes (see above)')
    print(f'DONE: {out} matches the reference build (all files, SHA-256).')


if __name__ == '__main__':
    main()
