import pymupdf
import json
import io
import re
from pathlib import Path
from PIL import Image, ImageOps

PDF_PATH = Path("raw_assets/katalog_hq.pdf")
CATALOG_JSON = Path("src/data/catalog.json")
CATEGORIES_JSON = Path("src/data/categories.json")
REFERENCES_JSON = Path("src/data/references.json")

DIR_CORP = Path("public/catalog/corporate")
DIR_PROD = Path("public/catalog/products")
DIR_DRAW = Path("public/catalog/drawings")
DIR_REFS = Path("public/catalog/references_clean")

for d in (DIR_CORP, DIR_PROD, DIR_DRAW, DIR_REFS):
    d.mkdir(parents=True, exist_ok=True)


def extract_img_rgba(doc, xref: int) -> Image.Image | None:
    """Properly decode PDF image + SMask alpha into clean RGBA Pillow Image."""
    try:
        info = doc.extract_image(xref)
        if not info:
            return None
        im = Image.open(io.BytesIO(info["image"]))
        if im.mode == "CMYK":
            im = im.convert("RGB")
        elif im.mode in ("P", "LA"):
            im = im.convert("RGBA")
        elif im.mode == "L":
            im = im.convert("RGB")

        smask = info.get("smask", 0)
        if smask and smask > 0:
            m_info = doc.extract_image(smask)
            if m_info:
                mask = Image.open(io.BytesIO(m_info["image"])).convert("L")
                if mask.size != im.size:
                    mask = mask.resize(im.size, Image.Resampling.LANCZOS)
                im = im.convert("RGBA")
                im.putalpha(mask)
                return im

        # If image has no SMask, check if it has pure black/white corners that shouldn't be black
        return im.convert("RGBA")
    except Exception:
        return None


def trim_rgba(im: Image.Image, pad: int = 8) -> Image.Image:
    """Trim fully transparent margins with small padding."""
    bbox = im.getbbox()
    if not bbox:
        return im
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(im.width, bbox[2] + pad)
    y1 = min(im.height, bbox[3] + pad)
    return im.crop((x0, y0, x1, y1))


def strip_pure_white_bg(im: Image.Image, threshold: int = 246) -> Image.Image:
    """If an image has an opaque white background (e.g. photo on white), softly key it out only near edges."""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    # Sample 4 corners to see if image has opaque white background
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    opaque_white_corners = sum(1 for r, g, b, a in corners if a > 220 and r > 240 and g > 240 and b > 240)
    if opaque_white_corners < 3:
        return im

    # Flood-fill from border pixels so internal whites (like LCD labels or silver metal) stay untouched!
    from collections import deque
    visited = set()
    q = deque()
    for x in range(w):
        q.append((x, 0))
        q.append((x, h - 1))
    for y in range(h):
        q.append((0, y))
        q.append((w - 1, y))

    while q:
        x, y = q.popleft()
        if (x, y) in visited:
            continue
        r, g, b, a = px[x, y]
        if a > 10 and r >= threshold and g >= threshold and b >= threshold:
            visited.add((x, y))
            px[x, y] = (255, 255, 255, 0)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                    q.append((nx, ny))
    return im


def make_silver_monochrome_logo(im: Image.Image) -> Image.Image | None:
    """Convert any reference logo (colored or dark, with or without white box) into crisp monochrome white/silver transparent PNG."""
    im = im.convert("RGBA")
    # First check if corners are opaque dark (like a solid blue box logo, e.g. 'seal composite')
    px = im.load()
    w, h = im.size
    if w < 30 or h < 14:
        return None

    # Compute white background removal + luminance to crisp silver-white alpha
    data = list(im.getdata())
    # Detect if majority of pixels are opaque white (standard logo on white paper)
    white_count = sum(1 for r, g, b, a in data if a > 200 and r > 232 and g > 232 and b > 232)
    transparent_count = sum(1 for r, g, b, a in data if a < 40)
    on_white = white_count > (len(data) * 0.25) and transparent_count < (len(data) * 0.5)

    out = []
    if on_white:
        for r, g, b, a in data:
            if a < 20:
                out.append((255, 255, 255, 0))
            else:
                # Distance from pure white determines stroke opacity
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                dist = 255.0 - lum
                sat = max(r, g, b) - min(r, g, b)
                strength = max(dist, sat * 0.9)
                if strength < 18:
                    out.append((255, 255, 255, 0))
                else:
                    alpha = int(min(255, max(0, (strength - 16) * 2.4)))
                    out.append((240, 244, 250, alpha))
    else:
        # Already has transparent alpha (SMask!) — turn visible ink clean crisp silver-white
        for r, g, b, a in data:
            if a < 18:
                out.append((255, 255, 255, 0))
            else:
                # Keep original anti-aliased alpha cleanly
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                # Avoid solid opaque white rectangles hiding logos
                if lum > 246 and a > 240:
                    out.append((255, 255, 255, 0))
                else:
                    out.append((240, 244, 250, min(255, int(a * 0.96))))

    res = Image.new("RGBA", (w, h))
    res.putdata(out)
    res = trim_rgba(res, pad=4)
    # Reject degenerate/empty outputs
    if res.width < 20 or res.height < 10:
        return None
    # Check non-transparent pixel ratio
    nz = sum(1 for _, _, _, a in res.getdata() if a > 30)
    if nz < 60:
        return None
    return res


def clean_tr_text(s: str) -> str:
    """Fix PDF font-encoding missing-glyph artifacts in Turkish descriptions."""
    if not s:
        return ""
    repls = [
        (r"\bstanda\s+", "standart "),
        (r"\bStanda\s+", "Standart "),
        (r"\bo\s+am", "ortam"),
        (r"\bO\s+am", "Ortam"),
        (r"\bbeli\s+ilmelidir", "belirtilmelidir"),
        (r"\bbeli\s+ilmesi", "belirtilmesi"),
        (r"\bçi\s+", "çift "),
        (r"\bÇi\s+", "Çift "),
        (r"\btransmi\s+er", "transmitter"),
        (r"\bTransmi\s+er", "Transmitter"),
        (r"\büs\s+en", "üstten"),
        (r"\be\s+iğinde", "ettiğinde"),
        (r"\bpa\s+ikül", "partikül"),
        (r"\bşa\s+lar", "şartlar"),
        (r"\bşekilde", "şekilde"),
        (r"\bpe\s+ormans", "performans"),
        (r"\bsıkalası", "skalası"),
        (r"\ba\s+ıkça", "arttıkça"),
        (r"\bLaboratuva\b", "Laboratuvar"),
        (r"\bSu\s+ace", "Surface"),
        (r"\bConve\s+er", "Converter"),
        (r"\bThermocoupl\b", "Thermocouple"),
        (r"\bÇi\s+likleri", "Çiftlikleri"),
        (r"\bCalışma", "Çalışma"),
        (r"\binse\s+", "inset "),
        (r"\s+", " "),
    ]
    out = s
    for pat, rep in repls:
        out = re.sub(pat, rep, out)
    return out.strip()


def extract_corporate_assets(doc):
    """Extract clean real industrial cover/section images from katalog_hq.pdf into public/catalog/corporate/."""
    print("1/4 -> Extracting corporate & section photography...")
    cover_map = {
        1: "cover_thermocouples.jpg",
        9: "cover_headed_tc.jpg",
        49: "cover_rtd_pt100.jpg",
        121: "cover_transmitters.jpg",
        153: "cover_pid_controllers.jpg",
        165: "cover_level_pressure.jpg",
        173: "cover_surface_handheld.jpg",
        181: "cover_custom_rd.jpg",
        213: "cover_references.jpg",
    }
    saved = {}
    for pn, fname in cover_map.items():
        page = doc[pn - 1]
        best_im = None
        best_area = 0
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            w, h = img_info[2], img_info[3]
            if w < 400 or h < 300:
                continue
            area = w * h
            if area > best_area:
                rgba = extract_img_rgba(doc, xref)
                if rgba:
                    best_im = rgba
                    best_area = area
        if best_im:
            # Composite onto deep obsidian if transparent
            bg = Image.new("RGB", best_im.size, (10, 12, 16))
            bg.paste(best_im, mask=best_im.split()[3])
            # Resize neatly to max 1600px wide
            if bg.width > 1600:
                nh = int(bg.height * (1600 / bg.width))
                bg = bg.resize((1600, nh), Image.Resampling.LANCZOS)
            out_path = DIR_CORP / fname
            bg.save(out_path, "JPEG", quality=84, optimize=True)
            saved[pn] = f"/catalog/corporate/{fname}"
            print(f"   P.{pn:03d} -> {out_path} ({bg.size})")

    # Also save crisp full-page render of P.3 (Thermocouple anatomy) & P.7 (Protective sheaths) cropped neatly
    p3 = doc[2]
    pix3 = p3.get_pixmap(dpi=160, clip=pymupdf.Rect(24, 95, p3.rect.width - 24, 480))
    pix3.save(DIR_CORP / "anatomy_thermocouple.jpg")

    p2 = doc[1]
    pix2 = p2.get_pixmap(dpi=160, clip=pymupdf.Rect(24, 95, 290, 740))
    pix2.save(DIR_CORP / "seebeck_principle.jpg")

    p7 = doc[6]
    pix7 = p7.get_pixmap(dpi=160, clip=pymupdf.Rect(24, 120, p7.rect.width - 24, p7.rect.height - 50))
    pix7.save(DIR_CORP / "sheath_materials_chart.jpg")

    return saved


