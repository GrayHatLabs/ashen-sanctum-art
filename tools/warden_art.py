"""Art for the Storm Warden (ninth playable class: a longbow ranger with storm arrows and a hawk).

    python tools/warden_art.py sprite     8-direction in-game character (generated/warden_hero)
    python tools/warden_art.py anims      walk / attack / sky / cast / trap / hit / death (5 directions each)
    python tools/warden_art.py review     contact sheet: generated/warden_review.png

The portrait comes from OpenAI: python tools/oai_portraits.py gen warden 3.

Lessons from the other heroes (memory: class-queue):
- PixelLab animates from the standing pose, so every animation keeps the bow held as it is standing
  (low in her left hand). Asking for it raised makes it lift over the first frames and snap back on loops.
- Keep prompts short and feature-first; the endings of long prompts get lost.
- Small realistic heads, never chibi.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen  # noqa: E402
import act2_art  # noqa: E402

NAME = "warden_hero"
HEADS = "small head, realistic adult body proportions, long legs"
SPRITE = (
    "ranger woman archer, storm-grey hood, long moss-green cloak, dark leather jerkin over chainmail, copper bracers, "
    "quiver of arrows on her back, a tall black longbow held low in her left hand, long dark braid, tall leather boots"
)

BOW = "the longbow held low in her left hand exactly as in her standing pose"
ANIMS = [
    (NAME, f"walking forward with clear long strides, legs stepping one after the other, {BOW}, cloak swaying", 6),
    (NAME, "raising the longbow, drawing the bowstring back to her cheek and loosing an arrow straight ahead", 6),
    (NAME, "aiming the longbow high up into the sky and loosing an arrow upward", 6),
    (NAME, f"raising her free right hand to the sky to call down lightning, {BOW}", 6),
    (NAME, f"crouching down and pressing a small trap onto the ground with her right hand, {BOW}", 6),
    (NAME, f"flinching backward from a hit, staggering one step, {BOW}", 6),
    (NAME, "falling down dead, collapsing to her knees and then onto the ground, the bow dropping", 6),
]


def sprite():
    if not (gen.GEN / NAME / "rotation_urls_south.png").exists():
        if gen.state(NAME).get("character_id"):
            act2_art.safe(gen.fetch, NAME)
        else:
            act2_art.safe(gen.character, NAME, f"{SPRITE}, {HEADS}", 56, "realistic_female", "")
    print("sprite done", flush=True)


def run_pairs(name, action, frames):
    """Like world_art.run_anim, but at most two directions (two jobs) in flight: five sessions share the
    account's concurrent job slots (2026-12-13)."""
    import time
    import world_art
    for _ in range(8):
        have, group = world_art.anim_dirs(name, action)
        missing = [d for d in world_art.DIRS5 if d not in have]
        if not missing:
            gen.fetch(name)
            print("done", name, action, flush=True)
            return
        pair = missing[:2]
        body = {"character_id": gen.state(name)["character_id"], "action_description": action, "animation_name": action,
                "mode": "v3", "frame_count": int(frames), "keep_first_frame": False, "directions": pair, "isometric": True}
        if group:
            body["animation_group_id"] = group
        r = gen.call("POST", "/animate-character", body)
        gen.log_charge(f"{name} request {action} {pair}", r.get("usage"))
        print("requested", action[:40], pair, flush=True)
        for jid in r.get("background_job_ids") or []:
            try:
                gen.wait(jid, f"{name} animate")
            except RuntimeError as e:
                print("job", jid, e, flush=True)
        time.sleep(3)
    print("GAVE UP", action, flush=True)


def anims():
    only = sys.argv[2:]  # optional indices
    for i, (name, action, frames) in enumerate(ANIMS):
        if only and str(i) not in only:
            continue
        act2_art.safe(run_pairs, name, action, frames)
    print("warden anims done", flush=True)


# Skill effects (bitforge singles; the game draws arrows and lightning in code).
EFFECTS = [
    # (name, description, w, h, top-down?)
    ("warden_hawk", "a brown storm hawk flying seen from directly above, wings spread wide, tail fanned, small "
                    "lightning sparks on the wing tips", 32, 32),
    ("warden_hawk2", "a brown storm hawk flying seen from directly above, wings swept down and back mid flap, tail "
                     "fanned", 32, 32),
    ("warden_trap", "a small round iron spring trap on the ground with copper wire coils and a glowing violet storm "
                    "crystal in the middle", 24, 24),
    ("warden_cloud", "a small dark storm cloud with violet lightning flickering inside, seen from above", 48, 32),
]


def extras():
    for name, desc, w, h in EFFECTS:
        if not (gen.GEN / name / "image.png").exists():
            act2_art.safe(gen.prop, name, desc, w, h, "text, character, person, background, floor tiles, ground, platform")
    bg = gen.d_of("portrait_bg") / "warden.png"
    if not bg.exists():
        body = {
            "description": "a wind-lashed moor at night under a black storm sky, violet lightning forking down, a ruined "
                           "stone watchtower on a crag, wet heather and standing stones, rain slanting, background scenery "
                           f"only, no people, portrait orientation, {gen.STYLE}",
            "image_size": {"width": 140, "height": 200},
            "no_background": False,
            "outline": "single color black outline",
            "shading": "medium shading",
            "detail": "highly detailed",
            "view": "side",
            "negative_description": "people, person, character, figure, woman, text, watermark",
        }
        r = act2_art.safe(gen.call, "POST", "/create-image-bitforge", body)
        if r:
            gen.log_charge("portrait bg warden", r.get("usage"))
            gen.save_b64(r["image"], bg)
    print("extras done", flush=True)


def review():
    d = gen.GEN / NAME
    ps = [d / f"rotation_urls_{k}.png" for k in ["south", "south-east", "east", "north-east", "north",
                                                   "north-west", "west", "south-west"]]
    gen.review(gen.GEN / "warden_review.png", *[p for p in ps if p.exists()])


if __name__ == "__main__":
    {"sprite": sprite, "anims": anims, "review": review, "extras": extras}[sys.argv[1]]()
