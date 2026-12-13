"""Exercise the actual page tools with isolated preferences and no OCR downloads."""

import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from test_studio import HOME

from churro_document_studio.image_tools import ImageDialog
from churro_document_studio.imaging import estimate, project_box, render
from churro_document_studio.projects import digest, dump
from churro_document_studio.studio import Studio


class ImageChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(
            ["test", "-platform", "offscreen"]
        )

    def setUp(self):
        self.im = Image.new("RGB", (650, 480), "white")
        for y in range(60, 440, 40):
            ImageDraw.Draw(self.im).line((20, y, 630, y), "black", 3)

    def test_live_adjustments(self):
        from churro_document_studio.adjustments import Adjustments
        from churro_document_studio.imaging import adjust_pixels

        def settle(dlg):
            for _ in range(300):
                QTest.qWait(15)
                if not dlg.timer.isActive() and not dlg.delay.isActive():
                    return
            self.fail("Preview timed out")

        root = Path(HOME.name)
        path = root / "adjustments.tif"
        image = Image.new("RGB", (1920, 900), "#d8d8d8")
        ImageDraw.Draw(image).line((300, 10, 300, 820), "#555555", 3)
        image.save(path, save_all=True, append_images=[image])
        original = digest(path)
        w = Studio()
        try:
            w.open_path(str(path))
            v = w.view
            v.fitmode = None
            v.scale(4, 4)
            v.centerOn(570, 385)
            v.box = [40, 50, 350, 420]
            def position():
                return (v.transform(), v.horizontalScrollBar().value(), v.verticalScrollBar().value())

            start = position()
            d = Adjustments(w)
            d.show()
            d.preset(2)
            self.assertEqual(d.values(), (-6, 28, 20))
            d.sliders[0].setValue(-40)
            d.request_preview()
            d.fields[0].setValue(-20)
            settle(d)
            self.assertEqual(d.sliders[0].value(), -20)
            self.assertEqual(v.page_item.pixmap().width(), 1500)
            self.assertEqual(v.page_item.pixmap().toImage().pixelColor(20, 20).red(),
                             adjust_pixels(d.pixels.small, d.values()).getpixel((20, 20))[0])
            self.assertEqual(position(), start)
            d.compare.click()
            self.assertEqual(v.page_item.pixmap().cacheKey(), d.before.cacheKey())
            d.compare.click()
            d.live.click()
            self.assertEqual(v.page_item.pixmap().width(), 1920)
            d.live.click()
            d.reject()
            self.assertEqual(w.image_steps(), [])
            self.assertEqual(position(), start)

            d = Adjustments(w)
            d.show()
            d.preset(4)
            d.fields[0].setValue(-10)
            d.commit()
            settle(d)
            self.assertEqual(d.result(), 1)
            w.apply_image({"adjust": list(d.values())}, d.output)
            expected = adjust_pixels(image, (-10, 0, 30))
            self.assertEqual(w.im.tobytes(), expected.tobytes())
            self.assertNotEqual(expected.tobytes(), adjust_pixels(image, (-10, 0, 0)).tobytes())
            self.assertEqual(position(), start)
            self.assertEqual(v.box, [40, 50, 350, 420])
            w.apply_image({"adjust": [10, 20, 0]})
            self.assertEqual(w.im.tobytes(), adjust_pixels(image, (10, 20, 0)).tobytes())
            w.apply_image("undo")
            self.assertEqual(w.im.tobytes(), expected.tobytes())
            w.apply_image("redo")
            d = Adjustments(w)
            self.assertEqual(d.values(), (10, 20, 0))
            d.preset(1)
            d.commit()
            settle(d)
            self.assertEqual(d.output.tobytes(), image.tobytes())
            w.apply_image({"crop": [100, 100, 800, 700]})
            w.apply_image({"angle": 2})
            pixels = w.im.tobytes()
            w.page.setValue(2)
            self.assertEqual(w.im.tobytes(), image.tobytes())
            w.page.setValue(1)
            w.path = str(root / "adjusted.json")
            w.save_project()
            w.open_path(w.path)
            self.assertEqual(w.im.tobytes(), pixels)
            self.assertEqual(render(image, w.image_steps()).tobytes(), pixels)

            from types import SimpleNamespace
            from unittest.mock import Mock
            from churro_document_studio.batch import Batch
            from churro_document_studio.segments import Planner
            from churro_document_studio.translations import tr2

            planner = Planner(w, tr2)
            planner.area.setCurrentIndex(1)
            self.assertEqual(planner.parts["A"][1].tobytes(), pixels)
            planner.reject()
            for page in (1, 2):
                w.page.setValue(page)
                job = dict(page=1, kind="page", light=100, contrast=100, rotation=0)
                batch = SimpleNamespace(w=w, paused=False, active=True, jobs=[job],
                                        live=Mock(), speed=Mock(), log=Mock(), proc=Mock(), tick=Mock())
                Batch.send(batch)
                with batch.tmp as directory, Image.open(Path(directory) / "input.png") as transmitted:
                    self.assertEqual(transmitted.tobytes(), pixels)
            self.assertEqual(digest(path), original)
        finally:
            w.dirty = False
            w.close()

    def test_angle_and_geometry(self):
        tilted = self.im.rotate(4.5, expand=True, fillcolor="white")
        self.assertAlmostEqual(estimate(tilted)[0], -4.5, delta=0.2)
        self.assertFalse(estimate(Image.new("RGB", (64, 64), "white"))[1])
        ops = [{"crop": [10, 20, 600, 400]}, {"angle": 12.5}]
        out = render(self.im, ops)
        self.assertGreater(out.width, 590)
        self.assertGreater(out.height, 380)
        self.assertEqual(
            project_box([30, 40, 50, 60], self.im.size, [], ops[:1]), [20, 20, 40, 40]
        )
        self.assertIsNone(project_box([0, 0, 9, 10], self.im.size, [], ops[:1]))
        marker = Image.new("RGB", self.im.size, "white")
        ImageDraw.Draw(marker).rectangle((150, 220, 155, 225), "black")
        x, y, r, b = project_box([150, 220, 156, 226], marker.size, [], ops)
        self.assertLess(render(marker, ops).crop((x, y, r, b)).getextrema()[0][0], 20)

    def test_preview_tools(self):
        def drag(a, b):
            port = c.viewport()
            QTest.mousePress(port, Qt.LeftButton, pos=c.mapFromScene(QPointF(*a)))
            QTest.mouseMove(port, c.mapFromScene(QPointF(*b)))
            QTest.mouseRelease(port, Qt.LeftButton, pos=c.mapFromScene(QPointF(*b)))

        for mode in ("manual", "line", "crop"):
            dlg = ImageDialog(None, self.im, mode, mode)
            dlg.show()
            self.app.processEvents()
            c = dlg.canvas
            c.fitmode = None
            if mode == "manual":
                dlg.angle.setValue(12.3)
                self.assertEqual(c.angle, -12.3)
                dlg.reset()
                self.assertEqual(c.angle, 0)
            elif mode == "line":
                c.resetTransform()
                drag((200, 200), (400, 220))
                self.assertEqual(dlg.angle.value(), 5.7)
                dlg.reset()
                c.resetTransform()
                drag((200, 100), (220, 300))
                self.assertEqual(dlg.angle.value(), -5.7)
            else:
                for zoom in (0.5, 1, 2):
                    dlg.reset()
                    c.resetTransform()
                    c.scale(zoom, zoom)
                    c.centerOn(300, 240)
                    drag((220, 160), (380, 300))
                    self.assertEqual(c.area, [220, 160, 380, 300])
                    self.assertEqual(len(c.handles()), 8)
                    drag((380, 300), (400, 320))
                    drag((300, 240), (320, 240))
                    self.assertEqual(c.area, [240, 160, 420, 320])
            dlg.reject()

    def test_pages_history_legacy_and_export(self):
        root = Path(HOME.name)
        src = root / "pages.tif"
        self.im.save(src, save_all=True, append_images=[self.im])
        original = digest(src)
        w = Studio()
        try:
            w.open_path(str(src))
            legacy = root / "legacy.json"
            legacy.write_text(dump(w.project), encoding="utf8")
            w.open_path(str(legacy))
            w.view.box = [50, 60, 130, 140]
            w.selection()
            w.open_path(
                str(Path(__file__).resolve().parents[1] / "examples/inventory.xml"),
                add=True,
            )
            raw = w.rec["raw"]
            w.view.box = [50, 60, 130, 140]
            w.text.selectAll()
            w.link()
            link = w.rec["links"][0]
            w.apply_image({"crop": [20, 30, 520, 430]})
            self.assertEqual(w.mapped_box(w.project["regions"][0]), [30, 30, 110, 110])
            self.assertTrue(w.review(w.rec))
            self.assertTrue(w.review(link))
            w.highlight(link)
            self.assertEqual(w.view.box, [30, 30, 110, 110])
            self.assertEqual(w.boxes("crop")[0][1], w.view.box)
            self.assertEqual(w.boxes("both")[0][1][2], 305)
            w.apply_image({"angle": -3.1})
            pixels = w.im.tobytes()
            w.apply_image("undo")
            self.assertEqual(w.im.size, (500, 400))
            w.apply_image("redo")
            self.assertEqual(w.im.tobytes(), pixels)
            w.page.setValue(2)
            self.assertEqual(w.im.size, self.im.size)
            w.page.setValue(1)
            w.path = str(root / "edited.json")
            w.save_project()
            w.open_path(w.path)
            self.assertEqual(w.im.tobytes(), pixels)
            self.assertEqual(w.rec["raw"], raw)
            dest = root / "out.png"
            with patch.object(
                QFileDialog, "getSaveFileName", return_value=(str(dest), "PNG")
            ):
                w.image_action("export")
            with Image.open(dest) as out:
                self.assertEqual(out.tobytes(), pixels)
            w.apply_image("reset")
            self.assertFalse(w.review(w.rec))
            self.assertEqual(w.mapped_box(link), link["box"])
            self.assertEqual(w.im.tobytes(), self.im.tobytes())
            self.assertEqual(digest(src), original)
        finally:
            w.dirty = False
            w.close()
