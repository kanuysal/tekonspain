from pathlib import Path

checks = [
    ("dist/index.html", ["https://tekontech.eu/og/og-en.jpg", 'hreflang="x-default"', "favicon.ico", "site.webmanifest"]),
    ("dist/es/index.html", ["https://tekontech.eu/og/og-es.jpg", 'og:locale" content="es_ES"', 'hreflang="de"', "tekon-cookie-banner", "Preferencias de Cookies", "application/ld+json"]),
    ("dist/tr/index.html", ["https://tekontech.eu/og/og-tr.jpg", 'og:locale" content="tr_TR"', "Çerez ve Depolama Tercihleri", "Çerez Tercihleri"]),
    ("dist/de/about/index.html", ["https://tekontech.eu/og/og-de.jpg", 'hreflang="fr"', "tekon-cookie-banner"]),
    ("dist/en/product/tt82-headed-thermocouples/index.html", ['"@type":"Product"', '"sku":"TT82"', 'og:type" content="product"', 'hreflang="es"']),
    ("dist/_routes.json", ['"include"', '"/index.html"', '"/og/*"']),
]

all_ok = True
for fp, needles in checks:
    txt = Path(fp).read_text(encoding="utf-8")
    miss = [n for n in needles if n not in txt]
    status = "PASS" if not miss else "FAIL"
    if miss:
        all_ok = False
    print(f"{status} {fp} | missing={miss}")

assert all_ok, "Some dist SEO checks failed!"
print("ALL DIST SEO CHECKS PASSED 100%!")
