"""Сургасан нейрон сүлжээ (зөвхөн numpy-аар ажиллана: компьютер, вэб хоёуланд).
Оролт: хэвтээ болгож тайрсан эсэргүүцлийн бие. Гаралт: багана бүрийн цагирагийн өнгө."""
import os

import cv2
import numpy as np

from resistor_codes import DIGIT, MULTIPLIER

COLORS = ["Black", "Brown", "Red", "Orange", "Yellow", "Green", "Blue", "Violet", "Grey", "White", "Gold", "Silver"]
E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82]
E24 = E12 + [11, 13, 16, 20, 24, 30, 36, 43, 51, 62, 75, 91]
_W = None


def _weights():
    global _W
    if _W is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resistor_net.npz")
        with np.load(path) as z:
            _W = {k: z[k].astype(np.float32) for k in z.files}
    return _W


def _conv2d(x, w, b):
    """x: (C,H,W), w: (O,C,3,3)"""
    p = np.pad(x, ((0, 0), (1, 1), (1, 1)))
    _, h, wd = x.shape
    cols = np.stack([p[:, i:i + h, j:j + wd] for i in range(3) for j in range(3)], 1)   # (C,9,H,W)
    out = w.reshape(w.shape[0], -1) @ cols.reshape(-1, h * wd)
    return (out + b[:, None]).reshape(-1, h, wd)


def _conv1d(x, w, b, dilation):
    n = x.shape[1]
    pad = 2 * dilation
    p = np.pad(x, ((0, 0), (pad, pad)))
    cols = np.stack([p[:, k * dilation:k * dilation + n] for k in range(5)], 1)          # (C,5,N)
    return w.reshape(w.shape[0], -1) @ cols.reshape(-1, n) + b[:, None]


def column_probs(crop_bgr):
    """48 багана тус бүрийн 13 ангийн магадлал (0 = цагираг биш)."""
    w = _weights()
    img = cv2.resize(crop_bgr, (192, 48), interpolation=cv2.INTER_AREA)
    x = img.astype(np.float32).transpose(2, 0, 1) / 127.5 - 1
    for i, (ph, pw) in enumerate(((2, 2), (2, 2), (2, 1), (2, 1))):
        x = np.maximum(_conv2d(x, w[f"w{i}"], w[f"b{i}"]), 0)
        c, h, wd = x.shape
        x = x.reshape(c, h // ph, ph, wd // pw, pw).max((2, 4))
    x = x.reshape(-1, x.shape[2])
    x = np.maximum(_conv1d(x, w["hw0"], w["hb0"], 1), 0)
    x = np.maximum(_conv1d(x, w["hw1"], w["hb1"], 2), 0)
    x = _conv1d(x, w["hw2"], w["hb2"], 1)
    x = np.exp(x - x.max(0))
    return (x / x.sum(0)).T


def four_bands(p):
    """Багануудаас 4 цагираг: [(төв, 12 өнгөний магадлал)] эсвэл None."""
    fg = 1 - p[:, 0]
    for thr in (0.5, 0.35, 0.65, 0.8, 0.2):
        segs, start = [], None
        for i, on in enumerate(list(fg > thr) + [False]):
            if on and start is None:
                start = i
            if not on and start is not None:
                segs.append((start, i))
                start = None
        if len(segs) > 4:
            segs = sorted(sorted(segs, key=lambda s: -fg[s[0]:s[1]].sum())[:4])
        if len(segs) == 4:
            out = []
            for a, b in segs:
                color = (p[a:b, 1:] * fg[a:b, None]).sum(0)
                out.append(((a + b) / 2, color / color.sum()))
            return out
    return None


def _candidates():
    digit = {v: k for k, v in DIGIT.items()}
    out = []
    for base in E24:
        for mult, factor in MULTIPLIER.items():
            value = round(base * factor, 4)
            if not 1 <= value <= 10e6:
                continue
            for tol, pen in (("Gold", 0.0), ("Silver", 2.5), ("Brown", 2.0), ("Red", 3.0)):
                names = (digit[base // 10], digit[base % 10], mult, tol)
                out.append((names, value, pen + (0 if base in E12 else 1.5)))
    return out


CANDIDATES = _candidates()
_INDEX = np.array([[COLORS.index(c) for c in names] for names, _, _ in CANDIDATES])
_PENALTY = np.array([pen for _, _, pen in CANDIDATES])


def value_scores(crop_bgr):
    """{Ohm: (оноо, өнгөнүүд, урвуу эсэх)}. Цагираг олдохгүй бол {}."""
    bands = four_bands(column_probs(crop_bgr))
    if bands is None:
        return {}
    logp = np.log(np.array([c for _, c in bands]) + 1e-6)
    scores = {}
    for flipped in (False, True):
        lp = logp[::-1] if flipped else logp
        picked = lp[np.arange(4), _INDEX]
        # Хүлцлийн цагираг утгад нөлөөлдөггүй, ихэвчлэн бүдэг байдаг тул доод хязгаар тавина
        gold = _INDEX[:, 3] == COLORS.index("Gold")
        picked[:, 3] = np.where(gold, np.maximum(picked[:, 3], np.log(0.08)), picked[:, 3])
        total = np.exp(picked.sum(1) - _PENALTY)
        for (names, value, _), s in zip(CANDIDATES, total):
            old = scores.get(value, (0.0, 0.0, names, flipped))
            best = (s, names, flipped) if s > old[1] else (old[1], old[2], old[3])
            scores[value] = (old[0] + s, *best)
    return {v: (t[0], t[2], t[3]) for v, t in scores.items()}


def read(crop_bgr):
    """(Ohm, өнгөнүүд, итгэлцэл 0..1, урвуу эсэх) эсвэл None.
    Бага зэрэг өөр тайралтаар 3 удаа уншиж дундажлана."""
    h, w = crop_bgr.shape[:2]
    dx = max(1, w // 40)
    wide = cv2.copyMakeBorder(crop_bgr, 0, 0, dx, dx, cv2.BORDER_REPLICATE)
    total, info = {}, {}
    for view in (crop_bgr, wide, crop_bgr[:, dx:w - dx]):
        scores = value_scores(view)
        norm = sum(s for s, _, _ in scores.values())
        if norm <= 0:
            continue
        # бүх хувилбар муу таарвал итгэлцэл буурна
        fit = min(1.0, (norm / 0.02) ** 0.5)
        for v, (s, names, flipped) in scores.items():
            total[v] = total.get(v, 0) + fit * s / norm / 3
            info[v] = (names, flipped)
    if not total:
        return None
    value = max(total, key=total.get)
    names, flipped = info[value]
    return value, list(names), float(total[value]), flipped
