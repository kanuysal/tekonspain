import json
import re
import shutil
from pathlib import Path

RAW_JSON = Path("extracted_data/pages_raw.json")
IMG_SRC_DIR = Path("extracted_data/images")
PUBLIC_PROD_DIR = Path("public/catalog/products")
DATA_OUT_DIR = Path("src/data")

PUBLIC_PROD_DIR.mkdir(parents=True, exist_ok=True)
DATA_OUT_DIR.mkdir(parents=True, exist_ok=True)

# Tekon standart model kodu yakalayici (TT81, TR90P, EC144CO, WRNM-202A, SSK01002, LT05, UT17A, HT25, ST12-1/2/3, LYK 6802-II, TTW1)
CODE_PATTERN = re.compile(
    r"^(TT\d{2}[A-Z]*|TR\d{2}[A-Z]*|LT\d{2}|UT\d{2}[A-Z]*|CA\d{2}|HT\d{2}|ST12-[123/]+|EC\d{3}(?:CO)?|WRNM-\d{3}\s?[A-Z]?|LYK\s?6802-II|SSK\d{5}|TTW[123])\b"
)

CATEGORY_MAP = {
    "KAFALI TERMOKUPLLAR": ("headed-thermocouples", "thermocouples", ["ceramics", "metallurgy", "cement", "energy"]),
    "BAYONET-MANIFOLD TERMOKUPLLAR": ("bayonet-thermocouples", "thermocouples", ["plastics", "packaging", "automotive"]),
    "BAYONET-MANİFOLD TERMOKUPLLAR": ("bayonet-thermocouples", "thermocouples", ["plastics", "packaging", "automotive"]),
    "PORTATİF TERMOKUPLLAR": ("portable-thermocouples", "thermocouples", ["laboratory", "hvac", "general"]),
    "REKORLU-DİĞER TERMOKUPLLAR": ("threaded-thermocouples", "thermocouples", ["metallurgy", "food", "automotive", "energy"]),
    "43650 SOKET VE M12 PİN": ("socket-m12-thermocouples", "thermocouples", ["food", "pharma", "hvac", "plastics"]),
    "KAFALI REZİSTANS TERMOMETRELER": ("headed-rtd-pt100", "rtd-pt100", ["chemical", "energy", "food", "hvac"]),
    "BAYONET-MANIFOLD REZİSTANS": ("bayonet-rtd-pt100", "rtd-pt100", ["plastics", "packaging", "textile"]),
    "PORTATİF REZİSTANS": ("portable-rtd-pt100", "rtd-pt100", ["laboratory", "food", "calibration"]),
    "REKORLU ve DİĞER REZİSTANS": ("threaded-rtd-pt100", "rtd-pt100", ["marine", "energy", "machinery"]),
    "43650 SOKETLİ-M12 PİN BAĞLANTILI": ("socket-m12-rtd-pt100", "rtd-pt100", ["food", "pharma", "sterilization"]),
    "REZİSTANS TERMOMETRE KABLOLARI": ("rtd-cables", "cables-connectors", ["general", "automation"]),
    "TERMOKUPL KOMPANZASYON": ("thermocouple-cables", "cables-connectors", ["metallurgy", "ceramics", "automation"]),
    "YÜKSEK SICAKLIK KABLOLARI": ("high-temp-cables", "cables-connectors", ["ceramics", "metallurgy", "defense"]),
    "ÖZEL SOKETLER": ("industrial-sockets", "cables-connectors", ["automation", "defense"]),
    "TERMOKUPL-REZİSTANS TERMOMETRE SOKETLERİ": ("standard-sockets", "cables-connectors", ["automation", "laboratory"]),
    "KAFALAR": ("connection-heads", "hardware-thermowells", ["chemical", "energy", "food"]),
    "KLEMENSLER": ("ceramic-terminal-blocks", "hardware-thermowells", ["ceramics", "energy"]),
    "THERMOWELLER": ("thermowells", "hardware-thermowells", ["energy", "chemical", "metallurgy"]),
    "KAFA TİPİ DÖNÜŞTÜRÜCÜLER": ("head-transmitters", "transmitters-converters", ["automation", "energy", "chemical"]),
    "RAY TİPİ DÖNÜŞTÜRÜCÜLER": ("rail-converters", "transmitters-converters", ["automation", "energy"]),
    "SERİ İLETİŞİM ADAPTÖRLERİ": ("communication-adapters", "transmitters-converters", ["automation"]),
    "BAĞIL NEM SICAKLIK TRANSMİTTERİ": ("humidity-temperature-transmitters", "transmitters-converters", ["food", "pharma", "hvac", "textile"]),
    "STANDART SICAKLIK KONTROL CİHAZLARI": ("pid-temperature-controllers", "controllers-indicators", ["plastics", "ceramics", "packaging", "machinery"]),
    "MOTORLU SEVİYE SENSÖRÜ": ("motorized-level-sensors", "level-pressure", ["cement", "ceramics", "food", "plastics"]),
    "PİEZOREZİSTİF/FLUSH": ("pressure-transmitters", "level-pressure", ["chemical", "food", "energy", "hydraulics"]),
    "YÜZEY TİPİ SICAKLIK SENSÖRLERİ": ("surface-temperature-sensors", "portable-handheld", ["textile", "metallurgy", "plastics"]),
    "EL TİPİ TERMOMETRELER": ("handheld-thermometers", "portable-handheld", ["laboratory", "maintenance"]),
    "ÖZEL ÜRÜNLER": ("custom-engineered-sensors", "custom-rd", ["defense", "ceramics", "food", "marine", "plastics"]),
}

