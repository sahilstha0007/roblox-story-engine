"""Make a new character for your videos. Plain-words guide: CHARACTERS.md

Mix and match from the characters you already have (works offline, no account needed):

    python new_character.py sam --like ben --shirt-from mia --pants-from dad --hair-from zoe --skin tan
    python new_character.py coach --like dad --role "the gym coach" --height 1.1

Use any Roblox catalog item or account (needs the free ROBLOX_API_KEY in keys.env, see CHARACTERS.md):

    python new_character.py sam --like ben --shirt 6456894334 --hair 119537025570923
    python new_character.py sam --copy-user SomeRobloxName

Use your own clothing picture (a Roblox shirt/pants template .png, 585x559):

    python new_character.py sam --like ben --shirt my_shirt.png --pants my_pants.png

    --skin      a colour like "#E0AC86", or one of: light, fair, tan, brown, dark, yellow (classic Roblox), green, blue
    --hair-from copies ALL hats/hair/accessories from that character; --hair <id> adds one item; --bald removes all
    --height    1.0 = kid, 1.1-1.2 = grown-up

The character is saved to assets/avatars_classic/<name>/ and can then be used in any video by its name.
"""
import argparse
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
SPECS = os.path.join(ROOT, "avatars_classic")
BUILT = os.path.join(ROOT, "assets", "avatars_classic")
SKINS = dict(light="#F5CDB0", fair="#EAB892", tan="#E0AC86", brown="#A0704B", dark="#6B4430", yellow="#F5CD30",
             green="#4B974B", blue="#6E99CA", white="#F2F3F3", grey="#A3A2A5")
PARTS = ("head", "torso", "left_arm", "right_arm", "left_leg", "right_leg")


def spec_of(name):
    p = os.path.join(SPECS, name + ".json")
    if not os.path.exists(p):
        have = sorted(f[:-5] for f in os.listdir(SPECS) if f.endswith(".json") and f != "picks.json")
        sys.exit("There is no character called %r. You have: %s" % (name, ", ".join(have)))
    return json.load(open(p, encoding="utf8"))


def item(value):
    """A catalog id (number) or a path to your own .png template."""
    if value is None:
        return None
    if str(value).isdigit():
        return int(value)
    path = os.path.abspath(value)
    if not os.path.exists(path):
        sys.exit("Can't find the picture %s" % value)
    return path


