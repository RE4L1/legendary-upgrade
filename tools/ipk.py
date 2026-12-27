import struct, sys, json

def read_ipk(path):
    with open(path, 'rb') as f:
        hdr = f.read(0x40)
        magic, ver = struct.unpack('>II', hdr[:8])
        assert magic == 0x50EC12BA, hex(magic)
        nf_off = 0x2C if ver == 5 else 0x34
        base = struct.unpack('>I', hdr[0x0C:0x10])[0]
        nfiles = struct.unpack('>I', hdr[nf_off:nf_off+4])[0]
        f.seek(nf_off + 4)
        data = f.read(base)
    p = 0
    out = []
    def u32():
        nonlocal p
        v = struct.unpack_from('>I', data, p)[0]; p += 4; return v
    def u64():
        nonlocal p
        v = struct.unpack_from('>Q', data, p)[0]; p += 8; return v
    def s():
        nonlocal p
        n = u32(); v = data[p:p+n].decode('utf-8', 'replace'); p += n; return v
    for _ in range(nfiles):
        no = u32(); size = u32(); csize = u32(); ts = u64()
        offs = [u64() for _ in range(no)]
        d = s(); n = s(); crc = u32(); flag = u32()
        out.append(dict(path=d + n, size=size, csize=csize, off=offs[0] if offs else 0, crc=crc, flag=flag))
    return dict(version=ver, base=base, files=out)

if __name__ == '__main__':
    r = read_ipk(sys.argv[1])
    json.dump(r, open(sys.argv[2], 'w'), indent=0)
    print(r['version'], len(r['files']))
