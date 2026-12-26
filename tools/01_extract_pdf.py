import fitz  # PyMuPDF
import json
from pathlib import Path

PDF_PATH = Path("raw_assets/katalog_hq.pdf")
OUT_DIR = Path("extracted_data")
IMG_DIR = OUT_DIR / "images"
RENDER_DIR = OUT_DIR / "page_renders"

IMG_DIR.mkdir(parents=True, exist_ok=True)
RENDER_DIR.mkdir(parents=True, exist_ok=True)

def extract_catalog():
    if not PDF_PATH.exists():
        print(f"HATA: {PDF_PATH} bulunamadi! PDF'i raw_assets/katalog_hq.pdf olarak kaydedin.")
        return

    doc = fitz.open(PDF_PATH)
    catalog_pages = []
    seen_xrefs = {}

    print(f"Toplam {len(doc)} sayfa isleniyor...")

    for page_idx in range(len(doc)):
        page_num = page_idx + 1
        page = doc[page_idx]
        rect = page.rect

        # 1. Vektorel teknik cizimleri ve referans logolarini kayipsiz kesebilmek icin 250 DPI tam sayfa
        pix = page.get_pixmap(dpi=250)
        render_name = f"page_{page_num:03d}.png"
        pix.save(RENDER_DIR / render_name)

        # 2. Metin bloklari (koordinatli)
        blocks = page.get_text("blocks")
        blocks.sort(key=lambda b: (round(b[1] / 10), round(b[0] / 10)))
        clean_blocks = []
        for b in blocks:
            txt = b[4].strip()
            if txt and b[6] == 0:
                clean_blocks.append({
                    "bbox": [round(b[0], 1), round(b[1], 1), round(b[2], 1), round(b[3], 1)],
                    "text": txt
                })

        # 3. Gomulu ham urun fotograflari
        page_images = []
        for img_idx, img_info in enumerate(page.get_images(full=True)):
            xref = img_info[0]
            base_w, base_h = img_info[2], img_info[3]

            if base_w < 90 and base_h < 90:
                continue

            rects = page.get_image_rects(xref)
            bbox = [round(rects[0].x0, 1), round(rects[0].y0, 1), round(rects[0].x1, 1), round(rects[0].y1, 1)] if rects else None

            if xref in seen_xrefs:
                img_filename = seen_xrefs[xref]
            else:
                try:
                    pix_img = fitz.Pixmap(doc, xref)
                    if pix_img.n - pix_img.alpha > 3:
                        pix_img = fitz.Pixmap(fitz.csRGB, pix_img)
                    img_filename = f"p{page_num:03d}_img{img_idx + 1:02d}_{xref}.png"
                    pix_img.save(IMG_DIR / img_filename)
                    seen_xrefs[xref] = img_filename
                except Exception as e:
                    print(f"Sayfa {page_num} xref {xref} atlandi: {e}")
                    continue

            page_images.append({
                "file": img_filename,
                "width": base_w,
                "height": base_h,
                "bbox": bbox
            })

        catalog_pages.append({
            "page": page_num,
            "page_size": [round(rect.width, 1), round(rect.height, 1)],
            "render": render_name,
            "full_text": page.get_text("text").strip(),
            "blocks": clean_blocks,
            "images": page_images
        })

        if page_num % 20 == 0 or page_num == len(doc):
            print(f"  -> {page_num}/{len(doc)} tamamlandi.")

    out_json = OUT_DIR / "pages_raw.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(catalog_pages, f, ensure_ascii=False, indent=2)

    print(f"\nHAZIR! {len(seen_xrefs)} tekil urun gorseli ve {len(doc)} yuksek cozunurluklu sayfa cikarildi.")

if __name__ == "__main__":
    extract_catalog()