def extract_clean_references(doc):
    """Extract reference logos from P.214-219 with EXACT sector tagging by Y-coordinate."""
    print("2/4 -> Extracting exact-sector clean monochrome reference logos...")

    # Clear old references_clean
    for f in DIR_REFS.glob("*.png"):
        f.unlink()

    # Exact Y thresholds measured from PDF text blocks
    page_sector_bands = {
        214: [
            (150, 470, ["metallurgy"]),  # Demir Çelik
            (470, 820, ["metallurgy"]),  # Alüminyum Demirdışı
        ],
        215: [
            (140, 395, ["energy"]),  # Enerji
            (395, 820, ["food"]),  # Gıda
        ],
        216: [
            (140, 460, ["cement"]),  # Çimento
            (460, 820, ["defense"]),  # Savunma Sanayi
        ],
        217: [
            (140, 460, ["ceramics"]),  # Seramik-Cam
            (460, 820, ["general"]),  # Kağıt-Orman
        ],
        218: [
            (140, 380, ["automotive"]),  # Otomotiv
            (380, 538, ["textile"]),  # Tekstil
            (538, 820, ["plastics", "chemical"]),  # Plastik - Kimya
        ],
        219: [
            (140, 380, ["defense", "automotive"]),  # Kompozit ve Kaplama
            (380, 560, ["metallurgy"]),  # Isıl İşlem
            (560, 820, ["energy", "chemical"]),  # Basınçlı Kaplar-Kazan
        ],
    }

    refs = []
    seen_xrefs = set()

    for pn, bands in page_sector_bands.items():
        page = doc[pn - 1]
        p_rect = page.rect
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            if xref in seen_xrefs:
                continue
            w, h = img_info[2], img_info[3]
            if w > 1400 or h > 1000 or (w < 60 and h < 35):
                continue
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            r0 = rects[0]
            # Skip header/background images and footer icons
            if r0.y1 < 185 or r0.y0 > p_rect.height - 55:
                continue
            if r0.width > p_rect.width * 0.7:
                continue

            cy = (r0.y0 + r0.y1) / 2.0
            sectors = ["general"]
            for y0, y1, secs in bands:
                if y0 <= cy < y1:
                    sectors = secs
                    break

            rgba = extract_img_rgba(doc, xref)
            if not rgba:
                continue
            mono = make_silver_monochrome_logo(rgba)
            if not mono:
                continue

            # Scale to reasonable crisp resolution (max width 420px, max height 140px)
            if mono.width > 420 or mono.height > 140:
                ratio = min(420 / mono.width, 140 / mono.height)
                mono = mono.resize(
                    (max(1, int(mono.width * ratio)), max(1, int(mono.height * ratio))),
                    Image.Resampling.LANCZOS,
                )

            fname = f"ref_p{pn}_{xref}.png"
            mono.save(DIR_REFS / fname, "PNG", optimize=True)
            seen_xrefs.add(xref)
            refs.append({
                "file": f"/catalog/references_clean/{fname}",
                "cleanFile": f"/catalog/references_clean/{fname}",
                "sectors": sectors,
                "page": pn,
                "w": mono.width,
                "h": mono.height,
            })

    # Print counts per sector
    from collections import Counter
    sc = Counter(s for r in refs for s in r["sectors"])
    print(f"   Extracted {len(refs)} clean monochrome reference logos! Sector breakdown: {dict(sc)}")
    REFERENCES_JSON.write_text(json.dumps(refs, ensure_ascii=False, indent=2), encoding="utf-8")
    return refs


