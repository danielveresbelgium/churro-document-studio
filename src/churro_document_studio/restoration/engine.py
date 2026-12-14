import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path
import hashlib, json, io

VERSION = "0.1.0-alpha"
KEYS = "water foxing yellow paper lighting bleed noise contrast ink sensitivity".split()
PROFILES = [
    [70, 65, 35, 45, 65, 12, 15, 4, 8, 68, 0],
    [50, 40, 18, 24, 46, 0, 5, 0, 0, 90, 0],
    [65, 60, 55, 60, 65, 30, 20, 25, 30, 53, 0],
    [95, 90, 0, 0, 0, 0, 0, 0, 0, 72, 0],
    [10, 10, 5, 15, 38, 0, 0, 20, 65, 85, 0],
    [75, 65, 60, 65, 75, 25, 20, 20, 40, 65, 2],
    [0] * 9 + [75, 0],
]


def read(path):
    data = Path(path).read_bytes()
    with Image.open(io.BytesIO(data), formats=["JPEG", "TIFF", "BMP", "PNG"]) as im:
        if getattr(im, "n_frames", 1) > 1:
            raise ValueError("Meerbladig bestand / Multiple frames")
        return decode(im, hashlib.sha256(data).hexdigest())


def decode(im, digest):
    if im.mode.startswith("I;16"):
        dpi = im.info.get("dpi")
        rgb = cv.cvtColor(
            (np.asarray(im) // 257).astype("uint8"), cv.COLOR_GRAY2RGB
        )
        return (
            rgb,
            tuple(map(float, dpi)) if dpi else None,
            digest,
        )
    dpi = im.info.get("dpi")
    if "A" in im.getbands() or "transparency" in im.info:
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
    return (
        np.array(im.convert("RGB")),
        tuple(map(float, dpi)) if dpi else None,
        digest,
    )


def export(path, result, meta, state, side, page=1):
    path = Path(path)
    fmt = {".png": "PNG", ".tif": "TIFF", ".tiff": "TIFF"}[path.suffix.lower()]
    dpi, digest = meta
    v, roi, lines = state
    info = dict(
        version=VERSION,
        derived=True,
        page=page,
        source_sha256=digest,
        dpi=dpi,
        settings=dict(zip(KEYS + ["mode"], v)),
        region=roi,
        brushes=lines,
    )
    created = []
    try:
        if side:
            p = Path(str(path) + ".json")
            with p.open("x") as f:
                created.append(p)
                json.dump(info, f, indent=2)
        with path.open("xb") as f:
            created.append(path)
            Image.fromarray(result).save(f, format=fmt, **({"dpi": dpi} if dpi else {}))
    except Exception:
        for p in created:
            p.unlink(missing_ok=True)
        raise


def byte(a):
    return np.clip(a, 0, 255).astype("uint8")


def ramp(a, n):
    return np.clip(a / n, 0, 1)


def restore(src, state, tick=lambda n: None):
    values, roi, lines = state
    water, fox, yellow, paper, light, bleed, noise, contrast, ink, sens = (
        np.array(values[:10], np.float32) / 100
    )
    mode = values[10]
    h, w = src.shape[:2]
    r = max(3, min(19, round(min(h, w) / 180)))
    gray = cv.cvtColor(src, cv.COLOR_RGB2GRAY)
    L, a, b = cv.split(cv.cvtColor(src, cv.COLOR_RGB2LAB))
    tick(10)

    def close(n):
        return cv.morphologyEx(
            gray,
            cv.MORPH_CLOSE,
            cv.getStructuringElement(cv.MORPH_RECT, (2 * n + 1,) * 2),
        )

    local = cv.blur(close(r), (r, r)).astype("f")
    g = gray.astype("f")
    depth = local - g
    edge = cv.Canny(L, 18, 52)
    near = cv.dilate(edge, np.ones((3, 3), np.uint8)) > 0
    threshold = 27 - 19 * sens
    smooth = cv.GaussianBlur(g, (5, 5), 0.85)
    ridge = local - smooth - 3
    text = (depth > threshold) & (near | (ridge > threshold * 1.3))
    unsure = (~text) & ((ridge > threshold * 0.45) | (near & (depth > 1)) | (g < 100))
    del smooth, ridge, edge, L, near
    tick(25)
    tiny = cv.resize(
        close(3 * r),
        (max(1, w // (3 * r)), max(1, h // (3 * r))),
        interpolation=cv.INTER_AREA,
    )
    target = max(222, float(np.percentile(tiny, 95)))
    field = cv.resize(
        cv.GaussianBlur(tiny, (5, 5), 0), (w, h), interpolation=cv.INTER_LINEAR
    ).astype("f")
    warm = b.astype("f") - 128 + 0.45 * (a.astype("f") - 128)
    base = float(np.median(warm[::5, ::5]))
    chroma = ramp(cv.blur(warm, (5, 5)) - base - 2, 12)
    deficit = ramp(field - g - 3, 24)
    broad = cv.blur(chroma, (3 * r,) * 2)
    wet = np.maximum(chroma, broad) * 0.85 + 0.15 * deficit
    dots = chroma * ramp(chroma - broad, 0.42) * deficit
    stain = (wet > 0.34) | (dots > 0.25)
    del a, b, warm, chroma, broad, deficit, tiny
    tick(40)
    labels = np.where(text, 1, np.where(unsure, 3, np.where(stain, 2, 0))).astype(
        "uint8"
    )
    if lines:
        mask = Image.new("L", (w, h))
        draw = ImageDraw.Draw(mask)
        for kind, size, points in lines:
            draw.line(points, kind, size, joint="curve")
            for x, y in (points[0], points[-1]):
                d = size // 2
                draw.ellipse((x - d, y - d, x + d, y + d), kind)
        m = np.asarray(mask)
        labels[m == 1] = 4

        labels[m == 2] = 5
    del text, unsure, stain
    tick(48)
    protected = (labels == 1) | (labels == 3) | (labels == 4)
    strength = np.maximum(water * wet, fox * dots)
    del wet, dots
    strength[labels == 5] = max(water, fox)
    # Apply the same slow illumination shift to faint strokes and adjacent paper.
    # Taper toward dense ink to retain its darkness.
    shade = light * np.maximum(target - field, 0)
    shade += paper * np.maximum(field - local, 0) * (1 - light * 0.3)
    body = cv.GaussianBlur(strength, (0, 0), max(1, r * 0.48))
    shade += body * np.maximum(target - local - shade, 0)
    weight = ramp((g - 55), 140) * (1 - ramp(depth - 10, 85))
    weight[labels == 5] = 1
    delta = shade * weight
    residual = strength * np.maximum(target - g - shade, 0)
    ghost = bleed * np.clip(depth - 3, 0, 22) * ramp(32 - depth, 16)
    if noise:
        residual += noise * (cv.medianBlur(gray, 3).astype("f") - g)
    residual[protected] = 0
    ghost[protected] = 0
    delta += residual + ghost
    del residual, ghost, shade, weight, field, local, strength
    tick(60)
    if contrast:
        enhanced = cv.createCLAHE(2, (12, 12)).apply(gray)
        change = np.minimum(enhanced.astype("f") - g, 0)
        change[labels == 3] = 0
        delta += contrast * change
    delta -= ink * np.minimum(np.maximum(depth, 0), 65) * (labels == 1)
    neutral = 1 - (1 - yellow) * (1 - body)
    neutral[protected] = 0
    del body, depth
    out = np.empty_like(src)
    for i in range(3):
        c = src[:, :, i].astype("f")
        out[:, :, i] = byte(c + delta + neutral * (g - c) + 0.5)
        tick(65 + i * 7)
    if mode:
        mono = cv.cvtColor(out, cv.COLOR_RGB2GRAY)
        if mode == 2:
            f = mono.astype("f")
            k = (8 * r + 1,) * 2
            avg = cv.blur(f, k)
            std = np.sqrt(np.maximum(cv.blur(f * f, k) - avg * avg, 0))
            mono = np.where(f <= avg * (1 + 0.16 * (std / 128 - 1)), 0, 255).astype(
                "uint8"
            )
        out[:] = mono[:, :, None]
    out[labels == 4] = src[labels == 4]
    if roi:
        x, y, X, Y = roi
        tmp = src.copy()
        tmp[y:Y, x:X] = out[y:Y, x:X]
        out = tmp
    tick(95)
    return out, labels
