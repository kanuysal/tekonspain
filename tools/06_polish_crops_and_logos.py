import json
import pymupdf
from pathlib import Path
from PIL import Image

doc = pymupdf.open("raw_assets/katalog_hq.pdf")

# 1. Remove any overly-solid blob reference logos (e.g. solid circle MKE where inner detail was lost)
refs_path = Path("src/data/references.json")
refs = json.loads(refs_path.read_text(encoding="utf-8"))
good_refs = []
removed = []
for r in refs:
    fp = Path("public") / r["cleanFile"].lstrip("/")
    if not fp.exists():
        continue
    im = Image.open(fp).convert("RGBA")
    data = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
    opaque = sum(1 for _, _, _, a in data if a > 120)
    ratio = opaque / max(1, len(data))
    aspect = im.width / max(1, im.height)
    # A solid white circle/square blob has >68% fill ratio and nearly 1:1 aspect ratio
    if ratio > 0.68 and 0.75 <= aspect <= 1.35:
        removed.append((fp.name, round(ratio, 2), im.size))
        continue
    good_refs.append(r)

print(f"Filtered {len(removed)} overly-solid blob logos: {removed}")
refs_path.write_text(json.dumps(good_refs, ensure_ascii=False, indent=2), encoding="utf-8")

# 2. Tighten exact vector drawing crops for TT06, LT05, EC144, TMS, PT-PZ, PT-FD
exact_crops = {
    "draw_tekon-tt06.png": (126, pymupdf.Rect(28, 635, 315, 795)),
    "draw_tekon-lt05.png": (123, pymupdf.Rect(310, 395, 575, 690)),
    "draw_tekon-ec144.png": (155, pymupdf.Rect(270, 560, 575, 790)),
    "draw_tekon-tms.png": (167, pymupdf.Rect(24, 520, 295, 760)),
    "draw_tekon-pt-pz.png": (168, pymupdf.Rect(305, 315, 575, 452)),
    "draw_tekon-pt-fd.png": (168, pymupdf.Rect(305, 632, 575, 772)),
    "draw_tekon-tt82.png": (10, pymupdf.Rect(28, 560, 565, 740)),
}
for fname, (pn, rect) in exact_crops.items():
    p = doc[pn - 1]
    pix = p.get_pixmap(dpi=240, clip=rect)
    pix.save(Path("public/catalog/drawings") / fname)
    print(f"Polished crop: {fname} (P.{pn})")

# 3. Rebuild clean QA preview of TT06, TMS, PT-PZ drawings & check P.216 defense logos
by_code = {c["code"]: c for c in json.loads(Path("src/data/catalog.json").read_text(encoding="utf-8"))}
sheet = Image.new("RGB", (1400, 380), (244, 246, 249))
for idx, code in enumerate(["TT06", "TMS", "PT-PZ", "PT-FD", "EC144"]):
    dp = Path("public/catalog/drawings") / f"draw_{by_code[code]['id']}.png"
    if dp.exists():
        dm = Image.open(dp).convert("RGB")
        dm.thumbnail((265, 340))
        sheet.paste(dm, (idx * 278 + 10, 20))
sheet.save("extracted_data/previews/qa_polished_draws.jpg", "JPEG", quality=88)
print("Saved qa_polished_draws.jpg")
