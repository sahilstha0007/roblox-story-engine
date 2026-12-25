"""Fit accessories (fetched hair/hat items and any head accessory) properly onto a rig.

What "fit" does, in order:
  1. Re-anchor fetched items from canonical R6 part-local coords to the rig's own attachment point
     (R6: unchanged; R15: slot local offset on that rig's part).
  2. Push every vertex that sits inside the head ellipsoid (base head bbox + margin) or inside the body volume
     (R6 boxes / R15 part ellipsoids + margin) out to the nearest exit that is clear of everything. A vertex at
     the neck is inside both head and torso, so a plain head-then-body pass would bounce it back in - `_clear`
     tests every exit candidate against all volumes at once.
  3. Rebuild smooth normals and round.

Glasses/lenses are skipped (they sit in front of the face on purpose).

    python -m bounce.characters.fit <avatar_dir> [--margin 0.02]     refit an existing avatar.json in place
    python -m bounce.characters.fit --item <id|path> [--rig R6|R15] [--out fitted.json]
    python -m bounce.characters.fit --check                           self-checks (no Blender, no network)
"""
import copy
import json
import os
import sys

import numpy as np

from . import rig as RIG

BODY_PARTS = {
    "R6": ("Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"),
    "R15": ("LowerTorso", "UpperTorso", "LeftUpperArm", "RightUpperArm", "LeftLowerArm", "RightLowerArm",
            "LeftHand", "RightHand", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg",
            "LeftFoot", "RightFoot"),
}
CANON = {name: pos for name, (_part, pos) in RIG.R6_ATTACHMENTS.items()}


def _bbox(base, part):
    p = base["parts"][part]
    V = np.asarray(p["verts"], dtype=np.float64) + np.asarray(p["center"], dtype=np.float64)
    return V.min(0), V.max(0)


def _proxies(rig, base, margin):
    """Clearance volumes in root/world studs (same frame as part centres)."""
    out = []
    for part in BODY_PARTS[rig]:
        if part not in base["parts"]:
            continue
        lo, hi = _bbox(base, part)
        if rig == "R6":
            out.append(dict(kind="box", part=part, lo=lo - margin, hi=hi + margin, eps=0.0005))
        else:
            c, r = (lo + hi) * 0.5, (hi - lo) * 0.5 + margin
            out.append(dict(kind="ellipsoid", part=part, c=c, r=np.maximum(r, 0.05), eps=0.0015))
    return out


def _head_vol(base, margin):
    lo, hi = _bbox(base, "Head")
    return dict(kind="ellipsoid", part="Head", c=(lo + hi) * 0.5, r=(hi - lo) * 0.5 + margin, eps=0.0015)


def _bbox_vol(base, part, margin):
    lo, hi = _bbox(base, part)
    return dict(kind="box", part=part, lo=lo - margin, hi=hi + margin, eps=0.0005)


def _inside(V, vol):
    """Boolean mask of points strictly inside a volume."""
    if vol["kind"] == "ellipsoid":
        d = (V - vol["c"]) / vol["r"]
        return (d * d).sum(1) < 1.0 - 1e-12
    return np.all((V > vol["lo"]) & (V < vol["hi"]), axis=1)


def _penetration(v, vol):
    """Approximate depth a point sits inside a volume (0 when outside)."""
    if vol["kind"] == "ellipsoid":
        d = (v - vol["c"]) / vol["r"]
        return max(0.0, 1.0 - float(np.sqrt((d * d).sum())))
    if np.all((v > vol["lo"]) & (v < vol["hi"])):
        return float(min((v - vol["lo"]).min(), (vol["hi"] - v).min()))
    return 0.0


def _candidates(v, vol):
    """Points just outside one volume (the possible exits from it), with move distances."""
    if vol["kind"] == "ellipsoid":
        c, r, eps = vol["c"], vol["r"], vol.get("eps", 0.0015)
        dv = v - c
        m = float(np.linalg.norm(dv / r))
        if m > 1e-9:
            t = c + dv / m * (1.0 + eps)
        else:
            t = c + np.array([0.0, 1.0, 0.0]) * r * (1.0 + eps)
        return [t], [float(np.linalg.norm(t - v))]
    out, dist = [], []
    eps = vol.get("eps", 0.0005)
    for a in range(3):
        for lo_side in (True, False):
            t = v.copy()
            t[a] = (vol["lo"][a] - eps) if lo_side else (vol["hi"][a] + eps)
            out.append(t)
            dist.append(abs(float(t[a] - v[a])))
    return out, dist


def _clear(V, vols):
    """Move every point inside any volume to the nearest exit that is outside all volumes. Returns moved count."""
    touched = np.zeros(len(V), dtype=bool)
    for _ in range(6):
        ins = np.zeros(len(V), dtype=bool)
        for vol in vols:
            ins |= _inside(V, vol)
        idx = np.where(ins)[0]
        if not len(idx):
            break
        for i in idx:
            v = V[i]
            best, bestd = None, 1e18
            fallback, fbpen = None, 1e18
            for vol in vols:
                cand, dist = _candidates(v, vol)
                for t, dd in zip(cand, dist):
                    pen = max(_penetration(t, q) for q in vols)
                    if pen <= 0.0:
                        if dd < bestd:
                            best, bestd = t, dd
                    elif pen < fbpen:
                        fallback, fbpen = t, pen
            V[i] = best if best is not None else fallback
            touched[i] = True
    return int(touched.sum())