def translate_spec_label(tr_key: str) -> tuple[str, dict]:
    """Map Turkish PDF technical table keys into clean canonical keys + 6-language labels."""
    k = clean_tr_text(tr_key).upper()
    mappings = [
        (["BESLEME"], "supply", {"en": "Supply Voltage", "de": "Versorgungsspannung", "es": "Tensión de Alimentación", "fr": "Tension d'Alimentation", "it": "Tensione di Alimentazione", "tr": "Besleme Gerilimi"}),
        (["GÜÇ TÜKETİM", "GÜÇ KAYNA"], "power", {"en": "Power Consumption / Source", "de": "Leistungsaufnahme", "es": "Consumo / Alimentación", "fr": "Consommation", "it": "Consumo Energetico", "tr": "Güç Tüketimi / Kaynak"}),
        (["ÜNİVERSAL ANALOG GİRİŞ", "ÜNİVERSAL SENSÖR", "ANALOG GİRİŞ TİP"], "input", {"en": "Input Types", "de": "Eingangssignale", "es": "Tipos de Entrada", "fr": "Types d'Entrée", "it": "Tipi di Ingresso", "tr": "Giriş Tipleri"}),
        (["EMPEDANS"], "impedance", {"en": "Input Impedance", "de": "Eingangsimpedanz", "es": "Impedancia de Entrada", "fr": "Impédance d'Entrée", "it": "Impedenza d'Ingresso", "tr": "Giriş Empedansı"}),
        (["GİRİŞ ÇÖZÜNÜR", "ÖLÇÜM ÇÖZÜNÜR", "ÇÖZÜNÜRLÜK"], "resolution", {"en": "Resolution", "de": "Auflösung", "es": "Resolución", "fr": "Résolution", "it": "Risoluzione", "tr": "Çözünürlük"}),
        (["ÇIKIŞ ÇÖZÜNÜR"], "output_resolution", {"en": "Output Resolution", "de": "Ausgangsauflösung", "es": "Resolución de Salida", "fr": "Résolution de Sortie", "it": "Risoluzione Uscita", "tr": "Çıkış Çözünürlüğü"}),
        (["ÖRNEKLEME"], "sampling", {"en": "Sampling Rate", "de": "Abtastrate", "es": "Frecuencia de Muestreo", "fr": "Fréquence d'Échantillonnage", "it": "Campionamento", "tr": "Örnekleme Periyodu"}),
        (["ANALOG ÇIKIŞ", "KONTROL ÇIKIŞ", "ÇIKIŞ SİNYAL", "SİNYAL ÇIKIŞ"], "output", {"en": "Output Signal", "de": "Ausgangssignal", "es": "Señal de Salida", "fr": "Signal de Sortie", "it": "Segnale di Uscita", "tr": "Çıkış Sinyali"}),
        (["ALARM ÇIKIŞ"], "alarm", {"en": "Alarm Outputs", "de": "Alarmausgänge", "es": "Salidas de Alarma", "fr": "Sorties d'Alarme", "it": "Uscite Allarme", "tr": "Alarm Çıkışları"}),
        (["ÇIKIŞ KONTA", "KONTAK ÖMRÜ"], "contact", {"en": "Contact Rating / Life", "de": "Kontaktleistung / Lebensdauer", "es": "Capacidad de Contacto", "fr": "Pouvoir de Coupure", "it": "Portata Contatti", "tr": "Çıkış Kontağı"}),
        (["YÜK DİRENC"], "load", {"en": "Load Resistance", "de": "Bürdenwiderstand", "es": "Resistencia de Carga", "fr": "Résistance de Charge", "it": "Resistenza di Carico", "tr": "Yük Direnci"}),
        (["DOĞRULUK", "HASSASİYET"], "accuracy", {"en": "Accuracy", "de": "Genauigkeit", "es": "Precisión", "fr": "Précision", "it": "Precisione", "tr": "Doğruluk / Hassasiyet"}),
        (["ISIL SÜRÜKLENME", "SICAKLIK KATSAY", "SÜRÜKLENME"], "drift", {"en": "Thermal Drift", "de": "Temperaturdrift", "es": "Deriva Térmica", "fr": "Dérive Thermique", "it": "Deriva Termica", "tr": "Isıl Sürüklenme"}),
        (["İZOLASYON"], "isolation", {"en": "Galvanic Isolation", "de": "Galvanische Trennung", "es": "Aislamiento Galvánico", "fr": "Isolement Galvanique", "it": "Isolamento Galvanico", "tr": "Galvanik İzolasyon"}),
        (["HAFIZA"], "memory", {"en": "Memory Retention", "de": "Datenspeicher", "es": "Retención de Memoria", "fr": "Mémoire", "it": "Memoria", "tr": "Hafıza"}),
        (["TEPKİ SÜRES", "REAKSİYON"], "response", {"en": "Response Time", "de": "Ansprechzeit", "es": "Tiempo de Respuesta", "fr": "Temps de Réponse", "it": "Tempo di Risposta", "tr": "Tepki Süresi"}),
        (["ÇALIŞMA SICAK", "ÇALIŞMA ORTAM"], "ambient", {"en": "Operating Temperature", "de": "Betriebstemperatur", "es": "Temperatura de Operación", "fr": "Température de Fonctionnement", "it": "Temperatura Operativa", "tr": "Çalışma Sıcaklığı"}),
        (["DEPOLAMA"], "storage", {"en": "Storage Temperature", "de": "Lagertemperatur", "es": "Temperatura de Almacenamiento", "fr": "Température de Stockage", "it": "Temperatura di Stoccaggio", "tr": "Depolama Sıcaklığı"}),
        (["KORUMA SINIFI"], "protection", {"en": "Protection Class", "de": "Schutzart", "es": "Grado de Protección", "fr": "Indice de Protection", "it": "Grado di Protezione", "tr": "Koruma Sınıfı"}),
        (["PANO KESİM"], "cutout", {"en": "Panel Cutout", "de": "Schalttafelausschnitt", "es": "Corte de Panel", "fr": "Découpe Panneau", "it": "Foratura Pannello", "tr": "Pano Kesim Ölçüleri"}),
        (["ÖLÇÜLER", "EBAT", "BOYUT"], "dimensions", {"en": "Dimensions", "de": "Abmessungen", "es": "Dimensiones", "fr": "Dimensions", "it": "Dimensioni", "tr": "Ölçüler"}),
        (["ÇAP"], "diameter", {"en": "Diameter", "de": "Durchmesser", "es": "Diámetro", "fr": "Diamètre", "it": "Diametro", "tr": "Çap"}),
        (["DERİNLİK", "YÜKSEKLİK"], "depth", {"en": "Depth / Height", "de": "Tiefe / Höhe", "es": "Profundidad / Altura", "fr": "Profondeur / Hauteur", "it": "Profondità / Altezza", "tr": "Derinlik / Yükseklik"}),
        (["AĞIRLIK"], "weight", {"en": "Weight", "de": "Gewicht", "es": "Peso", "fr": "Poids", "it": "Peso", "tr": "Ağırlık"}),
        (["ÖLÇÜM ARALIĞ", "SICAKLIK ÖLÇÜM"], "range", {"en": "Measurement Range", "de": "Messbereich", "es": "Rango de Medición", "fr": "Plage de Mesure", "it": "Campo di Misura", "tr": "Ölçüm Aralığı"}),
        (["TEKRARLANABİLİR"], "repeatability", {"en": "Repeatability", "de": "Wiederholbarkeit", "es": "Repetibilidad", "fr": "Répétabilité", "it": "Ripetibilità", "tr": "Tekrarlanabilirlik"}),
        (["HİSTEREZİS"], "hysteresis", {"en": "Hysteresis", "de": "Hysterese", "es": "Histéresis", "fr": "Hystérésis", "it": "Isteresi", "tr": "Histerezis"}),
        (["ELEKTRİKSEL BAĞLANTI"], "elec_conn", {"en": "Electrical Connection", "de": "Elektrischer Anschluss", "es": "Conexión Eléctrica", "fr": "Raccordement Électrique", "it": "Connessione Elettrica", "tr": "Elektriksel Bağlantı"}),
        (["PROSES BAĞLANTI", "BAĞLANTI TİP"], "process_conn", {"en": "Process Connection", "de": "Prozessanschluss", "es": "Conexión de Proceso", "fr": "Raccord de Process", "it": "Attacco al Processo", "tr": "Proses Bağlantısı"}),
        (["MONTAJ"], "mounting", {"en": "Mounting", "de": "Montage", "es": "Montaje", "fr": "Montage", "it": "Montaggio", "tr": "Montaj"}),
        (["MUHAFAZA", "GÖVDE MALZEME", "MALZEME GÖVDE"], "housing", {"en": "Housing Material", "de": "Gehäusematerial", "es": "Material del Cuerpo", "fr": "Matériau du Boîtier", "it": "Materiale Custodia", "tr": "Gövde Malzemesi"}),
        (["BIÇAK MALZEME"], "blade", {"en": "Paddle Material", "de": "Flügelmaterial", "es": "Material de la Paleta", "fr": "Matériau de la Palette", "it": "Materiale Elica", "tr": "Kanat Malzemesi"}),
        (["DÖNME HIZ"], "speed", {"en": "Rotation Speed", "de": "Drehzahl", "es": "Velocidad de Giro", "fr": "Vitesse de Rotation", "it": "Velocità di Rotazione", "tr": "Dönme Hızı"}),
        (["ÇALIŞMA BASINC"], "pressure", {"en": "Operating Pressure", "de": "Betriebsdruck", "es": "Presión de Trabajo", "fr": "Pression de Service", "it": "Pressione Operativa", "tr": "Çalışma Basıncı"}),
        (["PROB"], "probe", {"en": "Probe Length", "de": "Fühlerlänge", "es": "Longitud de Sonda", "fr": "Longueur de Sonde", "it": "Lunghezza Sonda", "tr": "Prob Boyu"}),
        (["UYARMA"], "excitation", {"en": "Excitation Current", "de": "Erregerstrom", "es": "Corriente de Excitación", "fr": "Courant d'Excitation", "it": "Corrente di Eccitazione", "tr": "Uyarma Akımı"}),
        (["AKIM LİMİT"], "current_limit", {"en": "Current Limit", "de": "Strombegrenzung", "es": "Límite de Corriente", "fr": "Limite de Courant", "it": "Limite di Corrente", "tr": "Akım Limiti"}),
        (["SENSÖR TİP", "TİP:"], "sensor_type", {"en": "Sensor Type", "de": "Sensortyp", "es": "Tipo de Sensor", "fr": "Type de Capteur", "it": "Tipo Sensore", "tr": "Sensör Tipi"}),
        (["UYGULAMA ORTAM"], "media", {"en": "Application Media", "de": "Medium / Anwendung", "es": "Medio de Aplicación", "fr": "Milieu d'Application", "it": "Fluido / Applicazione", "tr": "Uygulama Ortamı"}),
        (["EKRAN"], "display", {"en": "Display", "de": "Anzeige", "es": "Pantalla", "fr": "Affichage", "it": "Display", "tr": "Ekran"}),
        (["KABLO UZUNLU"], "cable_len", {"en": "Cable Length", "de": "Kabellänge", "es": "Longitud de Cable", "fr": "Longueur de Câble", "it": "Lunghezza Cavo", "tr": "Kablo Uzunluğu"}),
        (["SAP MALZEME"], "handle", {"en": "Handle Material", "de": "Griffmaterial", "es": "Material del Mango", "fr": "Matériau du Manche", "it": "Materiale Impugnatura", "tr": "Sap Malzemesi"}),
        (["TASARIM ÖZELL"], "design", {"en": "Probe Design", "de": "Bauform", "es": "Diseño de Sonda", "fr": "Conception", "it": "Design Sonda", "tr": "Tasarım Özelliği"}),
    ]
    for keywords, canon, labels in mappings:
        if any(kw in k for kw in keywords):
            return canon, labels
    cleaned = clean_tr_text(tr_key).strip(" :")
    return re.sub(r"[^a-z0-9]+", "_", cleaned.lower())[:24] or "spec", {
        "en": cleaned, "de": cleaned, "es": cleaned, "fr": cleaned, "it": cleaned, "tr": cleaned
    }


