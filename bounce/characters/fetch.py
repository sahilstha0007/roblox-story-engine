"""Fetch Roblox catalog items (hair, hats, face/neck/back accessories) into the character item library.

    python -m bounce.characters.fetch search "curly brown hair"       find catalog ids (no key needed)
    python -m bounce.characters.fetch info <id>                        name, type, creator, library status
    python -m bounce.characters.fetch <id|url> [--out DIR] [--force]   download + parse -> assets/characters/items/<id>/

Downloading a new item uses the repo's existing Roblox Open Cloud path (`rbx.fetch`, ROBLOX_API_KEY in keys.env,
permission legacy-asset:manage). Textures and a 150px thumbnail (best effort) are saved next to item.json.

item.json stores the item in canonical R6 part-local studs (origin at the part centre, -z forward, y up) with
the slot's attachment moved to the rig attachment point. Fitting onto a specific rig happens in fit.py -
hair and hat items are snapped and pushed clear of the head/body there.
"""
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rbx import fetch as rfetch, rbxm  # noqa: E402
from rbx.mesh import parse_mesh  # noqa: E402

from . import materials as M  # noqa: E402
from . import rig as RIG  # noqa: E402

ITEMS_DIR = os.path.join(ROOT, "assets", "characters", "items")
UA = {"User-Agent": "Mozilla/5.0 (roblox-story-engine character fetch)", "Accept": "application/json"}

# Roblox accessory asset type id -> (kind, default attachment slot, PBR preset when the item has no texture)
ASSET_KINDS = {
    8: ("hat", "HatAttachment", "fur"),
    41: ("hair", "HairAttachment", "hair"),
    42: ("face", "FaceFrontAttachment", "hair"),
    43: ("neck", "NeckAttachment", "fur"),
    44: ("shoulder", "LeftShoulderAttachment", "leather"),
    45: ("front", "BodyFrontAttachment", "cotton"),
    46: ("back", "BodyBackAttachment", "canvas"),
    47: ("waist", "WaistFrontAttachment", "leather"),
}
CANON = {name: pos for name, (_part, pos) in RIG.R6_ATTACHMENTS.items()}
KIND_ROUGH = {"hair": 0.42, "hat": 0.65, "face": 0.5, "neck": 0.7, "shoulder": 0.55,
              "front": 0.7, "back": 0.7, "waist": 0.55, "accessory": 0.65}


# --------------------------------------------------------------------------- HTTP helpers (public, keyless)
def _get(url, timeout=25):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def _get_json(url):
    try:
        return json.loads(_get(url))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RuntimeError("Roblox is rate limiting this connection (HTTP 429). Wait a minute and retry.") from None
        raise RuntimeError("Roblox request failed (HTTP %d): %s" % (e.code, url)) from None


def search(keyword, limit=10, cursor=None, category=11):
    """Catalog search (accessories by default). Returns (items, next_cursor)."""
    limit = 10 if limit <= 10 else (28 if limit <= 28 else 30)  # API allows only 10, 28 or 30
    q = {"Category": category, "Limit": limit, "Keyword": keyword}
    if cursor:
        q["Cursor"] = cursor
    d = _get_json("https://catalog.roblox.com/v1/search/items/details?" + urllib.parse.urlencode(q))
    out = []
    for it in d.get("data", []):
        if it.get("itemType") not in (None, "Asset"):
            continue
        out.append(dict(id=int(it["id"]), name=it.get("name", ""), price=it.get("price"),
                        asset_type=it.get("assetType") or it.get("assetTypeId"),
                        creator=it.get("creatorName", ""), favorites=it.get("totalFavorites")))
    return out, d.get("nextPageCursor")


def details(aid):
    """Public asset details (name, asset type, creator). Best effort: {} when unavailable."""
    try:
        d = _get_json("https://economy.roblox.com/v2/assets/%d/details" % int(aid))
        return dict(name=d.get("Name") or "", asset_type_id=d.get("AssetTypeId"),
                    creator=(d.get("Creator") or {}).get("Name", ""))
    except Exception:
        return {}


