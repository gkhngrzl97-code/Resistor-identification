"""Эсэргүүцэл олох (OpenCV) + цагираг унших (neural.py дахь сургасан сүлжээ).
Олон эсэргүүцэлтэй зураг: цайвар, нэг өнгийн дэвсгэр, бие биедээ хүрэхгүй.
Камер: биеийг онилох хүрээнд тааруулна (дэвсгэр хамаагүй)."""
import cv2
import numpy as np

import neural
from resistor_codes import format_ohm

MIN_BODY_PX = 70          # биеийн урт үүнээс бага бол цагираг ялгагдахгүй
MIN_CONFIDENCE = 0.6      # үүнээс бага итгэлцэлтэй бол Unknown


def background_model(img):
    """Цаасны өнгийг (сүүдрийн налуутай нь) квадрат гадаргуугаар тооцно."""
    s = 240 / max(img.shape[:2])
    small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = (xx / w - .5).ravel(), (yy / h - .5).ravel()
    X = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], 1)
    Y = small.reshape(-1, 3).astype(np.float32)
    lum = Y.mean(1)
    keep = lum >= np.percentile(lum, 45)
    for _ in range(5):
        coef = np.linalg.lstsq(X[keep], Y[keep], rcond=None)[0]
        err = np.abs(Y - X @ coef).max(1)
        keep = err < max(12.0, float(np.percentile(err, 55)))
    return np.clip(X @ coef, 1, 255).reshape(h, w, 3).astype(np.float32)


