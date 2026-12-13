import datetime
import hashlib
import json
import os
import tempfile
from pathlib import Path

import pypdfium2 as pdf
from PIL import Image, ImageEnhance

from .backend import ROOT

PROJECTS = ROOT / "Projects"
PROJECTS.mkdir(exist_ok=True)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data.encode("utf8"))
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2)


def load_image(path, index):
    if path.lower().endswith(".pdf"):
        with pdf.PdfDocument(path) as doc:
            page = doc[index]
            bitmap = page.render(scale=300 / 72)
            return bitmap.to_pil().convert("RGB").copy(), len(doc)
    with Image.open(path) as im:
        im.seek(index)
        return im.convert("RGB"), getattr(im, "n_frames", 1)


def enhance(im, light, contrast):
    if light != 100:
        im = ImageEnhance.Brightness(im).enhance(light / 100)
    if contrast != 100:
        im = ImageEnhance.Contrast(im).enhance(contrast / 100)
    return im