def extract_table_specs(page) -> tuple[list[dict], list[dict]]:
    """Extract structured technical specs table & optional sensor range table from a PDF page."""
    specs = []
    ranges = []
    seen_keys = set()
    try:
        found = page.find_tables()
        if found and found.tables:
            for tab in found.tables:
                rows = tab.extract()
                if not rows or len(rows) < 2:
                    continue
                header_str = " ".join(str(c or "") for c in rows[0]).upper()
                # Check if this is a Sensor Type / Standard / Range table (TT06, TT17H)
                if "IEC" in " ".join(str(c or "") for r in rows[:3] for c in r).upper() and len(rows[0]) >= 3:
                    continue  # skip complex merged range table here, handled cleanly below if needed
                # Check if this is a connection diagram legend table
                if any(w in header_str for w in ["BAĞLANTI ŞEMASI", "ALM1", "POWER", "SENSOR"]):
                    continue
                if len(rows[0]) in (2, 3):
                    for r in rows:
                        raw_k = clean_tr_text(str(r[0] or "")).replace("\n", " ").strip()
                        raw_v = clean_tr_text(str(r[1] or "")).replace("\n", " · ").strip()
                        # Handle weird merged key+val in column 0 like 'Besleme Gerilimi 8-36VDC'
                        if not raw_v and raw_k:
                            m = re.match(r"^(Besleme Gerilimi|Güç Tüketimi)\s+(.+)$", raw_k, re.I)
                            if m:
                                raw_k, raw_v = m.group(1), m.group(2)
                        if not raw_k or not raw_v:
                            continue
                        if raw_k.upper() in ("", "MODEL", "AÇIKLAMA", "SENSOR", "ALM1", "ALM2", "OUTPUT", "POWER"):
                            continue
                        canon, labels = translate_spec_label(raw_k)
                        # Clean Turkish common values
                        val = raw_v.replace("Yok", "None").replace("3 Yollu", "3-Way").replace("Ön Panel", "Front Panel").replace("Gövde", "Body")
                        val = val.replace("Genişlik :", "W:").replace("Yükseklik :", "H:").replace("Derinlik :", "D:")
                        val = val.replace("Çap :", "Ø").replace("Yüksüz :", "No-load:").replace("Rezistif Yükte :", "Resistive:")
                        val = val.replace("anahtarlama", "cycles").replace("yıl", "yr").replace("yenileme", "writes")
                        val = val.replace("Akım :", "Current:").replace("Gerilim :", "Voltage:").replace("Termokupl :", "TC:")
                        val = val.replace("Rezistans Termometre :", "RTD:").replace("Vidalı Terminal Blok", "Screw Terminal Block")
                        val = val.replace("değişen durum kontağı", "changeover").replace("Erkek", "Male")
                        val = val.replace("Çift kanat", "Dual paddle").replace("Tek kanat", "Single paddle")
                        val = val.replace("Yandan veya üstten montaj", "Side / Top mount")
                        val = val.replace("Toz, granül, pelet, ince partikül içeren ortamlar", "Powder, granule, pellet, bulk solids")
                        val = val.replace("Sensör Hariç", "excl. probe")
                        val = val.replace("Farklı aralıklar için firmamıza danışabilirsiniz", "Custom ranges on request")
                        val = val.replace("Farklı ölçüler için firmamıza danışabilirsiniz", "Custom sizes on request")
                        val = val.replace("Farklı uzunluklar için danışabilirsiniz", "Custom lengths on request")
                        val = val.replace("Yüksek Sıcaklık Seçeneği:Maks.", "High-temp opt.: Max.")
                        val = val.replace("Giriş Terminallerine 250Ω direnç bağlanmalıdır.", "250Ω external shunt required")
                        val = val.replace("Otam sıcaklık kompanzasyonu", "Cold junction comp.")
                        val = val.replace("Bağıl Nem :", "RH:")
                        val = val.replace("Sıcaklık :", "Temp:")
                        val = val.replace("Bkz Note*1", "see Note 1")
                        val = re.sub(r"\s+", " ", val).strip(" ·,")
                        if canon in seen_keys:
                            continue
                        seen_keys.add(canon)
                        specs.append({"key": canon, "label": labels, "value": val})
    except Exception:
        pass
    return specs, ranges


def parse_line_specs(text: str) -> list[dict]:
    """Parse 'Key: Value' specs for pages like WRNM-103..202A and LYK 6802-II."""
    specs = []
    seen = set()
    for line in text.splitlines():
        line = clean_tr_text(line)
        if ":" not in line or len(line) > 130:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if not k or not v or len(k) > 40:
            continue
        if any(skip in k.upper() for skip in ["MODEL NUMARA", "NOTE", "UYGULAMA", "GENEL"]):
            continue
        canon, labels = translate_spec_label(k)
        v = v.replace("Var", "Yes").replace("pil", "battery").replace("Düz sap-L Prob/Yüzey probu", "Straight / L-Type Surface Probe")
        v = v.replace("Yanında gelen probu", "Incl. probe:").replace("opsiyonel satın alacağınız prob ile", "Optional:")
        if canon not in seen:
            seen.add(canon)
            specs.append({"key": canon, "label": labels, "value": v})
    return specs


