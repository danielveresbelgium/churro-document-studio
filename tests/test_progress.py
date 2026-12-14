"""Exercise the same progress transitions as the local OCR worker."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

HOME = tempfile.TemporaryDirectory()
os.environ["CHURRO_STUDIO_HOME"] = HOME.name

from PySide6.QtWidgets import QApplication
from churro_document_studio.studio import Studio


class ProgressChecks(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication(["studio", "-platform", "offscreen"])
        self.w = Studio()
        self.w.open_path(str(Path(__file__).resolve().parents[1] / "examples/inventory.png"))
        self.b = self.w.batch
        self.b.ready = True
        self.b.proc = Mock()
        self.w.warn = Mock()
        self.w.backup = Mock()

    def tearDown(self):
        self.b.proc = None
        self.b.cancel()
        self.w.dirty = False
        self.w.close()

    def result(self):
        self.b.proc.canReadLine.side_effect = [True, False]
        self.b.proc.readLine.return_value = json.dumps(
            dict(raw="sample", seconds=1, peakMiB=1, tokens=2)
        ).encode()
        self.b.receive()

    def test_single_and_failure(self):
        self.w.start("page")
        self.assertEqual(self.b.bar.maximum(), 0)
        self.w.backup.side_effect = OSError("test failure")
        self.result()
        self.assertFalse(self.w.busy)
        self.assertEqual(self.b.bar.maximum(), 1)
        self.assertEqual(self.b.bar.value(), 0)
        self.w.warn.assert_called_once()

    def test_queue(self):
        self.w.start("both")
        self.b.toggle()
        self.result()
        self.assertEqual(self.b.bar.value(), 1)
        self.assertEqual(self.b.bar.maximum(), 2)
        self.assertIn("1/2", self.b.state.text())
        self.assertIsNone(self.b.segment_start)
        self.b.toggle()
        self.result()
        self.assertEqual(self.b.bar.value(), 2)
        self.assertFalse(self.w.busy)

    def test_cancel(self):
        self.w.start("page")
        self.b.cancel()
        self.assertFalse(self.w.busy)
        self.assertEqual(self.b.bar.maximum(), 1)
        self.assertEqual(self.b.bar.value(), 0)
