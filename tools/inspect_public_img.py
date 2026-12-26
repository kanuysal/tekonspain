from pathlib import Path
from PIL import Image, ImageDraw

img_dir = Path("public/img")
files = sorted([p for p in img_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and p.name != "grain.png"])
print(f"Found {len(files)} visual files in public/img/:")
for f in files:
    im = Image.open(f)
    print(f"  {f.name}: {im.size} ({im.mode}) {f.stat().st_size//1024}KB")

if files:
    cols = 3
    rows = (len(files) + cols - 1) // cols
    tw, th = 480, 320
    sheet = Image.new("RGB", (cols * tw, rows * (th + 28)), (7, 17, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, f in enumerate(files):
        im = Image.open(f).convert("RGB")
        im.thumbnail((tw - 16, th - 16))
        x = (idx % cols) * tw
        y = (idx // cols) * (th + 28)
        sheet.paste(im, (x + (tw - im.width) // 2, y + 8))
        draw.text((x + 10, y + th), f.name, fill=(147, 197, 253))
    out = Path("extracted_data/previews/public_img_sheet.jpg")
    sheet.save(out, "JPEG", quality=85)
    print(f"Saved {out}")
