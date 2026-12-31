"""Minimal Unreal Engine 4 .pak reader (pak versions 8-11, zlib or no compression)
and writer (version 8, no compression: the format of the Korean mod's own pak).

Reading is used to list a pak and to pull single files (the English text table,
the fonts of the Korean mod) out of it without unpacking the whole archive.
Game paks are only ever opened for reading.

  python pak.py info <file.pak>
  python pak.py list <file.pak> [substring]
  python pak.py extract <file.pak> <path inside pak> <out file>
"""
import hashlib
import struct
import sys
import zlib

PAK_MAGIC = 0x5A6F12E1


class Pak:
    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        self.f.seek(0, 2)
        self.size = self.f.tell()
        self._footer()
        self._index()

    def close(self):
        self.f.close()

    def _footer(self):
        # v8+: guid(16) encrypted(1) magic(4) version(4) offset(8) size(8) sha1(20) methods(N*32)
        for methods, extra in ((5, 0), (5, 1), (4, 0)):
            n = 16 + 1 + 4 + 4 + 8 + 8 + 20 + extra + methods * 32
            self.f.seek(self.size - n)
            b = self.f.read(n)
            if struct.unpack_from('<I', b, 17)[0] == PAK_MAGIC:
                self.encrypted_index = b[16] != 0
                self.version, self.index_offset, self.index_size = struct.unpack_from('<IQQ', b, 21)
                names = b[61 + extra:]
                self.methods = [names[i * 32:(i + 1) * 32].split(b'\0')[0].decode('ascii') for i in range(methods)]
                return
        raise ValueError('not a v8+ pak: ' + self.path)

    @staticmethod
    def _fstring(b, p):
        n = struct.unpack_from('<i', b, p)[0]
        p += 4
        if n < 0:
            s = b[p:p - n * 2].decode('utf-16-le').rstrip('\0')
            return s, p - n * 2
        return b[p:p + n].decode('latin-1').rstrip('\0'), p + n

    def _index(self):
        if self.encrypted_index:
            raise ValueError('encrypted index')
        self.f.seek(self.index_offset)
        b = self.f.read(self.index_size)
        self.mount, p = self._fstring(b, 0)
        self.count = struct.unpack_from('<i', b, p)[0]
        p += 4
        self.files = {}
        if self.version < 10:
            for _ in range(self.count):
                name, p = self._fstring(b, p)
                entry, p = self._entry(b, p)
                self.files[name] = entry
            return
        p += 8  # path hash seed
        has_hash = struct.unpack_from('<i', b, p)[0]
        p += 4
        if has_hash:
            p += 8 + 8 + 20
        has_dir = struct.unpack_from('<i', b, p)[0]
        p += 4
        if not has_dir:
            raise ValueError('pak has no full directory index')
        dir_off, dir_size = struct.unpack_from('<qq', b, p)
        p += 8 + 8 + 20
        enc_size = struct.unpack_from('<i', b, p)[0]
        p += 4
        self.encoded = b[p:p + enc_size]
        p += enc_size
        n_plain = struct.unpack_from('<i', b, p)[0]
        p += 4
        self.plain = []
        for _ in range(n_plain):
            entry, p = self._entry(b, p)
            self.plain.append(entry)
        self.f.seek(dir_off)
        d = self.f.read(dir_size)
        q = 0
        n_dirs = struct.unpack_from('<i', d, q)[0]
        q += 4
        for _ in range(n_dirs):
            dname, q = self._fstring(d, q)
            n_files = struct.unpack_from('<i', d, q)[0]
            q += 4
            for _ in range(n_files):
                fname, q = self._fstring(d, q)
                loc = struct.unpack_from('<i', d, q)[0]
                q += 4
                self.files[(dname + fname).lstrip('/')] = loc

    def _entry(self, b, p):
        """A full FPakEntry record (pak versions 8-11)."""
        offset, csize, usize = struct.unpack_from('<qqq', b, p)
        p += 24
        if self.version == 8 and len(self.methods) == 4:
            method = b[p]
            p += 1
        else:
            method = struct.unpack_from('<I', b, p)[0]
            p += 4
        p += 20
        blocks = []
        if method:
            n = struct.unpack_from('<i', b, p)[0]
            p += 4
            for _ in range(n):
                blocks.append(struct.unpack_from('<qq', b, p))
                p += 16
        encrypted = b[p]
        p += 1
        block_size = struct.unpack_from('<I', b, p)[0]
        p += 4
        return dict(offset=offset, csize=csize, usize=usize, method=method, blocks=blocks,
                    encrypted=encrypted, block_size=block_size, relative=self.version >= 5), p

    def _decode(self, loc):
        """An entry of the bit-packed index (pak versions 10+)."""
        if loc < 0:
            return self.plain[-loc - 1]
        b, p = self.encoded, loc
        flags = struct.unpack_from('<I', b, p)[0]
        p += 4
        method = (flags >> 23) & 0x3f
        encrypted = (flags >> 22) & 1
        n_blocks = (flags >> 6) & 0xffff
        block_size = flags & 0x3f
        if block_size == 0x3f:
            block_size = struct.unpack_from('<I', b, p)[0]
            p += 4
        else:
            block_size <<= 11

        def num(small):
            nonlocal p
            if small:
                v = struct.unpack_from('<I', b, p)[0]
                p += 4
            else:
                v = struct.unpack_from('<Q', b, p)[0]
                p += 8
            return v
        offset = num(flags & 0x80000000)
        usize = num(flags & 0x40000000)
        csize = num(flags & 0x20000000) if method else usize
        header = 8 + 8 + 8 + 4 + 20 + 1 + 4
        if method:
            header += 4 + n_blocks * 16
        blocks = []
        if n_blocks == 1 and not encrypted:
            blocks.append((header, header + csize))
        elif n_blocks:
            pos = header
            for _ in range(n_blocks):
                sz = struct.unpack_from('<I', b, p)[0]
                p += 4
                blocks.append((pos, pos + sz))
                pos += (sz + 15) & ~15 if encrypted else sz
        if n_blocks == 1:
            block_size = usize
        return dict(offset=offset, csize=csize, usize=usize, method=method, blocks=blocks,
                    encrypted=encrypted, block_size=block_size, relative=True)

    def entry(self, name):
        e = self.files[name]
        return self._decode(e) if isinstance(e, int) else e

    def read(self, name):
        e = self.entry(name)
        if e['encrypted']:
            raise ValueError('encrypted entry: ' + name)
        if not e['method']:
            header = 8 + 8 + 8 + 4 + 20 + 1 + 4
            self.f.seek(e['offset'] + header)
            return self.f.read(e['usize'])
        method = self.methods[e['method'] - 1]
        if method.lower() != 'zlib':
            raise ValueError('compression %s is not supported: %s' % (method, name))
        out = bytearray()
        for start, end in e['blocks']:
            base = e['offset'] if e['relative'] else 0
            self.f.seek(base + start)
            out += zlib.decompress(self.f.read(end - start))
        if len(out) != e['usize']:
            raise ValueError('size mismatch for ' + name)
        return bytes(out)