def detect(img):
    """Эсэргүүцлийн биеүүдийг олно: [{'rect': minAreaRect, 'ok': bool}]."""
    H, W = img.shape[:2]
    s = min(1.0, 2000 / max(H, W))
    work = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
    h, w = work.shape[:2]
    bg = cv2.resize(background_model(work), (w, h))
    lab = cv2.cvtColor(work.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    blab = cv2.cvtColor(bg / 255, cv2.COLOR_BGR2LAB)
    d = lab - blab
    chroma = np.hypot(d[..., 1], d[..., 2])
    fg = ((cv2.GaussianBlur(-d[..., 0], (5, 5), 0) > 22) |
          (cv2.GaussianBlur(chroma, (5, 5), 0) > 13)).astype(np.uint8)
    # Цагаан цагираг цаастай нийлж биеийг таслахаас сэргийлж цоорхойг нөхнө
    gap = max(5, int(0.014 * max(h, w))) | 1
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (gap, gap)))

    # Ойроос дарсан үед цоорхой том байдаг тул биеийн зузаантай харьцуулж дахин нөхнө
    dist = cv2.distanceTransform(fg, cv2.DIST_L2, 5)
    thick = 2 * float(dist.max())
    if thick > 3.5 * gap:
        k = int(min(thick, 0.3 * max(h, w)) * 0.3) | 1
        padded = cv2.copyMakeBorder(fg, k, k, k, k, cv2.BORDER_CONSTANT)
        padded = cv2.morphologyEx(padded, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
        fg = padded[k:-k, k:-k]

    n, lbl, stats, _ = cv2.connectedComponentsWithStats(fg)
    found = []
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        if area < (0.012 * max(h, w)) ** 2 or area > 0.4 * h * w:
            continue
        m = np.pad((lbl[y:y + bh, x:x + bw] == i).astype(np.uint8), 2)
        # Утсыг биеийн зузаантай харьцуулж арилгана (хол, ойр аль ч зурагт ажиллана)
        thick = cv2.distanceTransform(m, cv2.DIST_L2, 5).max() * 2
        if thick < max(8, 0.008 * max(h, w)):
            continue
        k = max(3, int(thick * 0.55)) | 1
        body = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
        cnts, _ = cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        c = max(cnts, key=cv2.contourArea)
        (cx, cy), (rw, rh), ang = cv2.minAreaRect(c)
        long_, short_ = max(rw, rh), min(rw, rh)
        if short_ < 8 or long_ / short_ < 1.4:
            continue
        ok = long_ / short_ < 5 and cv2.contourArea(c) / (rw * rh) > 0.6
        rect = (((cx + x - 2) / s, (cy + y - 2) / s), (rw / s, rh / s), ang)
        found.append({"rect": rect, "ok": bool(ok)})
    found.sort(key=lambda f: (round(f["rect"][0][1] / (H / 6)), f["rect"][0][0]))
    return found


def crop_rotated(img, rect, pad=0.0):
    """Эх (бүрэн нягтралтай) зургаас урт тэнхлэгийг хэвтээ болгож тайрна."""
    (cx, cy), (w, h), ang = rect
    if w < h:
        w, h = h, w
        ang += 90
    cw, ch = max(1, int(w * (1 + pad))), max(1, int(h * (1 + pad)))
    M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    M[0, 2] += cw / 2 - cx
    M[1, 2] += ch / 2 - cy
    return cv2.warpAffine(img, M, (cw, ch), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def read_crop(crop):
    """Хэвтээ тайрсан биеэс утгыг уншина: dict(status, value, colors, note, crop, confidence)."""
    result = {"status": "unknown", "value": None, "colors": [], "note": "", "crop": crop, "confidence": 0.0}
    out = neural.read(crop)
    if out is None:
        result["note"] = "4 цагираг ялгагдсангүй"
        return result
    value, colors, confidence, flipped = out
    result["confidence"] = confidence
    if flipped:
        result["crop"] = cv2.rotate(crop, cv2.ROTATE_180)   # хүлцэл баруун талд харагдана
    if confidence >= MIN_CONFIDENCE:
        result.update(status="ok", value=value, colors=colors)
    elif confidence >= 0.2:
        result["note"] = f"эргэлзээтэй, магадгүй {format_ohm(value)} ({confidence:.0%})"
    else:
        result["note"] = "өнгө тодорхойгүй"
    return result


def recognise(img, rect):
    crop = crop_rotated(img, rect)
    if max(crop.shape[:2]) < MIN_BODY_PX:
        return {"status": "unknown", "value": None, "colors": [], "crop": crop, "confidence": 0.0,
                "note": "хэт жижиг: ойртуулж дарна уу"}
    return read_crop(crop)


def aim_box(width, height):
    """Камерын кадрын голд байх онилох хүрээ (x0, y0, x1, y1)."""
    bw = int(width * 0.26)
    bh = int(bw / 3.2)
    x0, y0 = (width - bw) // 2, (height - bh) // 2
    return x0, y0, x0 + bw, y0 + bh


def recognise_aimed(frame):
    """Хүрээнд тааруулж барьсан эсэргүүцлийг уншина (гарт барьж болно)."""
    x0, y0, x1, y1 = aim_box(frame.shape[1], frame.shape[0])
    center, size = ((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0, y1 - y0)

    def sharpness(angle):          # цагираг босоо болсон үед баганын ялгаа хамгийн тод
        c = crop_rotated(frame, (center, size, angle)).astype(np.float32)
        h = c.shape[0]
        return float(np.abs(np.diff(c[h // 4:3 * h // 4].mean(0), axis=0)).sum())

    angle = max(range(-14, 15, 2), key=sharpness)
    return read_crop(crop_rotated(frame, (center, size, angle)))


def analyse(img):
    """Бүтэн зураг -> (тэмдэглэсэн зураг, эсэргүүцэл бүрийн үр дүн)."""
    vis, results = img.copy(), []
    t = max(2, max(img.shape[:2]) // 600)
    for i, item in enumerate(detect(img), 1):
        if item["ok"]:
            r = recognise(img, item["rect"])
        else:
            r = {"status": "unknown", "value": None, "colors": [], "crop": crop_rotated(img, item["rect"]),
                 "note": "хэлбэр тодорхойгүй (давхацсан/наалдсан байж магадгүй)"}
        r["no"] = i
        results.append(r)
        box = cv2.boxPoints(item["rect"]).astype(np.int32)
        color = (0, 170, 0) if r["status"] == "ok" else (0, 0, 255)
        cv2.polylines(vis, [box], True, color, t)
        label = f"{i}: {short(r['value'])}" if r["status"] == "ok" else f"{i}: ?"
        org = (int(box[:, 0].min()), max(20, int(box[:, 1].min()) - 2 * t))
        cv2.putText(vis, label, org, cv2.FONT_HERSHEY_SIMPLEX, t * 0.35, color, t)
    return vis, results


def short(v):
    """OpenCV Ω тэмдэг зурж чаддаггүй тул ASCII шошго."""
    return f"{v/1e6:g}M" if v >= 1e6 else f"{v/1e3:g}k" if v >= 1e3 else f"{v:g}R"
