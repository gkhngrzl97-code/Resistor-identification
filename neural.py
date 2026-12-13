"""Сургасан нейрон сүлжээ (зөвхөн numpy-аар ажиллана: компьютер, вэб хоёуланд).
Оролт: хэвтээ болгож тайрсан эсэргүүцлийн бие. Гаралт: багана бүрийн цагирагийн өнгө.
3, 4, 5 цагиражтай эсэргүүцлийг уншина."""
import os

import cv2
import numpy as np

from resistor_codes import DIGIT, MULTIPLIER, TOLERANCE

COLORS = ["Black", "Brown", "Red", "Orange", "Yellow", "Green", "Blue", "Violet", "Grey", "White", "Gold", "Silver"]
E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82]
E24 = E12 + [11, 13, 16, 20, 24, 30, 36, 43, 51, 62, 75, 91]
E96 = sorted({int(round(10 ** (i / 96 + 2))) for i in range(96)})
W_IN, H_IN = 256, 48
FAMILY_PRIOR = {3: 0.12, 4: 0.55, 5: 0.33}
_CACHE = {}
_MODE = "photo"


def use(mode):
    """'photo' — зураг оруулах (нарийн), 'cam' — вэб камер (бүдэг, бага нягтрал)."""
    global _MODE
    _MODE = mode


def _weights():
    if _MODE not in _CACHE:
        name = "resistor_cam.npz" if _MODE == "cam" else "resistor_net.npz"
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
        if not os.path.exists(path):
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resistor_net.npz")
        with np.load(path) as z:
            _CACHE[_MODE] = {k: z[k].astype(np.float32) for k in z.files}
    return _CACHE[_MODE]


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
    """64 багана тус бүрийн 13 ангийн магадлал (0 = цагираг биш)."""
    w = _weights()
    img = cv2.resize(crop_bgr, (W_IN, H_IN), interpolation=cv2.INTER_AREA)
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


def _segments(fg, thr):
    segs, start = [], None
    for i, on in enumerate(list(fg > thr) + [False]):
        if on and start is None:
            start = i
        if not on and start is not None:
            if i - start <= 14:
                segs.append((start, i))
            start = None
    return segs


def _split_runs(segs, p):
    """Хоорондоо хоосон зайгүй залгаа хоёр өөр өнгийг (жишээ нь алт+улаан) салгана."""
    out = []
    arg = p[:, 1:].argmax(1)
    mx = p[:, 1:].max(1)
    for a, b in segs:
        cuts = [a]
        for i in range(a + 1, b):
            if arg[i] != arg[i - 1] and mx[i] > 0.5 and mx[i - 1] > 0.5:
                cuts.append(i)
        cuts.append(b)
        out.extend(zip(cuts[:-1], cuts[1:]))
    return out


def band_sets(p):
    """{цагирагийн тоо: [(төв, 12 өнгөний магадлал)]} 3, 4, 5 тоогоор боломжтой хуваалтууд."""
    fg = 1 - p[:, 0]
    out = {}
    for thr, split in [(t, sp) for t in (0.5, 0.35, 0.65, 0.8, 0.2) for sp in (False, True)]:
        segs = _segments(fg, thr)
        if split:
            segs = _split_runs(segs, p)
        n = len(segs)
        for c in (3, 4, 5):
            if c in out:
                continue
            if n == c:
                use = segs
            elif c < n <= c + 2:       # илүү зураасыг (толбо) хамгийн сул нь гэж хасна
                use = sorted(sorted(segs, key=lambda s: -fg[s[0]:s[1]].sum())[:c])
            else:
                continue
            bands = []
            for a, b in use:
                color = (p[a:b, 1:] * fg[a:b, None]).sum(0)
                bands.append(((a + b) / 2, color / color.sum()))
            out[c] = bands
    return out


def structure_score(p):
    """Энэ тайралт эсэргүүцлийн биед хэр төстэй вэ (0..1). Байрлал хайхад ашиглана."""
    fg = 1 - p[:, 0]
    segs = _segments(fg, 0.5)
    if not 3 <= len(segs) <= 5:
        return 0.0
    inside = np.zeros(len(fg), bool)
    peak, conf = [], []
    for a, b in segs:
        inside[a:b] = True
        peak.append(fg[a:b].max())
        m = p[a:b, 1:].sum(0)
        conf.append(m.max() / m.sum())
    outside = fg[~inside].mean()
    return float(np.mean(peak) * np.mean(conf) * (1 - outside))


# ---- Боломжит бүх хувилбар: (цагирагийн өнгөнүүд, Ohm, торгууль) ----
_DIGIT_NAME = {v: k for k, v in DIGIT.items()}
_FAMILY = {3: [], 4: [], 5: []}
_VALUES = {}


def _add(n, names, value, pen):
    value = round(value, 4)
    if not 0.1 <= value <= 100e6:
        return
    _FAMILY[n].append((names, _VALUES.setdefault(value, len(_VALUES)), pen))


