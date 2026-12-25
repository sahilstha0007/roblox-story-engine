"""Minimal Roblox model reader (.rbxm binary and .rbxmx XML). Pure Python + numpy.

load(bytes) -> list of root Instance objects.
Only the property types needed for avatars are decoded; others are skipped.
CFrames are returned as (pos(x,y,z), rot[9] row-major).
"""
import math
import struct
import xml.etree.ElementTree as ET

import numpy as np


class Instance:
    def __init__(self, class_name):
        self.class_name = class_name
        self.props = {}
        self.children = []
        self.parent = None

    @property
    def name(self):
        return self.props.get("Name", self.class_name)

    def descendants(self):
        for c in self.children:
            yield c
            yield from c.descendants()

    def find(self, class_name=None, name=None):
        for d in self.descendants():
            if (class_name is None or d.class_name == class_name) and (name is None or d.name == name):
                return d
        return None

    def find_all(self, class_name):
        return [d for d in self.descendants() if d.class_name == class_name]

    def __repr__(self):
        return "<%s %r>" % (self.class_name, self.name)


# ---------------------------------------------------------------- LZ4 block
def lz4_block(src, out_len):
    dst = bytearray()
    i, n = 0, len(src)
    while i < n:
        tok = src[i]; i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1
                lit += b
                if b != 255:
                    break
        dst += src[i:i + lit]; i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8); i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(dst) - off
        if off >= ml:
            dst += dst[start:start + ml]
        else:
            for k in range(ml):
                dst.append(dst[start + k])
    assert len(dst) == out_len, (len(dst), out_len)
    return bytes(dst)


# ---------------------------------------------------------------- helpers
class Reader:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def u8(self):
        v = self.d[self.p]; self.p += 1; return v

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]; self.p += 4; return v

    def i32(self):
        v = struct.unpack_from("<i", self.d, self.p)[0]; self.p += 4; return v

    def string(self):
        n = self.u32()
        s = self.d[self.p:self.p + n]; self.p += n
        return s

    def interleaved_u32(self, n):
        raw = np.frombuffer(self.d, dtype=np.uint8, count=n * 4, offset=self.p).reshape(4, n)
        self.p += n * 4
        return ((raw[0].astype(np.uint32) << 24) | (raw[1].astype(np.uint32) << 16) |
                (raw[2].astype(np.uint32) << 8) | raw[3].astype(np.uint32))

    def ints(self, n):
        u = self.interleaved_u32(n)
        return ((u >> 1).astype(np.int64) ^ -(u & 1).astype(np.int64)).astype(np.int64)

    def refs(self, n):
        return np.cumsum(self.ints(n))

    def floats(self, n):
        u = self.interleaved_u32(n)
        u = (u >> 1) | ((u & 1) << 31)
        return u.astype(np.uint32).view(np.float32)


def _euler(x, y, z):
    x, y, z = math.radians(x), math.radians(y), math.radians(z)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return [round(float(v)) + 0.0 for v in (rx @ ry @ rz).reshape(9)]


_ROT = {0x02: (0, 0, 0), 0x03: (90, 0, 0), 0x05: (0, 180, 180), 0x06: (-90, 0, 0), 0x07: (0, 180, 90),
        0x09: (0, 90, 90), 0x0A: (0, 0, 90), 0x0C: (0, -90, 90), 0x0D: (-90, -90, 0), 0x0E: (0, -90, 0),
        0x10: (90, -90, 0), 0x11: (0, 90, 180), 0x14: (0, 180, 0), 0x15: (-90, -180, 0), 0x17: (0, 0, 180),
        0x18: (90, 180, 0), 0x19: (0, 0, -90), 0x1B: (0, -90, -90), 0x1C: (0, -180, -90), 0x1E: (0, 90, -90),
        0x1F: (90, 90, 0), 0x20: (0, 90, 0), 0x22: (-90, 90, 0), 0x23: (0, -90, 180)}
IDENT = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]


