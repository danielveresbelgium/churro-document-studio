from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QImage, QPainter, QPen, QColor
from PySide6.QtCore import Qt, QPointF, QRectF
import numpy as np


def image(a):
    return QImage(
        a.data, a.shape[1], a.shape[0], a.strides[0], QImage.Format_RGB888
    ).copy()


class Viewer(QWidget):
    def __init__(self, parent):
        super().__init__()
        self.win = parent
        self.left = self.right = self.overlay = None
        self.split = False
        self.div = 0.5
        self.zoom = 1
        self.offset = QPointF()
        self.action = None
        self.setMouseTracking(True)
        self.pointer = None

    def fit(self):
        self.zoom = 1
        self.offset = QPointF()
        self.update()

    def sizeX(self):
        return self.width() / (1 if self.split else 2)

    def scale(self):
        return (
            min(self.sizeX() / self.left.width(), self.height() / self.left.height())
            * self.zoom
        )

    def origin(self, i):
        return (
            QPointF(self.sizeX() * (i + 0.5), self.height() / 2)
            + self.offset
            - QPointF(self.left.width(), self.left.height()) * self.scale() / 2
        )

    def pane(self, p):
        return int(not self.split and p.x() >= self.sizeX())

    def changeZoom(self, f, p=None):
        if not self.left:
            return
        z = min(60, max(0.2, self.zoom * f))
        center = QPointF(self.sizeX() * 0.5, self.height() * 0.5)
        anchor = (
            p - QPointF(self.pane(p) * self.sizeX(), 0) - center
            if p is not None
            else QPointF()
        )
        self.offset = anchor + (self.offset - anchor) * (z / self.zoom)
        self.zoom = z
        self.update()

    def wheelEvent(self, e):
        self.changeZoom(1.2 ** (e.angleDelta().y() / 120), e.position())

    def point(self, p):
        q = (p - self.origin(self.index)) / self.scale()
        return max(0, min(self.left.width() - 1, int(q.x()))), max(
            0, min(self.left.height() - 1, int(q.y()))
        )

    def mousePressEvent(self, e):
        if not self.left:
            return
        self.prev = p = e.position()
        self.index = self.pane(p)
        self.action = self.win.tool.currentIndex() if e.button() == Qt.LeftButton else 0
        if self.split and abs(p.x() - self.width() * self.div) < 9 and self.action == 0:
            self.action = -1
        self.points = [self.point(p)]
        self.update()

    def mouseMoveEvent(self, e):
        self.pointer = p = e.position()
        if self.action == -1:
            self.div = min(0.99, max(0.01, p.x() / self.width()))
        elif self.action == 0:
            self.offset += p - self.prev
        elif self.action:
            self.points.append(self.point(p))
        self.prev = p
        self.update()

    def box(self):
        (x, y), (u, v) = self.points[0], self.points[-1]
        return min(x, u), min(y, v), max(x, u) + 1, max(y, v) + 1

    def mouseReleaseEvent(self, e):
        action = self.action
        self.action = None
        if action and action > 0:
            self.points.append(self.point(e.position()))
            if action == 1:
                self.win.roi = self.box()
            else:
                self.win.lines = self.win.lines + [
                    (action - 1, self.win.radius.value(), self.points)
                ]
            self.win.commit()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        w = self.win
        p.fillRect(self.rect(), QColor("#181e26" if w.dark else "#dce3e6"))
        if not self.left:
            p.setPen(QColor("#82929f"))
            p.drawText(
                self.rect(),
                Qt.AlignCenter,
                w.tr2(
                    "Sleep hier een scan naartoe\nJPG   PNG   TIFF   BMP",
                    "Drop a scan here\nJPG   PNG   TIFF   BMP",
                ),
            )
            return
        s = self.scale()
        p.setRenderHint(QPainter.SmoothPixmapTransform, s < 1)
        mid = self.width() * (self.div if self.split else 0.5)
        for i, im in enumerate((self.left, self.right or self.left)):
            p.save()
            p.setClipRect(
                QRectF(
                    mid if i else 0, 0, self.width() - mid if i else mid, self.height()
                )
            )
            p.translate(self.origin(0 if self.split else i))
            p.scale(s, s)
            p.drawImage(0, 0, im)
            if self.overlay:
                p.drawImage(0, 0, self.overlay)
            box = self.box() if self.action == 1 else w.roi
            if box:
                x, y, X, Y = box
                p.setPen(QPen(QColor("#00c7ca"), 2 / s, Qt.DashLine))
                p.drawRect(QRectF(x, y, X - x, Y - y))
            if self.action and self.action >= 2:
                p.setPen(
                    QPen(
                        QColor(21, 190, 185, 160),
                        w.radius.value(),
                        Qt.SolidLine,
                        Qt.RoundCap,
                        Qt.RoundJoin,
                    )
                )
                p.drawPolyline([QPointF(*q) for q in self.points])
            p.restore()
        p.setPen(QPen(QColor("#16afa9"), 3))
        p.drawLine(int(mid), 0, int(mid), self.height())
        if self.split:
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(mid, self.height() / 2), 8, 16)
        for x, label in [
            (10, w.tr2("Bron", "Source")),
            (self.width() - 120, w.tr2("Afgeleid", "Derived")),
        ]:
            rect = QRectF(x, 10, 110, 26)
            p.fillRect(rect, QColor(22, 38, 53, 210))
            p.setPen(Qt.white)
            p.drawText(rect, Qt.AlignCenter, label)
        if self.pointer and w.tool.currentIndex() >= 2:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#00bdba"), 2))
            r = w.radius.value() * s / 2
            p.drawEllipse(self.pointer, r, r)


def overlay(labels, index):
    if not index or labels is None:
        return None
    colors = np.array(
        [
            [68, 187, 115, 95],
            [20, 139, 255, 170],
            [255, 76, 37, 172],
            [248, 189, 12, 164],
            [34, 225, 222, 190],
            [210, 42, 110, 180],
        ],
        np.uint8,
    )
    if index > 1:
        select = [1, 2, 3, 0, 4][index - 2]
        colors[
            [i for i in range(6) if i != select and not (i == 5 and select == 2)], 3
        ] = 0
    a = colors[labels]
    return QImage(
        a.data, a.shape[1], a.shape[0], a.strides[0], QImage.Format_RGBA8888
    ).copy()