def thumbnail_url(aid, size="150x150"):
    try:
        d = _get_json("https://thumbnails.roblox.com/v1/assets?assetIds=%d&size=%s&format=Png" % (int(aid), size))
        return (d.get("data") or [{}])[0].get("imageUrl")
    except Exception:
        return None


# --------------------------------------------------------------------------- model parsing
def _find_handle(root):
    """The part that holds the mesh: Accessory/Hat's Handle, or a MeshPart anywhere in the model."""
    def children(x):
        yield x
        for c in x.children:
            yield from children(c)

    allx = list(children(root))
    for x in allx:
        if x.name == "Handle" and x.class_name in ("Part", "MeshPart"):
            return x
    for x in allx:
        if x.class_name == "MeshPart":
            return x
    for x in allx:
        if x.class_name == "Part" and any(c.class_name == "SpecialMesh" for c in x.children):
            return x
    return None


def _resolve_attachment(handle, asset_type_id=None):
    names = [c.name for c in handle.children if c.class_name == "Attachment"]
    for n in names:
        if n in CANON:
            return n
    if names:
        raise ValueError("unsupported attachment(s) %s (supported: %s)" % (", ".join(names), ", ".join(sorted(CANON))))
    if asset_type_id in ASSET_KINDS:
        return ASSET_KINDS[asset_type_id][1]
    raise ValueError("model has no Attachment; pass an item type or fetch details first")


def parse_model(data, asset_type_id=None, get_asset=None, mesh_parser=None):
    """Parse an accessory .rbxm (Accessory/Hat/Model) -> canonical R6 part-local geometry + texture bytes."""
    get_asset = get_asset or rfetch.fetch
    mesh_parser = mesh_parser or parse_mesh
    roots = rbxm.load(data)
    if not roots:
        raise ValueError("empty Roblox model")
    root = roots[0]
    handle = _find_handle(root)
    if handle is None:
        raise ValueError("no Handle/MeshPart found in model %r" % (root.name,))
    attach_name = _resolve_attachment(handle, asset_type_id)
    att = next(c for c in handle.children if c.class_name == "Attachment" and c.name == attach_name)
    apos, arot = att.props.get("CFrame", ((0, 0, 0), rbxm.IDENT))
    sm = next((c for c in handle.children if c.class_name == "SpecialMesh"), None)
    if sm is not None:
        mesh_ref = sm.props.get("MeshId")
        if not mesh_ref:
            raise ValueError("SpecialMesh without MeshId (primitive shapes are not accessories)")
        tex_ref = sm.props.get("TextureId")
        scale = sm.props.get("Scale", (1, 1, 1))
        offset = sm.props.get("Offset", (0, 0, 0))
        tint = sm.props.get("VertexColor", (1, 1, 1))
    else:
        mesh_ref = handle.props.get("MeshId") or handle.props.get("MeshID")
        if not mesh_ref:
            raise ValueError("handle has neither SpecialMesh nor MeshId")
        tex_ref = handle.props.get("TextureID") or handle.props.get("TextureId")
        size = handle.props.get("size") or handle.props.get("Size")
        init = handle.props.get("InitialSize")
        scale = tuple(s / i for s, i in zip(size, init)) if size and init else (1, 1, 1)
        offset = (0, 0, 0)
        tint = handle.props.get("Color") or (1, 1, 1)
    Rinv = np.array(arot, dtype=np.float64).reshape(3, 3).T
    anchor = np.array(CANON[attach_name], dtype=np.float64)
    shift = anchor - Rinv @ np.array(apos, dtype=np.float64)
    m = mesh_parser(get_asset(rfetch.asset_id(mesh_ref)))
    V = (np.array(m["verts"], dtype=np.float64) * np.array(scale, dtype=np.float64)
         + np.array(offset, dtype=np.float64)) @ Rinv.T + shift
    N = np.array(m["normals"], dtype=np.float64) @ Rinv.T
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    N = N / np.where(ln < 1e-9, 1.0, ln)
    tex_bytes = None
    if tex_ref and rfetch.asset_id(tex_ref):
        try:
            tex_bytes = get_asset(rfetch.asset_id(tex_ref))
        except Exception:
            tex_bytes = None
    return dict(
        attachment=attach_name, part=RIG.R6_ATTACHMENTS[attach_name][0],
        verts=V, normals=N,
        uvs=np.array(m["uvs"], dtype=np.float64), faces=np.array(m["faces"], dtype=np.int64),
        tint=[float(c) for c in tint], texture_bytes=tex_bytes, root_name=root.name,
    )