def _normals(V, F, fallback=None):
    N = np.zeros_like(V)
    if len(F):
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        for k in range(3):
            np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    bad = (ln[:, 0] < 1e-10)
    if fallback is not None and len(fallback) == len(V):
        N[bad] = np.asarray(fallback, dtype=np.float64)[bad]
    N = N / np.where(ln < 1e-10, 1.0, ln)
    return N


def is_head_accessory(entry):
    low = (entry.get("name") or "").lower()
    return entry.get("part") == "Head" and not any(k in low for k in ("glasses", "lens", "eye"))


def reanchor(entry, rig, atts):
    """Move a canonical item entry onto this rig's attachment (part + local offset). Mutates and returns entry."""
    if not entry.pop("canonical", False):
        return entry
    att = entry.get("attach")
    if att and att in atts and att in CANON:
        a = atts[att]
        entry["part"] = a["part"]
        local = a.get("local")
        if local is not None:
            delta = np.asarray(local, dtype=np.float64) - np.asarray(CANON[att], dtype=np.float64)
            entry["verts"] = (np.asarray(entry["verts"], dtype=np.float64) + delta).round(5).tolist()
    return entry


def fit_entry(entry, rig="R6", base=None, margin=0.02, head_clear=True, body_clear=True, atts=None):
    """Return a fitted copy of one avatar.json accessory entry."""
    rig = rig.upper()
    base = base or RIG.load_base(rig)
    atts = atts or RIG.attachments_for(rig, base)
    e = copy.deepcopy(entry)
    reanchor(e, rig, atts)
    part = e.get("part")
    if part not in base["parts"]:
        return e
    centre = np.asarray(base["parts"][part]["center"], dtype=np.float64)
    V = np.asarray(e["verts"], dtype=np.float64) + centre
    F = np.asarray(e["faces"], dtype=np.int64)
    moved = 0
    if is_head_accessory(e):
        vols = []
        if head_clear:
            vols.append(_head_vol(base, margin))
        if body_clear:
            vols += _proxies(rig, base, margin)
        if vols:
            moved = _clear(V, vols)
    elif body_clear and e.get("attach") in ("NeckAttachment", "BodyFrontAttachment", "BodyBackAttachment",
                                             "WaistFrontAttachment", "WaistCenterAttachment", "WaistBackAttachment"):
        # body-worn items: keep them out of the body part they hang on (not the head)
        moved = _clear(V, [_bbox_vol(base, part, margin)])
    if moved:
        V = V - centre
        e["verts"] = np.round(V, 5).tolist()
        e["normals"] = np.round(_normals(V, F, e.get("normals")), 4).tolist()
        e["pushed"] = int(e.get("pushed", 0)) + moved
    return e


def fit_avatar(avatar_dir, rig=None, **opts):
    """Refit every accessory of an avatar folder in place. Returns (rig, accessories changed)."""
    path = os.path.join(avatar_dir, "avatar.json")
    data = json.load(open(path))
    rig = (rig or ("R15" if "LowerTorso" in data.get("parts", {}) else "R6")).upper()
    base = RIG.load_base(rig)
    atts = RIG.attachments_for(rig, base)
    changed = 0
    for i, a in enumerate(data.get("accessories") or []):
        f = fit_entry(a, rig, base, atts=atts, **opts)
        if f.get("pushed"):
            data["accessories"][i] = f
            changed += 1
    json.dump(data, open(path, "w"), separators=(",", ":"))
    return rig, changed


def fit_item(ref, rig="R6", out=None, **opts):
    """Load an item from the library, fit it onto a rig and return the entry (optionally written to `out`)."""
    from . import fetch as F
    item, folder = F.load_item(ref)
    entry = F.item_entry(item, folder, entry_id=item.get("id"))
    entry = fit_entry(entry, rig, **opts)
    if out:
        json.dump(entry, open(out, "w"), separators=(",", ":"))
    return entry


