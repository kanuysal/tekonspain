import json
import re
import shutil
from pathlib import Path

RAW_PAGES = Path("extracted_data/pages_raw.json")
TR_CATALOG = Path("src/data/catalog.tr.json")
IMG_SRC = Path("extracted_data/images")
REF_PUBLIC_DIR = Path("public/catalog/references")
DATA_DIR = Path("src/data")

REF_PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 28 Kategorinin 6 Dilli Endustriyelarsiv Tanimlari
CATEGORIES_I18N = {
    "headed-thermocouples": {
        "group": "thermocouples",
        "codeRange": "TT61 – TT93",
        "sectors": ["ceramics", "metallurgy", "cement", "energy"],
        "label": {
            "en": "Headed Thermocouples",
            "de": "Thermoelemente mit Anschlusskopf",
            "es": "Termopares con Cabezal",
            "fr": "Thermocouples à Tête",
            "it": "Termocoppie con Testa",
            "tr": "Kafalı Termokupllar"
        }
    },
    "bayonet-thermocouples": {
        "group": "thermocouples",
        "codeRange": "TT11 – TT63",
        "sectors": ["plastics", "packaging", "automotive"],
        "label": {
            "en": "Bayonet & Manifold Thermocouples",
            "de": "Bajonett- & Heißkanal-Thermoelemente",
            "es": "Termopares de Bayoneta y Colector",
            "fr": "Thermocouples Baïonnette & Manifold",
            "it": "Termocoppie a Baionetta",
            "tr": "Bayonet & Manifold Termokupllar"
        }
    },
    "portable-thermocouples": {
        "group": "thermocouples",
        "codeRange": "TT21 – TT28",
        "sectors": ["laboratory", "hvac", "general"],
        "label": {
            "en": "Portable & Probe Thermocouples",
            "de": "Tragbare & Kabel-Thermoelemente",
            "es": "Termopares Portátiles y de Sonda",
            "fr": "Thermocouples Portables",
            "it": "Termocoppie Portatili",
            "tr": "Portatif Termokupllar"
        }
    },
    "threaded-thermocouples": {
        "group": "thermocouples",
        "codeRange": "TT29 – TT64",
        "sectors": ["metallurgy", "food", "automotive", "energy"],
        "label": {
            "en": "Threaded & Melt Process Thermocouples",
            "de": "Einschraub- & Schmelze-Thermoelemente",
            "es": "Termopares Roscados y de Fundición",
            "fr": "Thermocouples à Raccord Fileté",
            "it": "Termocoppie Filettate",
            "tr": "Rekorlu & Özel Proses Termokupllar"
        }
    },
    "socket-m12-thermocouples": {
        "group": "thermocouples",
        "codeRange": "TT70 – TT90P",
        "sectors": ["food", "pharma", "hvac", "plastics"],
        "label": {
            "en": "DIN 43650 & M12 Connector Thermocouples",
            "de": "DIN 43650 & M12 Stecker-Thermoelemente",
            "es": "Termopares con Conector DIN 43650 y M12",
            "fr": "Thermocouples Connecteur DIN 43650 & M12",
            "it": "Termocoppie Connettore DIN 43650 & M12",
            "tr": "DIN 43650 Soket & M12 Termokupllar"
        }
    },
    "headed-rtd-pt100": {
        "group": "rtd-pt100",
        "codeRange": "TR61 – TR92",
        "sectors": ["chemical", "energy", "food", "hvac"],
        "label": {
            "en": "Headed RTD Pt100 Sensors",
            "de": "Widerstandsthermometer Pt100 mit Kopf",
            "es": "Termorresistencias RTD Pt100 con Cabezal",
            "fr": "Sondes RTD Pt100 à Tête",
            "it": "Termoresistenze Pt100 con Testa",
            "tr": "Kafalı Rezistans Termometreler (Pt100)"
        }
    },
    "bayonet-rtd-pt100": {
        "group": "rtd-pt100",
        "codeRange": "TR11 – TR63",
        "sectors": ["plastics", "packaging", "textile"],
        "label": {
            "en": "Bayonet & Machinery RTD Pt100",
            "de": "Bajonett-Widerstandsthermometer Pt100",
            "es": "Sondas Pt100 de Bayoneta y Maquinaria",
            "fr": "Sondes Pt100 Baïonnette",
            "it": "Sonde Pt100 a Baionetta",
            "tr": "Bayonet & Manifold Pt100 Sensörler"
        }
    },
    "portable-rtd-pt100": {
        "group": "rtd-pt100",
        "codeRange": "TR20 – TR28",
        "sectors": ["laboratory", "food", "calibration"],
        "label": {
            "en": "Cable & Surface RTD Pt100 Probes",
            "de": "Kabel- & Oberflächenfühler Pt100",
            "es": "Sondas Pt100 Portátiles y de Cable",
            "fr": "Sondes Pt100 à Câble",
            "it": "Sonde Pt100 Portatili",
            "tr": "Portatif & Kablolu Pt100 Sensörler"
        }
    },
    "threaded-rtd-pt100": {
        "group": "rtd-pt100",
        "codeRange": "TR43D – TR64",
        "sectors": ["marine", "energy", "machinery"],
        "label": {
            "en": "Threaded, Clamp & Magnetic RTD Pt100",
            "de": "Einschraub- & Magnet-Widerstandsthermometer",
            "es": "Sondas Pt100 Roscadas y Magnéticas",
            "fr": "Sondes Pt100 Filetées & Magnétiques",
            "it": "Sonde Pt100 Filettate",
            "tr": "Rekorlu, Kelepçeli & Mıknatıslı Pt100"
        }
    },
    "socket-m12-rtd-pt100": {
        "group": "rtd-pt100",
        "codeRange": "TR70 – TR90P",
        "sectors": ["food", "pharma", "sterilization"],
        "label": {
            "en": "Hygienic M12 & DIN 43650 RTD Pt100",
            "de": "Hygiene-Pt100 mit M12 & DIN 43650",
            "es": "Pt100 Higiénicos con Conector M12 y DIN",
            "fr": "Pt100 Hygiéniques M12 & DIN 43650",
            "it": "Pt100 Igienici M12 & DIN 43650",
            "tr": "Hijyenik Soketli & M12 Pt100 Sensörler"
        }
    },
    "head-transmitters": {
        "group": "transmitters-converters",
        "codeRange": "LT05 – TT17H (HART)",
        "sectors": ["automation", "energy", "chemical"],
        "label": {
            "en": "Head-Mount Programmable Transmitters",
            "de": "Kopftransmitter (4-20mA / HART)",
            "es": "Transmisores Programables de Cabezal",
            "fr": "Transmetteurs de Tête Programmables",
            "it": "Trasmettitori da Testa",
            "tr": "Kafa Tipi Programlanabilir Transmitterler"
        }
    },
    "rail-converters": {
        "group": "transmitters-converters",
        "codeRange": "UT17 – UT18",
        "sectors": ["automation", "energy"],
        "label": {
            "en": "DIN-Rail Signal Converters & Isolators",
            "de": "Hutschienen-Messumformer & Trennverstärker",
            "es": "Convertidores de Señal para Carril DIN",
            "fr": "Convertisseurs sur Rail DIN",
            "it": "Convertitori su Guida DIN",
            "tr": "Ray Tipi Sinyal Dönüştürücüler"
        }
    },
    "communication-adapters": {
        "group": "transmitters-converters",
        "codeRange": "CA02 – CA12",
        "sectors": ["automation"],
        "label": {
            "en": "Serial & USB Configuration Adapters",
            "de": "USB- & RS485-Konfigurationsadapter",
            "es": "Adaptadores de Comunicación Serie y USB",
            "fr": "Adaptateurs de Communication USB/RS485",
            "it": "Adattatori di Comunicazione",
            "tr": "Seri İletişim & Konfigürasyon Adaptörleri"
        }
    },
    "humidity-temperature-transmitters": {
        "group": "transmitters-converters",
        "codeRange": "HT13 – ST12",
        "sectors": ["food", "pharma", "hvac", "textile"],
        "label": {
            "en": "Relative Humidity & Temp Transmitters",
            "de": "Feuchte- & Temperaturmessumformer",
            "es": "Transmisores de Humedad Relativa y Temp.",
            "fr": "Transmetteurs d'Humidité et Température",
            "it": "Trasmettitori di Umidità e Temperatura",
            "tr": "Bağıl Nem ve Sıcaklık Transmitterleri"
        }
    },
    "pid-temperature-controllers": {
        "group": "controllers-indicators",
        "codeRange": "EC144 – EC199CO",
        "sectors": ["plastics", "ceramics", "packaging", "machinery"],
        "label": {
            "en": "PID Process & Temperature Controllers",
            "de": "PID-Temperatur- & Prozessregler",
            "es": "Controladores PID de Temperatura y Proceso",
            "fr": "Régulateurs de Température PID",
            "it": "Regolatori di Temperatura PID",
            "tr": "PID Sıcaklık ve Proses Kontrol Cihazları"
        }
    },
    "motorized-level-sensors": {
        "group": "level-pressure",
        "codeRange": "TMS Series",
        "sectors": ["cement", "ceramics", "food", "plastics"],
        "label": {
            "en": "Rotary Paddle Level Switches",
            "de": "Drehflügel-Füllstandgrenzschalter",
            "es": "Sensores de Nivel Rotativos para Silos",
            "fr": "Détecteurs de Niveau à Palette Rotative",
            "it": "Livellostati a Elica Rotante",
            "tr": "Motorlu Silo & Seviye Sensörleri"
        }
    },
    "pressure-transmitters": {
        "group": "level-pressure",
        "codeRange": "Piezoresistive / Flush",
        "sectors": ["chemical", "food", "energy", "hydraulics"],
        "label": {
            "en": "Piezoresistive & Flush Pressure Transmitters",
            "de": "Druckmessumformer & Frontbündige Sensoren",
            "es": "Transmisores de Presión y Membrana Rasante",
            "fr": "Transmetteurs de Pression Affleurants",
            "it": "Trasmettitori di Pressione",
            "tr": "Piezorezistif & Flush Basınç Transmitterleri"
        }
    },
    "thermowells": {
        "group": "hardware-thermowells",
        "codeRange": "TTW1 – TTW3",
        "sectors": ["energy", "chemical", "metallurgy"],
        "label": {
            "en": "Barstock & Flanged Thermowells",
            "de": "Schutzrohre (Einschraub / Flansch / Dampf)",
            "es": "Termopozos Roscados y Bridados",
            "fr": "Doigts de Gant Industriels",
            "it": "Pozzetti Termometrici",
            "tr": "Endüstriyel Thermowell Koruyucu Kılıflar"
        }
    },
    "connection-heads": {
        "group": "hardware-thermowells",
        "codeRange": "Type A / B / Ex-Proof / 316L",
        "sectors": ["chemical", "energy", "food"],
        "label": {
            "en": "Sensor Connection Heads (Ex-Proof / Hygienic)",
            "de": "Anschlussköpfe (Ex-Schutz / Edelstahl)",
            "es": "Cabezales de Conexión (ATEX / Inox)",
            "fr": "Têtes de Raccordement",
            "it": "Teste di Connessione",
            "tr": "Sensör Bağlantı Kafaları (Ex-Proof / Paslanmaz)"
        }
    },
    "ceramic-terminal-blocks": {
        "group": "hardware-thermowells",
        "codeRange": "SSK01002 – SSK07003",
        "sectors": ["ceramics", "energy"],
        "label": {
            "en": "Ceramic Terminal Blocks",
            "de": "Keramik-Anschlusssockel",
            "es": "Borneras Cerámicas de Alta Temperatura",
            "fr": "Borniers Céramiques",
            "it": "Morsettiere Ceramiche",
            "tr": "Seramik Bağlantı Klemensleri"
        }
    },
    "rtd-cables": {
        "group": "cables-connectors",
        "codeRange": "PTFE / Silicone / Fiberglass",
        "sectors": ["general", "automation"],
        "label": {
            "en": "RTD Pt100 Extension Cables",
            "de": "Widerstandsthermometer-Anschlussleitungen",
            "es": "Cables de Extensión para RTD Pt100",
            "fr": "Câbles pour Sondes RTD Pt100",
            "it": "Cavi per Termoresistenze Pt100",
            "tr": "Rezistans Termometre (Pt100) Kabloları"
        }
    },
    "thermocouple-cables": {
        "group": "cables-connectors",
        "codeRange": "Type K / J / T / S / N",
        "sectors": ["metallurgy", "ceramics", "automation"],
        "label": {
            "en": "Thermocouple Compensating Cables",
            "de": "Thermoelement-Ausgleichsleitungen",
            "es": "Cables de Compensación para Termopar",
            "fr": "Câbles de Compensation Thermocouple",
            "it": "Cavi di Compensazione Termocoppia",
            "tr": "Termokupl Kompanzasyon Kabloları"
        }
    },
    "high-temp-cables": {
        "group": "cables-connectors",
        "codeRange": "Up to 1200°C Silica / Ceramic",
        "sectors": ["ceramics", "metallurgy", "defense"],
        "label": {
            "en": "Ultra High-Temperature Cables (1200°C)",
            "de": "Hochtemperaturleitungen bis 1200°C",
            "es": "Cables de Ultra Alta Temperatura (1200°C)",
            "fr": "Câbles Très Haute Température (1200°C)",
            "it": "Cavi Alta Temperatura (1200°C)",
            "tr": "Yüksek Sıcaklık Kabloları (1200°C)"
        }
    },
    "standard-sockets": {
        "group": "cables-connectors",
        "codeRange": "IEC / Ceramic / Panel",
        "sectors": ["automation", "laboratory"],
        "label": {
            "en": "Thermocouple & RTD Connectors",
            "de": "Thermoelement- & RTD-Steckverbinder",
            "es": "Conectores para Termopar y RTD",
            "fr": "Connecteurs Thermocouple & RTD",
            "it": "Connettori Termocoppia & RTD",
            "tr": "Termokupl & RTD Konnektör ve Soketleri"
        }
    },
    "industrial-sockets": {
        "group": "cables-connectors",
        "codeRange": "2–5 Pin Multi-Pole",
        "sectors": ["automation", "defense"],
        "label": {
            "en": "Multi-Pin Industrial Metal Connectors",
            "de": "Mehrpolige Industrie-Metallsteckverbinder",
            "es": "Conectores Metálicos Industriales Multipin",
            "fr": "Connecteurs Industriels Multipolaires",
            "it": "Connettori Industriali Multipolari",
            "tr": "Özel Çok Pinli Endüstriyel Soketler"
        }
    },
    "surface-temperature-sensors": {
        "group": "portable-handheld",
        "codeRange": "WRNM-103 – 202A",
        "sectors": ["textile", "metallurgy", "plastics"],
        "label": {
            "en": "Surface & Roller Temperature Probes",
            "de": "Oberflächen- & Rollen-Temperaturfühler",
            "es": "Sondas de Temperatura Superficial y Rodillo",
            "fr": "Sondes de Température de Surface",
            "it": "Sonde di Temperatura Superficiale",
            "tr": "Yüzey Tipi Sıcaklık Sensörleri"
        }
    },
    "handheld-thermometers": {
        "group": "portable-handheld",
        "codeRange": "LYK 6802-II",
        "sectors": ["laboratory", "maintenance"],
        "label": {
            "en": "Digital Handheld Thermometers",
            "de": "Digitale Handthermometer",
            "es": "Termómetros Digitales Portátiles",
            "fr": "Thermomètres Numériques Portables",
            "it": "Termometri Digitali Portatili",
            "tr": "El Tipi Dijital Termometreler"
        }
    },
    "custom-engineered-sensors": {
        "group": "custom-rd",
        "codeRange": "Custom R&D / Defense / OEM",
        "sectors": ["defense", "ceramics", "food", "marine", "plastics"],
        "label": {
            "en": "Custom Engineered & Aerospace Sensors",
            "de": "Kundenspezifische & Luftfahrt-Sensorik",
            "es": "Sensores a Medida e Ingeniería Especial",
            "fr": "Capteurs Sur-Mesure & Aéronautique",
            "it": "Sensori Custom su Specifiche",
            "tr": "Özel Üretim & Ar-Ge Mühendislik Sensörleri"
        }
    }
}

