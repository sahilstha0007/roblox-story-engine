"""Download Roblox assets by id, with an on-disk cache (assets/cache/<id>.bin).

Everything the bundled characters and sets need is already in the cache, so nothing is downloaded for them.
New clothing / hair needs a free Roblox Open Cloud API key (ROBLOX_API_KEY in keys.env, permission
"legacy-asset:manage"). That is Roblox's official way: you can delete the key any time, and it is not your
password. How to make one: CHARACTERS.md. This tool never asks for your Roblox password or browser login.
"""
import gzip
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "assets", "cache")

GZIP_MAGIC = bytes([0x1F, 0x8B])
PNG_MAGIC = bytes([0x89]) + b"PNG"
JPG_MAGIC = bytes([0xFF, 0xD8, 0xFF])


class NeedKey(PermissionError):
    pass


def asset_id(ref):
    """'rbxassetid://123', 'http://www.roblox.com/asset/?id=123', 123 -> 123"""
    if isinstance(ref, int):
        return ref
    m = re.search(r"(\d{4,})", str(ref))
    return int(m.group(1)) if m else None


def _api_key():
    sys.path.insert(0, ROOT)
    import settings
    return settings.key("ROBLOX_API_KEY")


def _get(url, headers=None):
    h = {"User-Agent": "town-story-engine"}
    h.update(headers or {})
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60).read()


def _download(aid):
    key = _api_key()
    if not key:
        raise NeedKey("Roblox item %d is not bundled. To download new Roblox items, add a free ROBLOX_API_KEY to "
                      "keys.env (steps in CHARACTERS.md), or use clothing that is already bundled." % aid)
    # Roblox answers with where the file lives; that link is then fetched WITHOUT the key.
    try:
        info = json.loads(_get("https://apis.roblox.com/asset-delivery-api/v1/assetId/%d" % aid, {"x-api-key": key}))
    except urllib.error.HTTPError as e:
        body = e.read()[:200].decode("utf8", "replace")
        if e.code in (401, 403):
            raise NeedKey("Roblox refused the API key for item %d (HTTP %d). Check the key has the "
                          "legacy-asset:manage permission and has not expired. %s" % (aid, e.code, body)) from None
        raise RuntimeError("Roblox could not send item %d (HTTP %d): %s" % (aid, e.code, body)) from None
    loc = info.get("location") or (info.get("locations") or [{}])[0].get("location")
    if not loc:
        raise RuntimeError("Roblox did not send item %d: %s" % (aid, info.get("errors") or info))
    return _get(loc)


def fetch(ref):
    aid = asset_id(ref)
    if aid is None:
        raise ValueError("no asset id in %r" % (ref,))
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "%d.bin" % aid)
    if os.path.exists(path):
        return open(path, "rb").read()
    data = _download(aid)
    if data[:2] == GZIP_MAGIC:
        data = gzip.decompress(data)
    with open(path, "wb") as f:
        f.write(data)
    return data


def kind(data):
    if data.startswith(b"<roblox"):
        return "model"
    if data.startswith(b"version "):
        return "mesh"
    if data.startswith(PNG_MAGIC):
        return "png"
    if data[:3] == JPG_MAGIC:
        return "jpg"
    return "unknown"
