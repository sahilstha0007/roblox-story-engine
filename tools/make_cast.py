"""Build the standing cast: clean painted outfits + real catalog hair and hats.

    python tools/make_cast.py            build everyone (keeps accessory choices already saved in avatars/<name>.json)
    python tools/make_cast.py --research also re-pick accessories from the catalog

Edit ROSTER below to change colours or add people. Accessory picks are saved in avatars/<name>.json;
to swap one, replace the id there (the number in the item's catalog URL) and re-run.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build_avatar  # noqa: E402
from rbx import fetch, rbxm  # noqa: E402
from rbx.mesh import parse_mesh  # noqa: E402

J = "jeans"
ROSTER = [
    # name, role, height, skin, top, bottom, accessory searches (first that works wins) or fixed ids
    dict(name="red", role="main kid", height=1.0, skin="#F5CDB0", top=dict(style="sweater", color="#E3211C"),
         bottom=dict(style=J, color="#6F92C4", shoes="#F4F4F4"), fixed=[6413944746, 10376960504]),
    dict(name="nora", role="best friend (girl)", height=1.0, skin="#EDBE98", top=dict(style="hoodie", color="#8E5BD9"),
         bottom=dict(style=J, color="#3F5488", shoes="#FFFFFF"), find=[["long brown hair", "brown long hair girl"]]),
    dict(name="jax", role="popular rival", height=1.0, skin="#F5CDB0", top=dict(style="jacket", color="#1F6FEB", inner="#FFFFFF"),
         bottom=dict(style="slacks", color="#2B2D33", shoes="#FFFFFF"), find=[["blonde spiky hair", "blonde boy hair"]]),
    dict(name="mia", role="classmate (girl)", height=1.0, skin="#C68A5E", top=dict(style="stripes", color="#FFD23F", trim="#FFFFFF"),
         bottom=dict(style="shorts", color="#2F6FDE", shoes="#FF5A5A"), find=[["black ponytail", "black hair ponytail"]]),
    dict(name="theo", role="shy kid", height=1.0, skin="#8D5A3B", top=dict(style="hoodie", color="#2FA35B"),
         bottom=dict(style=J, color="#56719E", shoes="#2B2D33"), find=[["black short hair", "short black hair boy"], ["round glasses", "glasses"]]),
    dict(name="zoe", role="classmate (girl)", height=1.0, skin="#F5CDB0", top=dict(style="sweater", color="#FF7EB6"),
         bottom=dict(style="skirt", color="#7A4BD6", shoes="#FFFFFF"), find=[["pink hair buns", "pink hair"]]),
    dict(name="ben", role="classmate", height=1.0, skin="#E0AC86", top=dict(style="tee", color="#FF8A1F"),
         bottom=dict(style="shorts", color="#55595F", shoes="#3B82F6"), find=[["curly brown hair", "brown curly hair"]]),
    dict(name="mom", role="mom", height=1.16, skin="#F5CDB0", top=dict(style="sweater", color="#1FA7A0"),
         bottom=dict(style="slacks", color="#3A3D4A", shoes="#8B5A3C"), find=[["brown hair bun", "brown bun hair"]]),
    dict(name="dad", role="dad", height=1.2, skin="#F5CDB0", top=dict(style="sweater", color="#6B7280"),
         bottom=dict(style=J, color="#33456B", shoes="#3A2A20"), find=[["short brown hair", "brown hair boy"]]),
    dict(name="teacher", role="teacher", height=1.2, skin="#E0AC86", top=dict(style="shirt_tie", color="#DCE6F2", tie="#B3261E"),
         bottom=dict(style="slacks", color="#2F3640", shoes="#1E1E1E"), find=[["grey hair", "gray hair"], ["glasses", "round glasses"]]),
    dict(name="principal", role="principal", height=1.25, skin="#A9714B", top=dict(style="suit", color="#23272F", inner="#FFFFFF", tie="#1F6FEB"),
         bottom=dict(style="slacks", color="#23272F", shoes="#111111"), find=[["mustache", "moustache"]]),
    dict(name="lunchlady", role="lunch lady", height=1.15, skin="#EDBE98", top=dict(style="tee", color="#F2F2F2", sleeves="short"),
         bottom=dict(style="slacks", color="#9AA3AD", shoes="#FFFFFF"), find=[["chef hat", "hairnet"]]),
    dict(name="mayor", role="mayor", height=1.2, skin="#F5CDB0", top=dict(style="suit", color="#3B1F5C", inner="#FFFFFF", tie="#E3B341"),
         bottom=dict(style="slacks", color="#3B1F5C", shoes="#111111"), find=[["top hat", "black top hat"]]),
    dict(name="santa", role="santa", height=1.2, skin="#F2C6A8", top=dict(style="santa", color="#C8102E"),
         bottom=dict(style="slacks", color="#C8102E", shoes="#1A1A1A"), find=[["santa hat"], ["white beard", "santa beard"]]),
    dict(name="pip", role="elf (boy)", height=0.85, skin="#F5CDB0", top=dict(style="jacket", color="#1E9E4A", inner="#C8102E"),
         bottom=dict(style="slacks", color="#C8102E", shoes="#1E9E4A"), find=[["elf hat", "green elf hat"]]),
    dict(name="holly", role="elf (girl)", height=0.85, skin="#EDBE98", top=dict(style="sweater", color="#C8102E"),
         bottom=dict(style="skirt", color="#1E9E4A", shoes="#FFFFFF"), find=[["elf hat", "christmas elf hat"], ["red braids", "red hair braids"]]),
    dict(name="mrsclaus", role="mrs claus", height=1.15, skin="#F2C6A8", top=dict(style="sweater", color="#C8102E"),
         bottom=dict(style="skirt", color="#C8102E", shoes="#1A1A1A"), find=[["white hair bun", "grey hair bun"], ["glasses", "round glasses"]]),
    dict(name="grandma", role="grandma (cooties)", height=1.1, skin="#F2C6A8", top=dict(style="sweater", color="#B45309"),
         bottom=dict(style="skirt", color="#6B21A8", shoes="#3A2A20"), find=[["grey hair bun", "white hair bun"], ["round glasses", "glasses"]]),
    dict(name="doctor", role="doctor", height=1.2, skin="#C68A5E", top=dict(style="shirt_tie", color="#F8FAFC", tie="#0EA5E9"),
         bottom=dict(style="slacks", color="#334155", shoes="#111111"), find=[["short black hair", "black hair man"]]),
    dict(name="fogg", role="mailman Mr. Fogg", height=1.2, skin="#F5CDB0", top=dict(style="shirt_tie", color="#93C5FD", tie="#1E3A8A"),
         bottom=dict(style="slacks", color="#1E3A8A", shoes="#111111"), find=[["mail carrier hat", "postman hat"], ["mustache", "moustache"]]),
    dict(name="doctor_suit", role="the doctor in a space suit", height=1.2, skin="#C68A5E", top=dict(style="suit", color="#F8FAFC", inner="#E5E7EB", tie="#9CA3AF"),
         bottom=dict(style="slacks", color="#F8FAFC", shoes="#9CA3AF"), find=[["astronaut helmet", "space helmet"]]),
    dict(name="dad_rain", role="dad in a raincoat", height=1.2, skin="#F5CDB0", top=dict(style="jacket", color="#FACC15", inner="#FACC15"),
         bottom=dict(style=J, color="#33456B", shoes="#3A2A20"), find=[["rain hat", "yellow rain hat"]]),
    dict(name="gary", role="Gary, hiding in the maze since 1987 (old man, long grey beard)", height=1.15, skin="#F2C6A8",
         top=dict(style="sweater", color="#4D7C0F"), bottom=dict(style="slacks", color="#78350F", shoes="#3A2A20"),
         find=[["long grey beard", "white beard"], ["grey hair", "messy grey hair"]]),
    dict(name="pizza_guy", role="pizza delivery guy with a long beard (the maze)", height=1.2, skin="#E0AC69",
         top=dict(style="tee", color="#DC2626"), bottom=dict(style="slacks", color="#1F2937", shoes="#111111"),
         find=[["red cap", "red baseball cap"], ["long brown beard", "brown beard"]]),
    dict(name="kai", role="classmate", height=1.0, skin="#8D5A3B", top=dict(style="hoodie", color="#F2C230"),
         bottom=dict(style=J, color="#3F5488", shoes="#FFFFFF"), find=[["black curly hair", "curly hair boy"]]),
    dict(name="lily", role="classmate (girl)", height=1.0, skin="#F5CDB0", top=dict(style="tee", color="#7DD3FC"),
         bottom=dict(style="skirt", color="#F472B6", shoes="#FFFFFF"), find=[["blonde ponytail", "blonde hair girl"]]),
    dict(name="remy", role="main kid (selfies)", height=1.0, skin="#C68A5E", top=dict(style="hoodie", color="#F97316"),
         bottom=dict(style=J, color="#334155", shoes="#FFFFFF"), find=[["black messy hair", "messy black hair boy"]]),
    dict(name="tess", role="quiet girl with a camera", height=1.0, skin="#F5CDB0", top=dict(style="sweater", color="#84CC16"),
         bottom=dict(style="skirt", color="#1E3A8A", shoes="#FFFFFF"), find=[["red bob hair", "short red hair girl"], ["round glasses", "glasses"]]),
    dict(name="skye", role="influencer girl", height=1.0, skin="#EDBE98", top=dict(style="tee", color="#F9A8D4"),
         bottom=dict(style="skirt", color="#FFFFFF", shoes="#F472B6"), find=[["blonde long hair", "long blonde hair girl"], ["sunglasses on head", "sunglasses"]]),
    dict(name="rosa", role="remy's mom", height=1.16, skin="#C68A5E", top=dict(style="sweater", color="#0EA5E9"),
         bottom=dict(style="slacks", color="#1F2937", shoes="#7C2D12"), find=[["black hair bun", "black bun hair"]]),
    dict(name="milo", role="classmate", height=1.0, skin="#8D5A3B", top=dict(style="tee", color="#A855F7"),
         bottom=dict(style="shorts", color="#374151", shoes="#22C55E"), find=[["black afro", "afro hair"]]),
    dict(name="ivy", role="classmate (girl)", height=1.0, skin="#F5CDB0", top=dict(style="hoodie", color="#14B8A6"),
         bottom=dict(style=J, color="#1E40AF", shoes="#FFFFFF"), find=[["brown braids", "braids hair"]]),
    dict(name="dex", role="classmate", height=1.0, skin="#E0AC86", top=dict(style="jacket", color="#DC2626", inner="#111111"),
         bottom=dict(style="slacks", color="#111827", shoes="#FFFFFF"), find=[["blue hair", "spiky blue hair"]]),
    dict(name="bigred", role="red grown up, in the santa suit", height=1.2, skin="#F5CDB0", top=dict(style="santa", color="#C8102E"),
         bottom=dict(style="slacks", color="#C8102E", shoes="#1A1A1A"), fixed=[97923423950017, 63690008]),   # short hair: messy hair poked through the hat
]
OK_TYPES = {8, 41, 42, 43, 44, 45, 46, 47}


def search(keyword):
    url = "https://catalog.roblox.com/v1/search/items/details?keyword=%s&limit=30" % urllib.parse.quote(keyword)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read()).get("data", [])
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(6 * (attempt + 1))
                continue
            return []
    return []


def usable(aid):
    """Can we download it, read its mesh, and attach it? Returns the item name or None."""
    try:
        root = rbxm.load(fetch.fetch(aid))[0]
        handle = root.find(name="Handle")
        att = next((c for c in handle.children if c.class_name == "Attachment"), None)
        if att is None or att.name not in build_avatar.ATTACH:
            return None
        sm = handle.find("SpecialMesh")
        m = parse_mesh(fetch.fetch(sm.props["MeshId"] if sm is not None else handle.props["MeshId"]))
        if not 50 < len(m["verts"]) < 30000:
            return None
        return root.name
    except Exception:
        return None


def pick(keywords, taken):
    for kw in keywords:
        for it in search(kw):
            if it.get("itemType") != "Asset" or it.get("assetType") not in OK_TYPES or it["id"] in taken:
                continue
            name = usable(it["id"])
            if name:
                return it["id"], name
        time.sleep(1.5)
    return None, None


def main():
    research = "--research" in sys.argv
    os.makedirs(os.path.join(ROOT, "avatars"), exist_ok=True)
    taken, summary = set(), []
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for c in ROSTER:
        if only and c["name"] not in only:
            continue
        path = os.path.join(ROOT, "avatars", c["name"] + ".json")
        old = json.load(open(path)) if os.path.exists(path) else {}
        acc, names = list(c.get("fixed", [])), []
        if c.get("find"):
            if old.get("outfit") and old.get("accessories") and not research:
                acc = old["accessories"]
            else:
                for kws in c["find"]:
                    aid, name = pick(kws, taken)
                    if aid:
                        acc.append(aid); names.append(name)
                    else:
                        names.append("(nothing usable for %s)" % kws[0])
        taken.update(acc)
        spec = dict(name=c["name"], role=c["role"], height=c["height"],
                    body_colors={k: c["skin"] for k in ("head", "torso", "left_arm", "right_arm", "left_leg", "right_leg")},
                    outfit=dict(top=c["top"], bottom=c["bottom"]), face=None, accessories=acc)
        json.dump(spec, open(path, "w"), indent=2)
        build_avatar.build(path)
        summary.append((c["name"], c["role"], names))
    print("\nCAST")
    for n, r, names in summary:
        print("  %-10s %-20s %s" % (n, r, "; ".join(x.encode("ascii", "replace").decode() for x in names)))


if __name__ == "__main__":
    main()
