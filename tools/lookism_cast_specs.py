#!/usr/bin/env python3
"""Write the Lookism cast specs into avatars_classic/ and build their assets with build_avatar.build.

Reference: the 16-character Lookism Roblox Character Set sheet (main / supporting / key art cast).
Rebuild order: faces -> specs (build) -> paint -> detail -> proportions.
"""
import json, os, sys, copy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ.setdefault("LOCALAPPDATA", "/mnt/c/Users/gauta/AppData/Local")
import build_avatar

SPECS = os.path.join(ROOT, "avatars_classic")
BUILT = os.path.join(ROOT, "assets", "avatars_classic")
SKINS = {
    "daniel": "#E8B58C", "daniel_new": "#EBC19C", "logan": "#E3AE84", "mrs_park": "#E7B58E",
    "zack": "#E5B089", "mira": "#F3C6A5", "vasco": "#D9A074", "hyeji": "#F5CBA9", "mae": "#F0C8A8",
    "beom": "#F0C29F", "soojin": "#F4C8A8", "gun": "#E9B98F", "james": "#EBC19C", "johan": "#F2C4A2",
    "jake": "#E3AE85", "goo": "#EBC09A",
}
PARTS = ("head", "torso", "left_arm", "right_arm", "left_leg", "right_leg")
REBUILD = ("Rebuild: faces -> lookism_cast_specs.py {n} -> lookism_cast_paint.py {n} -> "
           "lookism_cast_detail.py {n} -> lookism_cast_proportions.py {n}")


def spec(name, role, height, acc, top, bottom, voice, note):
    skin = SKINS[name]
    return {
        "name": name,
        "role": role,
        "height": height,
        "body_colors": {p: skin for p in PARTS},
        "face": "assets/generated/faces_classic/%s.png" % name,
        "accessories": acc,
        "outfit": {"top": top, "bottom": bottom},
        "voice": voice,
        "_note": note + " " + REBUILD.format(n=name),
    }


def outfit(top_style, top_color, bottom_style, bottom_color, shoes="#17171B", sole="#0B0B0D", **extra):
    top = {"style": top_style, "color": top_color}
    for k in ("trim", "inner", "tie", "sleeves"):
        if k in extra:
            top[k] = extra[k]
    bottom = {"style": bottom_style, "color": bottom_color, "shoes": shoes, "sole": sole}
    return top, bottom


WHITE_SHOE, WHITE_SOLE = "#F2F0EB", "#C9C9C4"
BLACK_SHOE, BLACK_SOLE = "#1C1C22", "#0D0D10"
S = {}

