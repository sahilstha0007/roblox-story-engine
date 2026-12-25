#!/usr/bin/env python3
"""Write reconciled R15 spec JSON files for the Lookism cast.

Town Story Engine rule (CLAUDE.md / CHARACTERS.md) wins over Roblox-Studio
fields: the engine builds R15 meshes from tools/r15_male.py / r15_female.py
into assets/avatars_r15/<id>_r15/.  HumanoidDescription scales, accessory
slots, layered-clothing slots, per-character animation clips and
per-character voices are therefore recorded here as documentation /
Roblox-port fields, never passed into the mesh builder.  No catalog IDs are
invented: accessory IDs are copied from the existing R6 specs in
avatars_classic/ (already cached), everything else is TODO + description.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from r15_male import MALE_CAST, MALE_PRESETS
from r15_female import FEMALE_CAST, FEMALE_PRESETS

OUT = os.path.join(ROOT, "avatars_r15")
os.makedirs(OUT, exist_ok=True)

ANIM_ENGINE_NOTE = ("staging/pose note only in this engine -- no per-character idle/walk/run "
                    "clip asset exists; renderer uses generic locomotion + bounce/moves poses. "
                    "TODO only if a hero close-up needs a custom retargeted clip.")
VOICE_ENGINE_NOTE = ("documentation-only in this engine -- narration is one clip-level voice "
                     "(settings.json); per-character voices need custom two-voice audio scripts.")

def scales(h, w, head, bt, prop, source):
    return {"HeightScale": h, "WidthScale": w, "HeadScale": head,
            "BodyTypeScale": bt, "ProportionScale": prop, "_source": source}

DOCS = {
# ------------------------------------------------------------ 11 story cast
"daniel": dict(display="Daniel Park (original body)", age=17,
    age_note="teen / high-school story age; exact DOB not published",
    req=scales(0.82, 1.00, 1.00, 0.9, 0.2, "user_spec"),
    face="small tired narrow eyes, thin sharp brows, small nose, sad/timid soft round mouth (neutral expression pack), NO glasses (user spec)",
    slots=dict(hair="messy_bowl sculpted hair (engine), black #1D1B1A, bangs over forehead", face="none (glasses removed per user spec; canon has round glasses -- AU choice)",
               neck="none -- open collar", shoulder="TODO shoulder/back: old single-strap backpack (scene prop exists, no worn accessory)",
               front="none", back="TODO backpack body (see shoulder)", waist="belt painted on torso texture"),
    clothes="oversized wrinkled white school shirt (painted white torso + short sleeves), loose dark trousers, scuffed white sneakers (#F2F0EB)",
    marks=[("bruise, left cheek", "painted on face texture -- lookism_r15_paint.py persistent detail, wide soft translucent purple ellipse (viewer-left)"),
           ("scraped knuckles", "painted on hand texture -- short reddish dashes in knuckle band")],
    anim="slouched idle, shuffling walk, shoulders hunched; run: short hurried shuffle",
    personality="Timid and apologetic; reads everyone else's mood before his own.",
    canon=["Canon early Daniel: bowl cut + round glasses -- glasses deliberately omitted here per your spec (AU)", "Post-diet original body later looks almost like the second body; this build is the early chubby body"],
    conflicts=["requested id ben NOT used -- ben is bundled cast (rule wins); engine id is daniel", "HeightScale 0.82 is Roblox-Studio only; engine height is 0.89 (1.0=kid convention)"],
    todo=["TODO backpack: source/make a single-strap backpack mesh or use scene prop; no catalog ID assigned"]),
"daniel_new": dict(display="Daniel Park (second body)", age=17,
    age_note="same person as daniel; second body, teen",
    req=scales(1.00, 0.85, 0.95, 0.3, 0.8, "user_spec"),
    face="clean narrow eyes, calm/slightly confused, sharp jaw (v_jaw sculpt), neutral mouth, NO glasses",
    slots=dict(hair="two_block sculpted hair, black #15161B, natural bangs over brows", face="none (perfect eyesight)",
               neck="loose black tie (3D neckwear shell)", shoulder="TODO shoulder/back: one-strap backpack (scene prop only, no worn accessory)",
               front="none", back="TODO backpack body", waist="belt painted"),
    clothes="fitted black blazer (3D shell) over white shirt, loose black tie, black trousers, white sneakers (#F2F0EB)",
    marks=[("none", "no persistent face/hand marks in paint")],
    anim="relaxed upright idle, steady walk; run: smooth athletic stride",
    personality="Polite and earnest; brave by instinct long before he feels confident.",
    canon=["Canon height 182 cm", "No glasses in second body"],
    conflicts=["requested id remy NOT used -- remy is bundled cast (rule wins); engine id is daniel_new"],
    todo=["TODO backpack worn accessory"]),
"logan": dict(display="Logan Lee", age=17,
    age_note="teen bully (Daniel's old school); exact age not published -- story age",
    req=scales(0.93, 1.00, 1.00, 0.7, 0.5, "user_spec"),
    face="square jaw, smirking mouth (smirk is his neutral in the expression pack), angled brows",
    slots=dict(hair="spiky_undercut sculpted hair, dark #2B2118 (lighter tips TODO -- builder is single-colour)", face="none",
               neck="open collar, no tie", shoulder="none", front="none", back="none",
               waist="belt chain -- painted arc on hip in torso texture, not a waist accessory asset"),
    clothes="untucked white school shirt (painted, no jacket shell), rolled sleeves (white upper arm + cuff band + skin forearm paint), loose black trousers, belt chain paint",
    marks=[("scar through left eyebrow", "painted on face texture -- persistent diagonal line (viewer-left brow)"),
           ("canon tattoos: carp forearm + Buddha stomach", "TODO_NOT_BUILT -- sleeves cover arms; needs rolled/short sleeve variant + torso/arm tattoo paint")],
    anim="slouched, swaggering walk, hands in pockets (pose/staging note); idle: weight-shift swagger",
    personality="Cruel for attention; laughs first, backs down only from a bigger threat.",
    canon=["Wiki: huge/heavysetc build, tattoos carp (arm) + Buddha (stomach), hair swept up -> tied -> slicked back; NO eyebrow scar in canon (your scar is kept as your design, flagged)",
           "Your dark spiky hair with lighter tips is followed here; the two-tone tips are TODO (single-colour hair builder)"],
    conflicts=["jax NOT reused for Logan (or Zack): jax is a bundled cast member used by other clips (rule wins). Engine id: logan; Zack engine id: zack (same naming style, no _lee suffix like james/jake)"],
    todo=["TODO carp/Buddha tattoos if you want canon Logan", "TODO two-tone light hair tips (builder limitation)"]),
"mrs_park": dict(display="Mrs. Park (Seonhui Park)", age="~44 (unverified)",
    age_note="middle-aged mother; wiki gives no exact age -- approximate story age only",
    req=scales(0.80, 1.00, 1.00, 0.7, 0.3, "user_spec"),
    face="kind tired face, worried eyes, faint smile lines (soft expression pack; closed happy eyes in R6 reference build)",
    slots=dict(hair="mature_bob sculpted hair, black #1D1B1A (low bun + loose strands TODO -- no bun style in builder)", face="none",
               neck="none", shoulder="none", front="apron panel painted on torso texture (cream rectangle)", back="none",
               waist="TODO waist: tied apron strings / cardigan tie -- painted only"),
    clothes="beige cardigan (3D shell #C9B18C) over a simple cream blouse (painted), long dark skirt (painted legs), apron panel paint, white shoes",
    marks=[("faint smile lines / tired eyes", "soft face painter; no dedicated scar/mark decal"),
           ("apron", "painted torso panel, not a front accessory asset")],
    anim="slow stooped small steps, busy hands (folding/selling work) -- staging note; idle: gentle sway, hands clasped",
    personality="Gentle and self-sacrificing; hides worry behind food and soft scolding.",
    canon=["Canon: short tightly permed black hair, dark slit eyes, white shirt + flower pants + blue flip-flops (youth: wavy shoulder hair + bangs)"],
    conflicts=["requested id mom NOT used -- mom is bundled cast (rule wins); engine id is mrs_park",
               "canon flower pants/flip-flops/permed hair are NOT built -- your cardigan + dark skirt + apron design is followed (AU)"],
    todo=["TODO apron as front accessory mesh if apron must read in close-up", "TODO low-bun hair style (builder has no bun)"]),
"zack": dict(display="Zack Lee", age=17,
    age_note="teen boxer, high-school story age",
    req=scales(0.99, 0.95, 1.00, 0.5, 0.8, "user_spec"),
    face="intense angry narrow eyes, sharp/square jaw, clenched flat mouth",
    slots=dict(hair="spiky_undercut sculpted hair, black #15161B (your spiky messy -- close; canon slicked/comma -- see flag)", face="none",
               neck="none -- open jacket over white tee", shoulder="none", front="none", back="none", waist="belt painted; trackpants waistband not a separate asset"),
    clothes="open dark jacket shell over white tee, black trackpants (white side-stripe paint on legs), boxing shoes (dark #1A1C22, 3D shoe shells)",
    marks=[("small chin nick", "painted on face texture -- subtle persistent line (your chin scar, softened)"),
           ("taped knuckles", "painted on hand texture -- white knuckle band")],
    anim="forward-leaning bouncy boxer idle, clenched fists (user spec); combat poses exist in bounce/moves/combat.py",
    personality="Hot-headed loyalist; acts before thinking and hates being pitied.",
    canon=["Canon 185 cm; first-year hair slicked back with pomade, later comma fringe; no chin scar early (blue chest/arm scars only much later)"],
    conflicts=["new id suggestion applied: zack (Logan keeps neither jax claim -- jax stays bundled jax; logan/zack follow the james/jake first-name style)"],
    todo=["TODO slicked-back/comma hair variant if you shoot first-year Zack exactly", "TODO trackpants stripe paint if jacket variant needs it"]),
"mira": dict(display="Mira Kim", age=17,
    age_note="teen, J High story age",
    req=scales(0.84, 0.85, 1.00, 0.2, 0.5, "user_spec"),
    face="soft round/friendly eyes, worried expression in sad pack, small smile neutral",
    slots=dict(hair="long_soft_wavy sculpted hair, black #171820, side part (small hair clip TODO -- no clip accessory in builder)", face="none",
               neck="dark red ribbon bow (3D neckwear)", shoulder="TODO shoulder: small shoulder bag (no worn asset; scene prop only)", front="none", back="none", waist="pleated skirt (3D skirt shell) at waist"),
    clothes="J High uniform: white blouse (painted + white sleeves, no blazer shell), navy pleated skirt, white knee socks (painted legs), white sneakers (#F2F0EB)",
    marks=[("none", "clean face")],
    anim="upright light idle, hands clasped when worried (staging note); walk: brisk small steps",
    personality="Kind mediator; teases Zack to defuse him and turns firm when Daniel is hurt.",
    canon=["Canon 165 cm, auburn hair WITH fringe, early chapters two braids, later bun/ponytail"],
    conflicts=["requested id mia NOT used -- mia is bundled cast (rule wins); engine id is mira",
               "your black shoulder-length hair + clip conflicts with canon auburn fringe -- engine follows canon/reference"],
    todo=["TODO hair clip (small face/hair accessory) + two-braids early-chapter hair variant", "TODO small shoulder bag worn accessory"]),
"vasco": dict(display="Vasco (Lee Eun-tae / Euntae Lee)", age=18,
    age_note="teen fighter who looks older; exact age not published -- story age",
    req=scales(1.02, 1.00, 0.95, 0.9, 0.9, "user_spec"),
    face="sharp strong brow, calm confident, beard/goatee painted (canon), narrow dark eyes",
    slots=dict(hair="pompadour_tall sculpted hair, black #19171B (your short messy -- see canon flag)", face="beard is face paint, not a face accessory",
               neck="none -- open jacket over white tee V", shoulder="none", front="none",
               back="none", waist="TODO waist: Burn Knuckles jumpsuit tied around waist (canon) -- engine uses jacket + painted belt only"),
    clothes="open dark bomber/jacket shell, fitted dark tee (painted white V at collar), black trousers, heavy dark boots/shoes",
    marks=[("scarred knuckles", "painted line on hand texture"),
           ("forearm scar / tattoo bands", "painted bands + lines on arm texture (hint level)"),
           ("scar crossing right eye", "painted on face texture -- thin persistent line (viewer-left eye)"),
           ("beard + mustache", "painted face texture (your clean-shaven spec NOT followed -- canon)")],
    anim="relaxed fighter stance, arms loose (user spec); idle: still, weight even",
    personality="Calm protector; few words, and treats loyalty as a debt he always pays.",
    canon=["Canon: bushy beard + mustache, jet-black centre-parted hair early, Japanese tattoos both arms + chest, Burn Knuckles jumpsuit tied at waist over white undershirt"],
    conflicts=["your clean-shaven open leather jacket conflicts with canon beard/tattoos/jumpsuit -- engine follows canon/reference sheet; your knuckle/forearm scars are kept"],
    todo=["TODO jumpsuit-tied-at-waist waist accessory + fuller chest/arm tattoo paint", "TODO centre-part hair variant"]),
"hyeji": dict(display="Hyeji (Choi)", age=17,
    age_note="teen bully (Ep 1); appearance TBA on wiki -- placeholder design",
    req=scales(0.84, 0.85, 1.00, 0.2, 0.5, "proposed_from_build (user gave Height only)"),
    face="cold smirk (smirk expression), narrow sharp eyes, angled brows",
    slots=dict(hair="hime_cut sculpted hair, black #22191B (your light-brown dyed ends NOT built -- single-colour hair)", face="small earrings: TODO face/ear accessory, none built",
               neck="red necktie (3D neckwear)", shoulder="none", front="none", back="none", waist="pleated skirt shell; ribbon loose (neckwear)"),
    clothes="altered J High uniform: white shirt + navy sweater vest paint, red tie, navy pleated skirt, black knee socks, black shoes -- short skirt is the 3D skirt shell length",
    marks=[("dyed hair ends", "TODO_NOT_BUILT -- needs two-tone hair paint/mesh split")],
    anim="arms crossed, still, head tilt (user spec -- staging pose, no crossed-arms clip asset); walk: slow deliberate",
    personality="Cold and status-conscious; cruelty dressed up as superiority.",
    canon=["Wiki lists Hyeji only as Daniel's Ep-1 old bully; appearance TBA -- your design is a placeholder, flagged as such"],
    conflicts=["HeightScale 0.84 taken from sheets table; engine R15 height 0.93"],
    todo=["TODO two-tone dyed-ends hair", "TODO small earrings accessory", "TODO crossed-arms hero pose if close-up needs it"]),
"mae": dict(display="Mae Kim", age=17,
    age_note="teen bully (Ep 2); wiki appearance is minimal/TBA -- see conflict",
    req=scales(0.90, 0.90, 1.00, 0.3, 0.5, "proposed_from_user_build_description (user gave Height only)"),
    face="YOUR spec: narrow shifty eyes, mocking grin. ENGINE face: soft female follower face (see conflict)",
    slots=dict(hair="ENGINE: wavy_bob sculpted hair, platinum blonde #DFBD76, long wavy. YOUR spec: short black side-swept -- NOT built", face="none -- engine; your shifty/grin face TODO",
               neck="ENGINE: red tie + cardigan shell. YOUR spec: collar flipped up -- TODO collar shell variant", shoulder="none", front="none", back="none", waist="pleated skirt shell (engine female build)"),
    clothes="ENGINE: white shirt, red tie, navy pleated skirt, white knee socks, black shoes, dark cardigan shell. YOUR spec: slim boy uniform -- NOT built",
    marks=[("mocking grin", "smirk expression pack exists, but on the engine female face")],
    anim="bouncy lean-in laugh (staging note); engine idle is the female cast idle",
    personality="Loud follower; laughs to stay on the stronger side of the room.",
    canon=["Workspace canon sheet (LOOKISM_CHARACTER_SHEETS.md): Mae Kim is a teen BOY, big-nosed, likeness Messi/Jackie Chan, Ep-2 bully. Wiki minor-character list gives no appearance detail."],
    conflicts=["RULE WINS / FLAGGED: existing engine mae is a female blonde follower (reference-sheet build, avatars_classic/mae.json). Your boy spec conflicts with that approved build and matches the canon sheet better. NOT rebuilt here -- a gender swap means moving mae from FEMALE_CAST to MALE_CAST, new hair/face/outfit, and breaking clips that use the female mae. Needs your explicit go-ahead."],
    todo=["TODO_DECISION mae gender: keep engine female mae, or rebuild as canon boy (short black side-swept hair, large nose face paint, flipped collar, loose boy uniform)"]),
"beom": dict(display="Beom Kim", age=17,
    age_note="teen music major (Ep 3); exact age not published",
    req=scales(0.90, 0.90, 1.00, 0.3, 0.6, "proposed_from_build (user gave Height only)"),
    face="sleepy gentle narrow eyes, soft neutral mouth, round glasses (engine/reference addition)",
    slots=dict(hair="tidy_part sculpted hair, dark brown-black #211F24, neat side-swept", face="round glasses (3D engine accessory)",
               neck="TODO neck/shoulder: headphones around neck (no worn asset built)", shoulder="TODO headphones over shoulder hard-case? -- shoulder slot empty in build", front="none", back="none", waist="belt painted"),
    clothes="J High blazer/shirt with tie (engine: white shirt, navy tie, long sleeves -- your rolled sleeves NOT sculpted), black trousers, dark shoes",
    marks=[("none", "clean face")],
    anim="relaxed sway, slight hum (staging note); walk: calm even pace",
    personality="Vain dreamer; soft-spoken until his pride or his music is slighted.",
    canon=["Wiki: Ep-3 music major, very vain; later fitting model. No canon outfit detail -- headphones/score are your placeholder, kept as TODO props"],
    conflicts=["glasses + tie are engine/reference-sheet additions not in your spec"],
    todo=["TODO headphones around neck (neck accessory mesh)", "TODO sheet-music score (hand prop for scenes; engine prop system can hold it, not worn)", "TODO rolled-sleeve sleeve variant"]),
"soojin": dict(display="Soojin", age=16,
    age_note="teen J High student (Ep-3 walk-on); exact age not published -- approximate",
    req=scales(0.85, 0.85, 1.00, 0.2, 0.5, "proposed_from_build (user gave Height only)"),
    face="bright wide eyes, excited open expression (happy/shocked packs), blush follow -- soft face paint",
    slots=dict(hair="high_ponytail sculpted hair, black #171820, hair tie implied by ponytail base (no separate tie mesh)", face="none",
               neck="navy bow (3D neckwear)", shoulder="none", front="none", back="none",
               waist="TODO waist: cardigan tied at waist (no waist accessory built; skirt shell only)"),
    clothes="J High uniform: white blouse, navy bow, navy pleated skirt, black knee socks (painted), black shoes; cardigan at waist = TODO above",
    marks=[("blushing", "soft face paint / happy expression; no separate blush decal asset")],
    anim="bouncy excited lean-forward (staging note); walk: quick eager steps",
    personality="Excitable admirer; says out loud the crush-age line everyone else only thinks.",
    canon=["Only a one-line Ep-3 walk-on (runs to glimpse handsome Daniel); no canon design -- placeholder OK"],
    conflicts=["engine hair is a high ponytail, your spec is long wavy with a hair tie -- close enough at cast distance, flagged"],
    todo=["TODO cardigan tied at waist (waist accessory)", "TODO long wavy hair variant if ponytail reads wrong in close-up"]),
# ------------------------------------------------------------ key-art cast
"gun": dict(display="Gun Park", age="~28 (unverified)",
    age_note="adult enforcer; wiki gives no exact DOB in the sheet research -- approximate only",
    req=scales(1.02, 1.00, 0.95, 0.9, 0.9, "user_spec Height/Width/BodyType; Head/Proportion proposed_from_build"),
    face="severe narrow eyes, strong jaw, angled brows, calm flat mouth; black sclera is a later/canon detail NOT in the face paint",
    slots=dict(hair="slick_back sculpted hair, black #14151A, combed straight back", face="TODO face: black glasses/sunglasses (canon) -- none built; brow scar is face paint, not an accessory",
               neck="open shirt collar (no tie)", shoulder="none", front="none", back="faint back scars: TODO_NOT_BUILT (back never in lineup; would need back texture paint)",
               waist="belt painted (silver buckle)"),
    clothes="open black suit jacket/blazer shell over white dress shirt, black trousers, black dress shoes; bare chest/abs in your spec is NOT built -- chest is shirt + skin V peek",
    marks=[("diagonal scar through left brow", "painted on face texture -- persistent line (viewer-right)"),
           ("cross scar (left pec) + horizontal chest scar", "painted faintly inside the exposed skin V on torso texture; scars under shirt/shell are hidden (engine limit)"),
           ("full-sleeve arm tattoos (roses/tiger/eye/lettering)", "TODO_NOT_BUILT -- blazer sleeves are solid charcoal paint")],
    anim="still, minimal movement, slow head turn (staging note); walk: measured, economical",
    personality="Quiet menace; polite surface, violence treated as business.",
    canon=["Canon: glasses/sunglasses often worn, brow scar, chest/back scars, full-sleeve tattoos, lean-muscular; not shirtless by default"],
    conflicts=["your bare-chest/abs open jacket conflicts with canon suited look + engine clothing shells -- engine follows canon/reference"],
    todo=["TODO sunglasses face accessory", "TODO short-sleeve/rolled variant to show sleeve tattoos + more chest", "TODO back-scar texture if you shoot turnarounds"]),
"james": dict(display="James Lee (DG)", age="~21-22 current / 16-17 First-Gen teen",
    age_note="era-dependent; current-timeline estimate ~21-22, First-Gen teen years ~16-18",
    req=scales(0.99, 0.90, 1.00, 0.5, 0.8, "user_spec Height/Width/BodyType; Head/Proportion proposed_from_build"),
    face="cold narrow eyes, composed flat mouth, sharp jaw",
    slots=dict(hair="ENGINE (DG era): pink_curtain sculpted hair, pastel pink #F0A3BC side-part. YOUR spec: neat black side-part -- see era conflict", face="none (DG often sunglasses -- TODO)",
               neck="black turtleneck under white jacket in engine build; YOUR spec: white shirt + black tie -- era conflict", shoulder="none", front="none", back="none", waist="belt painted; hands-in-pockets is a pose, not an asset"),
    clothes="ENGINE: white/pale jacket shell (#ECEBE8), black turtleneck shirt paint, black trousers, light shoes. YOUR spec: black tailored suit + white shirt + black tie (current James) -- NOT the built variant",
    marks=[("none on face", "clean face paint"),
           ("forearm tattoo (DG persona)", "TODO_NOT_BUILT -- sleeves cover arms")],
    anim="hands in pockets, measured stride (your spec -- staging pose); idle: still, analytical head tilt",
    personality="Analytical and composed; reads people like pieces on a board.",
    canon=["Three eras: First-Gen teen = curly black hair + crimson streaks + tan blazer + lollipop; DG idol = pastel-pink side-part + light clothes/turtleneck; current = black hair + black suit/tie"],
    conflicts=["ERA MIX FLAGGED: your black-suit James is current-era canon; the engine build is DG-era (pink hair, white jacket). Both are canon -- pick the era before rebuilding. Johan's pink hair in your spec is actually James/DG's hair (see johan)."],
    todo=["TODO_DECISION james era: keep DG pink build, or rebuild current black-suit variant (black side-part hair, black blazer shell, white shirt, black tie, black dress shoes)", "TODO sunglasses (DG) / lollipop hand prop (First-Gen teen) if those eras are shot"]),
"johan": dict(display="Johan Seong", age=17,
    age_note="teen, God Dog era story age; later taller/heavier post-surgery era differs",
    req=scales(0.94, 0.85, 1.00, 0.3, 0.7, "user_spec Height/Width/BodyType; Head/Proportion proposed_from_build"),
    face="sleepy soft eyes, gentle small smile, hair over eyes in your spec (engine fringe is lifted so eyes read -- see conflicts)",
    slots=dict(hair="ENGINE: shaggy_brown sculpted hair, brown #6E4934, loose over brow. YOUR spec: pastel pink covering eyes -- NOT built (that is James/DG pink)", face="none in engine build; post-surgery glasses era = TODO",
               neck="none -- open collar", shoulder="none", front="none", back="none", waist="belt painted"),
    clothes="ENGINE: pale/grey-white button-up paint + open dark jacket shell, black trousers. YOUR spec: pale grey untucked button-up, black trousers -- shirt colour close, jacket is the difference",
    marks=[("none", "clean face; later grey left eye = TODO_NOT_BUILT (per-eye iris colour not in painter)")],
    anim="sleepy posture, slow shuffle, soft laugh head tilt (your spec -- staging note)",
    personality="Sleepy and gentle; an easy laugh over failing eyes and old loyalty.",
    canon=["Canon: naturally BROWN hair (black = God Dog dyed era), shaggy/mullet, eyesight fails mid-series, glasses + uniform after surgery"],
    conflicts=["pastel-pink Johan in your spec is wrong for Johan -- pink is DG/James. Engine follows canon. Your pale untucked button-up is close to the engine shirt paint."],
    todo=["TODO glasses face accessory for post-surgery era", "TODO grey-eye variant if you shoot the later arc", "TODO eye-covering fringe variant only if you want the God-Dog silhouette (eyes must still read on camera)"]),
"jake": dict(display="Jake Kim", age=18,
    age_note="teen crew leader; exact age not published -- story age",
    req=scales(0.94, 0.90, 1.00, 0.5, 0.7, "user_spec Height/Width/BodyType; Head/Proportion proposed_from_build"),
    face="firm steady, thick angled brows, upturned narrow eyes",
    slots=dict(hair="slick_back sculpted hair, black #1A1718 with loose swept bangs (engine style name)", face="none",
               neck="black tie (engine suit build); YOUR hoodie build would have no tie", shoulder="none", front="TODO front: embroidered chest design (hoodie era) -- painted emblem only possible on a hoodie shell variant", back="long coat tail (Big Deal suit era) = TODO back shell variant", waist="belt painted"),
    clothes="ENGINE: black Big Deal-style suit/blazer shell, white shirt, black tie, black trousers. YOUR spec: black hoodie jacket with embroidered chest design over white shirt, black trousers -- hoodie variant NOT built",
    marks=[("small scar, left cheek", "painted on face texture -- diagonal nose-bridge/cheek line (already in engine)"),
           ("irezumi tattoos, both arms (canon)", "TODO_NOT_BUILT -- suit sleeves cover arms; needs short/rolled sleeve variant")],
    anim="firm upright leader stance, steady walk (staging note)",
    personality="Steady leader; calm authority that protects his crew without raising his voice.",
    canon=["Canon: very tall/heavily built, thick sharply angled brows, irezumi both arms, usual outfit Big Deal suit + long coat (hoodie/casual also worn); wiki lists no cheek scar"],
    conflicts=["your hoodie + cheek scar vs engine suit + painted scar: scar kept (your design), suit kept (canon usual); flag both"],
    todo=["TODO hoodie variant with chest emblem paint if you shoot casual Jake", "TODO irezumi sleeve paint on a rolled-sleeve variant"]),
"goo": dict(display="Goo Kim", age="~25 (unverified)",
    age_note="adult; exact DOB not in sheet research -- approximate story age only",
    req=scales(0.95, 0.85, 1.00, 0.4, 0.8, "user_spec Height/Width/BodyType; Head/Proportion proposed_from_build"),
    face="narrow cunning eyes, playful smirk (his neutral), tinted-gold glasses (engine)",
    slots=dict(hair="ENGINE: swept_blonde sculpted hair, bleached blond #DCBA5C swept. YOUR spec: slicked black -- NOT built (canon flag)", face="tinted gold glasses (3D engine accessory)",
               neck="open collar, no tie", shoulder="none", front="none", back="none", waist="belt painted; thin metal cane = hand prop, NOT a worn accessory (scene prop wooden_stick exists in QA, no cane asset)"),
    clothes="dark gold-patterned button-up (painted gold floral on torso + sleeves) -- matches your spec; black trousers",
    marks=[("NONE (canon)", "Goo has no scars/tattoos canonically. Your tattoo-like cuff patterns = NOT built"),
           ("gold-pattern shirt cuffs read as pattern, not tattoos", "painted floral/gold pattern")],
    anim="loose swagger, cane twirl IF cane prop is held (scene staging); idle: relaxed, smiling",
    personality="Playful trickster; smiling while dangerous, and only stops joking when he turns serious.",
    canon=["Canon: bleached blond hair with dark roots, glasses, fashionable white/gold, NO tattoos/scars, no canon cane (weapon is whatever is at hand -- sword/belt/chair...)"],
    conflicts=["your slicked black hair + cuff tattoos conflict with canon blond/glasses/no-tattoos -- engine follows canon. Your cane is kept as a scene-prop TODO, which fits his anything-at-hand style."],
    todo=["TODO thin cane/staff prop mesh for scenes (hold_prop), not a worn accessory", "TODO dark-roots two-tone hair paint (blond with dark root band)"]),
}

ORDER = ["daniel","daniel_new","logan","mrs_park","zack","mira","vasco",
         "hyeji","mae","beom","soojin","gun","james","johan","jake","goo"]
GENDER = {k: "male" for k in MALE_CAST}; GENDER.update({k: "female" for k in FEMALE_CAST})

def merged_cfg(cid):
    cast = MALE_CAST if cid in MALE_CAST else FEMALE_CAST
    presets = MALE_PRESETS if cid in MALE_CAST else FEMALE_PRESETS
    spec = dict(cast[cid]); preset = spec.pop("preset")
    cfg = dict(presets[preset]); cfg.update(spec); cfg["preset"] = preset
    return cfg

def r6(cid):
    p = os.path.join(ROOT, "avatars_classic", cid + ".json")
    return json.load(open(p)) if os.path.exists(p) else {}

def unlock(req):
    out = []
    if req["HeightScale"] < 0.9: out.append(f"HeightScale min must unlock below 0.90 (this character: {req['HeightScale']})")
    if req["HeightScale"] > 1.05: out.append("HeightScale max above 1.05")
    if not (0.9 <= req["WidthScale"] <= 1.05): out.append(f"WidthScale outside default 0.90-1.05 (this character: {req['WidthScale']})")
    if not (0.9 <= req["HeadScale"] <= 1.05): out.append(f"HeadScale outside default 0.90-1.05 (this character: {req['HeadScale']})")
    return out or ["none for this character (all within default 0.90-1.05 / 0-1)"]

for cid in ORDER:
    d = DOCS[cid]; cfg = merged_cfg(cid); s6 = r6(cid); req = d["req"]
    doc = {
      "id": cid, "engine_name": cid + "_r15", "display_name": d["display"],
      "rig": "R15", "age": d["age"], "age_note": d["age_note"],
      "role_r6": s6.get("role"),
      "engine_build": {
        "height_r15": cfg.get("height"), "height_r6_classic": s6.get("height"),
        "preset": cfg.get("preset"), "gender_cast": GENDER[cid],
        "mesh_factors": {k: cfg.get(k) for k in ("width","depth","head_scale","shoulder","waist","hip_scale","thigh_scale","arm_bulk","leg_bulk","belly","jaw_style") if cfg.get(k) is not None},
        "skin": cfg.get("skin"), "shoes": cfg.get("shoes"),
        "hair_style": cfg.get("hair_style"), "hair_color": cfg.get("hair_color"),
        "outfit_spec": cfg.get("outfit_spec"),
        "note": "height/preset/mesh factors are the town-engine convention (1.0 = kid); they are NOT Roblox HeightScale values",
      },
      "requested_roblox_scales_studio_only": req,
      "roblox_game_settings_unlock_for_this_character": unlock(req),
      "body_colors": s6.get("body_colors"),
      "face": {"style": d["face"], "expression_pack_files": ["limb_head.png (neutral)"] + [f"limb_head_{e}.png" for e in ("blink","happy","smirk","angry","shocked","sad","talking_a","talking_o")]},
      "hair_accessory": {"engine_hair_style": cfg.get("hair_style"), "engine_hair_color": cfg.get("hair_color"),
                         "r6_catalog_ids_cached": s6.get("accessories", []),
                         "note": "R15 hair is a sculpted engine mesh (r15_hair_styles.py); the listed IDs are the R6 source accessories only -- do not use them as R15 catalog slots"},
      "accessories_by_slot": d["slots"],
      "clothing": {"description": d["clothes"], "engine_equivalent": "3D garment shells (r15_clothes.py outfit_spec) + painted body textures; no layered-clothing catalog slots in this engine"},
      "shoes": cfg.get("shoes"),
      "marks": [{"mark": m, "implementation": i} for m, i in d["marks"]],
      "animation": {"requested_style": d["anim"], "engine_status": ANIM_ENGINE_NOTE},
      "voice": {"profile": s6.get("voice"), "engine_status": VOICE_ENGINE_NOTE},
      "personality": d["personality"],
      "canonical_flags": d["canon"],
      "conflicts_rule_wins": d["conflicts"],
      "todo": d["todo"],
      "files": {"r6_spec": f"avatars_classic/{cid}.json", "built_r15": f"assets/avatars_r15/{cid}_r15/",
                "face_r6_256": f"assets/generated/faces_classic/{cid}.png", "face_1024": f"assets/generated/faces/{cid}.png"},
    }
    json.dump(doc, open(os.path.join(OUT, cid + ".json"), "w"), indent=2, ensure_ascii=False)
    print("spec", cid)

# Generic students: rule = reuse bundled cast, no new R15 files.
students = []
bundled = ["ben", "kai", "lily", "dex", "zoe", "nora", "tess", "theo"]
req_h = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.97, 0.86]
for i, b in enumerate(bundled):
    s6 = r6(b)
    students.append({
      "variant": f"student_{i+1:02d}", "reuse_bundled_id": b,
      "requested_roblox_HeightScale": req_h[i],
      "engine_r6_height": s6.get("height"), "role_r6": s6.get("role"),
      "uniform": "school uniform from the bundled character's own outfit (classic pipeline); no new R15 build",
      "hair_note": "bundled character hair/accessories as-is",
      "todo": ["TODO only if R15 generics are ever approved: build 6-8 gender/preset variants via r15_cast.py build <new_id> --gender ... --height ... (new files, needs approval; rule currently says reuse)"],
      "animation": "standard student walk/idle from renderer; vary by staging, not by clip asset",
      "voice": {"profile": s6.get("voice"), "engine_status": VOICE_ENGINE_NOTE},
      "personality": "background student -- one-word reactions only, no dialogue characterisation",
    })
json.dump({"note": "Generic students are NOT new files in this engine (rule wins): reuse bundled cast in the classic pipeline. Heights below are the requested Roblox-Studio HeightScale spread 0.85-0.97 mapped to bundled engine heights.",
           "students": students}, open(os.path.join(OUT, "students.json"), "w"), indent=2, ensure_ascii=False)
print("spec students (8 variants -> bundled cast, no new meshes)")
print("WROTE", len(ORDER) + 1, "files to", OUT)
