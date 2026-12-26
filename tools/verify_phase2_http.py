import re
import urllib.request

for path in [
    "/en/product/ec144-pid-controller",
    "/en/product/tt06-head-transmitters",
    "/en/product/tt82-headed-thermocouples",
    "/tr/product/ec144-pid-controller",
    "/en/",
    "/it/",
]:
    html = urllib.request.urlopen("http://localhost:4321" + path, timeout=15).read().decode("utf-8")
    imgs = re.findall(r'<img[^>]+src="([^"]+)"', html)
    draws = [i for i in imgs if "/drawings/" in i]
    tr_corp = [i for i in imgs if any(k in i for k in ("anatomy_thermocouple", "sheath_materials_chart", "seebeck_principle"))]
    studio = [i for i in imgs if "/img/" in i]
    print(f"{path} -> drawings={draws} | tr_corp={tr_corp} | studio_imgs={len(studio)}")

for loc in ["en", "de", "es", "fr", "it", "tr"]:
    for pg in ["/", "/about", "/contact"]:
        code = urllib.request.urlopen(f"http://localhost:4321/{loc}{pg}", timeout=15).status
        assert code == 200, f"FAIL {loc}{pg}: {code}"

print("ALL 18 CORE ROUTES (6 locales x /, /about, /contact) = HTTP 200 OK!")