# ---------------------------------------------------------------- MAIN CAST (7)
t, b = outfit("sweater", "#F2F0EB", "slacks", "#1B1C22", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#DAD4C8")
S["daniel"] = spec("daniel", "Daniel Park (original body) - Lookism", 0.92, [139952763739095, 82104552249669], t, b,
                   "soft, slightly high, hesitant, stammers when nervous",
                   "Reference sheet: messy black fringe (Remy hair, lifted), round glasses, white short-sleeve button shirt with chest pocket, black trousers, white sneakers. Shortest of the boys.")

t, b = outfit("suit", "#17181E", "slacks", "#15161B", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#0E0F13", inner="#F5F3EE", tie="#101116")
S["daniel_new"] = spec("daniel_new", "Daniel Park (second body) - Lookism", 1.08, [119537025570923], t, b,
                       "calm young male, mid-low pitch, gentle and polite, grows more confident over time",
                       "Reference sheet: parted wavy black hair (Ben hair recoloured black), black suit, white shirt, black tie, black trousers, white sneakers. Tall and clean-cut.")

t, b = outfit("jacket", "#1A1B21", "slacks", "#17181D", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#0F1014", inner="#F5F3EE")
S["logan"] = spec("logan", "Logan Lee - Lookism", 1.05, [10376960504], t, b,
                  "raspy, mocking, mid-low male voice with a lazy sneer",
                  "Reference sheet: swept-back golden blonde hair (Messy Hair recoloured blonde), black jacket over white shirt, black trousers, white sneakers. Tall and broad.")

t, b = outfit("sweater", "#D8C4A2", "skirt", "#F4EFE6", shoes=WHITE_SHOE, sole="#D9D9D4", trim="#BFA988")
S["mrs_park"] = spec("mrs_park", "Mrs. Park (Daniel's mother) - Lookism", 1.10, [14770789212], t, b,
                     "warm, soft, motherly, slightly shaky when worried",
                     "Reference sheet: brown wavy shoulder-length hair (Mom hair), beige cardigan over a white floral dress (pink blossoms painted), white shoes. Short and wide, smiling closed eyes.")

t, b = outfit("jacket", "#F2F0EB", "slacks", "#1B1C22", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#DAD4C8", inner="#1A1B20")
S["zack"] = spec("zack", "Zack Lee - Lookism", 1.07, [78195816190825], t, b,
                 "loud, rough, impulsive young male, mid pitch with a short temper",
                 "Reference sheet: spiky black hair (Kai hair), white short-sleeve shirt open over a black tee, chest pocket, black trousers, white sneakers. Tall and fit.")

t, b = outfit("shirt_tie", "#F4F2EE", "skirt", "#232E52", shoes=BLACK_SHOE, sole=BLACK_SOLE, trim="#D8D3C8", inner="#F4F2EE", tie="#8E2430")
S["mira"] = spec("mira", "Mira Kim - Lookism", 0.94, [10154313766], t, b,
                 "warm, bright female voice, a little teasing with Zack, gentle with others",
                 "Reference sheet: long straight dark brown hair (Nora hair), white blouse with dark red bow, navy pleated skirt, white knee socks, black shoes. Petite.")

t, b = outfit("jacket", "#1A1B20", "slacks", "#17181D", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#0E0F12", inner="#1A1B20")
S["vasco"] = spec("vasco", "Vasco (Lee Eun-tae) - Lookism", 1.12, [78195816190825], t, b,
                  "deep, slow, confident, calm and powerful with a slight growl",
                  "Reference sheet: messy black hair (Kai hair), black zip jacket with a white V emblem on the chest, black trousers, white sneakers. Tallest and broadest, tan skin.")

# ---------------------------------------------------------------- SUPPORTING CAST (4)
t, b = outfit("shirt_tie", "#F4F2EE", "skirt", "#232E52", shoes=BLACK_SHOE, sole=BLACK_SOLE, trim="#D8D3C8", inner="#F4F2EE", tie="#A32632")
S["hyeji"] = spec("hyeji", "Hyeji - Lookism (bully girl)", 0.96, [10154313766], t, b,
                  "sharp, sarcastic, mid-high female voice",
                  "Reference sheet: long straight black hair (Nora hair recoloured black), white shirt with red necktie, navy pleated skirt, black knee socks, black shoes.")

t, b = outfit("shirt_tie", "#F4F2EE", "skirt", "#232E52", shoes=BLACK_SHOE, sole=BLACK_SOLE, trim="#D8D3C8", inner="#F4F2EE", tie="#A32632")
S["mae"] = spec("mae", "Mae Kim - Lookism (bully's follower)", 0.96, [5645317235], t, b,
                "nasal, laughing, mid-pitch female voice",
                "Reference sheet: long wavy platinum blonde hair (Sam hair recoloured pale blonde), white shirt with red necktie, navy pleated skirt, white knee socks, black shoes.")

t, b = outfit("shirt_tie", "#F4F2EE", "slacks", "#1B1C22", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#D8D3C8", inner="#F4F2EE", tie="#15161B")
S["beom"] = spec("beom", "Beom Kim - Lookism (music student)", 1.00, [139952763739095, 82104552249669], t, b,
                 "soft, calm, mid-low male voice",
                 "Reference sheet: messy black fringe (Remy hair, lifted) with round glasses, white short-sleeve shirt with black tie and chest pocket, black trousers, white sneakers.")

t, b = outfit("shirt_tie", "#F4F2EE", "skirt", "#232E52", shoes=BLACK_SHOE, sole=BLACK_SOLE, trim="#D8D3C8", inner="#F4F2EE", tie="#1A1B22")
S["soojin"] = spec("soojin", "Soojin - Lookism (J High student)", 0.96, [10154313766], t, b,
                   "light, excited, higher-pitched female voice",
                   "Reference sheet: long straight black hair (Nora hair recoloured black), white blouse with black bow, navy pleated skirt, black knee socks, black shoes.")

# ---------------------------------------------------------------- KEY ART CAST (5)
t, b = outfit("sweater", "#16171C", "slacks", "#121318", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#0C0D10")
S["gun"] = spec("gun", "Gun Park - Lookism", 1.14, [78195816190825], t, b,
                "very deep, slow and controlled, quiet menace",
                "Reference sheet: spiky black hair (Kai hair), black fitted short-sleeve compression shirt (muscle shading painted), black trousers, white sneakers. Very broad shoulders.")

t, b = outfit("suit", "#15161C", "slacks", "#15161C", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#0C0D11", inner="#F6F4EF", tie="#101116")
S["james"] = spec("james", "James Lee - Lookism", 1.12, [63690008], t, b,
                  "smooth, low, measured, calm and analytical",
                  "Reference sheet: swept-back pale blonde hair (Dad Pal hair recoloured blonde), black tailored suit, white shirt, black tie, black trousers, white sneakers.")

t, b = outfit("sweater", "#F2F0EB", "slacks", "#1B1C22", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#DAD4C8")
S["johan"] = spec("johan", "Johan Seong - Lookism", 1.04, [139952763739095], t, b,
                  "light, friendly, casual, soft laugh",
                  "Reference sheet: fluffy pastel pink hair (Remy hair recoloured pink, lifted), white short-sleeve button shirt with two chest pockets, black trousers, white sneakers.")

t, b = outfit("suit", "#15161C", "slacks", "#15161C", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#0C0D11", inner="#F6F4EF", tie="#101116")
S["jake"] = spec("jake", "Jake Kim - Lookism", 1.04, [139952763739095], t, b,
                 "firm, steady, mid-low male voice, calm authority",
                 "Reference sheet: messy black fringe (Remy hair, lifted), black suit, white shirt, black tie, black trousers, white sneakers. Tall and broad.")

t, b = outfit("shirt_tie", "#1E1A18", "slacks", "#14151A", shoes=WHITE_SHOE, sole=WHITE_SOLE, trim="#12100E", inner="#1E1A18", tie="#1E1A18")
S["goo"] = spec("goo", "Goo Kim - Lookism", 1.10, [139952763739095, 82104552249669], t, b,
                "smooth, playful, slightly raspy mid-low male voice",
                "Reference sheet: messy black fringe (Remy hair, lifted) with round glasses, dark shirt with gold floral pattern (painted), black trousers, white sneakers.")

if __name__ == "__main__":
    names = sys.argv[1:] or list(S)
    for n in names:
        sp = S[n]
        p = os.path.join(SPECS, n + ".json")
        json.dump(sp, open(p, "w", encoding="utf8"), indent=2)
        print("spec", n)
        build_avatar.build(p, out_root=BUILT)
    print("BUILT", len(names))
