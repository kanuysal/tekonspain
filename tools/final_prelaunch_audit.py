import re
from pathlib import Path

LIMIT_BYTES = 25 * 1024 * 1024  # 25 MiB Cloudflare Pages limit

print("=== 1. CLOUDFLARE 25 MiB SINGLE-FILE LIMIT AUDIT ===")
for root_name in ("public", "dist"):
    root = Path(root_name)
    files = [f for f in root.rglob("*") if f.is_file()]
    oversized = [(f, f.stat().st_size) for f in files if f.stat().st_size > LIMIT_BYTES]
    largest = max(files, key=lambda f: f.stat().st_size)
    total_mb = sum(f.stat().st_size for f in files) / (1024 * 1024)
    print(f"{root_name}/: {len(files)} files, {total_mb:.2f} MB total, largest={largest.name} ({largest.stat().st_size/1024/1024:.2f} MB), >25MiB={len(oversized)}")
    assert not oversized, f"OVERSIZED FILES IN {root_name}: {oversized}"

print("\n=== 2. REQUIRED DIST OUTPUT FILES ===")
req_files = [
    "dist/favicon.svg",
    "dist/favicon.ico",
    "dist/apple-touch-icon.png",
    "dist/site.webmanifest",
    "dist/sitemap-index.xml",
    "dist/_routes.json",
    "dist/_headers",
    "dist/robots.txt",
]
for loc in ("en", "de", "es", "fr", "it", "tr"):
    req_files.append(f"dist/og/og-{loc}.jpg")

for rf in req_files:
    p = Path(rf)
    assert p.exists(), f"MISSING: {rf}"
    kb = p.stat().st_size / 1024
    if "/og/og-" in rf:
        assert kb < 250, f"OG TOO LARGE: {rf} = {kb:.1f} KB"
    print(f"  OK  {rf} ({kb:.1f} KB)")

print("\n=== 3. GENERATED HTML <head> & COOKIE BANNER INSPECTION ===")
sample_pages = [
    ("dist/es/index.html", "https://tekontech.eu/og/og-es.jpg", "Preferencias de Cookies"),
    ("dist/de/product/tt82-headed-thermocouples/index.html", "https://tekontech.eu/", "Cookie-"),
    ("dist/tr/about/index.html", "https://tekontech.eu/og/og-tr.jpg", "Çerez ve Depolama Tercihleri"),
]
for fp, og_expect, cookie_expect in sample_pages:
    txt = Path(fp).read_text(encoding="utf-8")
    head_m = re.search(r"<head>(.*?)</head>", txt, re.S)
    assert head_m, f"No <head> in {fp}"
    head = head_m.group(1)

    og_title = re.search(r'property="og:title"\s+content="([^"]+)"', head)
    og_desc = re.search(r'property="og:description"\s+content="([^"]+)"', head)
    og_img = re.search(r'property="og:image"\s+content="([^"]+)"', head)
    hreflangs = re.findall(r'rel="alternate"\s+hreflang="([^"]+)"', head)

    assert og_title, f"Missing og:title in {fp}"
    assert og_desc, f"Missing og:description in {fp}"
    assert og_img and og_img.group(1).startswith(og_expect), f"Bad og:image in {fp}: {og_img}"
    assert set(("en", "de", "es", "fr", "it", "tr", "x-default")).issubset(set(hreflangs)), f"Missing hreflangs in {fp}: {hreflangs}"
    assert cookie_expect in txt, f"Missing Cookie Banner in {fp}"

    print(f"\n  [{fp}]")
    print(f"    og:title       = {og_title.group(1)}")
    print(f"    og:description = {og_desc.group(1)[:90]}...")
    print(f"    og:image       = {og_img.group(1)}")
    print(f"    hreflang       = {hreflangs}")
    print(f"    cookie banner  = PRESENT ({cookie_expect})")

print("\nALL SECTION 5 & 6 PRE-LAUNCH AUDITS PASSED 100%!")