def write_pak(path, files, mount='../../../'):
    """Writes a version 8 pak without compression. files: [(path inside pak, bytes), ...]."""
    def fstr(s):
        raw = s.encode('ascii') + b'\0'
        return struct.pack('<i', len(raw)) + raw

    def record(offset, data):
        return (struct.pack('<qqqI', offset, len(data), len(data), 0) + hashlib.sha1(data).digest() +
                b'\0' + struct.pack('<I', 0))

    body = bytearray()
    index = bytearray(fstr(mount) + struct.pack('<i', len(files)))
    for name, data in files:
        index += fstr(name) + record(len(body), data)
        body += record(0, data) + data
    footer = (b'\0' * 16 + b'\0' + struct.pack('<IIqq', PAK_MAGIC, 8, len(body), len(index)) +
              hashlib.sha1(bytes(index)).digest() + b'\0' * (5 * 32))
    with open(path, 'wb') as f:
        f.write(body + index + footer)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    pak = Pak(argv[2])
    if argv[1] == 'info':
        print('version %d, %d files, mount %s, compression %s, index at %d' % (
            pak.version, len(pak.files), pak.mount, [m for m in pak.methods if m], pak.index_offset))
    elif argv[1] == 'list':
        sub = argv[3].lower() if len(argv) > 3 else ''
        for name in sorted(pak.files):
            if sub in name.lower():
                e = pak.entry(name)
                print('%12d %s%s' % (e['usize'], name, '' if not e['method'] else '  [' + pak.methods[e['method'] - 1] + ']'))
    elif argv[1] == 'extract' and len(argv) == 5:
        data = pak.read(argv[3])
        with open(argv[4], 'wb') as f:
            f.write(data)
        print('%d bytes -> %s' % (len(data), argv[4]))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
