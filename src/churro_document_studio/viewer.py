from PIL.ImageQt import ImageQt
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView


class Viewer(QGraphicsView):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.mode = "pan"
        self.anchor = None
        self.box = None
        self.horizontal = False
        self.fraction = 0.5
        self.angle = 0
        self.fitmode = "page"
        self.setBackgroundBrush(QColor("#282c32"))

    def show_image(self, im):
        self.scene().clear()
        self.image = im
        if im is None:
            return
        self.page_item = self.scene().addPixmap(QPixmap.fromImage(ImageQt(im)))
        self.setSceneRect(0, 0, *im.size)
        pen = QPen(QColor("#ff984d"), 2)
        pen.setCosmetic(True)
        self.rectitem = self.scene().addRect(QRectF(), pen, QColor(255, 154, 70, 42))
        self.divider = self.scene().addLine(0, 0, 0, 0, pen)
        self.draw()
        self.fit()

    def draw(self):
        if self.image is None:
            return
        self.rectitem.setRect(
            QRectF(QPointF(*self.box[:2]), QPointF(*self.box[2:]))
            if self.box
            else QRectF()
        )
        w, h = self.image.size
        self.divider.setVisible(self.mode == "split")
        if self.horizontal:
            self.divider.setLine(0, h * self.fraction, w, h * self.fraction)
        else:
            self.divider.setLine(w * self.fraction, 0, w * self.fraction, h)

    def tool(self, mode):
        if self.anchor is not None:
            if self.mode == "select":
                self.box = self.previous_box
            self.anchor = None
        self.mode = mode
        self.setDragMode(
            self.DragMode.ScrollHandDrag if mode == "pan" else self.DragMode.NoDrag
        )
        if mode == "select":
            self.viewport().setCursor(Qt.CursorShape.CrossCursor)
        elif mode != "pan":
            self.viewport().unsetCursor()
        self.draw()

    def fit(self, mode=None):
        if mode:
            self.fitmode = mode
        if not self.fitmode or getattr(self, "image", None) is None:
            return
        self.resetTransform()
        self.rotate(self.angle)
        if self.fitmode == "page":
            self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)
        if self.fitmode == "width":
            scale = (self.viewport().width() - 18) / self.transform().mapRect(
                self.sceneRect()
            ).width()
            self.scale(scale, scale)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "fitmode"):
            self.fit()

    def wheelEvent(self, e):
        self.fitmode = None
        z = 1.18 if e.angleDelta().y() > 0 else 1 / 1.18
        if 0.00001 < self.transform().determinant() * z * z < 900:
            self.scale(z, z)
        e.accept()

    def point(self, e):
        p = self.mapToScene(e.position().toPoint())
        return (
            max(0, min(self.image.width, p.x())),
            max(0, min(self.image.height, p.y())),
        )

    def mousePressEvent(self, e):
        if self.image and self.mode != "pan":
            self.previous_box = self.box
            self.anchor = self.point(e)
            self.mouseMoveEvent(e)
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.anchor is None:
            return super().mouseMoveEvent(e)
        x, y = self.point(e)
        a, b = self.anchor
        if self.mode == "split":
            self.fraction = max(
                0.01,
                min(
                    0.99,
                    y / self.image.height if self.horizontal else x / self.image.width,
                ),
            )
        else:
            self.box = (
                [min(a, x), min(b, y), max(a, x), max(b, y)]
                if x != a and y != b
                else None
            )
        self.draw()

    def mouseReleaseEvent(self, e):
        if self.anchor is not None:
            self.mouseMoveEvent(e)
            self.anchor = None
            self.changed.emit()
        else:
            super().mouseReleaseEvent(e)
