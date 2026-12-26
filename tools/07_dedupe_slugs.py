import json
from pathlib import Path

p = Path("src/data/catalog.json")
cat = json.loads(p.read_text(encoding="utf-8"))
seen = set()
fixed = 0
for it in cat:
    s = it["slug"]
    if s in seen:
        suffix = it["id"].replace("tekon-", "")
        it["slug"] = f"{s}-{suffix}"
        fixed += 1
    seen.add(it["slug"])

p.write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Deduplicated {fixed} colliding slugs! Unique slugs: {len(seen)} / {len(cat)}")
