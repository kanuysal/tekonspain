import pymupdf
from pathlib import Path

doc = pymupdf.open("raw_assets/katalog_hq.pdf")

# Check tables and full text on sample electronic pages
sample_pages = [123, 126, 130, 131, 142, 155, 156, 157, 158, 159, 160, 161, 162, 163, 167, 168, 169, 175, 179]
for pn in sample_pages:
    page = doc[pn - 1]
    txt = page.get_text("text")
    print(f"\n================ PAGE {pn} ================")
    print(txt[:1600])
    tabs = page.find_tables()
    if tabs and tabs.tables:
        print(f"--- FOUND {len(tabs.tables)} TABLES ---")
        for ti, t in enumerate(tabs.tables[:2]):
            rows = t.extract()
            print(f"Table {ti}: {len(rows)} rows x {len(rows[0]) if rows else 0} cols")
            for r in rows[:5]:
                print("  ", r)
