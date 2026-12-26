import json
import re
import pymupdf
from pathlib import Path

doc = pymupdf.open("raw_assets/katalog_hq.pdf")
cat_path = Path("src/data/catalog.json")
cats_path = Path("src/data/categories.json")
cat = json.loads(cat_path.read_text(encoding="utf-8"))
cats = json.loads(cats_path.read_text(encoding="utf-8"))

# Map every category to the gorgeous new midnight steel-blue visuals in public/img/
CAT_IMG_MAP = {
    "headed-thermocouples": "/img/thermocouple-types.png",
    "portable-thermocouples": "/img/thermocouple-types.png",
    "threaded-thermocouples": "/img/thermocouple-types.png",
    "socket-m12-thermocouples": "/img/thermocouple-types.png",
    "headed-rtd-pt100": "/img/resistance-thermometer.png",
    "portable-rtd-pt100": "/img/resistance-thermometer.png",
    "threaded-rtd-pt100": "/img/resistance-thermometer.png",
    "socket-m12-rtd-pt100": "/img/resistance-thermometer.png",
    "head-transmitters": "/img/temperature-transmitter.png",
    "rail-converters": "/img/temperature-transmitter.png",
    "communication-adapters": "/img/serial-adapter.png",
    "humidity-temperature-transmitters": "/img/humidity-sensor.png",
    "pid-temperature-controllers": "/img/pid-controller.png",
    "motorized-level-sensors": "/img/level-transmitter.png",
    "pressure-transmitters": "/img/level-transmitter.png",
    "thermowells": "/img/comp-cable.png",
    "ceramic-terminal-blocks": "/img/comp-cable.png",
    "industrial-sockets": "/img/serial-adapter.png",
    "surface-temperature-sensors": "/img/resistance-thermometer.png",
    "handheld-thermometers": "/img/advanced-process-controller.png",
    "custom-engineered-sensors": "/img/advanced-step-controller.png",
}

for c in cats:
    slug = c["slug"]
    if slug in CAT_IMG_MAP:
        c["heroImage"] = CAT_IMG_MAP[slug]
        c["studioVisual"] = CAT_IMG_MAP[slug]

cats_path.write_text(json.dumps(cats, ensure_ascii=False, indent=2), encoding="utf-8")

# Electronic/device categories whose PDF diagrams contain Turkish labels/annotations
TR_DIAGRAM_CATS = {
    "head-transmitters",
    "rail-converters",
    "communication-adapters",
    "humidity-temperature-transmitters",
    "pid-temperature-controllers",
    "motorized-level-sensors",
    "handheld-thermometers",
    "surface-temperature-sensors",
}

# Turkish words commonly embedded on PDF sensor pages
TR_WORDS_RE = re.compile(
    r"(ş|ğ|ı|İ|Ç|Ö|Ü|standart|rekor|kafa|flanş|üretilmektedir|belirtilmelidir|kullanıl|sıcaklık|ölçüm|bağlantı|besleme|gerilim|doğruluk|özellik|modeli|termokupl|rezistans|sensör|çıkış|giriş|kılıf|koruyucu|kablo|ortam|şeması|genel|bilgi|torsiyon|yayı|güçlü|zayıf|açıklama|modül)",
    re.I,
)

draw_dir = Path("public/catalog/drawings")
clean_sensor_draws = 0
tr_only_draws = 0

# Group catalog by page for clean vector-only mechanical drawing re-cropping
by_page = {}
for it in cat:
    by_page.setdefault(it["sourcePage"], []).append(it)

