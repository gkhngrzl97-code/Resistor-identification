"""Туршилтын зохиомол зураг. Анхаар: бодит зургийн нарийвчлалыг ЭНЭ ХЭМЖИХГҮЙ."""
import cv2
import numpy as np

# BGR
PAINT = {"Black": (28, 28, 30), "Brown": (30, 55, 105), "Red": (35, 35, 185), "Orange": (20, 115, 235),
         "Yellow": (25, 215, 235), "Green": (60, 135, 40), "Blue": (165, 80, 30), "Violet": (145, 55, 115),
         "Grey": (128, 128, 128), "White": (232, 235, 236), "Gold": (45, 140, 180), "Silver": (172, 172, 170)}


def draw_resistor(colors, L=220, body=(140, 190, 220)):
    d = int(L * .36)
    W, H = L * 2, int(L * .8)
    img = np.zeros((H, W, 3), np.uint8)
    mask = np.zeros((H, W), np.uint8)
    cx, cy = W // 2, H // 2
    cv2.line(img, (5, cy), (W - 5, cy), (125, 125, 130), max(2, d // 9))
    cv2.line(mask, (5, cy), (W - 5, cy), 255, max(2, d // 9))
    b = np.zeros_like(mask)
    x0 = cx - L // 2
    cv2.rectangle(b, (x0 + d // 3, cy - int(d * .42)), (x0 + L - d // 3, cy + int(d * .42)), 255, -1)
    for ex in (x0 + d // 2, x0 + L - d // 2):
        cv2.circle(b, (ex, cy), d // 2, 255, -1)
    img[b > 0] = body
    for pos, color in zip((.19, .34, .49, .79), colors):
        x = x0 + int(pos * L)
        sel = b[:, x - int(L * .036):x + int(L * .036)] > 0
        img[:, x - int(L * .036):x + int(L * .036)][sel] = PAINT[color]
    return img, np.maximum(mask, b)


def scene(color_list, seed=0, L=220, cols=4):
    rng = np.random.default_rng(seed)
    cw, ch = L * 2 + 20, int(L * 1.7)
    rows = (len(color_list) + cols - 1) // cols
    canvas = np.full((rows * ch, cols * cw, 3), 222, np.uint8)
    for i, colors in enumerate(color_list):
        res, mask = draw_resistor(colors, L)
        h, w = mask.shape
        side = int(L * 1.7)
        pr = np.zeros((side, w, 3), np.uint8)
        pm = np.zeros((side, w), np.uint8)
        y = (side - h) // 2
        pr[y:y + h], pm[y:y + h] = res, mask
        ang = rng.uniform(-22, 22) + 180 * rng.integers(0, 2)
        M = cv2.getRotationMatrix2D((w / 2, side / 2), ang, 1)
        pr = cv2.warpAffine(pr, M, (w, side))
        pm = cv2.warpAffine(pm, M, (w, side))
        r, c = divmod(i, cols)
        roi = canvas[r * ch:r * ch + side, c * cw:c * cw + w]
        roi[pm > 127] = pr[pm > 127]
    img = cv2.GaussianBlur(canvas, (3, 3), 0).astype(np.float32)
    tint = rng.uniform(.88, 1.06, 3)
    ramp = np.linspace(rng.uniform(.82, 1), rng.uniform(.9, 1.08), img.shape[1])[None, :, None]
    img = img * tint * ramp + rng.normal(0, 3, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)
