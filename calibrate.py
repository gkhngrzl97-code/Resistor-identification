"""Өөрийн зургаар сургах:  samples/4K7/a.jpg, samples/220R/b.jpg ... гэж тавиад
python calibrate.py   ->  color_model.json (вэбсайт мөн ашиглана)"""
import glob
import json
import os
import re

import numpy as np

from pipeline import read_photo
from resistor_codes import value_to_colors
from resistor_vision import (PROTOTYPES, color_costs, crop_rotated, detect, find_bands, paper_color)

BASE = os.path.dirname(os.path.abspath(__file__))


def parse(name):
    m = re.fullmatch(r"(\d+)([RKM])(\d*)", name.upper())
    if not m:
        return None
    return round(float(f"{m[1]}.{m[3] or 0}") * {"R": 1, "K": 1e3, "M": 1e6}[m[2]], 4)


def main():
    seen, used, skipped = {}, 0, []
    for path in sorted(glob.glob(os.path.join(BASE, "samples", "*", "*"))):
        value = parse(os.path.basename(os.path.dirname(path)))
        if value is None:
            skipped.append(path)
            continue
        img = read_photo(path)
        found = [f for f in detect(img) if f["ok"]]
        bands = []
        if found:
            rect = max(found, key=lambda f: f["rect"][1][0] * f["rect"][1][1])["rect"]
            bands = find_bands(crop_rotated(img, rect), paper_color(img, rect))
        if len(bands) != 4:
            skipped.append(path)
            continue
        colors = value_to_colors(value)            # хүлцэл Gold гэж үзнэ
        # Зөв чиглэл = мэдэгдэж буй өнгөтэй илүү таарах нь
        best = min((bands, bands[::-1]),
                   key=lambda o: sum(color_costs(lab, PROTOTYPES)[c] for (_, lab), c in zip(o, colors)))
        for (_, lab), color in zip(best, colors):
            seen.setdefault(color, []).append(lab)
        used += 1
    model = {c: [[round(float(x), 1) for x in np.median(labs, axis=0)]] for c, labs in seen.items()}
    with open(os.path.join(BASE, "color_model.json"), "w", encoding="utf-8") as fh:
        json.dump(model, fh, indent=1)
    print(f"Ашигласан зураг: {used}, алгассан: {len(skipped)}")
    print("Сурсан өнгө:", ", ".join(f"{c}({len(v)})" for c, v in seen.items()) or "алга")
    for p in skipped:
        print("  алгассан:", p)


if __name__ == "__main__":
    main()
