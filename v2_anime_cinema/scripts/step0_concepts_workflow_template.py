#!/usr/bin/env python3
"""
Self-healing sequential Step 0 Concept Keyframe generator for Batch 3
("凡人斩神 · 六兽六色 · 百米虚化巨兽 × 遮天大场面", 6 episodes).
Runs 1-at-a-time with automatic backoff retry on transient HTTP 503 capacity errors,
and saves clean 9:16 RGB PNGs into ${COMIC_ROOT:-./comic}/outputs/batch3_step0/.
All 6 frames strictly enforce:
- TOP 30% (y=0%..30%) clean dark negative space for Douyin dual covers
- Hero face safely in y=52%..68% (zero occlusion)
- Strictly ZERO text, zero Chinese characters, zero letters, zero numbers, zero plaques.
"""
import asyncio
import glob
import subprocess
import time
from pathlib import Path

OUT_DIR = Path("${COMIC_ROOT:-./comic}/outputs/batch3_step0")
BRAIN_GLOB = "${BRAIN_DIR:-./brain}/*"
VENV_PY = "${DH_ROOT:-./digital-human}/workbench/.venv/bin/python"

JOBS = [
    (
        "B3_01_屠呦呦青蒿素_冰翠斩毒蚊魔神",
        "b3_01_tuyouyou_monster",
        "Style: High-budget 9:16 theatrical shonen anime blockbuster boss-battle keyframe (80% Ufotable/Demon Slayer/Jujutsu Kaisen explosive dark-fantasy cel-shading & dynamic energy animation + 20% Hollywood IMAX megalophobia scale). "
        "Color Palette LOCK: Piercing sub-zero ice-emerald green (#00E896) x pitch swamp-black storm sky (#051C14) x dark toxic miasma shadow. Strictly NO purple, NO crimson. "
        "Composition: Epic 16mm heroic low-angle vertical shot with 1:80 mortal-vs-colossus scale contrast. "
        "TOP 30% OF FRAME (y=0% to 30%): Strictly deep, brooding, uncluttered near-black emerald-charcoal storm clouds — pure dark negative space for poster cover typography (NO bright beams or monster eyes entering top 30%). "
        "MIDDLE BOSS-CLASH ZONE (y=31% to 72%): Towering in the dark storm sky, a colossal 100-meter ethereal translucent phantom demon formed from swirling toxic dark-green swamp miasma and millions of ghostly glowing six-winged insect silhouettes (ethereal ghostly nightmare colossus, zero gore) is being violently shattered and flash-frozen mid-roar by a blinding soaring river of sub-zero ice-emerald crystalline starlight blades erupting upward from a clear unmarked glass cold-extraction condenser below! "
        "LOWER FOREGROUND HERO (hero face safely at y=55% to 67%, body y=52% to 96%): Standing fearless in the lower center foreground, a resolute 41-year-old Chinese female botanical scientist with neat short dark hair, classic black-rimmed glasses, and a fluttering plain white lab coat gazes steadily upward as brilliant ice-emerald frost light illuminates her spectacles and swirling blank ancient bamboo slips drift around her in the wind.",
    ),
    (
        "B3_02_海瑞死谏嘉靖_霜白剑气劈丹魔",
        "b3_02_hairui_monster",
        "Style: High-budget 9:16 theatrical shonen anime blockbuster boss-battle keyframe (80% Ufotable/MAPPA monumental Eastern dark-fantasy cel-shading & explosive fire-vs-light contrast + 20% Hollywood IMAX palace cinema). "
        "Color Palette LOCK: Blazing molten alchemy cinnabar-orange (#FF4D00) x obsidian imperial night (#0E1017) x piercing frost-white righteous beam (#E6F9FF). "
        "Composition: Epic 16mm extreme low-angle vertical shot inside a vast nocturnal ancient Ming Dynasty forbidden palace courtyard with 1:80 mortal-vs-deity scale contrast. "
        "TOP 30% OF FRAME (y=0% to 30%): Strictly deep, pure-black swirling sulfur incense smoke canopy and dark night sky — completely dark uncluttered negative space for cover typography (monster head strictly below y=31%). "
        "MIDDLE BOSS-CLASH ZONE (y=31% to 74%): Looming above towering shadowed golden-tiled palace eaves, a colossal 100-meter ethereal translucent Eastern alchemy fire colossus formed from roaring cinnabar flames, dark smoke, and a spectral giant three-faced bronze eight-trigram furnace deity draped in blazing fire chains is cleanly cleaved right down the center by a towering, razor-sharp vertical pillar of blinding frost-white righteous light blasting skyward! "
        "LOWER FOREGROUND HERO (hero face safely at y=55% to 67%): On the rain-slicked marble courtyard amid rows of prostrate crimson-robed officials, a gaunt, unbending 52-year-old Ming official with short dark beard in a faded plain turquoise-blue round-collar official robe stands tall beside a sleek dark-lacquered rectangular cedar chest (zero text!), raising high a pure 100% BLANK EMPTY WHITE folded memorial scroll that unleashes the frost-white beam.",
    ),
    (
        "B3_03_潘季驯束水攻沙_白金水炮锁黄龙",
        "b3_03_panjixun_monster",
        "Style: High-budget 9:16 theatrical shonen anime blockbuster boss-battle keyframe (80% Ufotable/One Piece colossal elemental fluid animation & dramatic linework + 20% Hollywood IMAX disaster-epic scale). "
        "Color Palette LOCK: Churning turbid yellow-amber silt storm (#C98228) x stormy charcoal night (#17120A) x blinding pressurized electric-white hydro-cannon torrent (#C4F6FF). "
        "Composition: Monumental 14mm extreme low-angle axial perspective looking down twin towering stone river levees under a raging night rainstorm. "
        "TOP 30% OF FRAME (y=0% to 30%): Strictly deep brooding dark-brown-black rainstorm clouds — clean dark negative space for cover typography (river dragon crest strictly below y=32%). "
        "MIDDLE BOSS-CLASH ZONE (y=31% to 74%): A colossal 100-meter ethereal monster of roaring muddy amber floodwaters shaped like a ferocious multi-headed yellow-silt serpent dragon trying to burst outward across the plains is brutally squeezed and choked between two monumental converging stone levees, instantly compressing its fury into a blinding, ultra-high-pressure electric-white liquid cannon jet blasting straight forward like a roaring water-dragon beam scouring mountains of silt toward the distant sea! "
        "LOWER FOREGROUND HERO (hero face safely at y=56% to 68%): Standing firmly on a rain-lashed timber-and-stone levee watchtower at lower left foreground, an austere weathered 55-year-old Ming river-control governor with silver-streaked beard in a drenched dark woven straw cloak and dark robe points decisively forward toward the sea as icy-white spray and amber floodlight carve his heroic profile.",
    ),
    (
        "B3_04_户部银库925万两_银秤斩吞银饕餮",
        "b3_04_silvervault_monster",
        "Style: High-budget 9:16 theatrical shonen anime blockbuster boss-battle keyframe (80% Jujutsu Kaisen / Chainsaw Man dark gothic Eastern fantasy linework & dramatic metallic glint + 20% noir IMAX thriller atmosphere). "
        "Color Palette LOCK: Deep abyssal obsidian treasury shadows (#0C0E16) x greedy molten black-gold (#FFD230) x razor-sharp cold silver justice flash (#E2F1FF). "
        "Composition: Dramatic 16mm Dutch-tilted low-angle vertical shot inside a colossal cavernous 1843 Qing Dynasty imperial stone silver treasury vault. "
        "TOP 30% OF FRAME (y=0% to 30%): Strictly pure pitch-black cavernous vault ceiling beams and dark ink shadow — clean dark negative space for cover typography (beast crest strictly below y=31%). "
        "MIDDLE BOSS-CLASH ZONE (y=31% to 74%): Coiled around towering empty wooden vault shelves and iron chains, a terrifying 100-meter-scale ethereal phantom greedy monster (a mythic horned black-gold Taotie beast woven from swirling ink smoke, tangled brass chains, tumbling silver ingots, and hundreds of shadowy grasping spectral hands devouring the treasury empty!) is violently cleaved apart in mid-snarl by a blinding cold-silver crescent shockwave of justice light radiating from a gleaming hanging brass balance scale! "
        "LOWER FOREGROUND HERO (hero face safely at y=55% to 67%): Standing unshakable in the lower center foreground amidst shattered empty treasury crates and scattered silver ingots, a stern sharp-eyed senior Qing imperial inspector in a dark navy official robe and round dark hat holds aloft a glowing traditional brass balance weight and blank red-sealed ledger as silver sparks shatter the black-gold monster behind him.",
    ),
    (
        "B3_05_秦代史禄修灵渠_玄石铧嘴劈水魔",
        "b3_05_lingqu_monster",
        "Style: High-budget 9:16 theatrical shonen anime blockbuster boss-battle keyframe (80% Ufotable/Attack on Titan monumental mythic scale & dynamic water-and-stone cel-shading + 20% Hollywood ancient-war IMAX cinema). "
        "Color Palette LOCK: Ancient Qin obsidian black (#0D1117) x luminous emerald-teal mountain rapids (#14B8A6) x warm bronze-gold torchlight & mist. "
        "Composition: Breathtaking 14mm monumental low-angle vertical shot inside a dramatic storm-lit misty limestone karst mountain canyon (214 BC). "
        "TOP 30% OF FRAME (y=0% to 30%): Strictly brooding deep dark indigo-black storm sky and dark shadowed high mountain silhouette — clean dark negative space for cover typography (peaks & water colossus crest strictly below y=31%). "
        "MIDDLE BOSS-CLASH ZONE (y=31% to 74%): A colossal 100-meter ethereal storm-water and jagged black-karst mountain colossus roaring down the narrow gorge is cleanly sliced right in two by a monumental razor-sharp wedge-shaped obsidian cut-stone plowshare dam (Huazui) rising heroically from the river center! The raging emerald-teal water monster splits into two glowing luminous rushing channels (70% surging left, 30% curving right onto glowing terraced water-lock stairs carrying dark Qin Dynasty wooden grain barges effortlessly up and over the mountain pass!). "
        "LOWER FOREGROUND HERO (hero face safely at y=56% to 68%): Standing boldly on the prow tip of the giant wedge stone dam amid exploding glowing teal mist, a fierce battle-hardened Qin Dynasty hydraulic officer in dark black-and-bronze Qin lacquer armor cloak grips a long bronze measuring rod pointing forward as torrential spray whips his black cloak.",
    ),
    (
        "B3_06_红旗渠凌空除险_宝蓝天河斩旱魔",
        "b3_06_hongqiqu_monster",
        "Style: High-budget 9:16 theatrical shonen anime blockbuster boss-battle keyframe (80% Attack on Titan high-altitude aerial cliff action & dynamic painterly cel-shading + 20% IMAX mountaineering epic). "
        "Color Palette LOCK: Blazing radiant cerulean sky-blue mountain river (#008CFF) x scorched dark Taihang basalt cliff rock (#1F1A18) x glowing dry amber rock-crack sparks. "
        "Composition: Vertigo-inducing 14mm extreme wide low-angle vertical shot hugging a sheer 100-meter vertical dark granite canyon cliff face. "
        "TOP 30% OF FRAME (y=0% to 30%): Naturally filled by the overhanging pitch-dark backlit shadow of the towering sheer Taihang basalt cliff crest and dark overcast canyon shadow — completely dark uncluttered negative space for cover typography! "
        "MIDDLE BOSS-CLASH ZONE (y=31% to 74%): The colossal sheer scorched cliff wall manifests as a terrifying 100-meter ethereal cracked-basalt drought titan with glowing dry amber fissures looming over the abyss — and right through its chest tunnel explodes a breathtaking, roaring cerulean-blue artificial mountain river (sky-blue glowing aqueduct waterfall!) slicing horizontally across the sheer cliff waist, extinguishing the dry amber drought fissures and sending dazzling blue-white mist rainbows blasting outward! "
        "LOWER FOREGROUND HERO (hero face safely at y=53% to 66%): Suspended daringly in mid-air across the lower-right foreground by a thick braided hemp safety rope anchored far above, a wiry sun-bronzed 1960s Chinese cliff-clearing team captain wearing a woven willow safety helmet and dusty coarse cotton jacket swings heroically away from the cliff wall wielding a long forged-iron pry bar, sweat and blue water spray gleaming across his fierce triumphant grin.",
    ),
]