for pn, items in sorted(by_page.items()):
    page = doc[pn - 1]
    p_rect = page.rect
    blocks = [b for b in page.get_text("blocks") if b[6] == 0]
    n = len(items)

    # Sort items by Y coordinate
    code_pos = []
    for it in items:
        cy = None
        cu = it["code"].upper()
        for b in blocks:
            bt = b[4].strip()
            if cu in bt.upper() and b[1] > 75 and (bt.upper().startswith(cu) or len(bt) < 35):
                cy = (b[1] + b[3]) / 2.0
                break
        code_pos.append((it, cy))
    code_pos.sort(key=lambda x: x[1] if x[1] is not None else 9999)

    for idx, (it, cy) in enumerate(code_pos):
        cat_slug = it["category"]
        # Assign matching studio visual from public/img/
        it["studioVisual"] = CAT_IMG_MAP.get(cat_slug, "/img/biz-kimiz.png")

        if cat_slug in TR_DIAGRAM_CATS or cat_slug == "custom-engineered-sensors":
            # Electronic / custom PDF diagrams almost always carry Turkish labels -> gate strictly to lang === 'tr'
            it["hasTurkishTextInDrawing"] = True
            tr_only_draws += 1
            continue

        # For mechanical sensor dimensional drawings (TT / TR / TTW / Pressure):
        # Crop strictly around the vector line-art area and REDACT (whiteout) all Turkish prose text blocks!
        if cat_slug == "pressure-transmitters":
            # P.168 right-side dimensional drawings are completely language-neutral (48, Ø27, R 1/4", 115, 10, 8,5, 20, 12)
            it["hasTurkishTextInDrawing"] = False
            clean_sensor_draws += 1
            continue

        top_b = 92 if idx == 0 else ((code_pos[idx - 1][1] or 160) + (cy or 320)) / 2.0 - 20
        bot_b = (p_rect.height - 50) if idx == n - 1 else ((cy or 320) + (code_pos[idx + 1][1] or 600)) / 2.0 - 6
        y0 = max(86, min(top_b, (cy or 220) - 92))
        y1 = min(p_rect.height - 46, max(bot_b, (cy or 220) + 90))
        clip = pymupdf.Rect(20, y0, p_rect.width - 20, y1)

        # Render to a temporary single-page copy or redact ONLY on a cloned clip via Pillow!
        pix = page.get_pixmap(dpi=220, clip=clip)
        from PIL import Image, ImageDraw
        im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        draw = ImageDraw.Draw(im)
        scale_x = pix.width / clip.width
        scale_y = pix.height / clip.height

        # White-out ONLY Turkish descriptive text blocks & model headings, preserving universal symbols (L, L1, L2, D, R, Ø, 64, 68, 90°)
        redacted_any = False
        for b in blocks:
            bx0, by0, bx1, by1, btxt = b[0], b[1], b[2], b[3], b[4].strip()
            if by1 < clip.y0 or by0 > clip.y1 or bx1 < clip.x0 or bx0 > clip.x1:
                continue
            # Keep short dimension tokens (L, L1, L2, D, R, Ø12, 64, 68, 120, 145, M12x1.5, 90°)
            is_dim_token = len(btxt) <= 10 and re.match(r"^[LRDØøMG\d\s.,×x/\"'°+-]+$", btxt)
            if is_dim_token:
                continue
            if len(btxt) >= 12 or TR_WORDS_RE.search(btxt) or btxt.upper().startswith(("TT", "TR", "0850", "TEKON")):
                rx0 = max(0, int((bx0 - clip.x0) * scale_x) - 4)
                ry0 = max(0, int((by0 - clip.y0) * scale_y) - 4)
                rx1 = min(im.width, int((bx1 - clip.x0) * scale_x) + 4)
                ry1 = min(im.height, int((by1 - clip.y0) * scale_y) + 4)
                draw.rectangle([rx0, ry0, rx1, ry1], fill=(255, 255, 255))
                redacted_any = True

        # Save clean universal dimensional drawing (for EN/DE/ES/FR/IT AND PDFs!)
        clean_name = f"draw_clean_{it['id']}.png"
        im.save(draw_dir / clean_name, "PNG", optimize=True)
        it["drawingClean"] = f"/catalog/drawings/{clean_name}"
        it["hasTurkishTextInDrawing"] = False
        clean_sensor_draws += 1

cat_path.write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"DONE! Clean language-neutral drawings: {clean_sensor_draws} | TR-only diagrams gated: {tr_only_draws}")
