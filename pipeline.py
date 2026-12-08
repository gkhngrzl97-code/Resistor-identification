"""python pipeline.py зураг.jpg"""
import csv
import datetime
import os
import sys
from collections import Counter

import cv2
import numpy as np
from PIL import Image, ImageOps

from excel_log import log_counts
from resistor_codes import format_ohm
from resistor_vision import analyse

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def read_photo(path):
    """Утасны эргэлт, кирилл нэртэй хавтсыг зөв уншина."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)


def write_png(path, img):
    """cv2.imwrite кирилл замд чимээгүй амжилтгүй болдог тул ингэж бичнэ."""
    cv2.imencode(".png", img)[1].tofile(path)


def main():
    if len(sys.argv) < 2:
        sys.exit("Хэрэглээ: python pipeline.py зураг.jpg")
    path = sys.argv[1]
    img = read_photo(path)
    vis, results = analyse(img)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run = os.path.join(OUT, "results", stamp)
    unknown = os.path.join(OUT, "unknown")
    os.makedirs(run, exist_ok=True)
    os.makedirs(unknown, exist_ok=True)
    write_png(os.path.join(run, "annotated.png"), vis)
    counter, unknown_n, rows = Counter(), 0, []
    for r in results:
        name = f"resistor_{r['no']:02d}.png"
        write_png(os.path.join(run, name), r["crop"])
        if r["status"] == "ok":
            counter[r["value"]] += 1
            label = format_ohm(r["value"])
        else:
            unknown_n += 1
            label = "Unknown"
            write_png(os.path.join(unknown, f"{stamp}_{name}"), r["crop"])
        rows.append([r["no"], name, label, " - ".join(r["colors"]), r["note"]])
        print(f"  #{r['no']}: {label:>8}  {' - '.join(r['colors'])} {r['note']}")
    with open(os.path.join(run, "result.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["No", "Image", "Resistance", "Colors", "Note"])
        w.writerows(rows)
    print("Тоолол:")
    for v, n in sorted(counter.items()):
        print(f"  {format_ohm(v)} - {n} ширхэг")
    print(f"  Танигдаагүй - {unknown_n} ширхэг")
    if results:
        print("Excel:", log_counts(counter, unknown_n))
    print("Үр дүн:", run)


if __name__ == "__main__":
    main()