def _text(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b  # binary blob, keep bytes


def _read_prop(r, t, n):
    if t == 0x01:
        return [_text(r.string()) for _ in range(n)]
    if t == 0x02:
        return [bool(r.u8()) for _ in range(n)]
    if t == 0x03:
        return [int(v) for v in r.ints(n)]
    if t == 0x04:
        return [float(v) for v in r.floats(n)]
    if t == 0x0B or t == 0x12:
        return [int(v) for v in r.interleaved_u32(n)]
    if t == 0x0C:
        a, b, c = r.floats(n), r.floats(n), r.floats(n)
        return [(float(a[i]), float(b[i]), float(c[i])) for i in range(n)]
    if t == 0x0D:
        a, b = r.floats(n), r.floats(n)
        return [(float(a[i]), float(b[i])) for i in range(n)]
    if t == 0x0E:
        a, b, c = r.floats(n), r.floats(n), r.floats(n)
        return [(float(a[i]), float(b[i]), float(c[i])) for i in range(n)]
    if t == 0x10:
        rots = []
        for _ in range(n):
            rid = r.u8()
            if rid == 0:
                rots.append(list(struct.unpack_from("<9f", r.d, r.p))); r.p += 36
            else:
                rots.append(_euler(*_ROT.get(rid, (0, 0, 0))))
        a, b, c = r.floats(n), r.floats(n), r.floats(n)
        return [((float(a[i]), float(b[i]), float(c[i])), rots[i]) for i in range(n)]
    if t == 0x13:
        return [int(v) for v in r.refs(n)]
    if t == 0x1A:
        a = r.d[r.p:r.p + n]; b = r.d[r.p + n:r.p + 2 * n]; c = r.d[r.p + 2 * n:r.p + 3 * n]
        r.p += 3 * n
        return [(a[i] / 255.0, b[i] / 255.0, c[i] / 255.0) for i in range(n)]
    if t == 0x22:  # Content
        kinds = [int(v) for v in r.ints(n)]
        uris = [_text(r.string()) for _ in range(r.u32())]
        out, k = [], 0
        for kind in kinds:
            if kind == 1 and k < len(uris):
                out.append(uris[k]); k += 1
            else:
                out.append("")
        return out
    return None


def _load_binary(data):
    r = Reader(data)
    r.p = 16
    n_classes, n_inst = r.i32(), r.i32()
    r.p += 8
    classes, inst = {}, {}
    parents = []
    while r.p < len(data):
        name = data[r.p:r.p + 4]; r.p += 4
        clen, ulen = r.u32(), r.u32()
        r.p += 4
        if clen == 0:
            chunk = data[r.p:r.p + ulen]; r.p += ulen
        else:
            raw = data[r.p:r.p + clen]; r.p += clen
            if raw[:4] == b"\x28\xb5\x2f\xfd":
                from compression import zstd
                chunk = zstd.decompress(raw)
            else:
                chunk = lz4_block(raw, ulen)
        c = Reader(chunk)
        if name == b"INST":
            cid = c.i32(); cname = c.string().decode(); fmt = c.u8(); cnt = c.i32()
            ids = [int(v) for v in c.refs(cnt)]
            classes[cid] = ids
            for i in ids:
                inst[i] = Instance(cname)
        elif name == b"PROP":
            cid = c.i32(); pname = c.string().decode(); t = c.u8()
            ids = classes[cid]
            try:
                vals = _read_prop(c, t, len(ids))
            except Exception:
                vals = None
            if vals is not None:
                for i, v in zip(ids, vals):
                    inst[i].props[pname] = v
        elif name == b"PRNT":
            c.u8(); cnt = c.i32()
            kids = c.refs(cnt); pars = c.refs(cnt)
            parents = list(zip([int(v) for v in kids], [int(v) for v in pars]))
        elif name == b"END\x00":
            break
    roots = []
    for kid, par in parents:
        if par < 0 or par not in inst:
            roots.append(inst[kid])
        else:
            inst[kid].parent = inst[par]
            inst[par].children.append(inst[kid])
    return roots


def _xml_item(el):
    it = Instance(el.get("class"))
    props = el.find("Properties")
    if props is not None:
        for p in props:
            key, tag = p.get("name"), p.tag
            if tag in ("string", "ProtectedString", "BinaryString"):
                it.props[key] = p.text or ""
            elif tag == "Content":
                u = p.find("url")
                it.props[key] = (u.text or "") if u is not None else (p.text or "")
            elif tag == "bool":
                it.props[key] = (p.text or "").strip() == "true"
            elif tag in ("int", "token", "int64"):
                it.props[key] = int(p.text or 0)
            elif tag in ("float", "double"):
                it.props[key] = float(p.text or 0)
            elif tag in ("Vector3", "Color3") and len(p):
                it.props[key] = tuple(float(c.text) for c in p)
            elif tag == "CoordinateFrame":
                v = {c.tag: float(c.text) for c in p}
                it.props[key] = ((v["X"], v["Y"], v["Z"]),
                                 [v[k] for k in ("R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")])
    for c in el.findall("Item"):
        k = _xml_item(c); k.parent = it; it.children.append(k)
    return it


def load(data):
    if data.startswith(b"<roblox!"):
        return _load_binary(data)
    if data.lstrip().startswith(b"<roblox"):
        return [_xml_item(e) for e in ET.fromstring(data).findall("Item")]
    raise ValueError("not a Roblox model: %r" % data[:16])


def dump(roots, depth=0, keys=None):
    for it in roots:
        shown = {k: v for k, v in it.props.items()
                 if (keys is None or k in keys) and not isinstance(v, bytes) and len(str(v)) < 160}
        print("  " * depth + "%s %r %s" % (it.class_name, it.name, shown if keys else ""))
        dump(it.children, depth + 1, keys)
