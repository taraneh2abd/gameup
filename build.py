"""Generate voice (edge-tts), artwork (pollinations) and QR codes from games.json.
Skips files that already exist. Run: python3 build.py
"""
import asyncio, json, os, time, urllib.parse, urllib.request
import edge_tts, qrcode
from PIL import Image, ImageDraw, ImageFont

BASE = "https://taraneh2abd.github.io/gameup/"
GAMES = json.load(open("games.json", encoding="utf-8"))
for d in ("audio", "img", "qr"):
    os.makedirs(d, exist_ok=True)


async def tts(text, voice, path):
    if not os.path.exists(path):
        await edge_tts.Communicate(text, voice, rate="+4%").save(path)


async def audio():
    for g in GAMES:
        jobs = [(s["x"], f"audio/{g['id']}-{i}.mp3") for i, s in enumerate(g["sections"])]
        jobs += [(f["a"], f"audio/{g['id']}-q{i}.mp3") for i, f in enumerate(g["faq"])]
        await asyncio.gather(*(tts(t, g["voice"], p) for t, p in jobs))
        print("audio", g["id"])


def image(prompt, path, w, h, seed):
    if os.path.exists(path):
        return
    url = (f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"
           f"?width={w}&height={h}&seed={seed}&nologo=true")
    for attempt in range(6):  # ponytail: naive retry, free API is flaky
        try:
            data = urllib.request.urlopen(url, timeout=180).read()
            if data[:2] == b"\xff\xd8":
                im = Image.open(__import__("io").BytesIO(data)).convert("RGB")
                im.crop((0, 0, im.width, int(im.height * 0.94))).save(path, "JPEG", quality=82)  # drop watermark strip
                print("img", path)
                return
        except Exception as e:
            print("retry", path, e)
        time.sleep(8 * (attempt + 1))
    raise SystemExit(f"image failed: {path}")


def images():
    image("cozy futuristic board game cafe lounge at night, neon purple and cyan lights, shelves full of board games, dice and cards on wooden tables, cinematic, ultra detailed",
          "img/lounge.jpg", 1280, 1280, 11)
    for i, g in enumerate(GAMES):
        image(g["img"] + ", no text, no logo", f"img/{g['id']}.jpg", 832, 1216, 100 + i)
        image(g["avatar"] + ", no text", f"img/{g['id']}-gm.jpg", 512, 512, 200 + i)


def qrs():
    font = ImageFont.load_default(size=36)
    tiles = []
    for g in GAMES:
        q = qrcode.QRCode(border=2, box_size=12, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(f"{BASE}?g={g['id']}")
        img = q.make_image(fill_color="#111", back_color="white").convert("RGB")
        img.save(f"qr/{g['id']}.png")
        tile = Image.new("RGB", (img.width, img.height + 60), "white")
        tile.paste(img, (0, 0))
        ImageDraw.Draw(tile).text((tile.width // 2, img.height + 25), g["en"], fill=g["c1"], font=font, anchor="mm")
        tiles.append(tile)
    tw, th = tiles[0].size
    sheet = Image.new("RGB", (tw * 5, th * 2), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t.resize((tw, th)), ((i % 5) * tw, (i // 5) * th))
    sheet.save("qr/all.png")


if __name__ == "__main__":
    qrs()
    asyncio.run(audio())
    images()
    for g in GAMES:  # self-check: every asset the page references exists
        need = [f"img/{g['id']}.jpg", f"img/{g['id']}-gm.jpg", f"qr/{g['id']}.png"]
        need += [f"audio/{g['id']}-{i}.mp3" for i in range(len(g["sections"]))]
        need += [f"audio/{g['id']}-q{i}.mp3" for i in range(len(g["faq"]))]
        missing = [p for p in need if not os.path.exists(p)]
        assert not missing, missing
    print("all assets ok")
