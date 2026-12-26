import fitz  # PyMuPDF
import json
from PIL import Image, ImageOps
import io
from pathlib import Path

PDF_PATH = Path("raw_assets/katalog_hq.pdf")
RAW_PAGES = Path("extracted_data/pages_raw.json")
CATALOG_JSON = Path("src/data/catalog.json")

PUBLIC_PROD = Path("public/catalog/products")
PUBLIC_SLICES = Path("public/catalog/slices")
PUBLIC_REFS = Path("public/catalog/references_clean")

PUBLIC_PROD.mkdir(parents=True, exist_ok=True)
PUBLIC_SLICES.mkdir(parents=True, exist_ok=True)
PUBLIC_REFS.mkdir(parents=True, exist_ok=True)

def extract_transparent_png(doc, xref: int) -> Image.Image | None:
    """PDF icindeki SMask (seffaflik maskesi) olan gorselleri siyah kutu olmadan gercek seffaf PNG yapar."""
    try:
        img_dict = doc.extract_image(xref)
        if not img_dict:
            return None
        base_img = Image.open(io.BytesIO(img_dict["image"]))
        if base_img.mode == "CMYK":
            base_img = base_img.convert("RGB")

        smask_xref = img_dict.get("smask", 0)
        if smask_xref > 0:
            mask_dict = doc.extract_image(smask_xref)
            if mask_dict:
                mask_img = Image.open(io.BytesIO(mask_dict["image"])).convert("L")
                if mask_img.size != base_img.size:
                    mask_img = mask_img.resize(base_img.size, Image.Resampling.LANCZOS)
                base_img = base_img.convert("RGBA")
                base_img.putalpha(mask_img)
                return base_img

        return base_img.convert("RGBA")
    except Exception:
        return None

def make_white_bg_clean(pil_img: Image.Image) -> Image.Image:
    """Seffaf gorseli temiz beyaz veya koyu kartlara uyumlu trimlenmis RGBA yapar."""
    if pil_img.mode != "RGBA":
        pil_img = pil_img.convert("RGBA")
    # Bos seffaf kenarlari kirp
    bbox = pil_img.getbbox()
    if bbox:
        pil_img = pil_img.crop(bbox)
    return pil_img

def convert_logo_to_silver_transparent(src_path: Path, dst_path: Path):
    """Referans logolarinin beyaz arka planini siler ve siyah marquee ustunde parlayan gumus/beyaz monokrom yapar."""
    try:
        im = Image.open(src_path).convert("RGBA")
        datas = im.getdata()
        new_data = []
        for r, g, b, a in datas:
            if a < 25 or (r > 235 and g > 235 and b > 235):
                # Beyaz arka plani tamamen seffaf yap
                new_data.append((255, 255, 255, 0))
            else:
                # Koyu pikselleri parlak gumus-beyaza cevir (SVG etkisi)
                lum = int(0.299 * r + 0.587 * g + 0.114 * b)
                alpha = max(140, min(255, 255 - int(lum * 0.5)))
                new_data.append((235, 237, 240, alpha))
        im.putdata(new_data)
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        im.save(dst_path, "PNG")
        return True
    except Exception:
        return False

