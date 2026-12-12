"""python pipeline.py зураг.jpg
Олон эсэргүүцэлтэй зургийг таньж, утга бүрээр бүлэглэн тоолж, байрлалыг нь зурагт тэмдэглэнэ."""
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
from resistor_vision import analyse, annotate, group_sheet, short, summarise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def read_photo(path):
    """Утасны эргэлт, кирилл нэртэй хавтсыг зөв уншина."""
    im = ImageOps.exif_transpose(Image.open(path))
    if im.mode in ("RGBA", "LA", "P"):                  # ил тод PNG -> цагаан дэвсгэр
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im); im = bg
    im = im.convert("RGB")
    img = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    s = 2400 / max(img.shape[:2])
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img


def write_png(path, img):
    """cv2.imwrite кирилл замд чимээгүй амжилтгүй болдог тул ингэж бичнэ."""
    cv2.imencode(".png", img)[1].tofile(path)


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def main():
    if len(sys.argv) < 2:
        sys.exit("Хэрэглээ: python pipeline.py зураг.jpg")
    img = read_photo(sys.argv[1])
    results = analyse(img)
    groups = summarise(results)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run = os.path.join(OUT, "results", stamp)
    unknown_dir = os.path.join(OUT, "unknown")
    os.makedirs(run, exist_ok=True)
    os.makedirs(unknown_dir, exist_ok=True)

    write_png(os.path.join(run, "annotated.png"), annotate(img, results))
    rows = []
    for r in results:
        name = f"resistor_{r['no']:02d}.png"
        write_png(os.path.join(run, name), r["crop"])
        ok = r["status"] == "ok"
        if not ok:
            write_png(os.path.join(unknown_dir, f"{stamp}_{name}"), r["crop"])
        rows.append([r["no"], name, format_ohm(r["value"]) if ok else "Unknown", " - ".join(r["colors"]),
                     r["tol"], r["bands"] or "", r["note"]])
    write_csv(os.path.join(run, "resistors.csv"), ["No", "Image", "Resistance", "Colors", "Tolerance", "Bands", "Note"], rows)
    write_csv(os.path.join(run, "summary.csv"), ["Resistance", "Count", "Positions"],
              [[g["name"], g["count"], " ".join(f"#{n}" for n in g["numbers"])] for g in groups])
    for g in groups:
        tag = short(g["value"]) if g["value"] is not None else "unknown"
        write_png(os.path.join(run, f"group_{tag}.png"), group_sheet(g, results))

    print(f"Нийт эсэргүүцэл: {len(results)}")
    for g in groups:
        where = ", ".join(f"№{n}" for n in g["numbers"])
        print(f"  {g['name']:>9} - {g['count']} ширхэг  ({where})")
    counter = Counter({g["value"]: g["count"] for g in groups if g["value"] is not None})
    unknown_n = sum(g["count"] for g in groups if g["value"] is None)
    if results:
        print("Excel:", log_counts(counter, unknown_n))
    print("Үр дүн (зураг, CSV, бүлэг бүрийн хуудас):", run)


if __name__ == "__main__":
    main()
