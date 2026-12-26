import json
from pathlib import Path

# Collect ONLY paths actively referenced by the live app JSON files (catalog.json, categories.json, references.json)
used = set()
for name in ("catalog.json", "categories.json", "references.json"):
    p = Path("src/data") / name
    txt = p.read_text(encoding="utf-8")
    for part in txt.split('"'):
        if part.startswith("/catalog/"):
            used.add(part.lstrip("/").replace("/", "\\"))

removed_count = 0
removed_bytes = 0
for f in Path("public/catalog").rglob("*"):
    if not f.is_file():
        continue
    rel = str(f.relative_to(Path("public"))).replace("/", "\\")
    if rel not in used:
        removed_bytes += f.stat().st_size
        f.unlink()
        removed_count += 1

# Clean empty directories
for d in sorted(Path("public/catalog").rglob("*"), reverse=True):
    if d.is_dir() and not any(d.iterdir()):
        d.rmdir()

print(f"Removed {removed_count} orphaned files ({removed_bytes/1024/1024:.2f} MB freed!)")
remaining_bytes = sum(f.stat().st_size for f in Path("public/catalog").rglob("*") if f.is_file())
print(f"Remaining active public/catalog/ size: {remaining_bytes/1024/1024:.2f} MB")
