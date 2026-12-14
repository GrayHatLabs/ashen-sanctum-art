"""Painted act cards for Ashen Sanctum: a loading painting per act, an ending painting per act, hero-select backdrops.

PixelLab Pro (`generate-image-v2`) at 688x384 (16:9, its largest), one job in flight at a time.
Stops below MIN_LEFT subscription generations, and never touches USD credits (stops on HTTP 402).

    python tools/paintings.py run [name ...]     # generate the missing ones (or the named ones, again)
    python tools/paintings.py list
    python tools/paintings.py sheet              # contact sheet -> generated/paintings/_sheet.png
"""
import json
import sys
import time
import urllib.error
import urllib.request
import base64
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pixellab as pl  # noqa: E402

OUT = pl.GEN / "paintings"
LOGF = pl.GEN / "paintings.log"
MIN_LEFT = 300
W, H = 688, 384

STYLE = ("dark gothic fantasy pixel art painting, Diablo 2 loading screen, wide landscape, dramatic lighting, "
         "gritty muted colours, detailed, no text, no border")

# (name, prompt). Short and feature-first: what matters leads.
PAINTINGS = [
    # Loading cards: each act's land.
    ("act1", "ruined gothic cathedral on a hill under falling grey ash, burned village of Hollowmere below, "
             "dead trees, ember glow on the horizon"),
    ("act2", "frozen mountain pass with a Norse village of longhouses by a frozen lake, Kaldholm, blizzard, "
             "glacier and a huge dragon skull in the ice"),
    ("act3", "misty haunted forest, gothic vampire castle on a crag above a gloomy town, Mournhold, "
             "pale moon, crooked gravestones"),
    ("act4", "vast clockwork city of brass gears and towers, giant clock face, steam and smoke, "
             "copper bridges, Mechanus, dusk"),
    ("act5", "stormy black sea at dusk, Brinehollow fishing village on stilts by a lighthouse, ruined towers of a "
             "drowned city rising from the waves, giant leviathan fin and tentacles, moonlight on water"),
    ("act6", "floating sky islands above clouds, airships moored at a windy anchorage, a huge burning black sun "
             "in the sky, golden light"),
    ("act7", "chaotic realm of floating islands from other worlds, twisting rifts of colour, a quiet stone "
             "monastery on a calm island, Stillhold, shapeless storm above"),
    # Endings: the aftermath of each act's boss.
    ("end1", "dead horned Ash King on a cracked throne, broken crown of horns, ash stops falling, "
             "dawn light through a ruined cathedral window"),
    ("end2", "slain frost wyrm dragon on a cracking glacier, meltwater rivers, villagers dancing on a thawing "
             "lake, morning sun"),
    ("end3", "vampire count crumbling to dust on castle steps, mist tearing apart, first sunrise over a "
             "gothic town, old man sitting on the steps"),
    ("end4", "giant clockwork heart stopped and silent, still brass gears, sunset through broken factory "
             "windows, servants laughing"),
    ("end5", "black sea draining, light falling through water onto a sunken city, a stair of light climbing "
             "into the clouds, divers watching"),
    ("end6", "a dead burning sun guttering out like a candle, ash drifting through clean air, a young small "
             "new sun rising behind clouds, sky anchorage"),
    ("end7", "calm still sky over floating islands, peaceful monks opening their eyes in a quiet monastery, "
             "colourful toads, the end of the journey"),
    # Hero select: a backdrop behind the cards.
    ("heroes", "a ring of nine empty stone pedestals in a ruined gothic sanctuary, braziers, falling ash, "
               "moonlight through a broken roof, dark and atmospheric"),
]


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOGF.open("a") as f:
        f.write(line + "\n")


def raw_call(method, path, body=None):
    """pixellab.call with retries on 429/5xx; stops on 402 (no USD spending)."""
    for attempt in range(8):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(pl.API + path, data=data, method=method)
        req.add_header("Authorization", "Bearer " + pl.api_key())
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.loads(r.read() or b"{}")
            if isinstance(out, dict) and (out.get("usage") or {}).get("type") == "generations":
                with pl.LOG.open("a") as f:
                    f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {path} {json.dumps(out['usage'])}\n")
            return out
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:400]
            if e.code == 402:
                log(f"HTTP 402 on {path}: stopping (no USD spending). {text}")
                sys.exit(2)
            if e.code == 429 or e.code >= 500:
                wait = min(300, 15 * 2 ** attempt)
                log(f"HTTP {e.code} on {path}, retry in {wait}s")
                time.sleep(wait)
                continue
            log(f"HTTP {e.code} on {path}: {text}")
            sys.exit(1)
        except (urllib.error.URLError, TimeoutError) as e:
            log(f"network error on {path}: {e}; retry")
            time.sleep(30)
    sys.exit(f"gave up on {path}")