def main():
    ap = argparse.ArgumentParser(description="Make a new character (see CHARACTERS.md)")
    ap.add_argument("name")
    ap.add_argument("--like", help="start from this character")
    ap.add_argument("--role", help='who they are, e.g. "the new kid"')
    ap.add_argument("--height", type=float)
    ap.add_argument("--skin")
    ap.add_argument("--shirt-from"); ap.add_argument("--pants-from"); ap.add_argument("--hair-from")
    ap.add_argument("--shirt"); ap.add_argument("--pants")
    ap.add_argument("--hair", action="append", default=[], help="catalog id of a hat/hair/accessory (repeatable)")
    ap.add_argument("--bald", action="store_true")
    ap.add_argument("--copy-user", help="copy what a Roblox account is wearing (needs ROBLOX_API_KEY)")
    a = ap.parse_args()

    name = a.name.lower().strip()
    if not name.replace("_", "").isalnum():
        sys.exit("Use only letters, numbers and _ in the name (like: coach_bob)")
    if os.path.exists(os.path.join(SPECS, name + ".json")) and name != (a.like or ""):
        print("Note: a character called %s already exists and will be replaced." % name)

    import build_avatar
    from rbx import fetch
    if a.copy_user:
        build_avatar_copy(build_avatar, a.copy_user, name)
        return

    spec = spec_of(a.like or "ben")
    spec = dict(spec, name=name)
    spec.pop("source_user", None)
    if a.role:
        spec["role"] = a.role
    if a.height:
        spec["height"] = a.height
    if a.skin:
        col = SKINS.get(a.skin.lower(), a.skin)
        if not (col.startswith("#") and len(col) == 7):
            sys.exit("--skin must be a colour like #E0AC86 or one of: " + ", ".join(SKINS))
        spec["body_colors"] = {p: col for p in PARTS}
    if a.shirt_from:
        spec["shirt"] = spec_of(a.shirt_from).get("shirt")
    if a.pants_from:
        spec["pants"] = spec_of(a.pants_from).get("pants")
    if a.hair_from:
        spec["accessories"] = list(spec_of(a.hair_from).get("accessories", []))
    if a.bald:
        spec["accessories"] = []
    if a.shirt:
        spec["shirt"] = item(a.shirt)
    if a.pants:
        spec["pants"] = item(a.pants)
    spec["accessories"] = list(spec.get("accessories", [])) + [int(h) for h in a.hair]
    spec.setdefault("face", "assets/generated/faces_classic/neutral.png")

    path = os.path.join(SPECS, name + ".json")
    old = open(path, encoding="utf8").read() if os.path.exists(path) else None
    json.dump(spec, open(path, "w", encoding="utf8"), indent=2)
    try:
        build_avatar.build(path, out_root=BUILT)
    except fetch.NeedKey as e:
        _undo(path, old, name)
        sys.exit("\nCould not make %s: %s" % (name, e))
    except FileNotFoundError as e:
        _undo(path, old, name)
        sys.exit("\nCould not make %s: %s\nMaking characters needs Roblox installed on this computer (free from "
                 "roblox.com/download). Videos with the bundled characters work without it." % (name, e))
    print("\nDone! %s is ready. Use the name \"%s\" in a video's cast." % (name, name))
    print("Picture of them: python tools/cast_picture.py %s" % name)


def _undo(path, old, name):
    if old is None:
        os.remove(path)
        shutil.rmtree(os.path.join(BUILT, name), ignore_errors=True)
    else:
        open(path, "w", encoding="utf8").write(old)


def build_avatar_copy(build_avatar, user, name):
    """Copy a Roblox account's outfit (public info) into a new classic character."""
    from rbx import fetch
    import urllib.request

    def call(url, body=None):
        req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                     headers={"Content-Type": "application/json", "User-Agent": "town-story-engine"})
        return json.loads(urllib.request.urlopen(req, timeout=30).read())

    hit = call("https://users.roblox.com/v1/usernames/users", {"usernames": [user], "excludeBannedUsers": True})["data"]
    if not hit:
        sys.exit("No Roblox user named %r" % user)
    av = call("https://avatar.roblox.com/v2/avatar/users/%d/avatar" % hit[0]["id"])
    c3 = av.get("bodyColor3s") or {}
    col = lambda k: "#" + (c3.get(k) or "F5CDB0").lstrip("#")
    spec = dict(name=name, role="copied from %s" % hit[0]["name"], height=1.0,
                body_colors={p: col(p.replace("_a", "A").replace("_l", "L") + "Color3") for p in PARTS},
                face="assets/generated/faces_classic/neutral.png", accessories=[], shirt=None, pants=None)
    for x in av.get("assets", []):
        t = x["assetType"]["id"]
        if t == 11:
            spec["shirt"] = x["id"]
        elif t == 12:
            spec["pants"] = x["id"]
        elif t in build_avatar.ACCESSORY_TYPES:
            spec["accessories"].append(x["id"])
    path = os.path.join(SPECS, name + ".json")
    json.dump(spec, open(path, "w", encoding="utf8"), indent=2)
    try:
        build_avatar.build(path, out_root=BUILT)
    except fetch.NeedKey as e:
        os.remove(path)
        sys.exit("\nCould not copy %s: %s" % (user, e))
    print("\nDone! %s is ready (copied from %s)." % (name, hit[0]["name"]))


if __name__ == "__main__":
    main()
