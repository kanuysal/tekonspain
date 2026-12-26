import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# 1. Verify Turkish glyph rendering in TTFs via PyMuPDF Font (supports glyph inspection without fontTools!)
import pymupdf
chars = "İıŞşĞğÜüÖöÇçäößñéè°±Ωµ×–—·"
print("=== FONT GLYPH CHECK ===")
for p in sorted(Path("public/fonts").glob("*.ttf")):
    f = pymupdf.Font(fontfile=str(p))
    missing = [c for c in chars if not f.has_glyph(ord(c))]
    print(f"{p.name}: missing={missing}")

# 2. Verify key products images, drawings & specsTable
cat = json.loads(Path("src/data/catalog.json").read_text(encoding="utf-8"))
by_code = {c["code"]: c for c in cat}
print("\n=== SAMPLE PRODUCTS CHECK ===")
for code in ["TT81", "TT82", "TT83", "TT06", "LT05", "UT17", "HT13", "EC144", "TMS", "PT-PZ", "PT-FD", "LYK6802-II"]:
    it = by_code.get(code)
    if not it:
        print(f"MISSING: {code}")
        continue
    print(f"{code} (p.{it['sourcePage']}): img={it['images']} | draw={it.get('drawing')} | specsTable={len(it.get('specsTable',[]))} rows")

# 3. Render a verification sheet of transparent product PNGs on BOTH dark (#0A0C10) & light (#F4F6F9) + drawings
def make_qa_sheet():
    codes = ["TT82", "TT06", "LT05", "EC144", "TMS", "PT-PZ"]
    W, H = 1400, 900
    sheet = Image.new("RGB", (W, H), (244, 246, 249))
    draw = ImageDraw.Draw(sheet)
    for idx, code in enumerate(codes):
        it = by_code.get(code)
        if not it:
            continue
        col = idx % 3
        row = idx // 3
        x0, y0 = col * 466 + 10, row * 440 + 10
        draw.rectangle([x0, y0, x0 + 446, y0 + 420], fill=(255, 255, 255), outline=(200, 208, 220))
        draw.text((x0 + 12, y0 + 8), f"{code} ({len(it.get('specsTable',[]))} specs)", fill=(10, 12, 16))
        if it["images"]:
            ip = Path("public") / it["images"][0].lstrip("/")
            if ip.exists():
                im = Image.open(ip).convert("RGBA")
                im.thumbnail((195, 195))
                bg = Image.new("RGB", (200, 200), (244, 246, 249))
                bg.paste(im, ((200 - im.width) // 2, (200 - im.height) // 2), im.split()[3])
                sheet.paste(bg, (x0 + 12, y0 + 34))
        if it.get("drawing"):
            dp = Path("public") / it["drawing"].lstrip("/")
            if dp.exists():
                dm = Image.open(dp).convert("RGB")
                dm.thumbnail((420, 175))
                sheet.paste(dm, (x0 + 12, y0 + 240))
    sheet.save("extracted_data/previews/qa_products.jpg", "JPEG", quality=85)

    # Dark marquee sheet of defense + ceramics logos
    refs = json.loads(Path("src/data/references.json").read_text(encoding="utf-8"))
    pick = [r for r in refs if "defense" in r["sectors"] or "ceramics" in r["sectors"]][:20]
    rsheet = Image.new("RGB", (1400, 460), (10, 12, 16))
    for i, r in enumerate(pick):
        rp = Path("public") / r["cleanFile"].lstrip("/")
        if rp.exists():
            lm = Image.open(rp).convert("RGBA")
            lm.thumbnail((240, 80))
            cx = (i % 5) * 280 + 20 + (240 - lm.width) // 2
            cy = (i // 5) * 110 + 15 + (80 - lm.height) // 2
            rsheet.paste(lm, (cx, cy), lm.split()[3])
    rsheet.save("extracted_data/previews/qa_refs_dark.jpg", "JPEG", quality=85)

make_qa_sheet()
print("\nSaved qa_products.jpg and qa_refs_dark.jpg")