def _hex(rgb):
    return "#" + "".join("%02X" % max(0, min(255, int(round(float(c) * 255)))) for c in rgb[:3])


# --------------------------------------------------------------------------- item library
def item_dir(aid):
    return os.path.join(ITEMS_DIR, str(int(aid)))


def fetch_item(ref, out_dir=None, force=False, with_thumb=True):
    """Download + parse a Roblox item into the library. Returns the item dict (also written to item.json)."""
    aid = rfetch.asset_id(ref)
    if aid is None:
        raise ValueError("no Roblox asset id in %r" % (ref,))
    out = out_dir or item_dir(aid)
    path = os.path.join(out, "item.json")
    if os.path.exists(path) and not force:
        return json.load(open(path))
    os.makedirs(out, exist_ok=True)
    data = rfetch.fetch(aid)                              # raises NeedKey with setup steps when no key
    meta = details(aid)
    asset_type_id = meta.get("asset_type_id")
    p = parse_model(data, asset_type_id)
    kind, _slot, preset = ASSET_KINDS.get(asset_type_id, ("accessory", p["attachment"], "leather"))
    if p["attachment"] != _slot and asset_type_id in ASSET_KINDS:
        # the model's own attachment wins (e.g. a hair item attached to HatAttachment stays on the head)
        kind = ASSET_KINDS.get(asset_type_id, (kind,))[0]
    tint_hex = _hex(p["tint"])
    texture = None
    alpha = False
    if p["texture_bytes"]:
        from PIL import Image
        im = Image.open(io.BytesIO(p["texture_bytes"])).convert("RGBA")
        arr = np.asarray(im)
        alpha = bool((arr[..., 3] < 250).any())
        texture = "texture.png"
        im.save(os.path.join(out, texture))
    if with_thumb:
        url = thumbnail_url(aid)
        if url:
            try:
                open(os.path.join(out, "thumb.png"), "wb").write(_get(url))
            except Exception:
                pass
    item = dict(
        id=aid, name=meta.get("name") or p["root_name"] or "item %d" % aid,
        kind=kind, attachment=p["attachment"], part=p["part"], asset_type_id=asset_type_id,
        creator=meta.get("creator", ""), source="https://www.roblox.com/catalog/%d" % aid,
        texture=texture, alpha=alpha, tint=tint_hex,
        roughness=KIND_ROUGH.get(kind, 0.65), specular=0.5, preset=preset,
        verts=np.round(p["verts"], 5).tolist(), normals=np.round(p["normals"], 4).tolist(),
        uvs=np.round(p["uvs"], 5).tolist(), faces=[[int(i) for i in f] for f in p["faces"]],
        stats=dict(verts=int(len(p["verts"])), faces=int(len(p["faces"]))),
    )
    json.dump(item, open(path, "w"), separators=(",", ":"))
    return item


def load_item(ref):
    """Load an item dict + its folder from a library id, item.json path or folder."""
    if isinstance(ref, dict):
        return ref, None
    s = str(ref)
    if s.endswith(".json") and os.path.exists(s):
        return json.load(open(s)), os.path.dirname(os.path.abspath(s))
    if os.path.isdir(s) and os.path.exists(os.path.join(s, "item.json")):
        return json.load(open(os.path.join(s, "item.json"))), s
    aid = rfetch.asset_id(s)
    d = item_dir(aid) if aid is not None else None
    if d and os.path.exists(os.path.join(d, "item.json")):
        return json.load(open(os.path.join(d, "item.json"))), d
    raise FileNotFoundError("item %r is not in the library; fetch it first: python -m bounce.characters.fetch %s"
                            % (ref, aid if aid is not None else "<catalog id>"))