def build_default_sensor_specs(item: dict) -> list[dict]:
    """Generate rich engineering spec table for thermocouple / RTD / thermowell / custom sensor models."""
    code = item["code"].upper()
    cat = item["category"]
    tr_sum = clean_tr_text(item["i18n"]["tr"].get("summary", "")).upper()

    is_rtd = "rtd" in cat or code.startswith("TR")
    is_ceramic = "KER-" in tr_sum or "SERAMİK" in tr_sum or "SİALON" in tr_sum or "SIALON" in tr_sum or code in ("TT85", "TT93")
    is_portable = "portable" in cat
    is_socket = "socket" in cat
    is_well = cat == "thermowells"
    is_terminal = cat == "ceramic-terminal-blocks"

    rows = []

    if is_terminal:
        rows.append({"key": "material", "label": {"en": "Body Material", "de": "Körpermaterial", "es": "Material del Cuerpo", "fr": "Matériau", "it": "Materiale", "tr": "Gövde Malzemesi"}, "value": "Steatite Ceramic (DIN 40685)"})
        rows.append({"key": "temp_limit", "label": {"en": "Max. Service Temp.", "de": "Max. Betriebstemp.", "es": "Temp. Máx. de Servicio", "fr": "Temp. Max.", "it": "Temp. Max.", "tr": "Maks. Çalışma Sıcaklığı"}, "value": "Up to +200°C continuous"})
        rows.append({"key": "compatibility", "label": {"en": "Head Compatibility", "de": "Kopf-Kompatibilität", "es": "Compatibilidad", "fr": "Compatibilité Tête", "it": "Compatibilità Testa", "tr": "Kafa Uyumluluğu"}, "value": "DIN Form A / B / C Heads"})
        rows.append({"key": "terminals", "label": {"en": "Terminals", "de": "Klemmen", "es": "Bornes", "fr": "Bornes", "it": "Morsetti", "tr": "Klemens Yapısı"}, "value": "Nickel-plated Brass / Spring Screws"})
        return rows

    if is_well:
        rows.append({"key": "construction", "label": {"en": "Construction", "de": "Bauart", "es": "Construcción", "fr": "Construction", "it": "Costruzione", "tr": "Üretim Tipi"}, "value": "Drilled Barstock / Flanged / Tapered"})
        rows.append({"key": "material", "label": {"en": "Material Options", "de": "Werkstoffe", "es": "Materiales", "fr": "Matériaux", "it": "Materiali", "tr": "Malzeme Seçenekleri"}, "value": "AISI 316L · AISI 310 · Inconel 600 · Hastelloy"})
        rows.append({"key": "process_conn", "label": {"en": "Process Connection", "de": "Prozessanschluss", "es": "Conexión de Proceso", "fr": "Raccord de Process", "it": "Attacco al Processo", "tr": "Proses Bağlantısı"}, "value": "G 1/2\" · G 3/4\" · NPT · DIN/ANSI Flange"})
        rows.append({"key": "pressure", "label": {"en": "Pressure Rating", "de": "Nenndruck", "es": "Clase de Presión", "fr": "Pression Nominale", "it": "Pressione Nominale", "tr": "Basınç Sınıfı"}, "value": "PN16 – PN100 / Custom Wake Calc."})
        rows.append({"key": "dimensions", "label": {"en": "Dimensions", "de": "Abmessungen", "es": "Dimensiones", "fr": "Dimensions", "it": "Dimensioni", "tr": "Ölçüler"}, "value": "Immersion (U), Bore (Ø), Outer (D) custom"})
        return rows

    if is_rtd:
        rows.append({"key": "standard", "label": {"en": "Sensor Standard", "de": "Sensornorm", "es": "Norma del Sensor", "fr": "Norme Capteur", "it": "Norma Sensore", "tr": "Sensör Standardı"}, "value": "IEC 60751 / DIN EN 60751"})
        rows.append({"key": "element", "label": {"en": "Sensing Element", "de": "Messelement", "es": "Elemento Sensor", "fr": "Élément Sensible", "it": "Elemento Sensibile", "tr": "Ölçüm Elemanı"}, "value": "Pt100 (opt. Pt1000 / 2×Pt100) · Class A / B"})
        rows.append({"key": "range", "label": {"en": "Measurement Range", "de": "Messbereich", "es": "Rango de Medición", "fr": "Plage de Mesure", "it": "Campo di Misura", "tr": "Ölçüm Aralığı"}, "value": "-200°C to +600°C (MI up to +850°C)"})
        rows.append({"key": "wiring", "label": {"en": "Circuit Wiring", "de": "Schaltungsart", "es": "Conexión Interna", "fr": "Câblage", "it": "Collegamento", "tr": "Bağlantı Şekli"}, "value": "3-Wire Standard (opt. 2-Wire / 4-Wire)"})
    else:
        rows.append({"key": "standard", "label": {"en": "Sensor Standard", "de": "Sensornorm", "es": "Norma del Sensor", "fr": "Norme Capteur", "it": "Norma Sensore", "tr": "Sensör Standardı"}, "value": "IEC 60584 / DIN 43710"})
        rows.append({"key": "element", "label": {"en": "Thermocouple Type", "de": "Thermoelementtyp", "es": "Tipo de Termopar", "fr": "Type Thermocouple", "it": "Tipo Termocoppia", "tr": "Termokupl Tipi"}, "value": "J (Fe-CuNi) · K (NiCr-Ni) · S / R / B / N / T"})
        rows.append({"key": "range", "label": {"en": "Measurement Range", "de": "Messbereich", "es": "Rango de Medición", "fr": "Plage de Mesure", "it": "Campo di Misura", "tr": "Ölçüm Aralığı"}, "value": "Up to +1600°C / +1800°C (Type B)" if is_ceramic else "-200°C to +1200°C (by element & sheath)"})
        rows.append({"key": "accuracy", "label": {"en": "Tolerance Class", "de": "Toleranzklasse", "es": "Clase de Tolerancia", "fr": "Classe de Tolérance", "it": "Classe di Tolleranza", "tr": "Tolerans Sınıfı"}, "value": "IEC 60584 Class 1 / Class 2"})

    if is_ceramic:
        rows.append({"key": "sheath", "label": {"en": "Protective Sheath", "de": "Schutzrohr", "es": "Vaina Protectora", "fr": "Gaine de Protection", "it": "Guaina Protettiva", "tr": "Koruyucu Kılıf"}, "value": "KER-610 / KER-799 Alumina · SiAlON · SiC"})
    else:
        rows.append({"key": "sheath", "label": {"en": "Protective Sheath", "de": "Schutzrohr", "es": "Vaina Protectora", "fr": "Gaine de Protection", "it": "Guaina Protettiva", "tr": "Koruyucu Kılıf"}, "value": "AISI 316L (1.4404) · AISI 310 (1.4841) · Inconel 600"})

    if is_socket:
        rows.append({"key": "elec_conn", "label": {"en": "Electrical Connector", "de": "Steckverbinder", "es": "Conector Eléctrico", "fr": "Connecteur Électrique", "it": "Connettore Elettrico", "tr": "Elektriksel Bağlantı"}, "value": "M12×1 4-Pin / DIN 43650 Form A"})
        rows.append({"key": "protection", "label": {"en": "Protection Class", "de": "Schutzart", "es": "Grado de Protección", "fr": "Indice de Protection", "it": "Grado di Protezione", "tr": "Koruma Sınıfı"}, "value": "IP65 / IP67"})
    elif is_portable:
        rows.append({"key": "elec_conn", "label": {"en": "Lead Cable", "de": "Anschlussleitung", "es": "Cable de Salida", "fr": "Câble de Sortie", "it": "Cavo di Uscita", "tr": "Kablo Tipi"}, "value": "Silicone / PTFE / Fiberglass / Braided"})
        rows.append({"key": "protection", "label": {"en": "Protection Class", "de": "Schutzart", "es": "Grado de Protección", "fr": "Indice de Protection", "it": "Grado di Protezione", "tr": "Koruma Sınıfı"}, "value": "IP65 (sensor tip) / Custom"})
    else:
        head_val = "Ex-Proof / Heavy-Duty Housing" if "EXPROOF" in tr_sum or "EX-PROOF" in tr_sum else "DIN Form A / B / C · Hygienic 316L"
        rows.append({"key": "housing", "label": {"en": "Connection Head", "de": "Anschlusskopf", "es": "Cabezal de Conexión", "fr": "Tête de Raccordement", "it": "Testa di Connessione", "tr": "Bağlantı Kafası"}, "value": head_val})
        rows.append({"key": "protection", "label": {"en": "Protection Class", "de": "Schutzart", "es": "Grado de Protección", "fr": "Indice de Protection", "it": "Grado di Protezione", "tr": "Koruma Sınıfı"}, "value": "IP65 / IP67 (Head Transmitter Opt. 4–20 mA / HART)"})

    if "TRI-CLAMP" in tr_sum or "TRİ-CLAMP" in tr_sum or "SÜTÇÜ" in tr_sum:
        conn = "Tri-Clamp / Hygienic Dairy Fitting"
    elif "FLANŞ" in tr_sum:
        conn = "DIN / ANSI Flange (custom DN)"
    elif "1/2" in tr_sum or "REKOR" in tr_sum or "NPT" in tr_sum:
        conn = 'G 1/2" · G 3/4" · NPT Compression Fitting'
    elif "BAYONET" in tr_sum:
        conn = "Spring-Loaded Bayonet Cap"
    elif "M12" in tr_sum:
        conn = "M12×1 / Custom Process Thread"
    else:
        conn = 'None / Optional G 1/2", NPT, Flange'
    rows.append({"key": "process_conn", "label": {"en": "Process Connection", "de": "Prozessanschluss", "es": "Conexión de Proceso", "fr": "Raccord de Process", "it": "Attacco al Processo", "tr": "Proses Bağlantısı"}, "value": conn})

    # Specific dimensions note from PDF for TT83 / TT84 / TT85
    if code == "TT83":
        dim_val = "Neck length 120 mm · Custom L & D"
    elif code == "TT84":
        dim_val = "Neck length 145 mm · Custom L & D"
    elif code == "TT86":
        dim_val = "Wall box 64×68 mm · Optional 4–20 mA"
    else:
        dim_val = "Immersion L, Diameter D, Thread R to order"
    rows.append({"key": "dimensions", "label": {"en": "Configuration Options", "de": "Konfiguration", "es": "Configuración", "fr": "Options de Config.", "it": "Configurazione", "tr": "Ölçü ve Konfigürasyon"}, "value": dim_val})

    return rows


