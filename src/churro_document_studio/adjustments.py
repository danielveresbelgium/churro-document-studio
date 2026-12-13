"""Live page adjustments. Only the GUI thread touches Qt objects."""

from concurrent.futures import ThreadPoolExecutor

from PIL import Image
from PIL.ImageQt import ImageQt
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap, QTransform
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QGridLayout, QLabel, QPushButton, QSlider, QSpinBox,
)

from .imaging import adjust_pixels, render, spatial_steps, tone
from .translations import tr2


class PagePixels:
    """Single-worker cache shared by all requests in one editing session."""

    def __init__(self, studio):
        self.source = studio.original
        self.ops = spatial_steps(studio.image_steps())
        self.base = studio.im if not any(tone(studio.image_steps())) else None
        self.small = None

    def process(self, values, full):
        if self.base is None:
            self.base = render(self.source, self.ops)
        if full:
            return adjust_pixels(self.base, values)
        if self.small is None:
            self.small = self.base
            scale = 1500 / max(self.base.size)
            if scale < 1:
                size = tuple(max(1, round(d * scale)) for d in self.base.size)
                self.small = self.base.resize(size, Image.Resampling.LANCZOS, reducing_gap=2)
        return adjust_pixels(self.small, values)


class Adjustments(QDialog):
    def __init__(self, studio):
        super().__init__(studio)
        self.setWindowTitle(tr2("Beeldinstellingen|Image Adjustments"))
        self.view = studio.view
        self.before = self.view.page_item.pixmap()
        self.start = tone(studio.image_steps())
        self.pixels = PagePixels(studio)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.future = None
        self.revision = 0
        self.output = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.request_preview)

        grid = QGridLayout(self)
        grid.setSpacing(10)
        self.presets = QComboBox()
        for name, values in [
            ("Aangepast|Custom", None),
            ("Origineel|Original", (0, 0, 0)),
            ("Vervaagde inkt|Faded Ink", (-6, 28, 20)),
            ("Hoog contrast|High Contrast", (0, 55, 0)),
            ("Licht verscherpen|Light Sharpening", (0, 0, 30)),
        ]:
            self.presets.addItem(tr2(name), values)
        grid.addWidget(self.presets, 0, 0, 1, 3)
        self.fields = []
        self.sliders = []
        for i, label in enumerate(("Helderheid|Brightness", "Contrast|Contrast", "Scherpte|Sharpness")):
            slider = QSlider(Qt.Horizontal)
            slider.setMinimumWidth(180)
            field = QSpinBox()
            for control in (slider, field):
                control.setAccessibleName(tr2(label))
                control.setRange(0 if i == 2 else -100, 100)
                control.setValue(self.start[i])
            slider.valueChanged.connect(field.setValue)
            field.valueChanged.connect(slider.setValue)
            field.valueChanged.connect(self.edited)
            self.fields.append(field)
            self.sliders.append(slider)
            grid.addWidget(QLabel(tr2(label)), i + 1, 0)
            grid.addWidget(slider, i + 1, 1)
            grid.addWidget(field, i + 1, 2)
        self.presets.activated.connect(self.preset)
        self.live = QCheckBox(tr2("Livevoorbeeld|Live Preview"))
        self.live.setChecked(True)
        self.live.toggled.connect(self.changed)
        grid.addWidget(self.live, 4, 0)
        self.compare = QPushButton(tr2("Voor / Na|Before / After"))
        self.compare.setAutoDefault(False)
        self.compare.setCheckable(True)
        self.compare.setStyleSheet("QPushButton:checked {background:#246e75;color:white;}")
        self.compare.toggled.connect(self.changed)
        grid.addWidget(self.compare, 4, 1, 1, 2)
        for i, (label, slot) in enumerate([
            ("Instellingen herstellen|Reset Adjustments", lambda: self.preset(1)),
            ("Annuleren|Cancel", self.reject),
            ("Toepassen|Apply", self.commit),
        ]):
            button = QPushButton(tr2(label))
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            grid.addWidget(button, 5, i)
        self.adjustSize()
        # Leave the document visible on the left, above the transcript pane.
        bounds = studio.screen().availableGeometry()
        self.move(max(bounds.left(), min(studio.frameGeometry().right(), bounds.right()) - self.width() - 24),
                  max(bounds.top(), min(studio.frameGeometry().top() + 120, bounds.bottom() - self.height() - 50)))

    def values(self):
        return tuple(field.value() for field in self.fields)

    def preset(self, index):
        values = self.presets.itemData(index)
        if values is not None:
            for field, value in zip(self.fields, values):
                field.setValue(value)
            self.presets.setCurrentIndex(index)
            self.compare.setChecked(False)

    def edited(self):
        self.presets.setCurrentIndex(0)
        self.changed()

    def restore(self):
        self.view.page_item.setTransform(QTransform())
        self.view.page_item.setPixmap(self.before)

    def changed(self):
        self.revision += 1
        self.pending = None
        if not self.live.isChecked() or self.compare.isChecked() or self.values() == self.start:
            self.delay.stop()
            self.restore()
        elif not self.delay.isActive():
            self.delay.start(35)

    def request_preview(self):
        self.queue(False)

    def commit(self):
        self.delay.stop()
        if self.values() == self.start:
            self.reject()
            return
        self.setEnabled(False)
        self.revision += 1
        self.queue(True)

    def queue(self, full):
        self.pending = (self.revision, self.values(), full)
        self.timer.start(15)
        self.poll()

    def poll(self):
        if self.future is not None:
            if not self.future.done():
                return
            future, self.future = self.future, None
            if self.running == self.revision:
                try:
                    image = future.result()
                except Exception as exc:
                    self.timer.stop()
                    self.setEnabled(True)
                    self.restore()
                    self.parent().warn(str(exc))
                    return
                if self.full:
                    self.output = image
                    self.accept()
                    return
                item = self.view.page_item
                item.setPixmap(QPixmap.fromImage(ImageQt(image)))
                item.setTransform(QTransform.fromScale(
                    self.before.width() / image.width, self.before.height() / image.height
                ))
        if self.pending is None:
            self.timer.stop()
            return
        self.running, values, self.full = self.pending
        self.pending = None
        self.future = self.pool.submit(self.pixels.process, values, self.full)

    def done(self, result):
        self.timer.stop()
        self.delay.stop()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.restore()
        super().done(result)
