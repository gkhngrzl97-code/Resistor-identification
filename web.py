"""Вэбсайт (Pyodide) болон Python таних модулийн хоорондох холбоос."""
import base64
import json

import cv2
import numpy as np

from resistor_codes import format_ohm
from resistor_vision import Tracker, analyse, group_colors, summarise

TRACKER = Tracker()


def _bgr(buf, w, h):
    rgba = np.frombuffer(buf.to_py(), np.uint8).reshape(h, w, 4)
    a = rgba[..., 3:4].astype(np.float32) / 255          # downloaded PNG: ил тод хэсгийг цагаан дэвсгэр дээр тавина
    if a.min() < 1:
        rgba = (rgba[..., :3] * a + 255 * (1 - a)).astype(np.uint8)
        return cv2.cvtColor(rgba, cv2.COLOR_RGB2BGR)
    return cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)


def _url(img, width):
    if img.shape[1] > width:
        img = cv2.resize(img, (width, max(1, img.shape[0] * width // img.shape[1])), interpolation=cv2.INTER_AREA)
    return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", img)[1]).decode()


def _item(r):
    ok = r["status"] == "ok"
    return {"no": r.get("no", 1), "ok": ok, "name": format_ohm(r["value"]) if ok else "Unknown",
            "value": r["value"], "colors": r["colors"], "tol": r["tol"], "bands": r["bands"],
            "note": r["note"], "conf": round(r["confidence"], 2), "sharp": round(r.get("sharp", 1.0), 2), "box": r["box"], "crop": _url(r["crop"], 260)}


def photo(buf, w, h):
    """Зураг -> эсэргүүцэл бүрийн мэдээлэл + утгаар бүлэглэсэн тоо, байрлал, өнгө."""
    results = analyse(_bgr(buf, w, h))
    groups = summarise(results)
    colors = group_colors(groups)
    for g in groups:
        b, gr, r = colors[g["value"]]
        g["color"] = f"rgb({r},{gr},{b})"
    return json.dumps({"items": [_item(r) for r in results], "groups": groups})


def frame(buf, w, h):
    """Камерын кадр -> олдсон эсэргүүцэл (хаана ч байж болно) эсвэл null."""
    r = TRACKER.update(_bgr(buf, w, h))
    return "null" if r is None else json.dumps(_item(r))


def reset():
    TRACKER.rect = None
