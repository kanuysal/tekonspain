import json
import re
import pymupdf
from pathlib import Path

# 1. Clean ALL remaining Turkish spec keys & values in src/data/catalog.json
cat_path = Path("src/data/catalog.json")
cat = json.loads(cat_path.read_text(encoding="utf-8"))

KEY_DICT = {
    "güç tüketimi": ("power", {"en": "Power Consumption", "de": "Leistungsaufnahme", "es": "Consumo", "fr": "Consommation", "it": "Consumo", "tr": "Güç Tüketimi"}),
    "analog giriş tipleri": ("input", {"en": "Input Types", "de": "Eingangssignale", "es": "Tipos de Entrada", "fr": "Types d'Entrée", "it": "Tipi di Ingresso", "tr": "Analog Giriş Tipleri"}),
    "üniversal sensör girişi": ("input", {"en": "Universal Sensor Input", "de": "Universeller Sensoreingang", "es": "Entrada Universal", "fr": "Entrée Universelle", "it": "Ingresso Universale", "tr": "Üniversal Sensör Girişi"}),
    "giriş çözünürlüğü": ("resolution", {"en": "Input Resolution", "de": "Eingangsauflösung", "es": "Resolución de Entrada", "fr": "Résolution d'Entrée", "it": "Risoluzione Ingresso", "tr": "Giriş Çözünürlüğü"}),
    "çıkış çözünürlüğü": ("output_res", {"en": "Output Resolution", "de": "Ausgangsauflösung", "es": "Resolución de Salida", "fr": "Résolution de Sortie", "it": "Risoluzione Uscita", "tr": "Çıkış Çözünürlüğü"}),
    "tepki süresi": ("response", {"en": "Response Time", "de": "Ansprechzeit", "es": "Tiempo de Respuesta", "fr": "Temps de Réponse", "it": "Tempo di Risposta", "tr": "Tepki Süresi"}),
    "röle çıkışları": ("alarm", {"en": "Relay Outputs", "de": "Relaisausgänge", "es": "Salidas de Relé", "fr": "Sorties Relais", "it": "Uscite Relè", "tr": "Röle Çıkışları"}),
    "alarm çıkışları": ("alarm", {"en": "Alarm Outputs", "de": "Alarmausgänge", "es": "Salidas de Alarma", "fr": "Sorties d'Alarme", "it": "Uscite Allarme", "tr": "Alarm Çıkışları"}),
    "montaj vidası": ("mounting_screw", {"en": "Mounting Screw", "de": "Befestigungsschraube", "es": "Tornillo de Montaje", "fr": "Vis de Fixation", "it": "Vite di Fissaggio", "tr": "Montaj Vidası"}),
    "kanat tipi": ("paddle_type", {"en": "Paddle Type", "de": "Flügeltyp", "es": "Tipo de Paleta", "fr": "Type de Palette", "it": "Tipo di Elica", "tr": "Kanat Tipi"}),
    "prob uzunluğu": ("probe_len", {"en": "Probe Length", "de": "Fühlerlänge", "es": "Longitud de Sonda", "fr": "Longueur de Sonde", "it": "Lunghezza Sonda", "tr": "Prob Uzunluğu"}),
    "kontrol çıkışı": ("output", {"en": "Control Output", "de": "Regelausgang", "es": "Salida de Control", "fr": "Sortie de Régulation", "it": "Uscita di Controllo", "tr": "Kontrol Çıkışı"}),
    "doğruluk": ("accuracy", {"en": "Accuracy", "de": "Genauigkeit", "es": "Precisión", "fr": "Précision", "it": "Precisione", "tr": "Doğruluk"}),
    "calışma sıcaklığı": ("ambient", {"en": "Operating Temp.", "de": "Betriebstemp.", "es": "Temp. Operación", "fr": "Temp. de Fonctionnement", "it": "Temp. Operativa", "tr": "Çalışma Sıcaklığı"}),
    "çalışma sıcaklığı": ("ambient", {"en": "Operating Temp.", "de": "Betriebstemp.", "es": "Temp. Operación", "fr": "Temp. de Fonctionnement", "it": "Temp. Operativa", "tr": "Çalışma Sıcaklığı"}),
    "ekran": ("display", {"en": "Display", "de": "Anzeige", "es": "Pantalla", "fr": "Affichage", "it": "Display", "tr": "Ekran"}),
    "çözünürlük": ("resolution", {"en": "Resolution", "de": "Auflösung", "es": "Resolución", "fr": "Résolution", "it": "Risoluzione", "tr": "Çözünürlük"}),
    "hafıza": ("memory", {"en": "Memory Retention", "de": "Speichererhalt", "es": "Memoria", "fr": "Mémoire", "it": "Memoria", "tr": "Hafıza"}),
}

