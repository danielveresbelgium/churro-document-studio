from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, QTimer, QThread, Signal
from PySide6.QtGui import QShortcut, QKeySequence
from .viewer import Viewer, image, overlay
from . import engine as E
from pathlib import Path


class Job(QThread):
    progress = Signal(int)

    def __init__(self, kind, func):
        super().__init__()
        self.kind, self.func = kind, func
        self.cancelled = False
        self.error = None
        self.value = None

    def requestInterruption(self):
        self.cancelled = True
        super().requestInterruption()

    def tick(self, n):
        if self.isInterruptionRequested():
            raise InterruptedError
        self.progress.emit(n)

    def run(self):
        try:
            self.value = self.func(self.tick)
        except InterruptedError:
            pass
        except Exception as e:
            self.error = str(e) or type(e).__name__


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Document Restoration Studio   /   " + E.VERSION)
        self.resize(1340, 850)
        self.setAcceptDrops(False)
        self.en = self.dark = False
        self.src = self.result = self.labels = self.job = self.roi = None
        self.lines = []
        self.history = []
        self.pos = -1
        self.pending = False
        self.sync = True
        self.words = []
        self.combos = []
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        def row(parent):
            h = QHBoxLayout()
            parent.addLayout(h)
            return h

        def add(parent, obj, nl="", en=""):
            parent.addWidget(obj)
            if nl:
                self.words.append((obj, nl, en))
            return obj

        def button(parent, nl, en, fn):
            b = add(parent, QPushButton(), nl, en)
            b.setAutoDefault(False)
            b.clicked.connect(lambda: fn())
            return b

        def combo(parent, nl, en, fn):
            b = add(parent, QComboBox())
            self.combos.append((b, nl.split("|"), en.split("|")))
            b.currentIndexChanged.connect(fn)
            return b

        bar = row(layout)
        add(bar, QLabel("  DRS    /    STUDIO   ")).setObjectName("brand")
        self.openBtn = button(bar, "Terug zonder wijzigingen", "Cancel edits", self.close)
        self.undo = button(bar, "Ongedaan", "Undo", lambda: self.step(-1))
        self.redo = button(bar, "Opnieuw", "Redo", lambda: self.step(1))
        button(bar, "Reset", "Reset", self.reset)
        bar.addStretch()
        self.acceptBtn = button(bar, "Gebruiken voor OCR", "Use for OCR", self.accept_result)
        self.acceptBtn.setObjectName("primary")
        self.side = add(bar, QCheckBox(), "JSON", "JSON")
        self.side.setChecked(True)
        self.saveBtn = button(bar, "Exporteren", "Export", self.save)
        self.saveBtn.setObjectName("primary")
        body = row(layout)
        left = QVBoxLayout()
        body.addLayout(left, 1)
        self.canvas = Viewer(self)
        view = row(left)
        self.compare = combo(
            view, "Naast elkaar|Schuiflijn", "Side by side|Wipe", self.changeView
        )
        self.mask = combo(
            view,
            "Geen masker|Alle maskers|Tekst · blauw|Vlek · rood|Twijfel · geel|Papier · groen|Beschermd · turkoois",
            "No mask|All masks|Text · blue|Stain · red|Uncertain · yellow|Paper · green|Locked · teal",
            self.showMask,
        )
        view.addStretch()
        button(view, "−", "−", lambda: self.canvas.changeZoom(0.8))
        button(view, "Passend", "Fit", self.canvas.fit)
        button(view, "+", "+", lambda: self.canvas.changeZoom(1.25))
        left.addWidget(self.canvas, 1)
        tools = row(left)
        self.tool = combo(
            tools,
            "Verschuiven|Gebied selecteren|Beschermen|Als vlek markeren|Penseel wissen",
            "Pan|Select area|Protect|Mark stain|Erase brush",
            self.toolChanged,
        )
        self.radius = add(tools, QSpinBox())
        self.radius.setRange(1, 500)
        self.radius.setValue(28)
        self.radius.setSuffix(" px")
        button(tools, "Hele pagina", "Full page", self.clearRegion)
        tools.addStretch()
        self.region = add(tools, QLabel())
        self.hint = add(
            left,
            QLabel(),
            "Wiel om te zoomen   ·   Rechtermuisknop om te verschuiven   ·   Sleep de schuiflijn met Verschuiven",
            "Wheel to zoom   ·   Right-drag to pan   ·   Drag the divider with Pan",
        )
        scroll = QScrollArea()
        scroll.setFixedWidth(350)
        scroll.setWidgetResizable(True)
        panel = QWidget()
        scroll.setWidget(panel)
        body.addWidget(scroll)
        controls = QVBoxLayout(panel)
        add(
            controls, QLabel(), "RESTAURATIEPROFIEL", "RESTORATION PROFILE"
        ).setObjectName("brand")
        self.profile = combo(
            controls,
            "Automatische restauratie|Historisch handschrift|Gedrukt document|Vlekverwijdering|Vervaagde inkt|OCR-voorbereiding|Aangepast",
            "Automatic Restoration|Historical Manuscript|Printed Document|Stain Removal|Faded Ink|OCR Preparation|Custom",
            self.preset,
        )
        self.sliders = []
        for i, (nl, en) in enumerate(
            zip(
                "Koffie en vocht|Ouderdomsvlekken|Verkleuring|Papier egaliseren|Belichting|Doordruk|Ruisonderdrukking|Lokaal contrast|Inkt versterken|Tekstbescherming".split(
                    "|"
                ),
                "Coffee and moisture|Foxing|Discoloration|Even paper|Lighting|Bleed-through|Noise reduction|Local contrast|Strengthen ink|Text protection".split(
                    "|"
                ),
            )
        ):
            line = row(controls)
            add(line, QLabel(), nl, en)
            line.addStretch()
            val = add(line, QLabel())
            slider = add(controls, QSlider(Qt.Horizontal))
            slider.setRange(0, 100)
            slider.valueChanged.connect(val.setNum)
            slider.valueChanged.connect(self.custom)
            slider.sliderReleased.connect(self.commit)
            self.sliders.append(slider)
            val.setNum(0)
        self.mode = combo(
            controls,
            "Kleur|Grijswaarden|Zwart-wit · Sauvola",
            "Color|Grayscale|Black & white · Sauvola",
            self.custom,
        )
        add(
            controls,
            QLabel(),
            "Zwart-wit kan fijne tekst verliezen.\nControleer altijd de bron.",
            "Binarization may lose fine strokes.\nAlways check the source.",
        ).setWordWrap(True)
        controls.addStretch()
        foot = row(layout)
        self.status = add(foot, QLabel())
        foot.addStretch()
        self.progress = add(foot, QProgressBar())
        self.progress.setFixedWidth(140)
        self.cancelBtn = button(foot, "Annuleren", "Cancel", self.cancel)
        self.retry = button(foot, "Verwerken", "Process", self.request)
        add(
            layout,
            QLabel(),
            "Export is een afgeleide afbeelding. Bewaar de historische bron.",
            "Export creates a derivative. Keep the historical source.",
        )
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.commit)
        self.translate()
        self.style()
        self.sync = False
        self.reset()
        for key, fn in [
            ("Escape", self.openBtn.click),
            ("Ctrl+Z", self.undo.click),
            ("Ctrl+Y", self.redo.click),
            ("Ctrl+S", self.saveBtn.click),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def tr2(self, n, e):
        return e if self.en else n

    def translate(self):
        for obj, n, e in self.words:
            obj.setText(self.tr2(n, e))
        for obj, n, e in self.combos:
            obj.blockSignals(True)
            i = obj.currentIndex()
            obj.clear()
            obj.addItems(self.tr2(n, e))
            obj.setCurrentIndex(max(i, 0))
            obj.blockSignals(False)
        self.canvas.update()
        self.buttons()

    def style(self):
        bg, fg, pane, line = (
            ("#222b35", "#ecf1f5", "#303c49", "#47596a")
            if self.dark
            else ("#f4f6f7", "#203344", "#ffffff", "#cbd6db")
        )
        self.setStyleSheet(f"""
  QWidget {{font: 10pt 'Segoe UI';background:{bg};color:{fg}}}
  QPushButton,QComboBox,QSpinBox {{background:{pane};border:1px solid {line};border-radius:5px;padding:6px 9px}}
  QPushButton:hover,QComboBox:hover {{border-color:#13aaa2}}
  #primary,QProgressBar::chunk {{background:#087973;color:white}}
  QPushButton:disabled,#primary:disabled {{color:#8e9ba7;background:{bg}}}
  #brand {{font-weight:700;color:{"#50d2c1" if self.dark else "#087973"}}}
  QSlider {{min-height:18px}}
  QSlider::groove:horizontal {{height:4px;background:{line}}}
  QSlider::sub-page:horizontal {{background:#10998f}}
  QSlider::handle:horizontal {{width:14px;margin:-5px 0;background:#10998f;border-radius:7px}}
  QScrollArea,QProgressBar {{border:1px solid {line};border-radius:5px}}
  QProgressBar {{text-align:center}}
  """)

    def changeView(self, i):
        self.canvas.split = bool(i)
        self.canvas.fit()

    def toolChanged(self, i):
        if i >= 2:
            self.mask.setCurrentIndex(1)

    def showMask(self, *args):
        self.canvas.overlay = overlay(self.labels, self.mask.currentIndex())
        self.canvas.update()

    def clearRegion(self):
        self.roi = None
        self.commit()

    def state(self):
        return (
            [s.value() for s in self.sliders] + [self.mode.currentIndex()],
            self.roi,
            self.lines,
        )

    def apply(self, state, profile):
        self.sync = True
        v, self.roi, self.lines = state
        self.profile.setCurrentIndex(profile)
        for s, x in zip(self.sliders, v):
            s.setValue(x)
        self.mode.setCurrentIndex(v[-1])
        self.sync = False

    def preset(self, i):
        if self.sync:
            return
        self.apply((E.PROFILES[i], self.roi, self.lines), i)
        self.commit()

    def reset(self):
        self.apply((E.PROFILES[0], None, []), 0)
        self.tool.setCurrentIndex(0)
        self.mask.setCurrentIndex(0)
        self.commit()

    def custom(self, *args):
        if self.sync:
            return
        self.profile.blockSignals(True)
        self.profile.setCurrentIndex(6)
        self.profile.blockSignals(False)
        self.result = None
        self.timer.start(300)
        self.buttons()

    def commit(self):
        self.timer.stop()
        item = (self.state(), self.profile.currentIndex())
        if self.pos >= 0 and self.history[self.pos] == item:
            if self.result is None:
                self.request()
            return
        self.history = (self.history[: self.pos + 1] + [item])[-60:]
        self.pos = len(self.history) - 1
        self.request()

    def step(self, n):
        self.timer.stop()
        self.pos += n
        self.apply(*self.history[self.pos])
        self.request()

    def buttons(self):
        busy = self.job is not None
        self.undo.setEnabled(self.pos > 0)
        self.redo.setEnabled(self.pos + 1 < len(self.history))
        self.saveBtn.setEnabled(
            not busy and self.result is not None and not self.timer.isActive()
        )
        self.acceptBtn.setEnabled(self.saveBtn.isEnabled())
        self.openBtn.setEnabled(not busy or self.job.kind != "export")
        self.cancelBtn.setEnabled(busy and self.job.kind != "export")
        self.retry.setEnabled(not busy and self.src is not None)
        self.region.setText(
            self.tr2("Enkel selectie", "Selection only") if self.roi else ""
        )

    def request(self):
        self.result = None
        self.buttons()
        self.canvas.update()
        if self.src is None:
            return
        if self.job:
            self.pending = True
            if self.job.kind == "process":
                self.job.requestInterruption()
            return
        state = self.state()
        self.start("process", lambda tick: E.restore(self.src, state, tick))

    def start(self, kind, func):
        self.job = Job(kind, func)
        self.status.setText(self.tr2("Bezig…", "Working…"))
        self.progress.setRange(0, 100 if kind == "process" else 0)
        self.progress.setValue(0)
        self.job.progress.connect(self.progress.setValue)
        self.job.finished.connect(self.done)
        self.buttons()
        self.job.start()

    def cancel(self):
        self.timer.stop()
        self.pending = False
        if self.job:
            self.job.requestInterruption()

    def done(self):
        j = self.job
        j.wait()
        self.job = None
        j.deleteLater()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        pending = self.pending
        self.pending = False
        if j.error:
            self.status.setText(self.tr2("Fout", "Error"))
            QMessageBox.warning(self, "Studio", j.error)
        elif j.cancelled:
            if j.kind == "process":
                self.canvas.right = self.labels = None
                self.showMask()
            self.status.setText(self.tr2("Geannuleerd", "Cancelled"))
        elif j.kind == "load":
            self.src, *self.meta = j.value
            self.path = self.loading

            self.canvas.left = image(self.src)
            self.canvas.right = self.labels = self.result = None
            self.canvas.fit()
            self.showMask()
            self.pos = -1
            self.history = []
            if self.saved:
                self.apply(*self.saved)
                self.commit()
            else:
                self.reset()
            return
        elif j.kind == "process" and not self.timer.isActive():
            self.result, self.labels = j.value
            self.canvas.right = image(self.result)
            self.showMask()
            self.progress.setValue(100)
            self.status.setText(self.tr2("Gereed", "Ready"))
        elif j.kind == "export":
            self.status.setText(self.tr2("Opgeslagen", "Saved"))
        self.buttons()
        if pending:
            self.request()
        elif self.saveBtn.isEnabled() and getattr(self, "export_when_ready", False):
            self.export_when_ready = False
            self.save()

    def save(self):
        name, fmt = QFileDialog.getSaveFileName(
            self,
            self.tr2("Afgeleide opslaan", "Save derivative"),
            str(self.path.with_name(self.path.stem + "_restored")),
            "PNG (*.png);;TIFF (*.tif *.tiff)",
            options=QFileDialog.DontConfirmOverwrite,
        )
        if not name:
            return
        path = Path(name)
        if not path.suffix:
            path = path.with_suffix(".png" if fmt.startswith("PNG") else ".tif")
        if path.exists() or path.suffix.lower() not in (".png", ".tif", ".tiff"):
            QMessageBox.warning(
                self,
                "Studio",
                self.tr2(
                    "Kies een nieuwe PNG- of TIFF-naam.",
                    "Choose a new PNG or TIFF name.",
                ),
            )
            return
        args = path, self.result, self.meta, self.state(), self.side.isChecked()
        self.start("export", lambda tick: E.export(*args, page=self.page_number))
