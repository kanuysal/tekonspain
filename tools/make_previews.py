import pymupdf
from pathlib import Path
from PIL import Image, ImageDraw

out_dir = Path("extracted_data/previews")
out_dir.mkdir(parents=True, exist_ok=True)

doc = pymupdf.open("raw_assets/katalog_hq.pdf")

# Render key overview pages as crisp thumbnails for visual inspection
def save_grid(page_nums, fname, cols=3, dpi=90):
    imgs = []
    for pn in page_nums:
        pix = doc[pn - 1].get_pixmap(dpi=dpi)
        im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, 72, 24], fill=(10, 12, 16))
        draw.text((8, 6), f"P.{pn}", fill=(255, 255, 255))
        imgs.append(im)
    w = max(i.width for i in imgs)
    h = max(i.height for i in imgs)
    rows = (len(imgs) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w, rows * h), (220, 224, 230))
    for idx, im in enumerate(imgs):
        canvas.paste(im, ((idx % cols) * w, (idx // cols) * h))
    canvas.save(out_dir / fname, "JPEG", quality=82)
    print(f"Saved {out_dir / fname} ({canvas.size})")

save_grid([1, 2, 3, 7, 8, 9, 49, 121, 153, 165, 173, 181], "covers_grid.jpg", cols=4, dpi=70)
save_grid([10, 11, 12, 123, 126, 130, 131, 142, 155, 167, 168, 179], "products_grid.jpg", cols=4, dpi=70)
save_grid([213, 214, 215, 216, 217, 218, 219], "refs_grid.jpg", cols=4, dpi=70)

# Also check KATALOG TEKON.pdf info
k2 = Path("KATALOG TEKON.pdf")
if k2.exists():
    d2 = pymupdf.open(k2)
    print(f"KATALOG TEKON.pdf pages: {len(d2)}")
    for i in range(min(5, len(d2))):
        print(f"  K2 P.{i+1}: {' '.join(d2[i].get_text('text').split())[:120]}")