def new_missing_electronic_items() -> list[dict]:
    """Add PID controllers (EC144..EC199CO), TMS level sensor, and Pressure transmitters."""
    items = []

    pid_models = [
        ("EC144", 155, "48×48 mm DIN 1/16 · Relay + SSR 12V + 1 Alarm", "48×48 mm", "45×45 mm", "120 g"),
        ("EC144CO", 156, "48×48 mm DIN 1/16 · 4–20 mA Analog Output + 1 Alarm", "48×48 mm", "45×45 mm", "120 g"),
        ("EC149", 157, "48×96 mm DIN 1/8 · Relay + SSR 12V + 1 Alarm", "48×96 mm", "45×92 mm", "160 g"),
        ("EC177", 158, "72×72 mm DIN · Relay + SSR 12V + 1 Alarm", "72×72 mm", "68×68 mm", "180 g"),
        ("EC177CO", 159, "72×72 mm DIN · 4–20 mA Analog Output + 2 Alarms", "72×72 mm", "68×68 mm", "180 g"),
        ("EC194", 160, "96×48 mm DIN 1/8 (H) · Relay + SSR 12V + 1 Alarm", "96×48 mm", "92×45 mm", "185 g"),
        ("EC194CO", 161, "96×48 mm DIN 1/8 (H) · 4–20 mA Analog Output + 2 Alarms", "96×48 mm", "92×45 mm", "185 g"),
        ("EC199", 162, "96×96 mm DIN 1/4 · Relay + SSR 12V + 1 Alarm", "96×96 mm", "92×92 mm", "240 g"),
        ("EC199CO", 163, "96×96 mm DIN 1/4 · 4–20 mA Analog Output + 2 Alarms", "96×96 mm", "92×92 mm", "240 g"),
    ]
    for code, pg, desc, dim, cut, wt in pid_models:
        items.append({
            "id": f"tekon-{code.lower()}",
            "code": code,
            "slug": f"{code.lower()}-pid-controller",
            "category": "pid-temperature-controllers",
            "group": "controllers-indicators",
            "sectors": ["plastics", "ceramics", "metallurgy", "packaging"],
            "sourcePage": pg,
            "isCustomModel": False,
            "images": [],
            "specs": [],
            "specsTable": [],
            "i18n": {
                "en": {"title": f"{code} — PID Temperature & Process Controller", "summary": f"Microprocessor-based universal PID controller ({desc}) with SMT & SMPS architecture, Auto-Tuning fuzzy PID (±0.5% FS accuracy), universal TC/RTD/mA/V input, and dual 4-digit LED display."},
                "de": {"title": f"{code} — PID-Temperatur- und Prozessregler", "summary": f"Mikroprozessorgesteuerter Universal-PID-Regler ({desc}) mit Auto-Tuning, ±0,5% FS Genauigkeit, Universal-Eingang (TC/RTD/mA/V) und doppeltem 4-stelligem Display."},
                "es": {"title": f"{code} — Controlador PID de Temperatura y Proceso", "summary": f"Controlador PID universal con microprocesador ({desc}), Auto-Tuning, precisión ±0,5% FS, entrada universal (TC/RTD/mA/V) y doble pantalla LED de 4 dígitos."},
                "fr": {"title": f"{code} — Régulateur PID de Température et Process", "summary": f"Régulateur PID universel à microprocesseur ({desc}) avec Auto-Tuning, précision ±0,5% FS, entrée universelle (TC/RTD/mA/V) et double afficheur 4 digits."},
                "it": {"title": f"{code} — Regolatore PID di Temperatura e Processo", "summary": f"Regolatore PID universale a microprocessore ({desc}) con Auto-Tuning, precisione ±0,5% FS, ingresso universale (TC/RTD/mA/V) e doppio display LED a 4 cifre."},
                "tr": {"title": f"{code} — PID Sıcaklık ve Proses Kontrol Cihazı", "summary": f"Mikroişlemcili üniversal PID kontrol cihazı ({desc}). Auto-Tuning bulanık mantık PID (±0,5% FS), üniversal TC/RTD/mA/V giriş ve çift 4 haneli LED gösterge."},
            },
            "_meta": {"dim": dim, "cut": cut, "wt": wt},
        })

    items.append({
        "id": "tekon-tms",
        "code": "TMS",
        "slug": "tms-rotary-paddle-level-switch",
        "category": "motorized-level-sensors",
        "group": "level-pressure",
        "sectors": ["cement", "ceramics", "food", "plastics"],
        "sourcePage": 167,
        "isCustomModel": False,
        "images": [],
        "specs": [],
        "specsTable": [],
        "i18n": {
            "en": {"title": "TMS — Motorized Rotary Paddle Level Switch", "summary": "Heavy-duty rotary paddle level switch for silos, hoppers, and tanks holding powder, granules, cement, grain, or plastic pellets. IP65 aluminum housing, SUS304 shaft & paddle, 220 VAC / 24 VDC supply, optional 200°C high-temperature version."},
            "de": {"title": "TMS — Drehflügel-Füllstandgrenzschalter", "summary": "Robuster Drehflügelmelder für Silos und Bunker (Pulver, Granulat, Zement, Kunststoff). IP65 Aluminiumgehäuse, SUS304 Paddel, 220 VAC / 24 VDC, optional bis 200°C."},
            "es": {"title": "TMS — Sensor de Nivel Rotativo para Silos", "summary": "Interruptor de nivel por paleta rotativa para silos y tolvas (polvo, granulados, cemento, plásticos). Carcasa IP65 de aluminio, paleta SUS304, 220 VAC / 24 VDC, opción hasta 200°C."},
            "fr": {"title": "TMS — Détecteur de Niveau à Palette Rotative", "summary": "Détecteur de niveau rotatif pour silos et trémies (poudres, granulés, ciment, plastiques). Boîtier aluminium IP65, palette SUS304, 220 VAC / 24 VDC, option haute temp. 200°C."},
            "it": {"title": "TMS — Livellostato a Elica Rotante", "summary": "Indicatore di livello a elica rotante per silos e tramogge (polveri, granuli, cemento, plastica). Custodia in alluminio IP65, elica SUS304, 220 VAC / 24 VDC."},
            "tr": {"title": "TMS — Motorlu Silo ve Seviye Sensörü", "summary": "Silo, bunker ve tanklarda toz, granül, çimento, tahıl ve plastik hammadde seviye kontrolü için IP65 alüminyum gövdeli, SUS304 paslanmaz kanatlı motorlu seviye şalteri. 220 VAC / 24 VDC, opsiyonel 200°C yüksek sıcaklık seçeneği."},
        },
    })

    items.append({
        "id": "tekon-pt-pz",
        "code": "PT-PZ",
        "slug": "pt-pz-piezoresistive-pressure-transmitter",
        "category": "pressure-transmitters",
        "group": "level-pressure",
        "sectors": ["chemical", "energy", "automotive", "food"],
        "sourcePage": 168,
        "isCustomModel": False,
        "images": [],
        "specs": [],
        "specsTable": [],
        "i18n": {
            "en": {"title": "PT-PZ — Piezoresistive Industrial Pressure Transmitter", "summary": "Compact stainless-steel piezoresistive pressure transmitter for liquid, gas, and steam systems. Range -1 bar to 1000 bar, 4–20 mA output, ±0.5% FS accuracy, 24 VDC supply, G 1/4\" process connection, DIN 43650 plug, IP65 protection."},
            "de": {"title": "PT-PZ — Piezoresistiver Druckmessumformer", "summary": "Kompakter Edelstahl-Druckmessumformer für Flüssigkeiten, Gase und Dampf. Bereich -1 bis 1000 bar, 4–20 mA Ausgang, ±0,5% FS Genauigkeit, 24 VDC, IP65."},
            "es": {"title": "PT-PZ — Transmisor de Presión Piezoresistivo", "summary": "Transmisor de presión industrial en acero inoxidable para líquidos, gases y vapor. Rango -1 a 1000 bar, salida 4–20 mA, precisión ±0,5% FS, 24 VDC, IP65."},
            "fr": {"title": "PT-PZ — Transmetteur de Pression Piézorésistif", "summary": "Transmetteur de pression industriel inox pour liquides, gaz et vapeur. Plage -1 à 1000 bar, sortie 4–20 mA, précision ±0,5% FS, 24 VDC, IP65."},
            "it": {"title": "PT-PZ — Trasmettitore di Pressione Piezoresistivo", "summary": "Trasmettitore di pressione compatto in acciaio inox per liquidi, gas e vapore. Campo -1…1000 bar, uscita 4–20 mA, precisione ±0,5% FS, IP65."},
            "tr": {"title": "PT-PZ — Piezorezistif Basınç Transmitteri", "summary": "Sıvı, gaz ve buhar sistemleri için kompakt paslanmaz gövdeli piezorezistif basınç transmitteri. -1…1000 bar aralık, 4–20 mA çıkış, ±%0,5 doğruluk, 24 VDC, IP65."},
        },
    })

    items.append({
        "id": "tekon-pt-fd",
        "code": "PT-FD",
        "slug": "pt-fd-flush-diaphragm-pressure-transmitter",
        "category": "pressure-transmitters",
        "group": "level-pressure",
        "sectors": ["food", "chemical", "ceramics", "energy"],
        "sourcePage": 168,
        "isCustomModel": False,
        "images": [],
        "specs": [],
        "specsTable": [],
        "i18n": {
            "en": {"title": "PT-FD — Flush Diaphragm Pressure Transmitter", "summary": "Hygienic flush-diaphragm pressure transmitter in AISI 316L stainless steel for viscous, slurry, food, and clogging-prone media. Range 0–200 bar (customizable), 4–20 mA output, 0.25% / 0.5% FS accuracy, G 1/2\" male, DIN 43650 Type A, IP65."},
            "de": {"title": "PT-FD — Frontbündiger Druckmessumformer", "summary": "Hygienischer frontbündiger Drucktransmitter aus AISI 316L für viskose und abrasiv-verschmutzende Medien. 0–200 bar, 4–20 mA, ±0,25% / 0,5% FS, G 1/2\", IP65."},
            "es": {"title": "PT-FD — Transmisor de Presión de Membrana Rasante", "summary": "Transmisor higiénico de membrana rasante en acero inoxidable AISI 316L para fluidos viscosos y alimentación. Rango 0–200 bar, 4–20 mA, ±0,25% / 0,5% FS, G 1/2\", IP65."},
            "fr": {"title": "PT-FD — Transmetteur de Pression à Membrane Affleurante", "summary": "Transmetteur hygiénique à membrane affleurante AISI 316L pour fluides visqueux et agroalimentaire. Plage 0–200 bar, 4–20 mA, ±0,25% / 0,5% FS, G 1/2\", IP65."},
            "it": {"title": "PT-FD — Trasmettitore di Pressione a Membrana Affacciata", "summary": "Trasmettitore igienico a membrana affacciata AISI 316L per fluidi viscosi e alimentari. Campo 0–200 bar, 4–20 mA, ±0,25% / 0,5% FS, IP65."},
            "tr": {"title": "PT-FD — Flush Diyaframlı Basınç Transmitteri", "summary": "Viskoz, tortulu ve gıda prosesleri için AISI 316L paslanmaz flush diyaframlı basınç transmitteri. 0–200 bar, 4–20 mA çıkış, ±%0,25 / %0,5 FS doğruluk, G 1/2\" erkek, IP65."},
        },
    })

    return items