# Otomatik Ozellik Yakalayici ve 6 Dilli Teknik Ozet Uretici
def extract_specs_and_translate(item: dict) -> dict:
    tr_text = (item["i18n"]["tr"]["title"] + " " + item["i18n"]["tr"]["summary"]).upper()
    code = item["code"]
    cat = item["category"]
    cat_meta = CATEGORIES_I18N.get(cat, CATEGORIES_I18N["custom-engineered-sensors"])

    # Teknik etiket cikarimi
    specs = []
    if "4-20MA" in tr_text or "TRANSMITTER" in tr_text or "TRANSMİTTER" in tr_text:
        specs.append({"key": "output", "val": "4–20 mA" + (" / HART" if "HART" in tr_text else "")})
    if "0-10V" in tr_text:
        specs.append({"key": "output", "val": "0–10 V / 4–20 mA"})
    if "M12" in tr_text:
        specs.append({"key": "connection", "val": "M12x1 / M12 Bayonet"})
    elif "1/2" in tr_text or "REKOR" in tr_text:
        specs.append({"key": "connection", "val": 'G 1/2" / Process Thread'})
    elif "TRI-CLAMP" in tr_text or "TRİ-CLAMP" in tr_text:
        specs.append({"key": "connection", "val": "Tri-Clamp Hygienic"})
    elif "FLANŞ" in tr_text:
        specs.append({"key": "connection", "val": "DIN / ANSI Flange"})
    elif "43650" in tr_text:
        specs.append({"key": "connection", "val": "DIN 43650 Plug"})

    if "SERAMİK" in tr_text or "KER-610" in tr_text or "KER-799" in tr_text or "SİALON" in tr_text:
        specs.append({"key": "sheath", "val": "KER-610 / KER-799 Alumina / SiAlON"})
    elif "PASLANMAZ" in tr_text or "316" in tr_text:
        specs.append({"key": "sheath", "val": "AISI 316L / 310 / Inconel 600"})

    if "EXPROOF" in tr_text or "EX-PROOF" in tr_text:
        specs.append({"key": "protection", "val": "Ex-Proof / Heavy-Duty Housing"})
    elif "IP67" in tr_text:
        specs.append({"key": "protection", "val": "IP67"})
    elif "IP65" in tr_text:
        specs.append({"key": "protection", "val": "IP65"})
    elif "IP54" in tr_text:
        specs.append({"key": "protection", "val": "IP54 Front / IP20"})

    if not specs:
        specs.append({"key": "standard", "val": "IEC 60584 / IEC 60751"})
        specs.append({"key": "customizable", "val": "Length (L), Diameter (D), Thread (R)"})

    item["specs"] = specs

    # Temiz baslik ve muhendislik aciklamasi (6 dil)
    is_custom = item.get("isCustomModel", False)
    tr_title_raw = item["i18n"]["tr"]["title"]

    if not is_custom:
        item["i18n"] = {
            "en": {
                "title": f"{code} — {cat_meta['label']['en']}",
                "summary": f"Industrial {cat_meta['label']['en'].lower()} model {code}, manufactured in-house to IEC/DIN standards with configurable immersion length (L), probe diameter (D), and process connection."
            },
            "de": {
                "title": f"{code} — {cat_meta['label']['de']}",
                "summary": f"Industrielles Modell {code} ({cat_meta['label']['de']}), gefertigt nach IEC/DIN-Normen mit frei konfigurierbarer Einbaulänge (L), Schutzrohrdurchmesser (D) und Prozessanschluss."
            },
            "es": {
                "title": f"{code} — {cat_meta['label']['es']}",
                "summary": f"Modelo industrial {code} ({cat_meta['label']['es']}), fabricado bajo normas IEC/DIN con longitud de inmersión (L), diámetro de vaina (D) y racor de proceso configurables a medida."
            },
            "fr": {
                "title": f"{code} — {cat_meta['label']['fr']}",
                "summary": f"Modèle industriel {code} ({cat_meta['label']['fr']}), fabriqué selon les normes IEC/DIN avec longueur d'immersion (L), diamètre (D) et raccord de process sur mesure."
            },
            "it": {
                "title": f"{code} — {cat_meta['label']['it']}",
                "summary": f"Modello industriale {code} ({cat_meta['label']['it']}), prodotto internamente secondo norme IEC/DIN con lunghezza d'immersione (L), diametro (D) e attacco al processo personalizzabili."
            },
            "tr": {
                "title": f"{code} — {cat_meta['label']['tr']}",
                "summary": item["i18n"]["tr"]["summary"] or f"IEC/DIN standartlarında özel boy (L), çap (D) ve bağlantı seçenekleriyle üretilen {code} modeli."
            }
        }
    else:
        # Ozel Uretim kartlari icin terim cevirici
        t_up = tr_title_raw.upper()
        feat_en, feat_de, feat_es = [], [], []
        if "EXPROOF" in t_up:
            feat_en.append("Ex-Proof Head"); feat_de.append("Ex-Schutzkopf"); feat_es.append("Cabezal Ex-Proof")
        if "TRI-CLAMP" in t_up or "TRİ-CLAMP" in t_up or "SÜTÇÜ" in t_up:
            feat_en.append("Hygienic Tri-Clamp"); feat_de.append("Hygiene-Tri-Clamp"); feat_es.append("Tri-Clamp Higiénico")
        if "BAYONET" in t_up:
            feat_en.append("Spring Bayonet"); feat_de.append("Bajonettverschluss"); feat_es.append("Bayoneta con Muelle")
        if "FLANŞ" in t_up:
            feat_en.append("Flanged Process"); feat_de.append("Flanschanschluss"); feat_es.append("Conexión Bridada")
        if "M12" in t_up:
            feat_en.append("M12 4-Pin"); feat_de.append("M12 4-Polig"); feat_es.append("Conector M12 4 Pines")
        if "43650" in t_up:
            feat_en.append("DIN 43650 Plug"); feat_de.append("DIN 43650 Stecker"); feat_es.append("Conector DIN 43650")
        if "GEMİCİ" in t_up:
            feat_en.append("Marine Heavy-Duty"); feat_de.append("Schiffsausführung"); feat_es.append("Grado Marino")
        if "PLAKA" in t_up:
            feat_en.append("Surface Plate"); feat_de.append("Oberflächenplatte"); feat_es.append("Placa Superficial")
        if "KELEPÇE" in t_up:
            feat_en.append("Pipe Clamp"); feat_de.append("Rohrschelle"); feat_es.append("Abrazadera de Tubo")
        if "TEFLON" in t_up:
            feat_en.append("PTFE Coated"); feat_de.append("PTFE-ummantelt"); feat_es.append("Recubierto en PTFE")

        sensor_base = "RTD Pt100" if "PT-100" in t_up or "PT100" in t_up else "Thermocouple"
        en_name = f"Custom {' '.join(feat_en)} {sensor_base}".strip() if feat_en else f"Custom {cat_meta['label']['en']} ({code})"
        de_name = f"Sonderausführung {' '.join(feat_de)} {sensor_base}".strip() if feat_de else f"Sonderbau {cat_meta['label']['de']} ({code})"
        es_name = f"Diseño Especial {sensor_base} {' '.join(feat_es)}".strip() if feat_es else f"Fabricación Especial {cat_meta['label']['es']} ({code})"

        item["i18n"] = {
            "en": {"title": en_name, "summary": f"Bespoke R&D sensor assembly ({code}) engineered to client drawings, harsh process media, and custom mounting geometry."},
            "de": {"title": de_name, "summary": f"Kundenspezifische Sonderanfertigung ({code}) aus eigener F&E-Fertigung nach Zeichnung oder Prozessanforderung."},
            "es": {"title": es_name, "summary": f"Sensor de fabricación especial ({code}) desarrollado a medida según plano técnico y condiciones extremas de proceso."},
            "fr": {"title": f"Fabrication Sur-Mesure {sensor_base} ({code})", "summary": f"Capteur spécial ({code}) conçu sur plan par notre département R&D pour environnements industriels exigeants."},
            "it": {"title": f"Esecuzione Speciale {sensor_base} ({code})", "summary": f"Sensore custom ({code}) progettato su specifica tecnica del cliente per processi industriali gravosi."},
            "tr": {"title": tr_title_raw, "summary": item["i18n"]["tr"]["summary"]}
        }

    return item

