"""Unreal Engine .locres reader/writer (versions 0-3).

A .locres file maps (namespace, key) -> translated string and stores, for each
entry, the CRC32 of the source (English) string the translation was made from.
The engine shows a translation only when that hash matches the hash of the
source text compiled into the game, so the hash is kept and written back as is.

  python locres.py dump  <Game.locres> <out.jsonl>
  python locres.py build <in.jsonl> <Game.locres>      (writes version 3)
  python locres.py info  <Game.locres>

jsonl rows: {"ns": namespace, "key": key, "hash": source hash, "text": string}
"""
import json
import struct
import sys

MAGIC = bytes.fromhex('0E147475' '674A03FC' '4A15909D' 'C3377F1B')


class Reader:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def u8(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def i32(self):
        v = struct.unpack_from('<i', self.d, self.p)[0]
        self.p += 4
        return v

    def u32(self):
        v = struct.unpack_from('<I', self.d, self.p)[0]
        self.p += 4
        return v

    def i64(self):
        v = struct.unpack_from('<q', self.d, self.p)[0]
        self.p += 8
        return v

    def fstring(self):
        n = self.i32()
        if n == 0:
            return ''
        if n < 0:
            raw = self.d[self.p:self.p - n * 2]
            self.p += -n * 2
            return raw.decode('utf-16-le').rstrip('\0')
        raw = self.d[self.p:self.p + n]
        self.p += n
        return raw.decode('latin-1').rstrip('\0')


def read(path):
    """Returns (version, [(namespace, key, source_hash, text), ...]) in file order."""
    with open(path, 'rb') as f:
        r = Reader(f.read())
    version = 0
    if r.d[:16] == MAGIC:
        r.p = 16
        version = r.u8()
    strings = None
    if version >= 1:
        off = r.i64()
        back = r.p
        r.p = off
        n = r.i32()
        strings = []
        for _ in range(n):
            s = r.fstring()
            if version >= 2:
                r.i32()  # reference count
            strings.append(s)
        r.p = back
    if version >= 2:
        r.u32()  # total entry count
    rows = []
    for _ in range(r.u32()):
        if version >= 2:
            r.u32()  # namespace hash
        ns = r.fstring()
        for _ in range(r.u32()):
            if version >= 2:
                r.u32()  # key hash
            key = r.fstring()
            src_hash = r.u32()
            if version >= 1:
                text = strings[r.i32()]
            else:
                text = r.fstring()
            rows.append((ns, key, src_hash, text))
    return version, rows


# --- CityHash64 (the engine hashes namespace and key with it in version 3) ---
M64 = 0xFFFFFFFFFFFFFFFF
K0, K1, K2 = 0xc3a5c85c97cb3127, 0xb492b66fbe98f273, 0x9ae16a3b2f90404f


def _rot(v, s):
    return v if s == 0 else ((v >> s) | (v << (64 - s))) & M64


def _f64(s, i):
    return struct.unpack_from('<Q', s, i)[0]


def _f32(s, i):
    return struct.unpack_from('<I', s, i)[0]


def _smix(v):
    return v ^ (v >> 47)


def _h16(u, v, mul=0x9ddfea08eb382d69):
    a = ((u ^ v) * mul) & M64
    a ^= a >> 47
    b = ((v ^ a) * mul) & M64
    b ^= b >> 47
    return (b * mul) & M64


def _h0_16(s):
    n = len(s)
    if n >= 8:
        mul = (K2 + n * 2) & M64
        a = (_f64(s, 0) + K2) & M64
        b = _f64(s, n - 8)
        c = (_rot(b, 37) * mul + a) & M64
        d = ((_rot(a, 25) + b) * mul) & M64
        return _h16(c, d, mul)
    if n >= 4:
        mul = (K2 + n * 2) & M64
        return _h16((n + (_f32(s, 0) << 3)) & M64, _f32(s, n - 4), mul)
    if n > 0:
        y = s[0] + (s[n >> 1] << 8)
        z = n + (s[n - 1] << 2)
        return (_smix((y * K2 ^ z * K0) & M64) * K2) & M64
    return K2


def _h17_32(s):
    n = len(s)
    mul = (K2 + n * 2) & M64
    a = (_f64(s, 0) * K1) & M64
    b = _f64(s, 8)
    c = (_f64(s, n - 8) * mul) & M64
    d = (_f64(s, n - 16) * K2) & M64
    return _h16((_rot((a + b) & M64, 43) + _rot(c, 30) + d) & M64,
                (a + _rot((b + K2) & M64, 18) + c) & M64, mul)


def _weak(w, x, y, z, a, b):
    a = (a + w) & M64
    b = _rot((b + a + z) & M64, 21)
    c = a
    a = (a + x + y) & M64
    b = (b + _rot(a, 44)) & M64
    return (a + z) & M64, (b + c) & M64


def _weak_at(s, i, a, b):
    return _weak(_f64(s, i), _f64(s, i + 8), _f64(s, i + 16), _f64(s, i + 24), a, b)


def _h33_64(s):
    n = len(s)
    mul = (K2 + n * 2) & M64
    a = (_f64(s, 0) * K2) & M64
    b = _f64(s, 8)
    c = _f64(s, n - 24)
    d = _f64(s, n - 32)
    e = (_f64(s, 16) * K2) & M64
    f = (_f64(s, 24) * 9) & M64
    g = _f64(s, n - 8)
    h = (_f64(s, n - 16) * mul) & M64
    u = (_rot((a + g) & M64, 43) + ((_rot(b, 30) + c) * 9)) & M64
    v = (((a + g) ^ d) + f + 1) & M64
    w = (_bswap((u + v) * mul & M64) + h) & M64
    x = (_rot((e + f) & M64, 42) + c) & M64
    y = ((_bswap(((v + w) * mul) & M64) + g) * mul) & M64
    z = (e + f + c) & M64
    a = (_bswap((((x + z) * mul) + y) & M64) + b) & M64
    b = (_smix(((z + a) * mul + d + h) & M64) * mul) & M64
    return (b + x) & M64


def _bswap(v):
    return int.from_bytes(v.to_bytes(8, 'little'), 'big')


def cityhash64(s):
    n = len(s)
    if n <= 16:
        return _h0_16(s)
    if n <= 32:
        return _h17_32(s)
    if n <= 64:
        return _h33_64(s)
    x = _f64(s, n - 40)
    y = (_f64(s, n - 16) + _f64(s, n - 56)) & M64
    z = _h16((_f64(s, n - 48) + n) & M64, _f64(s, n - 24))
    v = _weak_at(s, n - 64, n, z)
    w = _weak_at(s, n - 32, (y + K1) & M64, x)
    x = (x * K1 + _f64(s, 0)) & M64
    i = 0
    rem = (n - 1) & ~63
    while True:
        x = (_rot((x + y + v[0] + _f64(s, i + 8)) & M64, 37) * K1) & M64
        y = (_rot((y + v[1] + _f64(s, i + 48)) & M64, 42) * K1) & M64
        x ^= w[1]
        y = (y + v[0] + _f64(s, i + 40)) & M64
        z = (_rot((z + w[0]) & M64, 33) * K1) & M64
        v = _weak_at(s, i, (v[1] * K1) & M64, (x + w[0]) & M64)
        w = _weak_at(s, i + 32, (z + w[1]) & M64, (y + _f64(s, i + 16)) & M64)
        z, x = x, z
        i += 64
        rem -= 64
        if rem == 0:
            break
    return _h16((_h16(v[0], w[0]) + _smix(y) * K1 + z) & M64,
                (_h16(v[1], w[1]) + x) & M64)


def str_hash(s):
    """FTextKey hash of a namespace or key in a version 3 file (0 for the empty string)."""
    if not s:
        return 0
    h = cityhash64(s.encode('utf-16-le'))
    return ((h & 0xFFFFFFFF) + ((h >> 32) * 23)) & 0xFFFFFFFF


def _fstr(s):
    if s == '':
        return struct.pack('<i', 0)
    try:
        raw = s.encode('ascii') + b'\0'
        return struct.pack('<i', len(raw)) + raw
    except UnicodeEncodeError:
        raw = s.encode('utf-16-le') + b'\0\0'
        return struct.pack('<i', -(len(raw) // 2)) + raw


def write(path, rows):
    """Writes a version 3 file. rows: [(namespace, key, source_hash, text), ...]."""
    by_ns = {}
    for ns, key, src_hash, text in rows:
        by_ns.setdefault(ns, []).append((key, src_hash, text))
    strings, index, refs = [], {}, []
    body = bytearray()
    body += struct.pack('<I', len(rows))
    body += struct.pack('<I', len(by_ns))
    for ns, keys in by_ns.items():
        body += struct.pack('<I', str_hash(ns)) + _fstr(ns)
        body += struct.pack('<I', len(keys))
        for key, src_hash, text in keys:
            i = index.get(text)
            if i is None:
                i = index[text] = len(strings)
                strings.append(text)
                refs.append(0)
            refs[i] += 1
            body += struct.pack('<I', str_hash(key)) + _fstr(key)
            body += struct.pack('<Ii', src_hash, i)
    head = MAGIC + bytes([3])
    off = len(head) + 8 + len(body)
    tail = bytearray(struct.pack('<i', len(strings)))
    for s, n in zip(strings, refs):
        tail += _fstr(s) + struct.pack('<i', n)
    with open(path, 'wb') as f:
        f.write(head + struct.pack('<q', off) + body + tail)


def main(argv):
    if len(argv) >= 3 and argv[1] == 'info':
        version, rows = read(argv[2])
        print('version %d, %d entries, %d namespaces' % (version, len(rows), len({r[0] for r in rows})))
    elif len(argv) == 4 and argv[1] == 'dump':
        version, rows = read(argv[2])
        with open(argv[3], 'w', encoding='utf-8', newline='\n') as f:
            for ns, key, h, text in rows:
                f.write(json.dumps({'ns': ns, 'key': key, 'hash': h, 'text': text}, ensure_ascii=False) + '\n')
        print('version %d, %d entries -> %s' % (version, len(rows), argv[3]))
    elif len(argv) == 4 and argv[1] == 'build':
        rows = []
        with open(argv[2], encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    o = json.loads(line)
                    rows.append((o['ns'], o['key'], o['hash'], o['text']))
        write(argv[3], rows)
        print('%d entries -> %s' % (len(rows), argv[3]))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