def extract_products_images_drawings_specs(doc):
    print("3/4 -> Extracting true-alpha product photos, vector drawings & structured specsTable...")
    catalog = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))

    # Remove old entries if re-running idempotently
    existing_ids = {c["id"] for c in catalog}
    for ni in new_missing_electronic_items():
        if ni["id"] not in existing_ids:
            catalog.append(ni)

    # Clear old drawings so we regenerate cleanly
    for f in DIR_DRAW.glob("*.png"):
        f.unlink()

    # Group by sourcePage
    by_page = {}
    for item in catalog:
        by_page.setdefault(item["sourcePage"], []).append(item)

    # Pages that contain full-page single electronic device datasheets
    single_device_cats = {
        "head-transmitters", "rail-converters", "communication-adapters",
        "humidity-temperature-transmitters", "pid-temperature-controllers",
        "motorized-level-sensors", "handheld-thermometers", "surface-temperature-sensors"
    }

    for pn, items in sorted(by_page.items()):
        page = doc[pn - 1]
        p_rect = page.rect
        raw_blocks = [b for b in page.get_text("blocks") if b[6] == 0]

        # Extract ALL clean product images on this page with true SMask alpha
        page_imgs = []
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            w, h = img_info[2], img_info[3]
            if w < 70 and h < 70:
                continue
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            r0 = rects[0]
            # Filter out full-page background graphics, header banners, and footer logos
            if r0.width > p_rect.width * 0.88 and r0.height > p_rect.height * 0.75:
                continue
            if r0.y1 < 85 or r0.y0 > p_rect.height - 52:
                continue
            # Also skip decorative dark top header strips
            if r0.width > p_rect.width * 0.65 and r0.height < 140 and r0.y0 < 160:
                continue

            rgba = extract_img_rgba(doc, xref)
            if not rgba:
                continue
            rgba = strip_pure_white_bg(rgba, threshold=244)
            rgba = trim_rgba(rgba, pad=6)
            if rgba.width < 40 or rgba.height < 40:
                continue

            # Resize excessively huge PNGs for fast web loading (max 900px)
            if max(rgba.width, rgba.height) > 900:
                sc = 900 / max(rgba.width, rgba.height)
                rgba = rgba.resize((max(1, int(rgba.width * sc)), max(1, int(rgba.height * sc))), Image.Resampling.LANCZOS)

            fname = f"v2_p{pn:03d}_{xref}.png"
            rgba.save(DIR_PROD / fname, "PNG", optimize=True)
            page_imgs.append({
                "url": f"/catalog/products/{fname}",
                "x_center": (r0.x0 + r0.x1) / 2.0,
                "y_center": (r0.y0 + r0.y1) / 2.0,
                "rect": r0,
                "area": r0.width * r0.height,
            })

        # Sort items on page by their code Y position
        code_pos = []
        for it in items:
            cy = None
            cx = None
            code_u = it["code"].upper()
            for b in raw_blocks:
                bt = b[4].strip()
                if code_u in bt.upper() and b[1] > 75:
                    # Prefer blocks that actually start with code or are small labels
                    if bt.upper().startswith(code_u) or len(bt) < 30:
                        cy = (b[1] + b[3]) / 2.0
                        cx = (b[0] + b[2]) / 2.0
                        break
            code_pos.append((it, cx, cy))
        code_pos.sort(key=lambda x: x[2] if x[2] is not None else 9999)

        n = len(code_pos)
        page_text = page.get_text("text")

        # Extract table specs once if page has 1 single electronic device
        table_specs_page = []
        if n == 1 and code_pos[0][0]["category"] in single_device_cats:
            table_specs_page, _ = extract_table_specs(page)
            if len(table_specs_page) < 3:
                table_specs_page = parse_line_specs(page_text)

        for idx, (it, cx, cy) in enumerate(code_pos):
            cat = it["category"]
            code_u = it["code"].upper()

            # Clean TR description text artifacts
            if it["i18n"].get("tr", {}).get("summary"):
                it["i18n"]["tr"]["summary"] = clean_tr_text(it["i18n"]["tr"]["summary"])

            # Match exact product photo (preferring closest photo in Y AND left side for sensor pages)
            if page_imgs:
                if n == 1:
                    # Single device page: pick the largest photo (usually the main product hero shot!)
                    best_im = max(page_imgs, key=lambda im: im["area"])
                    it["images"] = [best_im["url"]]
                elif cat == "pressure-transmitters":
                    # P.168 has 2 pressure transmitters (top PT-PZ, bottom PT-FD)
                    ordered = sorted(page_imgs, key=lambda im: im["y_center"])
                    pick = ordered[min(idx, len(ordered) - 1)]
                    it["images"] = [pick["url"]]
                elif cy is not None:
                    # Find closest image vertically; prefer non-tiny images
                    best_im = min(page_imgs, key=lambda im: abs(im["y_center"] - cy) + (0.25 * abs(im["x_center"] - (cx or 150))))
                    it["images"] = [best_im["url"]]
                else:
                    pick = page_imgs[min(idx, len(page_imgs) - 1)]
                    it["images"] = [pick["url"]]

            # Crop crisp HIGH-DPI vector technical drawing / wiring diagram
            if n == 1 and cat in single_device_cats:
                # Special clean crops for wiring diagrams / dimensional drawings on electronic pages
                if cat in ("head-transmitters", "rail-converters", "humidity-temperature-transmitters", "pid-temperature-controllers", "motorized-level-sensors"):
                    # Crop bottom-right or bottom-center where BAĞLANTI ŞEMASI sits
                    clip = None
                    for b in raw_blocks:
                        if "BAĞLANTI ŞEMASI" in b[4].upper():
                            bx, by = b[0], b[1]
                            if bx > p_rect.width * 0.4:
                                clip = pymupdf.Rect(max(20, bx - 15), by - 5, p_rect.width - 18, min(p_rect.height - 46, by + 290))
                            else:
                                clip = pymupdf.Rect(20, by - 5, min(p_rect.width - 18, bx + 330), min(p_rect.height - 46, by + 230))
                            break
                    if not clip:
                        clip = pymupdf.Rect(24, 380, p_rect.width - 24, p_rect.height - 48)
                else:
                    clip = pymupdf.Rect(24, 95, p_rect.width - 24, p_rect.height - 52)
            elif cat == "pressure-transmitters":
                if code_u == "PT-PZ":
                    clip = pymupdf.Rect(295, 195, p_rect.width - 18, 430)
                else:
                    clip = pymupdf.Rect(295, 505, p_rect.width - 18, 760)
            else:
                # Multi-product page (TT/TR/custom): crop the exact horizontal band containing product photo + vector drawing (L, D, R)
                top_b = 92 if idx == 0 else ((code_pos[idx - 1][2] or 160) + (cy or 320)) / 2.0 - 22
                bot_b = (p_rect.height - 50) if idx == n - 1 else ((cy or 320) + (code_pos[idx + 1][2] or 600)) / 2.0 - 8
                y0 = max(86, min(top_b, (cy or 220) - 92))
                y1 = min(p_rect.height - 46, max(bot_b, (cy or 220) + 95))
                clip = pymupdf.Rect(20, y0, p_rect.width - 20, y1)

            pix = page.get_pixmap(dpi=220, clip=clip)
            draw_name = f"draw_{it['id']}.png"
            pix.save(DIR_DRAW / draw_name)
            it["drawing"] = f"/catalog/drawings/{draw_name}"
            it["technicalSlice"] = it["drawing"]

            # Populate rich structured specsTable!
            if cat in single_device_cats and table_specs_page:
                it["specsTable"] = table_specs_page
                # Ensure PID dimensions are exact if present
                meta = it.pop("_meta", None)
                if meta:
                    specs_map = {r["key"]: r for r in it["specsTable"]}
                    if "dimensions" in specs_map:
                        specs_map["dimensions"]["value"] = meta["dim"]
                    if "cutout" in specs_map:
                        specs_map["cutout"]["value"] = meta["cut"]
                    if "weight" in specs_map:
                        specs_map["weight"]["value"] = meta["wt"]
            elif cat == "pressure-transmitters":
                if code_u == "PT-PZ":
                    it["specsTable"] = [
                        {"key": "range", "label": {"en": "Pressure Range", "de": "Druckbereich", "es": "Rango de Presión", "fr": "Plage de Pression", "it": "Campo di Pressione", "tr": "Ölçüm Aralığı"}, "value": "-1 to 1000 bar (customizable)"},
                        {"key": "output", "label": {"en": "Output Signal", "de": "Ausgangssignal", "es": "Señal de Salida", "fr": "Signal de Sortie", "it": "Segnale di Uscita", "tr": "Çıkış Sinyali"}, "value": "4–20 mA (opt. 0–10 V)"},
                        {"key": "supply", "label": {"en": "Supply Voltage", "de": "Versorgungsspannung", "es": "Alimentación", "fr": "Alimentation", "it": "Alimentazione", "tr": "Besleme Gerilimi"}, "value": "24 VDC"},
                        {"key": "accuracy", "label": {"en": "Accuracy", "de": "Genauigkeit", "es": "Precisión", "fr": "Précision", "it": "Precisione", "tr": "Hassasiyet"}, "value": "±0.5% FS"},
                        {"key": "ambient", "label": {"en": "Operating Temp.", "de": "Betriebstemp.", "es": "Temp. Operación", "fr": "Temp. Fonctionnement", "it": "Temp. Operativa", "tr": "Çalışma Sıcaklığı"}, "value": "-40°C to +80°C"},
                        {"key": "process_conn", "label": {"en": "Process Connection", "de": "Prozessanschluss", "es": "Conexión Proceso", "fr": "Raccord Process", "it": "Attacco Processo", "tr": "Proses Bağlantısı"}, "value": "G 1/4\" Male (custom options)"},
                        {"key": "elec_conn", "label": {"en": "Electrical Conn.", "de": "Elektrischer Anschluss", "es": "Conexión Eléctrica", "fr": "Raccordement Électrique", "it": "Connessione Elettrica", "tr": "Elektriksel Bağlantı"}, "value": "DIN 43650 Type A"},
                        {"key": "protection", "label": {"en": "Protection Class", "de": "Schutzart", "es": "Protección", "fr": "Protection", "it": "Protezione", "tr": "Koruma Sınıfı"}, "value": "IP65"},
                    ]
                else:
                    it["specsTable"] = [
                        {"key": "range", "label": {"en": "Pressure Range", "de": "Druckbereich", "es": "Rango de Presión", "fr": "Plage de Pression", "it": "Campo di Pressione", "tr": "Ölçüm Aralığı"}, "value": "0 to 200 bar (customizable)"},
                        {"key": "output", "label": {"en": "Output Signal", "de": "Ausgangssignal", "es": "Señal de Salida", "fr": "Signal de Sortie", "it": "Segnale di Uscita", "tr": "Çıkış Sinyali"}, "value": "4–20 mA"},
                        {"key": "supply", "label": {"en": "Supply Voltage", "de": "Versorgungsspannung", "es": "Alimentación", "fr": "Alimentation", "it": "Alimentazione", "tr": "Besleme Gerilimi"}, "value": "12–30 VDC"},
                        {"key": "accuracy", "label": {"en": "Accuracy", "de": "Genauigkeit", "es": "Precisión", "fr": "Précision", "it": "Precisione", "tr": "Hassasiyet"}, "value": "0.25% FS / 0.5% FS"},
                        {"key": "ambient", "label": {"en": "Operating Temp.", "de": "Betriebstemp.", "es": "Temp. Operación", "fr": "Temp. Fonctionnement", "it": "Temp. Operativa", "tr": "Çalışma Sıcaklığı"}, "value": "-30°C to +80°C"},
                        {"key": "housing", "label": {"en": "Wetted Material", "de": "Gehäusematerial", "es": "Material", "fr": "Matériau", "it": "Materiale", "tr": "Muhafaza Malzemesi"}, "value": "AISI 316L Stainless Steel (Flush)"},
                        {"key": "process_conn", "label": {"en": "Process Connection", "de": "Prozessanschluss", "es": "Conexión Proceso", "fr": "Raccord Process", "it": "Attacco Processo", "tr": "Proses Bağlantısı"}, "value": "G 1/2\" Male (custom options)"},
                        {"key": "elec_conn", "label": {"en": "Electrical Conn.", "de": "Elektrischer Anschluss", "es": "Conexión Eléctrica", "fr": "Raccordement Électrique", "it": "Connessione Elettrica", "tr": "Elektriksel Bağlantı"}, "value": "DIN 43650 Type A"},
                        {"key": "protection", "label": {"en": "Protection Class", "de": "Schutzart", "es": "Protección", "fr": "Protection", "it": "Protezione", "tr": "Koruma Sınıfı"}, "value": "IP65"},
                    ]
            else:
                it["specsTable"] = build_default_sensor_specs(it)

            # Populate compact card specs (top 4 key-value highlights)
            it["specs"] = [
                {"key": r["label"]["en"], "val": r["value"]}
                for r in it["specsTable"][:4]
            ]

    # Save enriched catalog.json
    CATALOG_JSON.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"   Updated {len(catalog)} products with true-alpha images, drawings & full specsTable!")
    return catalog