def left():
    b = raw_call("GET", "/balance")
    return float(b["subscription"]["generations"]), b


def find_b64(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("base64"), str) and len(obj["base64"]) > 100:
            yield obj["base64"]
        for v in obj.values():
            yield from find_b64(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from find_b64(v)


def make(name, prompt):
    before, _ = left()
    if before < MIN_LEFT:
        log(f"only {before} generations left: stopping before {name}")
        sys.exit(3)
    body = {"description": f"{prompt}. {STYLE}", "image_size": {"width": W, "height": H}, "no_background": False}
    r = raw_call("POST", "/generate-image-v2", body)
    job = r.get("background_job_id") or r.get("id")
    log(f"requested {name} job={job}")
    t0 = time.time()
    while True:
        time.sleep(8)
        j = raw_call("GET", f"/background-jobs/{job}")
        if j.get("status") == "completed":
            break
        if j.get("status") == "failed":
            log(f"{name} failed: {json.dumps(j.get('last_response'))[:300]}")
            return False
        if time.time() - t0 > 1800:
            log(f"{name} timed out")
            return False
    imgs = list(find_b64(j.get("last_response")))
    if not imgs:
        log(f"{name}: no image in response {json.dumps(j)[:300]}")
        return False
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"{name}.png"
    if dest.exists():
        k = 2
        while (OUT / f"{name}_v{k}.png").exists():
            k += 1
        dest.rename(OUT / f"{name}_v{k}.png")
    dest.write_bytes(base64.b64decode(imgs[0]))
    cost = (j.get("usage") or {}).get("generations", "?")
    log(f"saved {name} ({cost} generations; {before:.0f} left before)")
    return True


def run(names):
    todo = [(n, p) for n, p in PAINTINGS if (n in names if names else not (OUT / f"{n}.png").exists())]
    for n, p in todo:
        make(n, p)
    log("paintings done")


def sheet():
    from PIL import Image
    files = [OUT / f"{n}.png" for n, _ in PAINTINGS if (OUT / f"{n}.png").exists()]
    cols = 3
    rows = (len(files) + cols - 1) // cols
    s = Image.new("RGB", (cols * 344, rows * 192), (20, 20, 24))
    for i, f in enumerate(files):
        s.paste(Image.open(f).convert("RGB").resize((344, 192)), ((i % cols) * 344, (i // cols) * 192))
    s.save(OUT / "_sheet.png")
    print(OUT / "_sheet.png", s.size)


def cover():
    """The PortMaster cover (640x480): the Act I painting with the title logo over a dark veil."""
    import numpy as np
    from PIL import Image
    bg = Image.open(OUT / "act1.png").convert("RGBA")
    k = 480 / bg.height
    bg = bg.resize((round(bg.width * k), 480), Image.NEAREST)
    x = (bg.width - 640) // 2 + 20
    bg = bg.crop((x, 0, x + 640, 480))
    logo = Image.open(pl.GEN / "title" / "title_logo.png").convert("RGBA")
    logo = logo.resize((440, round(logo.height * 440 / logo.width)), Image.LANCZOS)
    veil = np.zeros((480, 640, 4), np.uint8)
    veil[:240, :, 3] = (150 * (1 - np.arange(240) / 240))[:, None].astype(np.uint8)
    bg.alpha_composite(Image.fromarray(veil))
    bg.alpha_composite(logo, ((640 - logo.width) // 2, 18))
    bg.convert("RGB").save(OUT / "cover.png")
    print(OUT / "cover.png")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "run":
        run(sys.argv[2:])
    elif cmd == "sheet":
        sheet()
    elif cmd == "cover":
        cover()
    else:
        for n, p in PAINTINGS:
            print(n, "done" if (OUT / f"{n}.png").exists() else "-", p[:70])
