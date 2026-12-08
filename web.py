"""Вэбсайт (Pyodide) болон Python таних модулийн хоорондох холбоос."""
import base64
import json

import cv2
import numpy as np

from resistor_codes import format_ohm
from resistor_vision import analyse, recognise_aimed

def _bgr(buf, w, h):
    rgba = np.frombuffer(buf.to_py(), np.uint8).reshape(h, w, 4)
    return cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)


def _url(img, width):
    if img.shape[1] > width:
        img = cv2.resize(img, (width, max(1, img.shape[0] * width // img.shape[1])), interpolation=cv2.INTER_AREA)
    return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", img)[1]).decode()


def _item(r):
    ok = r["status"] == "ok"
    return {"no": r.get("no", 1), "ok": ok, "name": format_ohm(r["value"]) if ok else "Unknown",
            "value": r["value"], "colors": r["colors"], "note": r["note"], "crop": _url(r["crop"], 260)}


def photo(buf, w, h):
    vis, results = analyse(_bgr(buf, w, h))
    return json.dumps({"annotated": _url(vis, 1400), "items": [_item(r) for r in results]})


def frame(buf, w, h):
    return json.dumps(_item(recognise_aimed(_bgr(buf, w, h))))