def slugify(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = text.translate(tr_map).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s

def detect_category(page_text: str):
    upper_txt = page_text.upper()
    for key, val in CATEGORY_MAP.items():
        if key.upper() in upper_txt:
            return val
    return None

def copy_image_to_public(filename: str) -> str:
    src = IMG_SRC_DIR / filename
    if src.exists():
        dst = PUBLIC_PROD_DIR / filename
        if not dst.exists():
            shutil.copy2(src, dst)
        return f"/catalog/products/{filename}"
    return ""

def build_catalog():
    if not RAW_JSON.exists():
        print("HATA: extracted_data/pages_raw.json bulunamadi. Once 01_extract_pdf.py calistirin.")
        return

    pages = json.loads(RAW_JSON.read_text(encoding="utf-8"))
    products = []
    seen_codes = set()

    for p in pages:
        page_num = p["page"]
        full_text = p["full_text"]

        # Genel bilgi veya kapak sayfalarini atla
        if "GENEL BİLGİLER" in full_text.upper() or "REFERANSLAR" in full_text.upper():
            continue

        cat_info = detect_category(full_text)
        if not cat_info:
            continue

        cat_slug, group_slug, default_sectors = cat_info
        blocks = p["blocks"]
        images = [img for img in p["images"] if img["width"] >= 120 or img["height"] >= 90]

        # Sayfadaki kodlu urunleri yakala
        page_Found_codes = []
        for idx, b in enumerate(blocks):
            lines = [ln.strip() for ln in b["text"].splitlines() if ln.strip()]
            for ln in lines:
                m = CODE_PATTERN.match(ln)
                if m:
                    code = m.group(1).replace(" ", "")
                    if code == "TT82" and cat_slug in ("head-transmitters", "communication-adapters"):
                        # PDF sablon hatasi: transmitter sayfalarinda koseye kalmis TT82 yazisini atla
                        continue
                    page_Found_codes.append((code, b["bbox"], b["text"], idx))

        for i, (code, bbox, raw_block_text, b_idx) in enumerate(page_Found_codes):
            if code in seen_codes:
                continue
            seen_codes.add(code)

            # Bu kod ile bir sonraki kod arasindaki aciklama metinlerini topla
            next_y = page_Found_codes[i + 1][1][1] if i + 1 < len(page_Found_codes) else 9999
            curr_y = bbox[1]

            desc_parts = []
            for b in blocks:
                by = b["bbox"][1]
                txt = b["text"].strip()
                if curr_y - 15 <= by < next_y - 5:
                    # Ust baslik ve telefon/footer temizligi
                    if any(skip in txt.upper() for skip in ["0850 888", "TEKON.COM.TR", cat_slug.upper()]):
                        continue
                    desc_parts.append(txt)

            clean_desc = " ".join(desc_parts)
            clean_desc = re.sub(r"\s+", " ", clean_desc).strip()

            # Y koordinatina en yakin gorselleri eslestir
            matched_imgs = []
            for img in images:
                if img["bbox"]:
                    iy = img["bbox"][1]
                    if curr_y - 120 <= iy <= next_y + 40:
                        url = copy_image_to_public(img["file"])
                        if url and url not in matched_imgs:
                            matched_imgs.append(url)

            if not matched_imgs and images:
                url = copy_image_to_public(images[min(i, len(images) - 1)]["file"])
                if url:
                    matched_imgs.append(url)

            products.append({
                "id": f"tekon-{slugify(code)}",
                "code": code,
                "slug": slugify(f"{code}-{cat_slug}"),
                "category": cat_slug,
                "group": group_slug,
                "sectors": default_sectors,
                "sourcePage": page_num,
                "isCustomModel": False,
                "images": matched_imgs,
                "i18n": {
                    "tr": {
                        "title": f"{code} Endüstriyel Sensör / Cihaz",
                        "summary": clean_desc[:420]
                    }
                }
            })

        # Kodsuz "MODELİ" kartlarini yakala (Ozel Urunler ve sayfa sonu vitrinleri)
        if not page_Found_codes and "MODEL" in full_text.upper():
            model_lines = [
                b for b in blocks
                if "MODEL" in b["text"].upper() and len(b["text"].strip()) < 95
            ]
            for m_idx, mb in enumerate(model_lines):
                raw_title = re.sub(r"\s+", " ", mb["text"]).strip()
                custom_code = f"CUSTOM-P{page_num:03d}-{m_idx+1:02d}"
                matched_url = ""
                if images:
                    pick_img = images[min(m_idx, len(images) - 1)]
                    matched_url = copy_image_to_public(pick_img["file"])

                products.append({
                    "id": f"tekon-{slugify(custom_code)}",
                    "code": custom_code,
                    "slug": slugify(raw_title)[:60],
                    "category": cat_slug,
                    "group": group_slug,
                    "sectors": default_sectors,
                    "sourcePage": page_num,
                    "isCustomModel": True,
                    "images": [matched_url] if matched_url else [],
                    "i18n": {
                        "tr": {
                            "title": raw_title.title(),
                            "summary": f"Tekon Ar-Ge ve özel üretim hattında prosese özel geliştirilen {raw_title.lower()} çözümü."
                        }
                    }
                })

    out_file = DATA_OUT_DIR / "catalog.tr.json"
    out_file.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TAMAMLANDI: {len(products)} urun karti '{out_file}' icine olusturuldu!")

if __name__ == "__main__":
    build_catalog()