"""Эсэргүүцэл олох (OpenCV) + цагираг унших (neural.py дахь сургасан сүлжээ).

analyse(img)  : олон эсэргүүцэлтэй зураг (цайвар дэвсгэр дээр тарсан)
Tracker       : камер. Эсэргүүцлийг гартаа барьсан ч, хаана ч байсан бүтэн биеийг нь олж дагана."""
import cv2
import numpy as np

import neural
from resistor_codes import format_ohm

MIN_BODY_PX = 60          # биеийн урт үүнээс бага бол цагираг ялгагдахгүй
MIN_CONFIDENCE = 0.4      # үүнээс бага итгэлцэлтэй бол Unknown
MIN_STRUCTURE = 0.25      # камер: энэ оноогоос бага бол "эсэргүүцэл алга"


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
    # Мод, даавуу зэрэг ЗУРАГТАЙ дэвсгэр: гэрэлтүүлгийн ялгаа биш, зөвхөн өнгөний (chroma) ялгаагаар ялгана
    if float(np.median(np.abs(d[..., 0]))) > 2.5:                    # дэвсгэр жигд биш (мод, даавуу)
        med = np.median(lab.reshape(-1, 3), 0)
        dm = lab - med
        cm = np.hypot(dm[..., 1], dm[..., 2])
        fg = ((cv2.GaussianBlur(cm, (5, 5), 0) > 22) | (cv2.GaussianBlur(-dm[..., 0], (5, 5), 0) > 45)).astype(np.uint8)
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

    # Биеийн дотор үлдсэн цоорхойг (цагаан/бөгс өнгөтэй цагираг) бүрэн дүүргэнэ
    cs, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(fg, cs, -1, 1, -1)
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
        if short_ < 8 or long_ / short_ < 1.4 or long_ / short_ > 5:   # >5: текст, шугам, утас
            continue
        ok = long_ / short_ < 5 and cv2.contourArea(c) / (rw * rh) > 0.6
        rect = (((cx + x - 2) / s, (cy + y - 2) / s), (rw / s, rh / s), ang)
        found.append({"rect": rect, "ok": bool(ok)})
    found.sort(key=lambda f: (round(f["rect"][0][1] / (H / 6)), f["rect"][0][0]))
    return found


def crop_rotated(img, rect, pad=0.0, interp=cv2.INTER_CUBIC):
    """Эх (бүрэн нягтралтай) зургаас урт тэнхлэгийг хэвтээ болгож тайрна."""
    (cx, cy), (w, h), ang = rect
    if w < h:
        w, h = h, w
        ang += 90
    cw, ch = max(1, int(w * (1 + pad))), max(1, int(h * (1 + pad)))
    M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    M[0, 2] += cw / 2 - cx
    M[1, 2] += ch / 2 - cy
    return cv2.warpAffine(img, M, (cw, ch), flags=interp, borderMode=cv2.BORDER_REPLICATE)