def find_latest_generated(prefix: str, since_ts: float):
    cands = []
    for folder in glob.glob(BRAIN_GLOB):
        for ext in ("png", "jpg", "jpeg", "webp"):
            for p in glob.glob(f"{folder}/{prefix}*.{ext}"):
                pt = Path(p)
                if pt.stat().st_mtime >= since_ts - 2.0:
                    cands.append((pt.stat().st_mtime, pt))
    if not cands:
        return None
    cands.sort(key=lambda x: x[0], reverse=True)
    return cands[0][1]


def save_as_png(src: Path, dst: Path):
    code = f"from PIL import Image; Image.open({str(src)!r}).convert('RGB').save({str(dst)!r})"
    subprocess.run([VENV_PY, "-c", code], check=True)


async def run_all():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    done = []
    failed = []
    for label, prefix, desc in JOBS:
        dst = OUT_DIR / f"{label}.png"
        if dst.is_file():
            log(f"[SKIP] {dst.name} already exists")
            done.append(str(dst))
            continue

        phase(f"Boss Concept: {label}")
        prompt = (
            f"Generate ONE single clean vertical 9:16 concept keyframe image (do not do extra refinement passes) saved with filename prefix `{prefix}`.\n"
            f"{desc}\n"
            "HARD RULES: STRICTLY ZERO text, zero Chinese characters, zero English letters, zero numbers, zero plaques, zero banners with words, no borders, no watermarks. "
            "Call finish with ONLY the exact saved image file path (or 'ERROR: ...' if capacity failed)."
        )

        saved_ok = False
        for attempt in range(1, 5):
            t0 = time.time()
            try:
                res = await agent(
                    prompt,
                    schema={"type": "string"},
                    role=f"{prefix} (try {attempt})",
                    type_name="image-generator",
                )
            except Exception as exc:
                res = f"EXCEPTION: {exc}"

            src = find_latest_generated(prefix, t0)
            if src is None and isinstance(res, str):
                cand = Path(res.strip().strip("`\"'"))
                if cand.is_file():
                    src = cand

            if src is not None and src.is_file():
                save_as_png(src, dst)
                log(f"[OK] {dst.name} <- {src.name}")
                done.append(str(dst))
                saved_ok = True
                break

            wait_s = 16 + attempt * 6
            log(f"[RETRY {attempt}/4] {label} failed ({str(res)[:120]}), backing off {wait_s}s...")
            await asyncio.sleep(wait_s)

        if not saved_ok:
            log(f"[FAILED] {label} after 4 attempts")
            failed.append(label)

    return {"done": done, "failed": failed}


result = await run_all()
print(result)