# --------------------------------------------------------------------------- checks
def _check():
    # synthetic hair: inner shell inside the head ellipsoid + a lock hanging inside the torso
    def shell(radius, seg=12, rings=6):
        V, F = [], []
        for i in range(rings + 1):
            lat = -0.9 + 1.8 * i / rings
            for j in range(seg + 1):
                lon = 2 * np.pi * j / seg
                V.append([radius * np.cos(lat) * np.sin(lon), radius * np.sin(lat),
                          -radius * np.cos(lat) * np.cos(lon)])
        for i in range(rings):
            for j in range(seg):
                a = i * (seg + 1) + j
                b = a + seg + 1
                F += [[a, a + 1, b + 1], [a, b + 1, b]]
        return np.array(V), np.array(F)

    Vh, Fh = shell(0.55, 12, 6)
    head_c = np.array([0.0, 1.5, 0.0])                     # R6 head centre in root coords
    # part-local (relative to the head centre): torso spans x +-1, y -2.5..-0.5, z +-0.5
    lock = np.array([[0.2, -1.1, 0.2], [0.3, -1.1, 0.2], [0.2, -1.5, 0.2], [0.3, -1.5, 0.2]])
    # neck vertex: inside both head ellipsoid and torso box (the overlap that breaks naive two-pass fitting)
    neck = np.array([[0.0, -0.52, 0.0]])
    Fl = np.array([[0, 1, 3], [0, 3, 2]]) + len(Vh)
    V = np.vstack([Vh, lock, neck])
    F = np.vstack([Fh, Fl])
    entry = dict(id=1, name="item_1_hair", part="Head", attach="HairAttachment", canonical=True,
                 verts=V.tolist(), normals=np.tile([0.0, 0.0, 1.0], (len(V), 1)).tolist(),
                 uvs=np.zeros((len(V), 2)).tolist(), faces=F.tolist())
    base = RIG.load_base("R6")
    e = fit_entry(entry, "R6", base, margin=0.02)
    assert entry["verts"] == V.tolist(), "fit_entry must not mutate its input"
    W = np.asarray(e["verts"]) + head_c
    head_vol = _head_vol(base, 0.02)
    torso_vol = _bbox_vol(base, "Torso", 0.02)
    pts = W[:len(Vh) + 4]                              # shell + lock: must all be outside head AND torso
    assert not _inside(pts, head_vol).any(), "head shell or lock still inside head"
    assert not _inside(pts, torso_vol).any(), "lock or shell still inside torso"
    wn = W[-1]                                         # neck vertex: outside both volumes too
    assert not _inside(wn[None, :], head_vol)[0] or not _inside(wn[None, :], torso_vol)[0]
    assert not (_inside(wn[None, :], head_vol)[0] and _inside(wn[None, :], torso_vol)[0]), "neck vertex inside both"
    assert e["pushed"] >= len(Vh) + 4
    N = np.asarray(e["normals"])
    assert np.allclose(np.linalg.norm(N, axis=1), 1.0, atol=1e-3)
    # idempotent
    e2 = fit_entry(e, "R6", base, margin=0.02)
    assert np.allclose(e2["verts"], e["verts"], atol=1e-4), "second fit moved vertices"
    # R15: canonical HairAttachment moves to this rig's head part + local, and the shell clears that head
    base15 = RIG.load_base("R15")
    e15 = fit_entry(entry, "R15", base15, margin=0.02)
    att = RIG.attachments_for("R15", base15)["HairAttachment"]
    assert e15["part"] == att["part"] and att["part"] == "Head"
    c15 = np.array(base15["parts"]["Head"]["center"])
    W15 = np.asarray(e15["verts"]) + c15
    h15 = _head_vol(base15, 0.02)
    for vol in [h15] + _proxies("R15", base15, 0.02):
        assert not _inside(W15, vol).any(), "R15 fitted geometry still inside " + vol["part"]
    # canonical anchor moved to the R15 head's own attachment local offset
    delta = np.asarray(att["local"]) - np.asarray(RIG.R6_ATTACHMENTS["HairAttachment"][1])
    assert np.linalg.norm(delta) > 1e-4, "expected an R15 anchor delta for HairAttachment"
    # glasses are not pushed
    gl = dict(id=2, name="glasses_frame", part="Head", attach="FaceFrontAttachment",
              verts=[[0, 0.05, -0.62]], normals=[[0, 0, -1]], uvs=[[0, 0]], faces=[])
    assert fit_entry(gl, "R6", base, margin=0.02)["verts"] == gl["verts"]
    # avatar round-trip
    import tempfile
    tmp = tempfile.mkdtemp(prefix="char_fit_")
    json.dump(dict(name="t", rig="R6", parts={p: {} for p in RIG.R6_PARTS}, accessories=[entry]),
              open(os.path.join(tmp, "avatar.json"), "w"))
    rig, n = fit_avatar(tmp)
    assert rig == "R6" and n == 1
    saved = json.load(open(os.path.join(tmp, "avatar.json")))["accessories"][0]
    assert np.allclose(saved["verts"], e["verts"], atol=1e-5)
    print("fit check OK: snap+reanchor, head/body clearance (neck overlap), normals, idempotent, R6+R15, avatar round-trip")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or "--check" in argv:
        _check()
        return
    if argv[0] == "--item":
        ref = argv[1]
        rig = argv[argv.index("--rig") + 1] if "--rig" in argv else "R6"
        out = argv[argv.index("--out") + 1] if "--out" in argv else None
        E = fit_item(ref, rig, out)
        V = np.asarray(E["verts"])
        print("fitted item -> %s (%s) %d verts, pushed %d, bbox y %.2f..%.2f" % (
            E["part"], E["name"], len(V), E.get("pushed", 0), V[:, 1].min(), V[:, 1].max()))
        return
    avatar = argv[0]
    margin = float(argv[argv.index("--margin") + 1]) if "--margin" in argv else 0.02
    rig, n = fit_avatar(avatar, margin=margin)
    print("fit %s: %d accessories adjusted" % (rig, n))


if __name__ == "__main__":
    main()