for _base in E24:
    for _mult, _f in MULTIPLIER.items():
        _slow = 0 if _base in E12 else 1.5
        _add(3, (_DIGIT_NAME[_base // 10], _DIGIT_NAME[_base % 10], _mult), _base * _f, 2.0 + _slow)
        for _tol, _pen in (("Gold", 0.0), ("Silver", 2.5), ("Brown", 2.0), ("Red", 3.0)):
            _add(4, (_DIGIT_NAME[_base // 10], _DIGIT_NAME[_base % 10], _mult, _tol), _base * _f, _pen + _slow)
_THREE = sorted({v for v in E96} | {b * 10 for b in E24})
for _num in _THREE:
    _slow = 0 if _num in {b * 10 for b in E24} else 0.5
    for _mult, _f in MULTIPLIER.items():
        for _tol, _pen in (("Brown", 0.0), ("Red", 0.7), ("Gold", 1.0), ("Green", 1.5), ("Blue", 2.0),
                           ("Violet", 2.0), ("Silver", 1.5)):
            _add(5, (_DIGIT_NAME[_num // 100], _DIGIT_NAME[_num // 10 % 10], _DIGIT_NAME[_num % 10], _mult, _tol),
                 _num * _f, _pen + _slow)

VALUE_LIST = [v for v, _ in sorted(_VALUES.items(), key=lambda t: t[1])]
IDX = {n: np.array([[COLORS.index(c) for c in names] for names, _, _ in fam]) for n, fam in _FAMILY.items()}
VIDX = {n: np.array([v for _, v, _ in fam]) for n, fam in _FAMILY.items()}
PEN = {n: np.array([p for _, _, p in fam]) for n, fam in _FAMILY.items()}
GOLD_LAST = {n: IDX[n][:, -1] == COLORS.index("Gold") for n in (4, 5)}


def value_scores(crop_bgr):
    """(Ohm бүрийн оноо, [(цагирагийн тоо, урвуу эсэх, хувилбар бүрийн оноо)]). Цагираг олдохгүй бол None."""
    return value_scores_from(column_probs(crop_bgr))


def value_scores_from(p):
    sets = band_sets(p)
    if not sets:
        return None
    per_value = np.zeros(len(VALUE_LIST))
    detail = []
    for n, bands in sets.items():
        logp = np.log(np.array([c for _, c in bands]) + 1e-6)
        for flipped in (False, True):
            lp = logp[::-1] if flipped else logp
            picked = lp[np.arange(n), IDX[n]]
            if n >= 4:      # хүлцлийн цагираг утгад нөлөөлдөггүй, бүдэг байдаг тул доод хязгаар тавина
                picked[:, -1] = np.where(GOLD_LAST[n], np.maximum(picked[:, -1], np.log(0.08)), picked[:, -1])
            tot = np.exp(picked.sum(1) - PEN[n]) * FAMILY_PRIOR[n]
            if n >= 4:      # хүлцлийн цагираг бусдаас илүү зайтай байдаг: түүнийг төгсгөл болгож унших нь илүү магадлалтай
                ctr = [b[0] for b in bands]
                ctr = [-c for c in ctr[::-1]] if flipped else ctr
                gaps = [ctr[j + 1] - ctr[j] for j in range(n - 1)]
                ref = max(1.0, float(np.median(gaps[:-1])))
                tot = tot * float(np.clip(max(gaps[-1], 0.5) / ref, 0.5, 2.0)) ** 2
            per_value += np.bincount(VIDX[n], weights=tot, minlength=len(VALUE_LIST))
            detail.append((n, flipped, tot))
    vl = np.array(VALUE_LIST)
    per_value = per_value * np.where(vl >= 1e7, 0.15, 1.0)   # 1MΩ-оос дээш утга лабд ховор
    return per_value, detail


def read(crop_bgr, views=3):
    """(Ohm, өнгөнүүд, итгэлцэл 0..1, урвуу эсэх, цагирагийн тоо) эсвэл None.
    Бага зэрэг өөр тайралтаар (views) уншиж дундажлана."""
    h, w = crop_bgr.shape[:2]
    dx = max(1, w // 40)
    wide = cv2.copyMakeBorder(crop_bgr, 0, 0, dx, dx, cv2.BORDER_REPLICATE)
    total, details = np.zeros(len(VALUE_LIST)), []
    for view in (crop_bgr, wide, crop_bgr[:, dx:w - dx])[:views]:
        out = value_scores(view)
        if out is None:
            continue
        scores, detail = out
        z = scores.sum()
        if z <= 0:
            continue
        fit = min(1.0, (z / 0.01) ** 0.5)           # бүх хувилбар муу таарвал итгэлцэл буурна
        total += fit * scores / z / views
        details.append(detail)
    if not details:
        return None
    vl = np.array(VALUE_LIST)
    total = total * np.where(vl >= 1e7, 0.5, 1.0)
    best = int(total.argmax())
    top = (-1, None)
    for detail in details:
        for n, flipped, tot in detail:
            mask = VIDX[n] == best
            if mask.any():
                k = int(np.argmax(np.where(mask, tot, -1)))
                if tot[k] > top[0]:
                    top = (float(tot[k]), (n, flipped, k))
    n, flipped, k = top[1]
    names = list(_FAMILY[n][k][0])
    return VALUE_LIST[best], names, float(total[best]), flipped, n


def tolerance_text(names):
    """['Brown','Black','Red','Gold'] -> '±5%'. 3 цагираг бол ±20%."""
    if len(names) == 3:
        return "±20%"
    t = TOLERANCE.get(names[-1])
    return f"±{t:g}%" if t is not None else ""