def resolve_item(spec_entry):
    """Spec entry {'id':...} / {'path':...} / {'item': {...}} -> (item dict, item folder or None)."""
    if spec_entry.get("item"):
        return spec_entry["item"], None
    return load_item(spec_entry.get("path") or spec_entry.get("id") or spec_entry.get("ref"))


def item_entry(item, folder=None, out_dir=None, entry_id=None):
    """Item dict -> avatar.json accessory entry (canonical coords + 'canonical': True, anchored by fit.py)."""
    aid = int(item.get("id", entry_id or 0))
    texture = None
    if item.get("texture") and folder:
        src = os.path.join(folder, item["texture"])
        fname = "acc_item_%d.png" % aid
        if out_dir and os.path.exists(src):
            from PIL import Image
            im = Image.open(src).convert("RGBA")
            im.save(os.path.join(out_dir, fname))
        texture = fname
    tint_hex = item.get("tint", "#FFFFFF")
    kind = item.get("kind", "accessory")
    e = dict(
        id=entry_id if entry_id is not None else aid,
        name="item_%d_%s" % (aid, kind), part=item["part"], attach=item["attachment"],
        canonical=True, texture=texture, tint=list(M.hex_rgb(tint_hex)),
        roughness=float(item.get("roughness", KIND_ROUGH.get(kind, 0.65))),
        specular=float(item.get("specular", 0.5)),
        verts=item["verts"], normals=item["normals"], uvs=item["uvs"], faces=item["faces"],
    )
    if item.get("alpha"):
        e["alpha"] = True
    if not texture:
        e["material"] = dict(preset=item.get("preset", "hair" if kind == "hair" else "leather"), tint=tint_hex)
    return e


