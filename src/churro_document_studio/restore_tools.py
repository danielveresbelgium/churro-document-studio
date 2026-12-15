from pathlib import Path
from hashlib import sha256

import numpy as np
from PIL import Image
from PIL.ImageQt import ImageQt
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QVBoxLayout, QProgressDialog, QScrollArea

from .backend import PREF
from .imaging import render
from .projects import digest, enhance
from .restoration import engine
from .restoration.studio import Studio, Job
from .translations import tr2, preferred_language


def inputs(path, page, frame, expected):
    actual = digest(path)
    if path.suffix.lower() == ".pdf":
        pixels, dpi = np.asarray(frame), (300, 300)
    else:
        with Image.open(path) as im:
            im.seek(page - 1)
            pixels, dpi, _ = engine.decode(im, actual)
    if actual != expected or pixels.shape[:2] != frame.size[::-1]:
        raise ValueError(tr2("Bron gewijzigd|Source changed"))
    return pixels, tuple(map(float, dpi)) if dpi else None, actual


def settings(recipe):
    values, roi, lines = recipe["state"]
    if (len(values) != 11 or values[-1] not in range(3)
            or not all(type(v) is int and 0 <= v <= 100 for v in values)
            or recipe["profile"] not in range(len(engine.PROFILES))):
        raise ValueError("Invalid restoration settings")
    strokes = []
    for kind, width, points in lines:
        if kind not in (1, 2, 3) or width not in range(1, 501) or not points:
            raise ValueError("Invalid brush")
        strokes.append((kind, width, [tuple(p) for p in points]))
    return (values, roi, strokes), recipe["profile"]


def restored(pixels, dpi):
    image = Image.fromarray(pixels)
    if dpi:
        image.info["dpi"] = dpi
    return image


class Workspace(Studio):
    def __init__(self, dialog, owner, saved):
        super().__init__()
        self.dialog = dialog
        self.en = preferred_language() == "EN"
        self.dark = PREF.value("theme", "Dark") == "Dark"
        self.translate()
        self.style()
        self.page_number = owner.page.value()
        self.loading = Path(owner.project["source"])
        self.saved = settings(saved) if saved else None
        self.setParent(dialog, Qt.Widget)
        self.setWindowIcon(owner.windowIcon())
        # Allow a smaller window than the toolbar and controls require.
        scroll = QScrollArea(dialog)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(self)
        QVBoxLayout(dialog).addWidget(scroll)
        dialog.setWindowTitle(tr2("Documentrestauratie|Document Restoration")
                              + f" · {self.loading.name} · p.{self.page_number}")
        args = self.loading, self.page_number, owner.source_frame, owner.project["hash"]
        self.start("load", lambda tick: inputs(*args))

    def accept_result(self):
        if self.acceptBtn.isEnabled() and self.result is not None:
            self.dialog.accept()

    def closeEvent(self, event):
        self.dialog.reject()
        event.accept()


