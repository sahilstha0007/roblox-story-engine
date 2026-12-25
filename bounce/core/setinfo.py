"""What every set offers to staging, crowds and sound (pure python, no Blender).

    import setinfo
    info = setinfo.get("school_hall")
    info["surface"]           default floor material for footsteps ("grass" | "concrete" | "tile" | "wood" | "carpet")
    setinfo.surface(name, x, y)  floor material at a point (regions override the default)
    info["ambience"]          looping bed from assets/sfx (amb_*.wav) and its level (dB under the voice)
    info["lanes"]             background walking lanes for extras: (x0, y0, x1, y1); extras walk either way
    info["spots"]             places for idle extras (chatting groups): (x, y, yaw)
    info["stage"]             the clear acting area around the origin: (x0, y0, x1, y1). Keep main actors inside.
    info["look"]              default look name (render/sets.py LOOKS)
    info["use"]               when to pick this set (for the auto-stager / script breakdown)

Coordinates: studs, actors near the origin, the default camera (az 0) on the +y side looking toward -y.
Indoor sets cut away any wall the camera is behind (render/sets.py cutaways), so every shot angle works.
"""
import json
import os

SETS = {
    "baseplate": dict(
        use="abstract Roblox world, rule explainers, anything with no real place",
        look="day", surface="grass", ambience=("amb_park", 34),
        stage=(-20, -20, 20, 20), lanes=[(-60, -26, 60, -26), (-60, 26, 60, 26)], spots=[]),
    "baseplate_night": dict(
        use="night on the abstract baseplate", look="night", surface="grass", ambience=("amb_night", 30),
        stage=(-20, -20, 20, 20), lanes=[], spots=[]),
    "driveway": dict(
        use="home: someone's house, front yard, driveway, leaving for school in the morning, family",
        look="day", surface="concrete", ambience=("amb_suburb", 32),
        regions=[((-90, -26, -8.5, 21.5), "grass"), ((8.5, -26, 90, 21.5), "grass")],
        stage=(-8, -20, 8, 20), lanes=[(-90, 24, 90, 24), (-90, 50, 90, 50)], spots=[]),
    "school_front": dict(
        use="outside the school, walking to school, sidewalk, bus stop, arriving/leaving school, street",
        look="day", surface="concrete", ambience=("amb_street", 30),
        regions=[((-200, 5.5, 200, 60), "grass")],
        stage=(-30, -4, 30, 4.5), lanes=[(-70, -2.5, 70, -2.5), (-70, 3.0, 70, 3.0)],
        spots=[(-16, -1.5, 30), (-13.5, -2.5, -60), (18, 2.5, 200), (20, 1.0, 130)]),
    "school_hall": dict(
        use="inside school: hallway, lockers, between classes, running in the hall, fire drill",
        look="hall", surface="tile", ambience=("amb_school_hall", 28),
        stage=(-50, -5.5, 50, 5.5), lanes=[(-60, -5.0, 60, -5.0), (-60, 4.6, 60, 4.6)],
        spots=[(-14, -6.2, 0), (-12.2, -6.0, -40), (15, -6.2, 20), (17, -6.1, -30), (24, 6.0, 180)]),
    "school_hall_night": dict(
        use="the school hallway after hours: empty, lights off, moonlight",
        look="hall_night", surface="tile", ambience=("amb_house", 32),
        stage=(-50, -5.5, 50, 5.5), lanes=[], spots=[]),
    "cafeteria": dict(
        use="school cafeteria, lunch, lunch lady, food",
        look="hall", surface="tile", ambience=("amb_school_hall", 26),
        stage=(-14, -3, 14, 4), lanes=[(-30, 9.5, 30, 9.5), (-30, 3.5, -8, 3.5)],
        spots=[(-12, 6.5, 160), (12, 7.5, 200), (9.5, 7.0, 150)]),
    "bedroom": dict(
        use="kid's bedroom, mirror, getting ready, at home inside, thinking alone",
        look="room", surface="wood", ambience=("amb_house", 34),
        regions=[((-4.5, -6.5, 4.5, 2.5), "carpet")],
        stage=(-6, -8, 6, 6), lanes=[], spots=[]),
    "park": dict(
        use="park, playground, outside fun, weekend",
        look="day", surface="grass", ambience=("amb_park", 28),
        regions=[((-200, -3, 200, 3), "concrete")],
        stage=(-20, -3, 20, 8), lanes=[(-70, 0.5, 70, 0.5), (-70, -16, 70, -16)],
        spots=[(-14, 10, 200), (16, 11, 160)]),
}


SETLIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "render", "setlib")


def _load_setlib():
    """Saved sets (render/setlib/<name>.json) join the catalogue, so a set built once is reused forever."""
    if not os.path.isdir(SETLIB):
        return
    for f in os.listdir(SETLIB):
        if f.endswith(".json"):
            d = json.load(open(os.path.join(SETLIB, f), encoding="utf8"))
            d["ambience"] = tuple(d["ambience"]) if d.get("ambience") else None
            d["lanes"] = [tuple(x) for x in d.get("lanes", [])]
            d["spots"] = [tuple(x) for x in d.get("spots", [])]
            d["regions"] = [(tuple(r[0]), r[1]) for r in d.get("regions", [])]
            SETS.setdefault(f[:-5], d)


def get(name):
    if name in SETS:
        return SETS[name]
    base = name.rsplit("_", 1)[0]
    return SETS.get(base, SETS["baseplate"])


_load_setlib()


def surface(name, x, y):
    info = get(name)
    for (x0, y0, x1, y1), kind in info.get("regions", []):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return kind
    return info["surface"]
