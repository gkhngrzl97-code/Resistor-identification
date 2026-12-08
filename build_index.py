import os
import re
import json
import pandas as pd
from resistor_codes import value_to_colors, format_ohm
from excel_log import standard_values

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "data", "raw_kaggle")

# Хүлцлийн кодыг өнгө рүү хөрвүүлэх (T5 = 5% = Gold)
TOL_COLOR = {1: "Brown", 2: "Red", 5: "Gold", 10: "Silver"}
UNIT = {"R": 1, "K": 1e3, "M": 1e6}


def parse_token(tok):
    """'1K2' -> 1200, '4R7' -> 4.7, '100K' -> 100000, '1M' -> 1e6. Таарахгүй бол None."""
    m = re.fullmatch(r"(\d+)([RKM])(\d*)", tok.upper())
    if not m:
        return None
    whole, unit, frac = m.groups()
    return round(float(f"{whole}.{frac or '0'}") * UNIT[unit], 4)


def jpgs(folder):
    return [f for f in os.listdir(folder) if f.lower().endswith((".jpg", ".jpeg", ".png"))]


rows = []

# ---------- 1. barrettotte: хавтасны нэр = найдвартай label ----------
src = os.path.join(RAW, "barrettotte__resistors")
for root, dirs, files in os.walk(src):
    name = os.path.basename(root)
    m = re.fullmatch(r"([45])B-(.+)-T(\d+)", name)      # жишээ: 4B-1K2-T5
    if not m:
        continue
    bands, tok, tol = int(m.group(1)), m.group(2), int(m.group(3))
    value = parse_token(tok)
    expected = ""
    if bands == 4 and value is not None and tol in TOL_COLOR:
        try:
            expected = " - ".join(value_to_colors(value, TOL_COLOR[tol]))
        except ValueError:
            expected = "(4 цагирагаар илэрхийлэх боломжгүй)"
    for f in jpgs(root):
        rows.append({"source": "barrettotte", "path": os.path.join(root, f),
                     "folder": name, "bands": bands, "value_ohm": value,
                     "tolerance_pct": tol, "expected_colors": expected,
                     "label_quality": "good" if value is not None else "unparsed"})

# ---------- 2. eralpozcan: label найдваргүй, зөвхөн дэмжих ----------
src = os.path.join(RAW, "eralpozcan__resistor-dataset")
for root, dirs, files in os.walk(src):
    name = os.path.basename(root)
    if root == src or not jpgs(root):
        continue
    tok = name.split("_")[0]
    value = parse_token(tok)
    for f in jpgs(root):
        rows.append({"source": "eralpozcan", "path": os.path.join(root, f),
                     "folder": name, "bands": None, "value_ohm": value,
                     "tolerance_pct": None, "expected_colors": "",
                     "label_quality": "weak" if value is not None else "unparsed"})

# ---------- 3. alptugaydin: segmentation (утгын label байхгүй) ----------
src = os.path.join(RAW, "alptugaydin__resistor-images-dataset-for-segmentation")
for root, dirs, files in os.walk(src):
    for f in jpgs(root):
        rows.append({"source": "alptugaydin", "path": os.path.join(root, f),
                     "folder": os.path.basename(root), "bands": None, "value_ohm": None,
                     "tolerance_pct": None, "expected_colors": "",
                     "label_quality": "segmentation_only"})

df = pd.DataFrame(rows)
out = os.path.join(BASE, "data", "dataset_index.csv")
df.to_csv(out, index=False, encoding="utf-8-sig")

# ---------- Тайлан ----------
print("Нийт зураг:", len(df))
print(df.groupby(["source", "label_quality"]).size().to_string())

# 80 төрлийн хэдийг нь barrettotte 4-band хамарч байна вэ?
our_vals = set(standard_values())
b4 = df[(df.source == "barrettotte") & (df.bands == 4)]
have = set(round(v, 4) for v in b4["value_ohm"].dropna())
print(f"\nbarrettotte 4-band: {len(have)} өөр утга, {len(b4)} зураг")
print(f"Манай 80 төрлөөс хамарсан: {len(our_vals & have)} / {len(our_vals)}")
missing = sorted(our_vals - have)
print("Дутуу:", [format_ohm(v) for v in missing])
extra = sorted(have - our_vals)
print("Манай жагсаалтад байхгүй (dataset-д байгаа):", [format_ohm(v) for v in extra])

# Label-ийн хавтас parse хийгдээгүй нэрс
bad = df[df.label_quality == "unparsed"]["folder"].unique()
print("\nParse хийгдээгүй хавтас:", list(bad)[:15])

# ---------- JSON болон README-г шалгах ----------
for root, dirs, files in os.walk(RAW):
    for f in files:
        p = os.path.join(root, f)
        if f.lower().endswith(".json") and os.path.getsize(p) < 80e6:
            try:
                j = json.load(open(p, encoding="utf-8"))
                keys = list(j.keys()) if isinstance(j, dict) else f"list[{len(j)}]"
                print(f"\nJSON {os.path.relpath(p, RAW)}: {keys}")
            except Exception as e:
                print(f"\nJSON {f}: уншиж чадсангүй ({e})")
        if f.lower().endswith(".md"):
            print(f"\n--- {f} (эхний 25 мөр) ---")
            print("".join(open(p, encoding="utf-8", errors="ignore").readlines()[:25]))

print("\nИндекс:", out)