class RestorationTools:
    def restoration_menu(self, menu, action):
        m = menu("Documentrestauratie|Document Restoration")
        action(m, "Openen / opnieuw bewerken…|Open / edit again…", self.edit_restoration)
        action(m, "Gerestaureerde afbeelding voor OCR|Use restored image for OCR",
               lambda: self.switch_source("use"))
        action(m, "Originele afbeelding voor OCR|Use original image for OCR",
               lambda: self.switch_source("original"))
        action(m, "Restauratie verwerpen|Discard restoration",
               lambda: self.switch_source("discard"))
        action(m, "Restauratie exporteren…|Export restoration…",
               lambda: self.edit_restoration(True))

    def entry(self, page):
        return self.project.get("restorations", {}).get(str(page), {})

    def active_recipe(self, page):
        entry = self.entry(page)
        return entry.get("recipe") if entry.get("active") else None

    def active_label(self):
        if not self.project["source"]:
            return ""
        return "   ·   OCR · " + (tr2("Gerestaureerd|Restored")
            if self.active_recipe(self.page.value()) else tr2("Origineel|Original"))

    def version_label(self, record):
        if record.get("model") == "import":
            return " · Import"
        recipe = record.get("restoration")
        return " · " + (tr2("Gerestaureerd|Restored") + " " + recipe["pixels"][:8]
                        if recipe else tr2("Origineel|Original"))

    def active_source(self, frame, page):
        recipe = self.active_recipe(page)
        if not recipe:
            return frame
        return self.rebuild_restoration(frame, page, recipe)

    def rebuild_restoration(self, frame, page, recipe):
        args = Path(self.project["source"]), page, frame, self.project["hash"]
        def compute(tick):
            src, dpi, _ = inputs(*args)
            pixels, _ = engine.restore(src, settings(recipe)[0], tick)
            if sha256(pixels).hexdigest() != recipe["pixels"]:
                raise ValueError(tr2("Restauratie wijkt af|Restoration mismatch"))
            return restored(pixels, dpi)

        progress = QProgressDialog(tr2("Restauratie laden…|Loading restoration…"),
                                   "", 0, 100, self)
        progress.setCancelButton(None)
        progress.setWindowFlags(Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.setMinimumDuration(0)
        job = Job("process", compute)
        job.progress.connect(progress.setValue)
        job.finished.connect(progress.accept)
        job.start()
        progress.exec()
        job.wait()
        progress.deleteLater()
        if job.error:
            raise ValueError(job.error)
        return job.value

    def available(self):
        if self.busy or not self.im:
            self.warn("Open een pagina en wacht tot OCR klaar is.|Open a page and wait for OCR to finish.")
            return False
        return True

    def edit_restoration(self, export_only=False):
        if not self.available():
            return
        saved = self.entry(self.page.value()).get("recipe")
        if export_only and not saved:
            return self.warn("Accepteer eerst een restauratie.|Accept a restoration first.")
        dialog = QDialog(
            self,
            Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
            | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint,
        )
        panel = None
        try:
            panel = Workspace(dialog, self, saved)
            if export_only:
                panel.export_when_ready = True
            key = "restoration/windowGeometry"
            geometry = PREF.value(key)
            if not geometry or not dialog.restoreGeometry(geometry):
                dialog.resize(1340, 850)
                dialog.setWindowState(Qt.WindowMaximized)
            # Keep the source page locked while editing. Qt stores the normal
            # bounds and maximized state together, without reopening minimized.
            result = dialog.exec()
            PREF.setValue(key, dialog.saveGeometry())
            PREF.sync()
            if result == QDialog.Accepted and panel.acceptBtn.isEnabled():
                pixels = panel.result
                recipe = dict(state=panel.state(), profile=panel.profile.currentIndex(),
                              engine=engine.VERSION, source_sha256=self.project["hash"],
                              dpi=panel.meta[0], pixels=sha256(pixels).hexdigest())
                self.activate_restoration(restored(pixels, panel.meta[0]), recipe, True)
        finally:
            if panel is not None:
                panel.timer.stop()
                if panel.job:
                    panel.job.finished.disconnect(panel.done)
                    if panel.job.kind != "export":
                        panel.job.requestInterruption()
                    panel.job.wait()
                panel.src = panel.result = panel.labels = None
                panel.canvas.left = panel.canvas.right = panel.canvas.overlay = None
            dialog.deleteLater()

    def switch_source(self, mode):
        if not self.available():
            return
        page = self.page.value()
        recipe = self.entry(page).get("recipe")
        if not recipe:
            return self.warn("Geen restauratie voor deze pagina.|No restoration for this page.")
        if mode == "discard":
            if not self.ask("Restauratie verwerpen en transcripties behouden?|Discard restoration and keep transcripts?"):
                return
            recipe = None
        frame = self.rebuild_restoration(self.source_frame, page, recipe) if mode == "use" else self.source_frame
        self.activate_restoration(frame, recipe, mode == "use")

    def activate_restoration(self, frame, recipe, active):
        im = render(frame, self.image_steps())
        shown = enhance(im, self.light, self.contrast)
        pixmap = QPixmap.fromImage(ImageQt(shown))
        entries = self.project.setdefault("restorations", {})
        key = str(self.page.value())
        if recipe:
            entries[key] = dict(active=active, recipe=recipe)
        else:
            entries.pop(key, None)
        self.original, self.im = frame, im
        self.view.image = shown
        self.view.page_item.setPixmap(pixmap)
        self.view.draw()
        self.retranslate()
        self.mark("restoration")
        self.update_info()