VAL_REPLACEMENTS = [
    (r"\bYıl\b", "yr"),
    (r"\byıl\b", "yr"),
    (r"\bYenileme\b", "writes"),
    (r"\byenileme\b", "writes"),
    (r"\bOrtam sıcaklık kompanzasyonu\b", "Cold junction comp."),
    (r"\bOtam sıcaklık kompanzasyonu\b", "Cold junction comp."),
    (r"\bHarici olarak bağlanmalıdır\.?\b", "External connection required"),
    (r"\bGiriş Terminallerine 250Ω direnç bağlanmalıdır\.?\b", "250Ω external shunt required"),
    (r"\bKuru kontak\b", "Dry contact"),
    (r"\bRöle\b", "Relay"),
    (r"\bröle\b", "relay"),
    (r"\bParalel\b", "Parallel"),
    (r"\bVidalı Terminal\b", "Screw Terminal"),
    (r"\bSıcaklık\b", "Temp"),
    (r"\bBağıl Nem\b", "RH"),
    (r"\bTermokupl\b", "TC"),
    (r"\bRezistans Termometre\b", "RTD"),
    (r"\bAkım\b", "Current"),
    (r"\bGerilim\b", "Voltage"),
    (r"\bÇıkış\b", "Output"),
    (r"\bGiriş\b", "Input"),
    (r"\bKontak\b", "Contact"),
    (r"\bAçma/Kapama Butonu\b", "Power Button"),
    (r"\bÖzelliği\b", ""),
    (r"\bBirim Seçebilme\b", "unit toggle"),
    (r"\bVar\b", "Yes"),
    (r"\bYok\b", "None"),
    (r"\bve\b", "&"),
    (r"\bBkz\b", "see"),
    (r"\b(Min/Max)\b", "Min/Max"),
    (r"\bStandart\b", "Standard"),
    (r"\bOpsiyonel\b", "Optional"),
    (r"\bYüksek Sıcaklık Seçeneği\b", "High-temp option"),
    (r"\b(toz ve su sıçramalarına karşı dayanıklı)\b", "(dust & splash resistant)"),
    (r"\bAlüminyum Alaşım\b", "Aluminum Alloy"),
    (r"\bBakalit\b", "Bakelite"),
    (r"\bDüz sap-L Prob\b", "Straight / L-Probe"),
    (r"\bYüzey probu\b", "Surface probe"),
    (r"\b(\d+)\s*gr\b", r"\1 g"),
    (r"\bTam Skala\b", "Full Scale"),
    (r"\bÇap\s*:\s*", "Ø"),
    (r"\bYükseklik\s*:\s*", "H: "),
    (r"\bGenişlik\s*:\s*", "W: "),
    (r"\bDerinlik\s*:\s*", "D: "),
    (r"\bEbat\s*:\s*", ""),
    (r"\s+", " "),
]

fixed_rows = 0
for it in cat:
    for r in it.get("specsTable", []):
        en_l = (r.get("label", {}).get("en") or "").lower()
        for tk, (canon, labels) in KEY_DICT.items():
            if tk in en_l:
                r["key"] = canon
                r["label"] = labels
                fixed_rows += 1
                break
        v = str(r.get("value", ""))
        orig_v = v
        for pat, rep in VAL_REPLACEMENTS:
            v = re.sub(pat, rep, v)
        v = v.strip(" ·,:")
        if v != orig_v:
            r["value"] = v
            fixed_rows += 1
    # Update compact card specs
    if it.get("specsTable"):
        it["specs"] = [{"key": r["label"]["en"], "val": r["value"]} for r in it["specsTable"][:4]]

# Also verify NO product has empty/broken image path
missing_imgs = 0
for it in cat:
    imgs = it.get("images") or []
    valid = [u for u in imgs if u and (Path("public") / u.lstrip("/")).exists()]
    if not valid:
        missing_imgs += 1
        # Try to fall back to the product's drawing if no standalone photo existed
        if it.get("drawing") and (Path("public") / it["drawing"].lstrip("/")).exists():
            it["images"] = [it["drawing"]]

cat_path.write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Polished {fixed_rows} spec label/value entries. Products without photo before fallback: {missing_imgs}")

# 2. Check generated PDF visually (if downloaded by browser verifier)
dl_pdf = Path(r"C:\Users\Serkan\.gemini\antigravity\brain\f0ec4b71-8797-44b1-be3f-7103896b82e1\browser_sandbox\downloads\Tekon-Technical-Catalog-EN.pdf")
if dl_pdf.exists():
    d = pymupdf.open(dl_pdf)
    print(f"Rendered PDF preview: {len(d)} pages")
    from PIL import Image
    imgs = []
    for i in range(len(d)):
        pix = d[i].get_pixmap(dpi=100)
        imgs.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
    cols = 3
    rows = (len(imgs) + cols - 1) // cols
    w, h = imgs[0].size
    sheet = Image.new("RGB", (cols * w + 20, rows * h + 20), (30, 35, 45))
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % cols) * w + 10, (i // cols) * h + 10))
    sheet.save("extracted_data/previews/pdf_verify_sheet.jpg", "JPEG", quality=86)
    print("Saved extracted_data/previews/pdf_verify_sheet.jpg")