# --------------------------------------------------------------------------- checks
def _check():
    from PIL import Image
    # id parsing
    assert rfetch.asset_id("https://www.roblox.com/catalog/119537025570923/curly-brown-hair") == 119537025570923
    assert rfetch.asset_id("rbxassetid://4242") == 4242
    # synthetic Roblox XML accessory: Handle(Part) + HairAttachment + SpecialMesh(Mesh) + texture
    xml = b"""<roblox version="4">
<Item class="Accessory" referent="RBX0"><Properties><string name="Name">Test Hair</string></Properties>
<Item class="Part" referent="RBX1"><Properties><string name="Name">Handle</string>
<CoordinateFrame name="CFrame"><X>0</X><Y>0</Y><Z>0</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame>
<Vector3 name="size"><X>2</X><Y>2</Y><Z>2</Z></Vector3></Properties>
<Item class="Attachment" referent="RBX2"><Properties><string name="Name">HairAttachment</string>
<CoordinateFrame name="CFrame"><X>0</X><Y>-0.5</Y><Z>0</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame></Properties></Item>
<Item class="SpecialMesh" referent="RBX3"><Properties>
<Content name="MeshId"><url>rbxassetid://1111</url></Content>
<Content name="TextureId"><url>rbxassetid://2222</url></Content>
<token name="MeshType">5</token>
<Vector3 name="Scale"><X>1</X><Y>1</Y><Z>1</Z></Vector3>
<Vector3 name="Offset"><X>0</X><Y>0</Y><Z>0</Z></Vector3>
<Vector3 name="VertexColor"><X>1</X><Y>1</Y><Z>1</Z></Vector3></Properties></Item>
</Item></Item></roblox>"""
    buf = io.BytesIO()
    Image.new("RGBA", (4, 4), (200, 40, 40, 0 if False else 255)).save(buf, format="PNG")
    assets = {1111: b"stub-mesh", 2222: buf.getvalue()}
    stub_mesh = lambda _d: dict(verts=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                                normals=[[0, 0, 1]] * 3, uvs=[[0, 0], [1, 0], [0, 1]], faces=[[0, 1, 2]])
    p = parse_model(xml, 41, get_asset=assets.__getitem__, mesh_parser=stub_mesh)
    assert p["attachment"] == "HairAttachment" and p["part"] == "Head", p
    # attachment pos (0,-0.5,0) -> anchor (0,0.6,0): shift = (0, 1.1, 0)
    assert np.allclose(p["verts"][0], [0, 1.1, 0]) and np.allclose(p["verts"][2], [0, 2.1, 0]), p["verts"]
    assert np.allclose(p["normals"][0], [0, 0, 1]) and p["texture_bytes"] == buf.getvalue()
    assert _hex([1, 0.5, 0]) == "#FF8000"
    # item -> entry (untracked texture, temp folder) + canonical flag
    import tempfile
    tmp = tempfile.mkdtemp(prefix="char_fetch_")
    item = dict(id=4242, name="stub", kind="hair", attachment="HairAttachment", part="Head", asset_type_id=41,
                texture="texture.png", alpha=False, tint="#FFFFFF", roughness=0.42, specular=0.5, preset="hair",
                verts=p["verts"].round(5).tolist(), normals=p["normals"].round(4).tolist(),
                uvs=p["uvs"].round(5).tolist(), faces=p["faces"].tolist())
    open(os.path.join(tmp, "texture.png"), "wb").write(buf.getvalue())
    json.dump(item, open(os.path.join(tmp, "item.json"), "w"))
    it, folder = load_item(tmp)
    e = item_entry(it, folder, out_dir=tmp, entry_id=4242)
    assert e["canonical"] and e["texture"] == "acc_item_4242.png", e
    assert os.path.exists(os.path.join(tmp, e["texture"])) and "material" not in e
    plain = dict(item, texture=None)
    e2 = item_entry(plain, None)
    assert e2["texture"] is None and e2["material"] == dict(preset="hair", tint="#FFFFFF")
    print("fetch check OK: id parsing, Roblox model parsing, item -> entry (texture + preset paths)")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or "--check" in argv:
        _check()
        return
    cmd = argv[0]
    if cmd == "search":
        kw = " ".join(a for a in argv[1:] if not a.startswith("--"))
        if not kw:
            raise SystemExit("usage: python -m bounce.characters.fetch search \"keyword\"")
        items, nxt = search(kw)
        print("%-16s %-8s %-40s %s" % ("id", "price", "name", "creator"))
        for it in items:
            print("%-16d %-8s %-40s %s" % (it["id"], "free" if not it["price"] else it["price"],
                                          it["name"][:40], it["creator"][:24]))
        if nxt:
            print("(more results available)")
    elif cmd == "info":
        aid = rfetch.asset_id(argv[1])
        d = details(aid)
        print("name:", d.get("name") or "?")
        print("asset type:", d.get("asset_type_id"), ASSET_KINDS.get(d.get("asset_type_id"), ("accessory",))[0])
        print("creator:", d.get("creator") or "?")
        print("library:", os.path.join(item_dir(aid), "item.json") if os.path.exists(os.path.join(item_dir(aid), "item.json")) else "not fetched")
    else:
        ref = cmd
        out = None
        args = argv[1:]
        if "--out" in args:
            out = args[args.index("--out") + 1]
        item = fetch_item(ref, out_dir=out, force="--force" in args, with_thumb="--no-thumb" not in args)
        V = np.array(item["verts"])
        s = item["stats"]
        print("fetched %d: %s [%s] -> %s" % (item["id"], item["name"], item["kind"], out or item_dir(item["id"])))
        print("  %d verts / %d faces, attachment %s (%s), bbox x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f, texture %s" % (
            s["verts"], s["faces"], item["attachment"], item["part"],
            V[:, 0].min(), V[:, 0].max(), V[:, 1].min(), V[:, 1].max(), V[:, 2].min(), V[:, 2].max(),
            item["texture"] or "none (PBR preset %s)" % item["preset"]))


if __name__ == "__main__":
    main()