def update_categories(catalog: list[dict]):
    print("4/4 -> Updating categories.json with counts, new categories & corporate cover photos...")
    cats = json.loads(CATEGORIES_JSON.read_text(encoding="utf-8"))
    cat_by_slug = {c["slug"]: c for c in cats}

    # Add missing categories if not already present
    extras = [
        {
            "slug": "pid-temperature-controllers",
            "group": "controllers-indicators",
            "codeRange": "EC144 – EC199CO",
            "sectors": ["plastics", "ceramics", "metallurgy", "packaging"],
            "label": {
                "en": "PID Temperature & Process Controllers",
                "de": "PID-Temperatur- & Prozessregler",
                "es": "Controladores PID de Temperatura y Proceso",
                "fr": "Régulateurs de Température PID",
                "it": "Regolatori di Temperatura PID",
                "tr": "PID Sıcaklık ve Proses Kontrol Cihazları",
            },
        },
        {
            "slug": "motorized-level-sensors",
            "group": "level-pressure",
            "codeRange": "TMS Series",
            "sectors": ["cement", "ceramics", "food", "plastics"],
            "label": {
                "en": "Rotary Paddle Level Switches",
                "de": "Drehflügel-Füllstandgrenzschalter",
                "es": "Sensores de Nivel Rotativos para Silos",
                "fr": "Détecteurs de Niveau à Palette Rotative",
                "it": "Livellostati a Elica Rotante",
                "tr": "Motorlu Silo & Seviye Sensörleri",
            },
        },
        {
            "slug": "pressure-transmitters",
            "group": "level-pressure",
            "codeRange": "PT-PZ / PT-FD",
            "sectors": ["chemical", "food", "energy", "automotive"],
            "label": {
                "en": "Piezoresistive & Flush Pressure Transmitters",
                "de": "Druckmessumformer & Frontbündige Sensoren",
                "es": "Transmisores de Presión y Membrana Rasante",
                "fr": "Transmetteurs de Pression Affleurants",
                "it": "Trasmettitori di Pressione",
                "tr": "Piezorezistif & Flush Basınç Transmitterleri",
            },
        },
    ]
    for ex in extras:
        if ex["slug"] not in cat_by_slug:
            cats.append(ex)
            cat_by_slug[ex["slug"]] = ex

    group_hero = {
        "thermocouples": "/catalog/corporate/cover_headed_tc.jpg",
        "rtd-pt100": "/catalog/corporate/cover_rtd_pt100.jpg",
        "transmitters-converters": "/catalog/corporate/cover_transmitters.jpg",
        "controllers-indicators": "/catalog/corporate/cover_pid_controllers.jpg",
        "level-pressure": "/catalog/corporate/cover_level_pressure.jpg",
        "portable-handheld": "/catalog/corporate/cover_surface_handheld.jpg",
        "hardware-thermowells": "/catalog/corporate/cover_thermocouples.jpg",
        "cables-connectors": "/catalog/corporate/cover_thermocouples.jpg",
        "custom-rd": "/catalog/corporate/cover_custom_rd.jpg",
    }

    for c in cats:
        slug = c["slug"]
        members = [p for p in catalog if p["category"] == slug]
        c["count"] = len(members)
        c["heroImage"] = group_hero.get(c["group"], "/catalog/corporate/cover_headed_tc.jpg")
        # Pick clean preview image from first member that has one
        preview = next((p["images"][0] for p in members if p.get("images")), "")
        c["previewImage"] = preview

    cats = [c for c in cats if c["count"] > 0]
    CATEGORIES_JSON.write_text(json.dumps(cats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"   Saved {len(cats)} active categories!")


def main():
    doc = pymupdf.open(PDF_PATH)
    extract_corporate_assets(doc)
    extract_clean_references(doc)
    catalog = extract_products_images_drawings_specs(doc)
    update_categories(catalog)
    print("\nALL DONE! Phase 1 pipeline completed successfully.")


if __name__ == "__main__":
    main()