def extract_references():
    if not RAW_PAGES.exists():
        return []
    pages = json.loads(RAW_PAGES.read_text(encoding="utf-8"))
    refs = []
    seen_files = set()

    SECTOR_KEYWORDS = {
        "DEMİR ÇELİK": "metallurgy",
        "ALÜMİNYUM": "metallurgy",
        "GIDA": "food",
        "ENERJİ": "energy",
        "ÇİMENTO": "cement",
        "SAVUNMA": "defense",
        "SERAMİK": "ceramics",
        "KAĞIT": "general",
        "OTOMOTİV": "automotive",
        "TEKSTİL": "textile",
        "PLASTİK": "plastics",
        "ISIL İŞLEM": "metallurgy",
    }

    for p in pages:
        txt_up = p["full_text"].upper()
        if "REFERANSLAR" not in txt_up and "REFERENCES" not in txt_up:
            continue

        page_sectors = [sec for kw, sec in SECTOR_KEYWORDS.items() if kw in txt_up]
        if not page_sectors:
            page_sectors = ["general"]

        for img in p["images"]:
            fname = img["file"]
            w, h = img["width"], img["height"]
            # Tam sayfa arka planlarini veya minik ikonlari atla; sadece logo boyutlarini al
            if fname in seen_files or w > 1400 or h > 1000 or (w < 95 and h < 60):
                continue
            src = IMG_SRC / fname
            if src.exists():
                seen_files.add(fname)
                shutil.copy2(src, REF_PUBLIC_DIR / fname)
                refs.append({
                    "file": f"/catalog/references/{fname}",
                    "sectors": page_sectors,
                    "page": p["page"]
                })

    return refs

def main():
    products = json.loads(TR_CATALOG.read_text(encoding="utf-8"))
    enriched = [extract_specs_and_translate(p) for p in products]

    # Sadece urunu olan kategorileri sirali kaydet
    active_cats = []
    for slug, meta in CATEGORIES_I18N.items():
        count = sum(1 for p in enriched if p["category"] == slug)
        if count > 0:
            active_cats.append({
                "slug": slug,
                "count": count,
                **meta
            })

    refs = extract_references()

    (DATA_DIR / "catalog.json").write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "categories.json").write_text(json.dumps(active_cats, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "references.json").write_text(json.dumps(refs, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"BASARILI: {len(enriched)} urun (6 dil), {len(active_cats)} aktif kategori ve {len(refs)} referans logosu hazir!")

if __name__ == "__main__":
    main()