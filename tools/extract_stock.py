"""Copy one file out of the stock PC game's Bundle_PC.ipk (base for merge_mods.py's 3-way merge).

usage: python -I extract_stock.py <PC game folder> <src root> <path inside ipk>
Writes <src root>/_pc_originals/<path>.
"""
import os, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stock import Stock

GAME, SRC, KEY = sys.argv[1:4]
d = Stock(GAME).read(KEY.lower())     # also with mods applied through a Rayman Control Panel library
o = os.path.join(SRC, '_pc_originals', *KEY.split('/'))
os.makedirs(os.path.dirname(o), exist_ok=True)
open(o, 'wb').write(d)
print('stock original:', KEY.rsplit('/', 1)[1], len(d), 'bytes')
