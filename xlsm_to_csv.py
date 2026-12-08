import os
import sys
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "data", "resistor_dataset.xlsx")
out_dir = os.path.join(BASE, "data", "csv")
os.makedirs(out_dir, exist_ok=True)

sheets = pd.read_excel(src, sheet_name=None, engine="openpyxl")

stem = os.path.splitext(os.path.basename(src))[0]
for name, df in sheets.items():
    path = os.path.join(out_dir, f"{stem}__{name}.csv")
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"{name}: {len(df)} мөр -> {path}")