def main():
    doc = fitz.open(PDF_PATH)
    pages_raw = {p["page"]: p for p in json.loads(RAW_PAGES.read_text(encoding="utf-8"))}
    catalog = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))

    print("1/3 -> Siyah kutulu urun PNG'leri SMask ile seffaf hale getiriliyor ve teknik cizim kesitleri aliniyor...")

    # Sayfa bazli urunleri grupla ki her urunun kendi dikey bolgesini (fotograf + vektorel teknik cizim) hatasiz keselim
    by_page = {}
    for item in catalog:
        by_page.setdefault(item["sourcePage"], []).append(item)

    for page_num, items in by_page.items():
        page = doc[page_num - 1]
        p_rect = page.rect
        raw_p = pages_raw.get(page_num, {})
        blocks = raw_p.get("blocks", [])

        # Sayfadaki tum gomulu gorselleri SMask ile temizle
        clean_page_imgs = []
        for img_idx, img_info in enumerate(page.get_images(full=True)):
            xref = img_info[0]
            w, h = img_info[2], img_info[3]
            if w < 90 and h < 90:
                continue
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            r0 = rects[0]
            # Tam sayfa dekoratif arka planlari veya kucuk ust logolari ele
            if r0.width > p_rect.width * 0.92 and r0.height > p_rect.height * 0.85:
                continue
            if r0.y1 < 75 or r0.y0 > p_rect.height - 55:
                continue

            pil_im = extract_transparent_png(doc, xref)
            if pil_im:
                pil_im = make_white_bg_clean(pil_im)
                fname = f"clean_p{page_num:03d}_{xref}.png"
                pil_im.save(PUBLIC_PROD / fname, "PNG")
                clean_page_imgs.append({
                    "url": f"/catalog/products/{fname}",
                    "y_center": (r0.y0 + r0.y1) / 2.0,
                    "rect": r0
                })

        # Her urun icin sayfadaki Y araligini bul ve Vektorel Teknik Cizim + Foto seridini 250 DPI kes
        code_positions = []
        for it in items:
            code_y = None
            for b in blocks:
                if it["code"] in b["text"]:
                    code_y = (b["bbox"][1] + b["bbox"][3]) / 2.0
                    break
            code_positions.append((it, code_y))

        # Y sirasina diz
        code_positions.sort(key=lambda x: x[1] if x[1] is not None else 9999)

        n = len(code_positions)
        for idx, (it, cy) in enumerate(code_positions):
            # Tam sayfa cihaz ise (EC144, LT05, UT17, HT13 vb.) tum orta alani teknik sema olarak kes
            if n == 1:
                y0, y1 = 85, p_rect.height - 50
            else:
                # Ust ve alt siniri komsu urunlerin ortasindan bol
                top_bound = 82 if idx == 0 else ((code_positions[idx - 1][1] or 150) + (cy or 300)) / 2.0 - 25
                bot_bound = (p_rect.height - 48) if idx == n - 1 else ((cy or 300) + (code_positions[idx + 1][1] or 600)) / 2.0 - 15
                y0 = max(78, min(top_bound, (cy or 200) - 95))
                y1 = min(p_rect.height - 45, max(bot_bound, (cy or 200) + 65))

            clip_rect = fitz.Rect(24, y0, p_rect.width - 24, y1)
            pix_slice = page.get_pixmap(dpi=240, clip=clip_rect)
            slice_name = f"slice_{it['id']}.png"
            pix_slice.save(PUBLIC_SLICES / slice_name)
            it["technicalSlice"] = f"/catalog/slices/{slice_name}"

            # En yakin temiz seffaf urun fotografini ata
            if clean_page_imgs:
                if cy is not None:
                    best = min(clean_page_imgs, key=lambda im: abs(im["y_center"] - cy))
                    it["images"] = [best["url"]]
                else:
                    pick = clean_page_imgs[min(idx, len(clean_page_imgs) - 1)]
                    it["images"] = [pick["url"]]

    CATALOG_JSON.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    print("2/3 -> Urun gorselleri seffaflastirildi ve vektorel teknik cizim kesitleri (technicalSlice) eklendi!")

    # 3. Referans logolarini siyah zemine uygun gumus-beyaz seffaf PNG yap
    refs_file = Path("src/data/references.json")
    if refs_file.exists():
        refs = json.loads(refs_file.read_text(encoding="utf-8"))
        clean_refs = []
        for r in refs:
            raw_name = Path(r["file"]).name
            src_p = Path("public") / r["file"].lstrip("/")
            dst_p = PUBLIC_REFS / raw_name
            if src_p.exists() and convert_logo_to_silver_transparent(src_p, dst_p):
                r["cleanFile"] = f"/catalog/references_clean/{raw_name}"
                clean_refs.append(r)
        refs_file.write_text(json.dumps(clean_refs, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"3/3 -> {len(clean_refs)} referans logosu siyah marquee icin monokrom gumus PNG'ye donusturuldu!")

if __name__ == "__main__":
    main()