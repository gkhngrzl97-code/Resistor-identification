"""Камерын өнгийг сургах: утгыг нь мэддэг эсэргүүцлийг хүрээнд барьж, live_camera дотор t дарна."""
import json
import os
import re

import numpy as np

from resistor_codes import value_to_colors
from resistor_vision import GAINS, PROTOTYPES, color_costs, find_bands, recognise_aimed

BASE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(BASE, "camera_samples.json")
MODEL = os.path.join(BASE, "camera_model.json")


def parse_value(text):
    """'4k7', '4.7k', '220', '1M' -> Ohm. Буруу бол None."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([rkm]?)(\d*)", text.strip().lower())
    if not m or ("." in m[1] and m[3]):
        return None
    number = float(f"{m[1]}.{m[3]}" if m[3] else m[1])
    return round(number * {"": 1, "r": 1, "k": 1e3, "m": 1e6}[m[2]], 4)


def learned():
    if not os.path.exists(SAMPLES):
        return {}
    with open(SAMPLES, encoding="utf-8") as fh:
        return json.load(fh)


def teach(frame, value):
    """Амжилттай бол сурсан өнгөнүүд, эс бөгөөс None."""
    try:
        colors = value_to_colors(value)
    except (ValueError, KeyError):
        return None
    crop = recognise_aimed(frame, PROTOTYPES)["crop"]
    white = np.percentile(frame[::4, ::4].reshape(-1, 3), 92, axis=0)
    bands = find_bands(crop, white)
    if len(bands) != 4:
        return None
    best = min((bands, bands[::-1]), key=lambda order: min(
        sum(color_costs(lab * g, PROTOTYPES)[c] for (_, lab), c in zip(order, colors)) for g in GAINS))
    data = learned()
    for (_, lab), color in zip(best, colors):
        data[color] = (data.get(color, []) + [[round(float(x), 1) for x in lab]])[-15:]
    with open(SAMPLES, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    with open(MODEL, "w", encoding="utf-8") as fh:
        json.dump({c: [np.median(v, axis=0).round(1).tolist()] for c, v in data.items()}, fh, indent=1)
    return colors
