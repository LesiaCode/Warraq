"""Image cleanup for photographed or scanned exam pages.

The steps are deliberately conservative: nothing here invents strokes. We find the
paper inside the photo, straighten it, even out the lighting, and shrink it to a
sane resolution so the PDF stays small.
"""
from __future__ import annotations

import os

import cv2
import numpy as np
from PIL import Image, ImageOps

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}


def load_gray(path: str) -> np.ndarray:
    """Read an image as 8-bit grayscale, honouring EXIF rotation."""
    with Image.open(path) as im:
        try:
            im = ImageOps.exif_transpose(im)
        except Exception:
            pass
        if im.mode in ("I", "I;16", "I;16B", "F"):
            a = np.asarray(im, dtype=np.float32)
            top = float(a.max()) or 1.0
            return np.clip(a / top * 255.0, 0, 255).astype(np.uint8)
        return np.asarray(im.convert("L"), dtype=np.uint8)


def find_paper(gray: np.ndarray) -> tuple[int, int, int, int] | None:
    """Bounding box of the sheet inside the photo (the bright, large blob).

    Returns None when the whole frame already looks like the sheet.
    """
    h, w = gray.shape
    small = cv2.resize(gray, (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA)
    blur = cv2.GaussianBlur(small, (0, 0), 3)
    _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    th = cv2.morphologyEx(th, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    c = max(cnts, key=cv2.contourArea)
    x, y, bw, bh = cv2.boundingRect(c)
    area = bw * bh
    if area < 0.35 * small.size or area > 0.995 * small.size:
        return None
    s = 4
    pad = int(0.01 * min(w, h))
    x, y = max(0, x * s - pad), max(0, y * s - pad)
    bw, bh = min(w - x, bw * s + 2 * pad), min(h - y, bh * s + 2 * pad)
    return x, y, bw, bh


def projection_score(bw: np.ndarray, angle: float) -> float:
    h, w = bw.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    rot = cv2.warpAffine(bw, m, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
    proj = rot.sum(axis=1, dtype=np.float64)
    return float(np.var(np.diff(proj)))


def estimate_skew(gray: np.ndarray, max_angle: float = 10.0) -> float:
    """Skew angle in degrees (positive = counter-clockwise) from text line profiles."""
    h, w = gray.shape
    scale = 900.0 / max(h, w)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    bw = cv2.adaptiveThreshold(
        small, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 15
    )
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    best_a, best_s = 0.0, projection_score(bw, 0.0)
    for a in np.arange(-max_angle, max_angle + 1e-9, 1.0):
        s = projection_score(bw, float(a))
        if s > best_s:
            best_a, best_s = float(a), s
    for a in np.arange(best_a - 1.0, best_a + 1.0 + 1e-9, 0.1):
        s = projection_score(bw, float(a))
        if s > best_s:
            best_a, best_s = float(a), s
    return best_a


def rotate(gray: np.ndarray, angle: float) -> np.ndarray:
    h, w = gray.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(
        gray, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=255
    )


def _order_points(pts: np.ndarray) -> np.ndarray:
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array(
        [pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]],
        dtype=np.float32,
    )


def rectify_paper(gray: np.ndarray) -> tuple[np.ndarray, float]:
    """Cut the sheet out of the photo and straighten it with one perspective warp.

    Returns (rectified_image, rotation_degrees). Falls back to the input when no
    confident sheet outline is found (e.g. the page is cropped by the frame).
    """
    h, w = gray.shape
    scale = 900.0 / max(h, w)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    blur = cv2.GaussianBlur(small, (0, 0), 3)
    _, mask = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return gray, 0.0
    c = max(cnts, key=cv2.contourArea)
    if cv2.contourArea(c) < 0.30 * small.size:
        return gray, 0.0
    rect = cv2.minAreaRect(c)
    (cx, cy), (rw, rh), angle = rect
    box = cv2.boxPoints(rect) / (scale if scale < 1 else 1.0)
    box = _order_points(np.asarray(box, dtype=np.float32))
    tl, tr, br, bl = box
    wa = np.linalg.norm(tr - tl); wb = np.linalg.norm(br - bl)
    ha = np.linalg.norm(bl - tl); hb = np.linalg.norm(br - tr)
    out_w, out_h = int(round(max(wa, wb))), int(round(max(ha, hb)))
    if out_w < 200 or out_h < 200:
        return gray, 0.0
    if out_w > out_h:                       # keep the page portrait-ish
        out_w, out_h = min(out_w, out_h), max(out_w, out_h)
    dst = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]], np.float32)
    m = cv2.getPerspectiveTransform(box, dst)
    warped = cv2.warpPerspective(gray, m, (out_w, out_h), flags=cv2.INTER_CUBIC,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    rot = float(angle)
    if rot > 45:
        rot -= 90
    return warped, rot


def trim_borders(gray: np.ndarray, ink_threshold: int = 160) -> np.ndarray:
    """Drop empty margins left over from cropping/rotation."""
    ink = (gray < ink_threshold).astype(np.uint8)
    rows = np.where(ink.mean(axis=1) > 0.002)[0]
    cols = np.where(ink.mean(axis=0) > 0.002)[0]
    if len(rows) == 0 or len(cols) == 0:
        return gray
    h, w = gray.shape
    pad_y, pad_x = int(0.015 * h), int(0.015 * w)
    y0, y1 = max(0, rows[0] - pad_y), min(h, rows[-1] + pad_y)
    x0, x1 = max(0, cols[0] - pad_x), min(w, cols[-1] + pad_x)
    if (y1 - y0) < 0.3 * h or (x1 - x0) < 0.3 * w:
        return gray
    return gray[y0:y1, x0:x1]


def even_lighting(gray: np.ndarray) -> np.ndarray:
    """Divide out the estimated paper background: kills shadows and hotspots."""
    h, w = gray.shape
    k = max(15, (min(h, w) // 18) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    bg = cv2.GaussianBlur(bg, (0, 0), max(1.0, k / 5.0))
    norm = cv2.divide(gray.astype(np.float32), np.maximum(bg, 1).astype(np.float32), scale=255.0)
    norm = np.clip(norm, 0, 255)
    # paper -> pure white: a flat background is what makes the JPEG small
    lo = float(np.percentile(norm, 1.0))
    hi = float(np.percentile(norm, 88.0))
    if hi - lo > 10:
        norm = (norm - lo) * (255.0 / (hi - lo))
    norm = np.clip(norm, 0, 255)
    norm[norm > 236] = 255.0
    return norm.astype(np.uint8)


def resize_to_max(gray: np.ndarray, max_edge: int) -> np.ndarray:
    h, w = gray.shape
    m = max(h, w)
    if m <= max_edge:
        return gray
    s = max_edge / float(m)
    return cv2.resize(gray, (int(round(w * s)), int(round(h * s))), interpolation=cv2.INTER_AREA)


def process_page(
    path: str,
    dpi: int = 200,
    paper_width_mm: float = 210.0,
    do_crop: bool = True,
    do_deskew: bool = True,
    sharpen: bool = True,
) -> dict:
    """Full cleanup for one photo. Returns the cleaned grayscale page + stats."""
    gray = load_gray(path)
    stats = {"input_px": (gray.shape[1], gray.shape[0]), "crop": None, "skew": 0.0}

    if do_crop:
        gray, rough = rectify_paper(gray)
        stats["crop"] = rough
        stats["skew_rough"] = rough

    if do_deskew:
        angle = estimate_skew(gray)
        if 0.08 < abs(angle) <= 10.0:
            gray = rotate(gray, angle)
            stats["skew"] = angle
        gray = trim_borders(gray)

    max_edge = int(round(paper_width_mm / 25.4 * dpi * 1.42))
    gray = resize_to_max(gray, max_edge)
    gray = cv2.medianBlur(gray, 3)
    gray = even_lighting(gray)
    if sharpen:
        gray = cv2.GaussianBlur(gray, (0, 0), 0.6)
        gray = cv2.addWeighted(gray, 1.45, cv2.GaussianBlur(gray, (0, 0), 1.5), -0.45, 0)
    stats["output_px"] = (gray.shape[1], gray.shape[0])
    return {"image": gray, "stats": stats}


def pad_to_ratio(gray: np.ndarray, ratio: float = 210.0 / 297.0, value: int = 255) -> np.ndarray:
    """Centre the page on a canvas of the given width/height ratio (white fill)."""
    h, w = gray.shape
    if abs((w / h) - ratio) < 0.005:
        return gray
    if w / h > ratio:                      # too wide -> add height
        new_h = int(round(w / ratio))
        canvas = np.full((new_h, w), value, np.uint8)
        top = (new_h - h) // 2
        canvas[top : top + h, :] = gray
    else:                                  # too tall -> add width
        new_w = int(round(h * ratio))
        canvas = np.full((h, new_w), value, np.uint8)
        left = (new_w - w) // 2
        canvas[:, left : left + w] = gray
    return canvas
