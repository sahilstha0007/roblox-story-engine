"""Roblox .mesh parser (versions 1.x - 5.x). Pure Python, no dependencies.

parse_mesh(bytes) -> dict(version, verts[(x,y,z)], normals, uvs[(u,v)], colors, faces[(a,b,c)])
UVs are returned exactly as stored (v=0 at the TOP of the image).
"""
import re
import struct


class MeshError(Exception):
    pass


def _parse_v1(data, version):
    text = data.decode("latin-1")
    lines = text.split("\n", 2)
    nfaces = int(lines[1].strip())
    nums = re.findall(r"\[([^\]]*)\]", lines[2])
    scale = 0.5 if version == "1.00" else 1.0
    verts, normals, uvs, faces = [], [], [], []
    for i in range(nfaces * 3):
        p = [float(x) for x in nums[i * 3].split(",")]
        n = [float(x) for x in nums[i * 3 + 1].split(",")]
        t = [float(x) for x in nums[i * 3 + 2].split(",")]
        verts.append((p[0] * scale, p[1] * scale, p[2] * scale))
        normals.append(tuple(n))
        uvs.append((t[0], 1.0 - t[1]))
    for i in range(nfaces):
        faces.append((i * 3, i * 3 + 1, i * 3 + 2))
    return dict(version=version, verts=verts, normals=normals, uvs=uvs,
                colors=None, faces=faces)


def _read_verts(data, off, n, size):
    verts, normals, uvs, colors = [], [], [], ([] if size >= 40 else None)
    for i in range(n):
        o = off + i * size
        px, py, pz, nx, ny, nz, u, v = struct.unpack_from("<8f", data, o)
        verts.append((px, py, pz))
        normals.append((nx, ny, nz))
        uvs.append((u, v))
        if colors is not None:
            colors.append(tuple(data[o + 36:o + 40]))
    return verts, normals, uvs, colors


def parse_mesh(data):
    if not data.startswith(b"version "):
        raise MeshError("not a Roblox mesh: %r" % data[:16])
    version = data[8:12].decode()
    if version.startswith("1."):
        return _parse_v1(data, version)
    off = data.index(b"\n") + 1
    major = version[0]
    if major == "2":
        hsize, vsize, fsize, nv, nf = struct.unpack_from("<HBBII", data, off)
        lods = None
    elif major == "3":
        hsize, vsize, fsize, lsize, nlods, nv, nf = struct.unpack_from("<HBBHHII", data, off)
    elif major in "45":
        hsize, lodtype, nv, nf, nlods, nbones, bnsize, nsub, nhq, _ = struct.unpack_from(
            "<HHIIHHIHBB", data, off)
        vsize, fsize = 40, 12
    else:
        raise MeshError("unsupported mesh version %s" % version)
    p = off + hsize
    verts, normals, uvs, colors = _read_verts(data, p, nv, vsize)
    p += nv * vsize
    if major in "45" and nbones > 0:
        p += nv * 8
    faces = [struct.unpack_from("<3I", data, p + i * fsize) for i in range(nf)]
    p += nf * fsize
    if major != "2" and nlods >= 2:
        lod = struct.unpack_from("<%dI" % nlods, data, p)
        faces = faces[lod[0]:lod[1]]  # highest quality LOD only
    return dict(version=version, verts=verts, normals=normals, uvs=uvs,
                colors=colors, faces=faces)


if __name__ == "__main__":
    import sys
    for path in sys.argv[1:]:
        m = parse_mesh(open(path, "rb").read())
        xs = [v[0] for v in m["verts"]]; ys = [v[1] for v in m["verts"]]; zs = [v[2] for v in m["verts"]]
        us = [t[0] for t in m["uvs"]]; vs = [t[1] for t in m["uvs"]]
        print("%s v%s verts=%d faces=%d  x[%.2f,%.2f] y[%.2f,%.2f] z[%.2f,%.2f]  u[%.3f,%.3f] v[%.3f,%.3f]" % (
            path.replace("\\", "/").split("/")[-1], m["version"], len(m["verts"]), len(m["faces"]),
            min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), min(us), max(us), min(vs), max(vs)))