def _stripes(img, rect):
    """Хурдан шүүлт: тайралтад 3-5 нарийн, өнгөөрөө ялгарах цагираг шиг зураас байна уу (0..1).
    Текст, ирмэг, арьсыг (олон зураас, эсвэл огт байхгүй) хасна."""
    c = crop_rotated(img, rect, interp=cv2.INTER_LINEAR)
    h = c.shape[0]
    if h < 4 or c.shape[1] < 8:
        return 0.0
    c = cv2.resize(c[h // 4:3 * h // 4], (64, 4), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(c.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    prof = np.median(lab, axis=0)
    dev = np.linalg.norm((prof - np.median(prof, axis=0)) * np.array([0.5, 1.0, 1.0], np.float32), axis=1)
    dev = np.convolve(dev, np.ones(3) / 3, mode="same")
    dev[:2] = dev[-2:] = 0
    peak = float(dev.max())
    if peak < 0.06:
        return 0.0
    segs, start = [], None
    for i, on in enumerate(list(dev > 0.28 * peak) + [False]):
        if on and start is None:
            start = i
        if not on and start is not None:
            if i - start <= 10:
                segs.append((start, i))
            start = None
    if not 3 <= len(segs) <= 6:
        return 0.0
    flat = float(np.median(dev))
    return min(peak / 0.25, 1.0) * (1 - min(flat / peak, 1.0))


def _structure(img, rect):
    """Сүлжээгээр: цагираг шиг бүтэцтэй бөгөөд хүчинтэй утга гарах магадлалтай эсэх."""
    p = neural.column_probs(crop_rotated(img, rect))
    s = neural.structure_score(p)
    if s < 0.2:
        return 0.1 * s
    out = neural.value_scores_from(p)
    if out is None:
        return 0.0
    scores = out[0]
    z = float(scores.sum())
    fit = min(1.0, (z / 0.01) ** 0.5)
    return s * fit * (0.5 + 0.5 * float(scores.max()) / max(z, 1e-12))


def _best(img, rects, small=None, scale=1.0, shortlist=5):
    """Олон тайралтаас хурдан ялгаралтаар шүүж, сүлжээгээр хамгийн сайныг нь сонгоно."""
    probe = small if small is not None else img
    ranked = sorted(rects, key=lambda r: -_stripes(probe, _scaled(r, scale) if small is not None else r))
    best, best_score = None, -1.0
    for r in ranked[:shortlist]:
        score = _structure(img, r)
        if score > best_score:
            best, best_score = r, score
    return best, best_score


def _scaled(rect, k):
    (cx, cy), (w, h), a = rect
    return ((cx * k, cy * k), (w * k, h * k), a)


def refine_rect(img, rect):
    """detect()-ийн тэгш өнцөгтийг эргэлт, урт, өргөнөөр бага зэрэг хөдөлгөж хамгийн сайн таарахыг олно."""
    (cx, cy), (w, h), a = rect
    if w < h:
        w, h, a = h, w, a + 90
    variants = [((cx, cy), (w * sl, h * sh), a + da)
                for da in (-8, -4, 0, 4, 8) for sl in (0.9, 1.0, 1.12) for sh in (1.0, 1.2)]
    best, _ = _best(img, variants, shortlist=4)
    return best or rect


def _propose(small, top=70):
    """Бүх байрлал, эргэлт, хэмжээгээр цагираг шиг зураастай цонхнуудыг вектороор хурдан шүүнэ.
    Буцаах нь: [(оноо, (төв x, y), (урт, өндөр), өнцөг)] жижиг зургийн координатад."""
    h, w = small.shape[:2]
    S = int(np.hypot(h, w)) + 2
    lab0 = cv2.cvtColor(small.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    ones = np.ones((h, w), np.float32)
    weight = np.array([0.5, 1.0, 1.0], np.float32)
    found = []
    for ang in range(0, 180, 8):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        M[0, 2] += S / 2 - w / 2
        M[1, 2] += S / 2 - h / 2
        lab = cv2.warpAffine(lab0, M, (S, S), flags=cv2.INTER_LINEAR)
        valid = cv2.warpAffine(ones, M, (S, S), flags=cv2.INTER_NEAREST)
        inv = cv2.invertAffineTransform(M)
        for frac in SIZES:
            Lw = frac * max(h, w)
            Lh = Lw / 3.2
            if Lw > S or Lh < 5:
                continue
            band = cv2.boxFilter(lab, -1, (1, max(1, int(Lh / 2))))
            vband = cv2.boxFilter(valid, -1, (1, int(Lh))) > 0.99
            xs = np.arange(0, S - int(Lw), max(2, int(Lw / 5)))
            ys = np.arange(int(Lh / 2), S - int(Lh / 2), max(2, int(Lh / 3)))
            if len(xs) == 0 or len(ys) == 0:
                continue
            gx, gy = np.meshgrid(xs, ys)
            gx, gy = gx.ravel(), gy.ravel()
            ok = vband[gy, gx] & vband[gy, gx + int(Lw) - 1]
            gx, gy = gx[ok], gy[ok]
            if len(gx) == 0:
                continue
            cols = gx[:, None] + np.linspace(0, Lw - 1, 64).astype(int)[None, :]
            prof = band[gy[:, None], cols]                                   # (n,64,3)
            dev = np.linalg.norm((prof - np.median(prof, axis=1, keepdims=True)) * weight, axis=2)
            dev = (dev + np.roll(dev, 1, 1) + np.roll(dev, -1, 1)) / 3
            dev[:, :2] = 0
            dev[:, -2:] = 0
            peak = dev.max(1)
            mask = dev > 0.28 * peak[:, None]
            runs = (mask[:, 1:] & ~mask[:, :-1]).sum(1) + mask[:, 0]
            flat = np.median(dev, axis=1) / np.maximum(peak, 1e-6)
            score = np.where((peak > 0.06) & (runs >= 3) & (runs <= 6) & (mask.sum(1) <= 30),
                             np.minimum(peak / 0.25, 1.0) * (1 - np.minimum(flat, 1.0)) * np.clip(1 - (mask.sum(1) - 12) / 18.0, 0.05, 1.0), 0.0)
            for i in np.argsort(-score)[:6]:
                if score[i] <= 0:
                    break
                cx, cy = inv @ np.array([gx[i] + Lw / 2, gy[i], 1.0])
                found.append((float(score[i]), (float(cx), float(cy)), (Lw, Lh), float(ang)))
    found.sort(key=lambda t: -t[0])
    picked = []
    for sc, c, sz, ang in found:             # ойролцоо давхардлыг хасна
        if all(np.hypot(c[0] - p[1][0], c[1] - p[1][1]) > 0.25 * sz[0] or abs((ang - p[3] + 90) % 180 - 90) > 16
               for p in picked):
            picked.append((sc, c, sz, ang))
        if len(picked) >= top:
            break
    return picked


def _result(img, rect, views=3):
    result = read_crop(crop_rotated(img, rect), views)
    result["rect"] = rect
    result["box"] = cv2.boxPoints(rect).astype(int).tolist()
    return result


SIZES = (0.10, 0.13, 0.17, 0.22, 0.28, 0.36, 0.46)      # биеийн урт / кадрын урт


def locate(frame, prev=None):
    """Кадрын аль ч хэсэгт, ямар ч эргэлттэй байгаа эсэргүүцлийг олно. (rect, оноо) буцаана."""
    H, W = frame.shape[:2]
    k = min(1.0, 480 / max(H, W))
    small = cv2.resize(frame, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else frame
    M = max(H, W)
    rects = []
    if prev is not None:                      # өмнөх байрлалын орчин
        (cx, cy), (w, h), a = prev
        if w < h:
            w, h, a = h, w, a + 90
        ux, uy = np.cos(np.radians(a)), np.sin(np.radians(a))
        for da in (-14, -7, 0, 7, 14):
            for sc in (0.85, 1.0, 1.15):
                for dx in (-0.3, -0.15, 0, 0.15, 0.3):
                    for dy in (-0.6, -0.3, 0, 0.3, 0.6):
                        ox, oy = dx * w * ux - dy * h * uy, dx * w * uy + dy * h * ux
                        rects.append(((cx + ox, cy + oy), (w * sc, h * sc), a + da))
        best, score = _best(frame, rects, small, k, shortlist=5)
        if score >= MIN_STRUCTURE:
            return best, score
    # Камерын голд хүрээ харагдана: эсэргүүцлийн бүтэн биеийг түүн рүү ойролцоо тааруулахад хангалттай.
    # Төв, хэмжээ, эргэлтийг хүрээний орчинд хайна.
    rects = []
    for fx in (-0.24, -0.16, -0.08, 0.0, 0.08, 0.16, 0.24):
        for fy in (-0.15, -0.075, 0.0, 0.075, 0.15):
            for f in (0.12, 0.17, 0.24, 0.33):
                L = f * M
                for ang in range(0, 180, 12):
                    rects.append(((W / 2 + fx * W, H / 2 + fy * H), (L, L / 3.2), ang))
    best, best_score = _best(frame, rects, small, k, shortlist=16)
    if best is not None and best_score >= 0.15:
        fine, fs = _best(frame, _variants(best), small, k, shortlist=5)
        if fine is not None and fs > best_score:
            best, best_score = fine, fs
    return (best, best_score) if best is not None and best_score >= MIN_STRUCTURE else (None, best_score)


def _variants(rect):
    (cx, cy), (w, h), a = rect
    if w < h:
        w, h, a = h, w, a + 90
    ux, uy = np.cos(np.radians(a)), np.sin(np.radians(a))
    out = []
    for da in (-8, -4, 0, 4, 8):
        for sc in (0.85, 1.0, 1.15):
            for dx in (-0.25, -0.12, 0, 0.12, 0.25):
                for dy in (-0.15, 0, 0.15):
                    ox, oy = dx * w * ux - dy * h * uy, dx * w * uy + dy * h * ux
                    out.append(((cx + ox, cy + oy), (w * sc, h * sc), a + da))
    return out


class Tracker:
    """Камерын кадр бүрт дуудна. Эсэргүүцлийг олоод дараагийн кадрт түүний орчноос хайна."""

    def __init__(self):
        self.rect = None
        self.sharp = []

    def update(self, frame):
        neural.use("cam")
        rect, score = locate(frame, self.rect)
        self.rect = rect
        if rect is None:
            return None
        result = _result(frame, rect, views=1)
        result["structure"] = score
        g = cv2.cvtColor(result["crop"], cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (200, max(8, g.shape[0] * 200 // max(1, g.shape[1]))), interpolation=cv2.INTER_AREA)
        sv = float(cv2.Laplacian(g, cv2.CV_32F).var())
        self.sharp = (self.sharp + [sv])[-20:]
        result["sharp"] = min(1.0, sv / max(self.sharp)) if max(self.sharp) > 0 else 1.0   # 1 = сүүлийн кадруудаас хамгийн тод
        return result


def read_crop(crop, views=3):
    """Хэвтээ тайрсан биеэс утгыг уншина."""
    result = {"status": "unknown", "value": None, "colors": [], "note": "", "crop": crop,
              "confidence": 0.0, "tol": "", "bands": 0}
    if max(crop.shape[:2]) < MIN_BODY_PX:
        result["note"] = "хэт жижиг тул ойртуулж зураг авна уу"
        return result
    out = neural.read(crop, views)
    if out is None:
        result["note"] = "цагираг ялгагдсангүй"
        return result
    value, colors, confidence, flipped, bands = out
    result.update(confidence=confidence, bands=bands)
    if flipped:
        result["crop"] = cv2.rotate(crop, cv2.ROTATE_180)   # хүлцэл баруун талд харагдана
    if confidence >= (MIN_CONFIDENCE if views > 1 else 0.5):   # камер: хатуу, зураг: зөөлөн
        result.update(status="ok", value=value, colors=colors, tol=neural.tolerance_text(colors))
    elif confidence >= 0.2:
        result["note"] = f"эргэлзээтэй: магадгүй {format_ohm(value)} ({confidence:.0%})"
    else:
        result["note"] = "өнгийг тодорхойлж чадсангүй"
    return result


def short(v):
    """OpenCV Ω тэмдэг зурж чаддаггүй тул ASCII шошго."""
    return f"{v/1e6:g}M" if v >= 1e6 else f"{v/1e3:g}k" if v >= 1e3 else f"{v:g}R"


def analyse(img):
    """Бүтэн зураг -> эсэргүүцэл бүрийн үр дүн (rect, box, утга, итгэлцэл...)."""
    neural.use("photo")
    items = detect(img)
    results = []
    for item in items:
        rect = item["rect"]
        if item["ok"]:
            r = _result(img, refine_rect(img, rect))
        else:                        # наалдсан, давхацсан байж болзошгүй: тэр хэсгээс дахин хайна
            r = None
            x, y = map(int, rect[0])
            half = int(max(rect[1]) * 0.7)
            x0, y0 = max(0, x - half), max(0, y - half)
            region = img[y0:y + half, x0:x + half]
            if min(region.shape[:2]) > 40:
                found, _ = locate(region)
                if found is not None:
                    (cx, cy), sz, ang = found
                    cand = _result(img, ((cx + x0, cy + y0), sz, ang))
                    r = cand if cand["status"] == "ok" else None
            if r is None:
                r = _result(img, rect)
                r["status"], r["note"] = "unknown", "хэлбэрийг тодорхойлж чадсангүй (резисторууд давхацсан эсвэл наалдсан байж болзошгүй)"
        results.append(r)
    if not results:                  # дэвсгэр нэг өнгөгүй: камерын арга ашиглана
        rect, _ = locate(img)
        if rect is not None:
            results.append(_result(img, rect))
    for i, r in enumerate(results, 1):
        r["no"] = i
    return results


def summarise(results):
    """Утга бүрээр бүлэглэнэ: [{value, name, count, numbers, tol}], Unknown сүүлд."""
    groups = {}
    for r in results:
        key = r["value"] if r["status"] == "ok" else None
        g = groups.setdefault(key, {"value": key, "name": format_ohm(key) if key is not None else "Unknown",
                                    "count": 0, "numbers": [], "tol": r["tol"]})
        g["count"] += 1
        g["numbers"].append(r["no"])
    return sorted(groups.values(), key=lambda g: (g["value"] is None, g["value"] or 0))


def group_colors(groups):
    """Бүлэг бүрт ялгарах өнгө (BGR). Unknown = улаан."""
    out = {}
    for i, g in enumerate([g for g in groups if g["value"] is not None]):
        hsv = np.uint8([[[int((i * 47) % 180), 200, 230]]])
        out[g["value"]] = tuple(int(c) for c in cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0])
    out[None] = (60, 60, 230)
    return out


def annotate(img, results):
    """Эсэргүүцэл бүрийг өөрийн бүлгийн өнгөөр хүрээлж, дугаар, утгыг бичнэ."""
    colors = group_colors(summarise(results))
    vis = img.copy()
    t = max(2, max(img.shape[:2]) // 600)
    for r in results:
        value = r["value"] if r["status"] == "ok" else None
        color = colors[value]
        box = np.array(r["box"], np.int32)
        cv2.polylines(vis, [box], True, color, t)
        label = f"#{r['no']} {short(value)}" if value is not None else f"#{r['no']} ?"
        org = (int(box[:, 0].min()), max(20, int(box[:, 1].min()) - 2 * t))
        cv2.putText(vis, label, org, cv2.FONT_HERSHEY_SIMPLEX, t * 0.4, (0, 0, 0), t + 3)
        cv2.putText(vis, label, org, cv2.FONT_HERSHEY_SIMPLEX, t * 0.4, color, t)
    return vis


def group_sheet(group, results, height=90):
    """Нэг утгатай бүх эсэргүүцлийн зургийг дугаартай нь нэг хуудсанд цуглуулна."""
    tiles = []
    for r in results:
        if r["no"] not in group["numbers"]:
            continue
        c = r["crop"]
        tile = cv2.resize(c, (max(1, int(c.shape[1] * height / c.shape[0])), height))
        cv2.putText(tile, f"#{r['no']}", (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
        cv2.putText(tile, f"#{r['no']}", (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        tiles.append(tile)
    width = max(sum(t.shape[1] + 6 for t in tiles[:4]), 200)
    rows, row, w = [], [], 0
    for t in tiles:
        if row and w + t.shape[1] > width:
            rows.append(row)
            row, w = [], 0
        row.append(t)
        w += t.shape[1] + 6
    rows.append(row)
    sheet = np.full((len(rows) * (height + 6) + 6, width + 6, 3), 255, np.uint8)
    for i, row in enumerate(rows):
        x = 6
        for t in row:
            sheet[6 + i * (height + 6):6 + i * (height + 6) + height, x:x + t.shape[1]] = t
            x += t.shape[1] + 6
    return sheet
