"""Locate an independent Churro Python environment without executing candidates."""

import os
from pathlib import Path

from PySide6.QtCore import QDir, QSettings

ROOT = Path(
    os.getenv("CHURRO_STUDIO_HOME")
    or Path(os.environ["LOCALAPPDATA"]) / "ChurroDocumentStudio"
)
ROOT.mkdir(parents=True, exist_ok=True)
PREF = QSettings(str(ROOT / "settings.ini"), QSettings.IniFormat)
ENGINE = Path(__file__).with_name("engine.py")
KEYS = ("root", "python", "model", "cache")


def defaults(root):
    root = Path(root)
    candidates = [
        root / p
        for p in (
            ".venv/Scripts/python.exe",
            "venv/Scripts/python.exe",
            "Scripts/python.exe",
            "python.exe",
        )
    ]
    exe = next((p for p in candidates if p.is_file()), candidates[0])
    home = root / "models"
    if not home.is_dir():
        home = Path(os.getenv("HF_HOME") or Path.home() / ".cache/huggingface")
    return [str(root), str(exe), "", str(home)]


def detect():
    roots = [
        os.getenv("CHURRO_HOME"),
        Path.home() / "Churro",
        *(Path(d.absolutePath()) / "Churro" for d in QDir.drives()),
        os.getenv("VIRTUAL_ENV"),
        os.getenv("CONDA_PREFIX"),
    ]
    for root in filter(None, roots):
        values = defaults(root)
        exe = Path(values[1])
        prefix = (
            exe.parent.parent if exe.parent.name.lower() == "scripts" else exe.parent
        )
        if exe.is_file() and (prefix / "Lib/site-packages/churro_ocr").is_dir():
            return values
    return [""] * 4


def current():
    return [PREF.value("backend/" + k, "") for k in KEYS]


def command(values, mode):
    _, exe, model, cache = values
    return exe, ["-I", "-B", "-X", "utf8", str(ENGINE), mode, model, cache]


def protected(dest):
    _, _, model, cache = current()
    return any(Path(p).resolve() in dest.parents for p in (model, cache) if p)
