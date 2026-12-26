import json
from pathlib import Path

# Find EVERY file in public/catalog/ actually referenced by src/ or src/data/
used = set()
for p in list(Path("src/data").glob("*.json")):
    txt = p.read_text(encoding="utf-8")
    for part in txt.split('"'):
        if part.startswith("/catalog/"):
            used.add(part.lstrip("/").replace("/", "\\"))

# Keep studio corporate covers in case needed
print(f"Total unique /catalog/ paths referenced in src/data/*.json: {len(used)}")

cat_root = Path("public/catalog")
unused_bytes = 0
unused_files = []
for f in cat_root.rglob("*"):
    if not f.is_file():
        continue
    rel = str(f.relative_to(Path("public"))).replace("/", "\\")
    if rel not in used:
        unused_bytes += f.stat().st_size
        unused_files.append(f)

print(f"Unused/orphaned files in public/catalog/: {len(unused_files)} files, {unused_bytes/1024/1024:.2f} MB")
by_dir = {}
for f in unused_files:
    d = f.parent.name
    by_dir[d] = by_dir.get(d, 0) + f.stat().st_size
for d, b in sorted(by_dir.items(), key=lambda x: -x[1]):
    print(f"  {d}: {b/1024/1024:.2f} MB unused")
