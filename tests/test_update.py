"""Offline update checks with synthetic releases, no model or Git credentials."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

SPEC = importlib.util.spec_from_file_location(
    "studio_update", Path(__file__).resolve().parents[1] / "scripts/update.py"
)
up = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(up)


def metadata(version):
    return f'[project]\nname="churro-document-studio"\nversion="{version}"\ndependencies=[]\n'.encode()


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Studio with spaces"
        self.root.mkdir()
        self.home = Path(tmp.name) / "user"
        self.home.mkdir()
        self.enterContext(patch.dict(os.environ, {"CHURRO_STUDIO_HOME": str(self.home)}))
        self.enterContext(patch.object(up.shutil, "which", return_value="uv"))
        self.enterContext(patch("builtins.input", return_value="yes"))
        self.enterContext(patch("builtins.print"))
        name = "Churro-Document-Studio-0.4.1-Windows.zip"
        data = io.BytesIO()
        with ZipFile(data, "w") as archive:
            for f in up.REQUIRED:
                archive.writestr("Churro-Document-Studio/" + f,
                                 metadata("0.4.1") if f == "pyproject.toml" else b"new")
            for f in ("models/sample.bin", "../settings.ini", "Projects/my.json"):
                archive.writestr("Churro-Document-Studio/" + f, b"wrong")
        self.data = data.getvalue()
        self.release = dict(tag_name="v0.4.1", prerelease=False, draft=False, assets=[dict(
            name=name, size=len(self.data), digest="sha256:" + hashlib.sha256(self.data).hexdigest(),
            browser_download_url=f"https://github.com/{up.REPO}/releases/download/v0.4.1/{name}")])
        self.saved = [self.home / "settings.ini", self.root / "models/sample.bin",
                      self.root / "Projects/my.json", self.root / "scan.tiff"]
        for file in self.saved + [self.root / up.LAUNCHER, self.root / "update.bat"]:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"old")
        (self.root / "pyproject.toml").write_bytes(metadata("0.4.0"))

    def tearDown(self):
        for file in self.saved:
            self.assertEqual(file.read_bytes(), b"old")

    def test_available(self):
        with patch.object(up, "fetch", side_effect=[json.dumps(self.release), self.data]), \
                patch.object(up.subprocess, "run") as process:
            up.update(self.root)
        self.assertIn("--no-deps", process.call_args_list[0].args[0])
        self.assertEqual(up.project(self.root)["version"], "0.4.1")
        self.assertEqual((self.root / "update.bat").read_bytes(), b"new")
        self.assertEqual(next((self.root / ".studio-backups").glob("*/update.bat")).read_bytes(), b"old")

    def test_current_or_declined(self):
        with patch.object(up, "fetch", return_value=json.dumps(self.release)) as fetch:
            with patch("builtins.input", return_value="n"):
                up.update(self.root)
            self.assertEqual(fetch.call_count, 1)
            (self.root / "pyproject.toml").write_bytes(metadata("0.4.1"))
            with patch("builtins.input", side_effect=AssertionError):
                up.update(self.root)
            self.assertEqual(fetch.call_count, 2)

    def test_prerelease(self):
        self.release["prerelease"] = True
        with patch.object(up, "fetch", return_value=json.dumps(self.release)), self.assertRaises(up.UpdateError):
            up.update(self.root)

    def test_network_and_integrity(self):
        for failures in ([TimeoutError()], [json.dumps(self.release), ConnectionResetError()],
                         [json.dumps(self.release), b"X" * len(self.data)]):
            with patch.object(up, "fetch", side_effect=failures), self.assertRaises((up.UpdateError, OSError)):
                up.update(self.root)
            self.assertFalse((self.root / ".studio-backups").exists())
            self.assertEqual(up.project(self.root)["version"], "0.4.0")

    def test_rollback(self):
        def fail(*args, **kwargs):
            (self.root / up.LAUNCHER).write_bytes(b"broken")
            raise OSError("test installer failure")

        with patch.object(up, "fetch", side_effect=[json.dumps(self.release), self.data]), \
                patch.object(up.subprocess, "run", side_effect=fail), self.assertRaises(OSError):
            up.update(self.root)
        self.assertEqual(up.project(self.root)["version"], "0.4.0")
        self.assertEqual((self.root / up.LAUNCHER).read_bytes(), b"old")
        self.assertEqual((self.root / "update.bat").read_bytes(), b"old")
        self.assertFalse((self.root / "scripts/update.py").exists())

    def test_running_studio(self):
        from PySide6.QtCore import QLockFile

        lock = QLockFile(str(self.home / "studio.lock"))
        self.assertTrue(lock.tryLock(0))
        try:
            with patch.object(up, "fetch", side_effect=[json.dumps(self.release), self.data]), \
                    patch("builtins.input", side_effect=["y", "q"]) as prompt:
                up.update(self.root)
                self.assertIn("Close Studio", prompt.call_args.args[0])
            self.assertEqual(up.project(self.root)["version"], "0.4.0")
        finally:
            lock.unlock()

    def test_pinned_packages(self):
        info = {"dependencies": ["PySide6-Essentials==6.12.1"]}
        dist = self.root / up.SITE / "PySide6_Essentials-6.12.1.dist-info"
        dist.mkdir(parents=True)
        (dist / "METADATA").write_text("Name: PySide6_Essentials\nVersion: 6.12.1\n")
        self.assertEqual(up.check_pins(self.root, info), [])
        info["dependencies"].append("other==1.0")
        self.assertEqual(up.check_pins(self.root, info), ["other==1.0"])
