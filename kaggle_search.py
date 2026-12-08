import os
import pandas as pd
from kaggle.api.kaggle_api_extended import KaggleApi

BASE = os.path.dirname(os.path.abspath(__file__))

api = KaggleApi()
api.authenticate()

queries = ["resistor", "resistor color code", "resistor detection", "resistor band"]
seen = {}
for q in queries:
    for ds in api.dataset_list(search=q):
        seen[ds.ref] = ds

rows = []
for ref, ds in seen.items():
    rows.append({
        "ref": ref,
        "title": getattr(ds, "title", ""),
        "license": getattr(ds, "license_name", "?"),
        "size_MB": round((getattr(ds, "total_bytes", 0) or 0) / 1e6, 1),
        "downloads": getattr(ds, "download_count", 0),
        "url": f"https://www.kaggle.com/datasets/{ref}",
    })

df = pd.DataFrame(rows).sort_values("downloads", ascending=False)
out = os.path.join(BASE, "data", "kaggle_candidates.csv")
os.makedirs(os.path.dirname(out), exist_ok=True)
df.to_csv(out, index=False, encoding="utf-8-sig")

pd.set_option("display.max_colwidth", 60, "display.width", 200)
print(f"{len(df)} dataset олдлоо")
print(df[["ref", "license", "size_MB", "downloads"]].head(15).to_string(index=False))
print("Бүрэн жагсаалт:", out)