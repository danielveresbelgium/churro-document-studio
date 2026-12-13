"""No model, Churro installation or display required."""
import os
from pathlib import Path
import tempfile
import unittest

HOME = tempfile.TemporaryDirectory()
os.environ["CHURRO_STUDIO_HOME"] = HOME.name

from churro_document_studio import backend, records, projects
from churro_document_studio.export import export
from churro_document_studio.segments import propose
from churro_document_studio.studio import Studio

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "inventory.png"


class Checks(unittest.TestCase):
    def test_isolation(self):
        self.assertEqual(backend.ROOT, Path(HOME.name))
        self.assertTrue(backend.ENGINE.is_file())
        self.assertTrue(callable(Studio))

    def test_segments(self):
        im, _ = projects.load_image(str(SAMPLE), 0)
        cuts = propose(im, 5, True)
        self.assertEqual([cuts[0], cuts[-1]], [0, im.height])
        self.assertEqual(len(set(cuts)), 6)
        self.assertEqual(cuts, sorted(cuts))

    def test_edit_export(self):
        raw = SAMPLE.with_suffix(".xml").read_text(encoding="utf8")
        table = records.parse(raw)
        records.setcell(table[1][1], "Cotton")
        record = dict(raw=raw, xml=records.serialize(table), rows={}, text="")
        self.assertIn("Cotton", export(record, "CSV", False, 0, ""))
        self.assertEqual(export(record, "XML", True, 0, ""), raw)

    def test_write_and_reopen(self):
        from types import SimpleNamespace
        w = SimpleNamespace(project={"source": str(SAMPLE), "records": []},
                            recovery=backend.ROOT / "recovery.json", warn=lambda _: None)
        target = backend.ROOT / "result.csv"
        self.assertTrue(Studio.target(w, target, "A,B"))
        self.assertEqual(target.read_text(), "A,B")
        self.assertFalse(Studio.target(w, SAMPLE, "blocked"))

    def test_first_start_and_selection(self):
        from PIL import Image
        from PySide6.QtCore import QPointF, Qt, QTimer
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QComboBox

        app = QApplication.instance() or QApplication(["studio", "-platform", "offscreen"])
        backend.PREF.clear()
        window = Studio()
        window.show()
        try:
            seen = []

            def inspect_settings():
                dialog = app.activeModalWidget()
                seen.append(dialog.windowTitle())
                seen.extend(c.currentText() for c in dialog.findChildren(QComboBox)
                            if c.itemText(0) == "NL")
                dialog.reject()

            QTimer.singleShot(0, inspect_settings)
            window.settings()
            self.assertEqual(seen, ["Settings", "EN"])
            self.assertEqual(window.menuBar().actions()[0].text(), "File")
            view = window.view
            view.show_image(Image.new("RGB", (200, 160)))
            port = view.viewport()
            for zoom in (0.5, 1, 2):
                view.resetTransform()
                view.scale(zoom, zoom)
                window.tools.setCurrentIndex(1)
                start = view.mapFromScene(QPointF(40, 40))
                end = view.mapFromScene(QPointF(120, 100))
                self.assertEqual(port.cursor().shape(), Qt.CrossCursor)
                QTest.mousePress(port, Qt.LeftButton, pos=start)
                QTest.mouseMove(port, end)
                self.assertEqual(port.cursor().shape(), Qt.CrossCursor)
                QTest.mouseRelease(port, Qt.LeftButton, pos=end)
                self.assertEqual(view.box, [40, 40, 120, 100])
                QTest.mousePress(port, Qt.LeftButton, pos=end)
                QTest.keyClick(view, Qt.Key_Escape)
                QTest.mouseRelease(port, Qt.LeftButton, pos=end)
                self.assertEqual(view.box, [40, 40, 120, 100])
                self.assertEqual(port.cursor().shape(), Qt.OpenHandCursor)
                self.assertEqual(window.tools.currentIndex(), 0)
            window.tools.setCurrentIndex(1)
            window.tools.setCurrentIndex(2)
            self.assertNotEqual(port.cursor().shape(), Qt.CrossCursor)
        finally:
            window.dirty = False
            window.close()
            backend.PREF.clear()

    def test_language_switch_preserves_live_document(self):
        from copy import deepcopy
        from unittest.mock import patch

        from PySide6.QtCore import QEvent, QSettings, QTimer
        from PySide6.QtWidgets import QApplication, QComboBox, QDialog
        from churro_document_studio.settings import BackendPanel

        app = QApplication.instance() or QApplication(["studio", "-platform", "offscreen"])
        pref = backend.PREF
        pref.setValue("language", "NL")
        pref.setValue("backend/python", "test-python.exe")
        window = Studio()
        window.show()
        try:
            window.open_path(str(SAMPLE))
            window.open_path(str(SAMPLE.with_suffix(".xml")), add=True)
            window.text.insertPlainText("Correction")
            window.view.box = [1, 2, 30, 40]
            window.selection()
            project = deepcopy(window.project)
            editor = window.text
            profile = window.profile
            config = backend.current()
            titles = []

            def accept_settings():
                dialog = app.activeModalWidget()
                try:
                    titles.append(dialog.windowTitle())
                    language = next(c for c in dialog.findChildren(QComboBox)
                                    if c.itemText(0) == "NL")
                    language.setCurrentText(target)
                finally:
                    dialog.accept()

            with patch.object(window.batch, "unload") as unload:
                for target in ("EN", "NL", "EN", "NL", "EN"):
                    QTimer.singleShot(0, accept_settings)
                    window.settings()
                    app.sendPostedEvents(None, QEvent.DeferredDelete)
                    self.assertFalse(window.findChildren(BackendPanel))
                    self.assertFalse(window.findChildren(QDialog))
                    self.assertEqual(window.tabs.tabText(0), "Text" if target == "EN" else "Leestekst")
                    self.assertEqual(window.menuBar().actions()[0].text(), "File" if target == "EN" else "Bestand")
                    self.assertIs(window.text, editor)
                    self.assertTrue(editor.document().isUndoAvailable())
                    self.assertTrue(window.dirty)
                    self.assertEqual(window.project, project)
                    self.assertEqual(window.view.box, [1, 2, 30, 40])
                    self.assertEqual(window.profile, profile)
                    self.assertEqual(backend.current(), config)
                    self.assertEqual(QSettings(pref.fileName(), QSettings.IniFormat).value("language"), target)
                unload.assert_not_called()
            self.assertEqual(titles, ["Instellingen", "Settings"] * 2 + ["Instellingen"])
        finally:
            window.dirty = False
            window.close()
            pref.clear()
