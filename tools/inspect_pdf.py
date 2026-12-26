import json
from pathlib import Path

pages = json.loads(Path("extracted_data/pages_raw.json").read_text(encoding="utf-8"))
for p in pages:
    pn = p["page"]
    if 115 <= pn <= 183 or pn in (9, 49, 50, 90, 95, 100, 105, 110):
        txt = " ".join(p["full_text"].split())
        print(f"P.{pn:03d} | {len(p['images']):2d}i | {txt[:150]}")
