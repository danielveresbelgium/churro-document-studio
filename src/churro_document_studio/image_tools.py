from math import atan2, degrees, hypot
from pathlib import Path

from PIL import Image, ImageChops
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from .adjustments import Adjustments
from .backend import protected
from .imaging import estimate, geometry, project_box, render, spatial_steps, split_position, steps, tone
from .projects import enhance
from .translations import tr2
from .viewer import Viewer


class Canvas(Viewer):
    aligned = Signal(float)

    def __init__(self, image, mode):
        super().__init__()
        self.image = image
        self.mode = mode
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.grid = False
        self.line = None
        self.drag = None
        self.setDragMode(
            self.DragMode.NoDrag
            if mode in ("crop", "line")
            else self.DragMode.ScrollHandDrag
        )
        self.setMouseTracking(True)
        if mode in ("crop", "line"):
            self.viewport().setCursor(Qt.CrossCursor)
        self.show_image(image)
        self.reset_box()

    def reset_box(self):
        self.area = [0, 0, *self.image.size]
        self.line = None
        self.drag = None
        self.viewport().update()

    def handles(self):
        x, y, r, b = self.area
        return {
            (i, j): QPointF(a, c)
            for i, a in enumerate((x, (x + r) / 2, r))
            for j, c in enumerate((y, (y + b) / 2, b))
            if (i, j) != (1, 1)
        }

    def drawForeground(self, p, rect):
        p.save()
        p.resetTransform()
        if self.grid:
            p.setPen(QPen(QColor(40, 160, 210, 165), 1))
            w, h = self.viewport().width(), self.viewport().height()
            for x in range(w // 2 % 48, w, 48):
                p.drawLine(x, 0, x, h)
            for y in range(h // 2 % 48, h, 48):
                p.drawLine(0, y, w, y)
        p.setPen(QPen(QColor("#ff922f"), 2))
        if self.mode == "crop":
            x, y, r, b = self.area
            target = QRectF(
                self.mapFromScene(QPointF(x, y)), self.mapFromScene(QPointF(r, b))
            )
            p.save()
            from PySide6.QtGui import QRegion

            p.setClipRegion(QRegion(self.viewport().rect()) - QRegion(target.toRect()))
            p.fillRect(self.viewport().rect(), QColor(0, 0, 0, 158))
            p.restore()
            p.drawRect(target)
            p.setBrush(Qt.white)
            for point in self.handles().values():
                p.drawRect(
                    QRectF(
                        self.mapFromScene(point).x() - 5,
                        self.mapFromScene(point).y() - 5,
                        10,
                        10,
                    )
                )
        elif self.line:
            p.drawLine(*(self.mapFromScene(QPointF(*point)) for point in self.line))
        p.restore()

    def mousePressEvent(self, e):
        if self.mode not in ("crop", "line"):
            return super().mousePressEvent(e)
        if e.button() != Qt.LeftButton:
            return
        self.origin = self.point(e)
        self.before = self.area.copy()
        self.drag = "new"
        if self.mode == "crop":
            for key, point in self.handles().items():
                if (
                    self.mapFromScene(point) - e.position().toPoint()
                ).manhattanLength() <= 10:
                    self.drag = key
                    return
            x, y, r, b = self.area
            a, c = self.origin
            if self.area != [0, 0, *self.image.size] and x < a < r and y < c < b:
                self.drag = "move"
        else:
            self.line = [self.origin, self.origin]

    def mouseMoveEvent(self, e):
        if self.drag is None:
            return super().mouseMoveEvent(e)
        a, c = self.origin
        u, v = self.point(e)
        if self.mode == "line":
            self.line = [self.origin, (u, v)]
        else:
            x, y, r, b = self.before
            if self.drag == "move":
                dx = max(-x, min(self.image.width - r, round(u - a)))
                dy = max(-y, min(self.image.height - b, round(v - c)))
                self.area = [x + dx, y + dy, r + dx, b + dy]
            elif self.drag == "new":
                if round(u) != round(a) and round(v) != round(c):
                    self.area = list(
                        map(round, [min(a, u), min(c, v), max(a, u), max(c, v)])
                    )
            else:
                i, j = self.drag
                self.area = [
                    min(round(u), r - 1) if i == 0 else x,
                    min(round(v), b - 1) if j == 0 else y,
                    max(round(u), x + 1) if i == 2 else r,
                    max(round(v), y + 1) if j == 2 else b,
                ]
            self.changed.emit()
        self.viewport().update()

    def mouseReleaseEvent(self, e):
        if self.drag is None:
            return super().mouseReleaseEvent(e)
        self.mouseMoveEvent(e)
        self.drag = None
        if self.mode == "line":
            (x, y), (r, b) = self.line
            if hypot(b - y, r - x) > 3:
                self.aligned.emit((degrees(atan2(b - y, r - x)) + 45) % 90 - 45)


class ImageDialog(QDialog):
    def __init__(self, parent, image, mode, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(1060, 760)
        self.canvas = Canvas(image, mode)
        self.crop = mode == "crop"
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setFixedSize(220, 210)
        self.thumb = image.copy()
        self.thumb.thumbnail((600, 600))
        layout = QVBoxLayout(self)
        body = QHBoxLayout()
        body.addWidget(self.canvas, 1)
        side = QVBoxLayout()
        body.addLayout(side)
        layout.addLayout(body, 1)
        hint = QLabel(
            tr2("Sleep een kader of de grepen.|Drag a box or its handles.")
            if self.crop
            else tr2(
                "Teken een horizontale of verticale lijn.|Trace a horizontal or vertical line."
            )
            if mode == "line"
            else tr2(
                "Controleer de hoek vóór toepassen.|Check the angle before applying."
            )
        )
        hint.setWordWrap(True)
        hint.setFixedWidth(220)
        side.addWidget(hint)
        side.addWidget(self.preview)
        self.details = QLabel()
        side.addWidget(self.details)
        self.grid = QCheckBox(tr2("Hulpraster|Grid"))
        self.grid.toggled.connect(self.update_preview)
        side.addWidget(self.grid)
        self.angle = QDoubleSpinBox()
        self.angle.setRange(-45, 45)
        self.angle.setDecimals(1)
        self.angle.setSingleStep(0.1)
        self.angle.setSuffix("°")
        if self.crop:
            auto = QPushButton(tr2("Randen zoeken|Detect borders"))
            auto.clicked.connect(self.borders)
            side.addWidget(auto)
        else:
            slider = QSlider(Qt.Horizontal)
            slider.setRange(-450, 450)
            slider.valueChanged.connect(lambda n: self.angle.setValue(n / 10))
            self.angle.valueChanged.connect(lambda n: slider.setValue(round(n * 10)))
            self.angle.valueChanged.connect(self.update_preview)
            self.canvas.aligned.connect(self.angle.setValue)
            side.addWidget(self.angle)
            side.addWidget(slider)
            if mode == "auto":
                value, confident = estimate(image)
                if not confident:
                    hint.setText(
                        tr2(
                            "Onzekere hoek. Controleer en pas aan.|Uncertain angle. Check and adjust."
                        )
                    )
                self.angle.setValue(value)
        side.addStretch()
        controls = QHBoxLayout()
        layout.addLayout(controls)
        for label, fn in [
            ("Passend|Fit", lambda: self.canvas.fit("page")),
            (
                "Bijsnijden herstellen|Reset Crop" if self.crop else "Herstellen|Reset",
                self.reset,
            ),
            (
                "Bijsnijden annuleren|Cancel Crop" if self.crop else "Annuleren|Cancel",
                self.reject,
            ),
            (
                "Bijsnijden toepassen|Apply Crop" if self.crop else "Toepassen|Apply",
                self.accept,
            ),
        ]:
            btn = QPushButton(tr2(label))
            btn.clicked.connect(fn)
            controls.addWidget(btn)
        self.canvas.changed.connect(self.update_preview)
        self.update_preview()

    def reset(self):
        self.canvas.reset_box()
        self.angle.setValue(0)
        self.update_preview()

    def borders(self):
        im = self.canvas.image.convert("L")
        bg = (
            255
            if sum(
                im.getpixel((x, y))
                for x in (0, im.width - 1)
                for y in (0, im.height - 1)
            )
            > 510
            else 0
        )
        box = (
            ImageChops.difference(im, Image.new("L", im.size, bg))
            .point(lambda p: 255 if p > 30 else 0)
            .getbbox()
        )
        self.canvas.area = list(box or (0, 0, *im.size))
        self.update_preview()

    def update_preview(self):
        c = self.canvas
        c.grid = self.grid.isChecked()
        if self.crop:
            x, y, r, b = c.area
            w, h = r - x, b - y
            # Scale the preview only. Coordinates always refer to full resolution.
            sx, sy = (
                self.thumb.width / c.image.width,
                self.thumb.height / c.image.height,
            )
            im = (
                c.image.crop(c.area)
                if max(w, h) <= 800
                else self.thumb.crop(
                    (
                        int(x * sx),
                        int(y * sy),
                        max(int(x * sx) + 1, round(r * sx)),
                        max(int(y * sy) + 1, round(b * sy)),
                    )
                )
            )
        else:
            angle = self.angle.value()
            c.rotate(-angle - c.angle)
            c.angle = -angle
            if c.fitmode:
                c.fit()
            im = self.thumb.rotate(
                angle, expand=True, fillcolor="white", resample=Image.Resampling.BICUBIC
            )
            (w, h), _ = geometry(c.image.size, [{"angle": angle}])
        self.details.setText(f"{w} × {h} px")
        self.preview.setPixmap(
            QPixmap.fromImage(ImageQt(im)).scaled(
                self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        c.viewport().update()


def icon(symbol):
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#226987"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(1, 1, 46, 46, 9, 9)
    p.setPen(QPen(Qt.white, 3))
    if symbol == "crop":
        p.drawPolyline([QPointF(13, 5), QPointF(13, 35), QPointF(43, 35)])
        p.drawPolyline([QPointF(5, 13), QPointF(35, 13), QPointF(35, 43)])
    else:
        font = p.font()
        font.setPixelSize(32)
        p.setFont(font)
        p.drawText(pix.rect(), Qt.AlignCenter, symbol)
    p.end()
    return QIcon(pix)


class ImageTools:
    def image_menu(self, menu, action):
        m = menu("Afbeelding|Image")
        for mode, title, symbol in [
            ("auto", "Automatisch rechtzetten|Auto Deskew", "✧"),
            ("manual", "Handmatig rechtzetten|Manual Deskew", "∠"),
            ("line", "Rechtzetten met lijn|Straighten by Line", "⟋"),
            ("crop", "Bijsnijden|Crop", "crop"),
            ("undo", "Beeldbewerking ongedaan maken|Undo Image Edit", "↶"),
            ("redo", "Beeldbewerking opnieuw|Redo Image Edit", "↷"),
            ("reset", "Afbeelding herstellen|Reset Image", "⟲"),
            ("export", "Bewerkte afbeelding exporteren|Export Processed Image", "⇩"),
        ]:
            a = action(
                m, title, lambda k=mode, t=title: self.image_action(k, tr2(t)), bar=True
            )
            a.setIcon(icon(symbol))

    def image_steps(self, page=None):
        return steps(self.project, page or self.page.value())

    def mapped_box(self, item):
        if not item or not item.get("box"):
            return None
        return project_box(
            item["box"],
            self.original.size,
            item.get("image_steps", []),
            self.image_steps(),
        )

    def review(self, item):
        if (item.get("image_steps", []) != self.image_steps(item["page"])
                or item.get("restoration") != self.active_recipe(item["page"])):
            return tr2(
                " ⚠ Andere beeldversie · controleren| ⚠ Different image version · review"
            )
        return ""

    def image_action(self, mode, title=""):
        if not self.im or self.busy:
            return self.warn(
                "Open een pagina en wacht tot OCR klaar is.|Open a page and wait for OCR to finish."
            )
        if mode == "export":
            path, _ = QFileDialog.getSaveFileName(
                self, title, "processed.png", "PNG (*.png)"
            )
            if path:
                dest = Path(path).with_suffix(".png").resolve()
                if (
                    protected(dest)
                    or dest.exists()
                    or dest == Path(self.project["source"]).resolve()
                ):
                    return self.warn("Kies een nieuw bestand.|Choose a new file.")
                with dest.open("xb") as f:
                    self.view.image.rotate(-self.view.angle, expand=True).save(f, "PNG")
            return
        if mode in ("reset", "undo", "redo"):
            return self.apply_image(mode)
        dlg = ImageDialog(self, self.im, mode, title)
        try:
            if dlg.exec():
                if dlg.crop:
                    if dlg.canvas.area != [0, 0, *self.im.size]:
                        self.apply_image({"crop": dlg.canvas.area})
                elif dlg.angle.value():
                    self.apply_image({"angle": dlg.angle.value()})
        finally:
            dlg.deleteLater()

    def adjust(self):
        if not self.im or self.busy:
            return self.warn(
                "Open een pagina en wacht tot OCR klaar is.|Open a page and wait for OCR to finish."
            )
        dlg = Adjustments(self)
        try:
            if dlg.exec() and dlg.output is not None:
                self.apply_image({"adjust": list(dlg.values())}, dlg.output)
        finally:
            dlg.deleteLater()

    def apply_image(self, operation, prepared=None):
        page = self.page.value()
        state = self.project.get("images", {}).get(str(page), {})
        old = self.image_steps()
        undo, redo = list(state.get("undo", [])), list(state.get("redo", []))
        v = self.view
        snapshot = dict(
            steps=old,
            box=v.box,
            split=v.fraction,
            horizontal=v.horizontal,
            angle=v.angle,
            light=self.light,
            contrast=self.contrast,
        )
        restore = None
        if operation == "undo":
            if not undo:
                return
            restore = undo.pop()
            new = restore["steps"]
            redo.append(snapshot)
        elif operation == "redo":
            if not redo:
                return
            restore = redo.pop()
            new = restore["steps"]
            undo.append(snapshot)
        else:
            if operation == "reset":
                new = []
            elif "adjust" in operation:
                new = spatial_steps(old)
                if any(operation["adjust"]):
                    new.append(operation)
            else:
                new = spatial_steps(old) + [operation]
                if any(tone(old)):
                    new.append({"adjust": list(tone(old))})
            if new == old and (v.angle, self.light, self.contrast) == (0, 100, 100):
                return
            undo.append(snapshot)
            redo.clear()
        try:
            image = prepared if prepared is not None else render(self.original, new)
        except ValueError as exc:
            return self.warn(str(exc))
        self.project.setdefault("images", {})[str(page)] = dict(
            steps=new, undo=undo, redo=redo
        )
        same_geometry = spatial_steps(old) == spatial_steps(new)
        previous_angle = v.angle
        if restore:
            v.angle, self.light, self.contrast = (
                restore["angle"],
                restore["light"],
                restore["contrast"],
            )
            v.box = restore["box"]
            v.fraction = restore["split"]
            if v.mode == "split":
                self.tools.setCurrentIndex(3 if restore["horizontal"] else 2)
        else:
            if operation == "reset":
                v.angle, self.light, self.contrast = 0, 100, 100
            elif "adjust" in operation:
                self.light = self.contrast = 100
            if not same_geometry:
                region = dict(horizontal=v.horizontal, split=v.fraction, image_steps=old)
                v.fraction = split_position(region, self.original.size, new)
                v.box = project_box(v.box, self.original.size, old, new)
        self.im = image
        shown = enhance(image, self.light, self.contrast)
        if same_geometry and previous_angle == v.angle:
            v.image = shown
            v.page_item.setPixmap(QPixmap.fromImage(ImageQt(shown)))
            v.draw()
        else:
            v.fitmode = "page"
            v.show_image(shown)
        for i, r in enumerate(self.project["records"]):
            self.pick.setItemText(i, self.record_label(i, r))
        for i, link in enumerate((self.rec or {}).get("links", [])):
            self.links.setItemText(
                i, str(i + 1) + " · " + link["fragment"][:24] + self.review(link)
            )
        self.mark()
        self.update_info()
