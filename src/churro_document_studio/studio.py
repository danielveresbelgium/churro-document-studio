import json
import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QEvent, QLockFile, QProcess, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QFont, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .backend import ROOT, protected
from .editor import Editor
from .export import export
from .restore_tools import RestorationTools
from .projects import PROJECTS, digest, dump, load_image, now, save
from .records import readable
from .settings import BackendPanel
from .translations import JOB_LABELS, PREF, STATES, Message, StandardButtons, preferred_language, statuses, tr2
from .viewer import Viewer
from .image_tools import ImageTools
from .imaging import render, split_position

APP = "Churro Document Studio"
TOOL_LABELS = ("Verschuiven|Pan", "Selectie|Select", "Verticaal splitsen|Vertical split",
               "Horizontaal splitsen|Horizontal split")
TAB_LABELS = ("Leestekst|Text", "Tabel|Table", "Bron-XML|Original XML",
              "Correcties · XML|Corrected XML", "Informatie|Information")


def button(label, fn):
    b = QPushButton(tr2(label))
    b.setProperty("translation", label)
    b.clicked.connect(lambda: fn())
    return b


def row(*items):
    layout = QHBoxLayout()
    for item in items:
        layout.addWidget(item)
    return layout


def panel(*items):
    w = QWidget()
    layout = QVBoxLayout(w)
    for item in items:
        if isinstance(item, QLayout):
            layout.addLayout(item)
        else:
            layout.addWidget(item)
    return w


def combo(items):
    c = QComboBox()
    c.addItems(items)
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(6)
    return c


def error(kind, value, tb):
    traceback.print_exception(kind, value, tb)
    QMessageBox.warning(None, APP, str(value) or kind.__name__)


sys.excepthook = error


class Studio(RestorationTools, ImageTools, Editor, QMainWindow):
    def __init__(self):
        super().__init__()
        self.standard_buttons = StandardButtons(self)
        QApplication.instance().installTranslator(self.standard_buttons)
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("studio.ico"))))
        self.setAcceptDrops(True)
        self.lock = True
        self.busy = False
        self.dirty = False
        self.path = None
        self.project = dict(
            studio=1,
            source="",
            hash="",
            records=[],
            notes="",
            status=0,
            regions=[],
            changes=[],
            created=now(),
            page=0,
        )
        self.recovery = PROJECTS / "recovery.json"
        self.undo_stack = []
        self.redo_stack = []
        self.view = Viewer()
        self.im = None
        self.view.show_image(None)
        self.view.changed.connect(self.selection)
        self.page = QSpinBox()
        self.page.setRange(1, 1)
        self.page.valueChanged.connect(self.navigate)
        self.pages = QLabel("/ 1")
        self.tools = combo([tr2(key) for key in TOOL_LABELS])
        self.tools.currentIndexChanged.connect(self.tool)
        self.pick = combo([])
        self.pick.currentIndexChanged.connect(self.select)
        self.text = QPlainTextEdit()
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.xml = QPlainTextEdit()
        self.notes = QPlainTextEdit()
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.notes.setPlaceholderText(tr2("Opmerkingen|Notes"))
        self.status = combo(statuses())
        self.status.currentIndexChanged.connect(self.metadata)
        self.notes.textChanged.connect(self.metadata)
        self.tables = combo([])
        self.tables.currentIndexChanged.connect(self.render_table)
        self.grid = QTableWidget()
        self.grid.setAlternatingRowColors(True)
        self.grid.itemChanged.connect(self.edit_cell)
        self.grid.currentCellChanged.connect(self.current)
        self.verify = combo(statuses())
        self.verify.activated.connect(self.verify_row)
        self.links = combo([])
        self.links.activated.connect(self.goto_link)
        self.tabs = QTabWidget()
        self.grid.setAcceptDrops(False)
        for editbox in (self.text, self.xml, self.raw, self.info, self.notes):
            editbox.setAcceptDrops(False)
        self.grid.installEventFilter(self)
        self.tabs.addTab(self.text, tr2(TAB_LABELS[0]))
        self.tabs.addTab(
            panel(
                row(
                    self.tables,
                    self.verify,
                    button("+ Rij|+ Row", lambda: self.structure("r+")),
                    button("↑", lambda: self.structure("up")),
                    button("↓", lambda: self.structure("down")),
                ),
                self.grid,
            ),
            tr2(TAB_LABELS[1]),
        )
        self.tabs.addTab(self.raw, tr2(TAB_LABELS[2]))
        self.tabs.addTab(
            panel(
                self.xml,
                button("XML toepassen op tabel|Apply XML to table", self.apply_xml),
            ),
            tr2(TAB_LABELS[3]),
        )
        self.tabs.addTab(
            panel(self.status, self.info, self.notes), tr2(TAB_LABELS[4])
        )
        self.tabs.currentChanged.connect(self.update_info)
        self.pick.setMinimumContentsLength(17)
        self.pick.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.grid.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.text.textChanged.connect(self.text_change)
        self.xml.textChanged.connect(self.xml_change)
        self.splitter = QSplitter()
        self.splitter.addWidget(
            panel(
                row(
                    self.page,
                    self.pages,
                    self.tools,
                    button("↺", self.rotate_view),
                    button("1:1", lambda: self.view.fit("actual")),
                    button("Breedte|Width", lambda: self.view.fit("width")),
                    button("Pagina|Page", lambda: self.view.fit("page")),
                ),
                self.view,
            )
        )
        self.splitter.addWidget(
            panel(
                row(self.pick, self.links, button("Koppelen|Link", self.link)),
                self.tabs,
            )
        )
        self.splitter.setSizes([720, 640])
        self.setCentralWidget(self.splitter)
        self.toolbar = self.addToolBar(APP)
        self.toolbar.setMovable(False)

        def menu(title):
            item = self.menuBar().addMenu(tr2(title))
            item.menuAction().setProperty("translation", title)
            return item

        def action(m, title, fn, key="", bar=False):
            a = m.addAction(tr2(title))
            a.setProperty("translation", title)
            a.triggered.connect(lambda: fn())
            if key:
                a.setShortcut(key)
            if bar:
                self.toolbar.addAction(a)
            return a

        file = menu("Bestand|File")
        action(file, "Openen|Open", self.choose, "Ctrl+O", True)
        action(
            file,
            "Transcriptie toevoegen|Add transcript",
            lambda: self.choose(True),
            "Ctrl+I",
            True,
        )
        action(
            file, "Afbeelding koppelen|Attach image", lambda: self.choose(False, True)
        )
        action(file, "Opslaan|Save", self.save_project, "Ctrl+S", True)
        action(
            file,
            "Opslaan als…|Save as…",
            lambda: self.save_project(True),
            "Ctrl+Shift+S",
        )
        action(file, "Exporteren|Export", self.export_dialog, "Ctrl+E", True)
        edit = menu("Bewerken|Edit")
        action(edit, "Ongedaan maken|Undo", lambda: self.history(False), "Ctrl+Z")
        action(edit, "Opnieuw|Redo", lambda: self.history(True), "Ctrl+Y")
        action(edit, "Zoeken en vervangen|Find and replace", self.find, "Ctrl+F")
        action(edit, "Kopiëren|Copy", self.copy)
        action(
            edit, "Leestekst uit XML herstellen|Reset text from XML", self.reset_text
        )
        self.image_menu(menu, action)
        self.restoration_menu(menu, action)
        table = menu("Tabel|Table")
        for op, label in [
            ("r+", "Rij invoegen|Insert row"),
            ("r-", "Rij verwijderen|Delete row"),
            ("c+", "Kolom invoegen|Insert column"),
            ("c-", "Kolom verwijderen|Delete column"),
            ("left", "Kolom naar links|Column left"),
            ("right", "Kolom naar rechts|Column right"),
            ("move", "Cel verplaatsen|Move cell"),
            ("repeat", "Herhaling uitwerken…|Expand ditto…"),
            ("uncertain", "Onzeker [?]|Uncertain [?]"),
            ("illegible", "Onleesbaar […]|Illegible […]"),
        ]:
            action(table, label, lambda op=op: self.structure(op))
        self.grid.addActions(table.actions())
        view = menu("Beeld|View")
        action(view, "Opgeslagen uitsnede|Saved region", self.restore_region)
        action(
            view,
            "Volledig scherm|Full screen",
            lambda: self.showNormal() if self.isFullScreen() else self.showFullScreen(),
            "F11",
        )
        action(view, "Beeldinstellingen|Image Adjustments", self.adjust)
        action(view, "Splitsing centreren|Center split", self.center_split)
        action(view, "Uitsnede bekijken|Preview crop", self.preview, "Ctrl+Space", True)
        action(view, "Instellingen|Settings", self.settings)
        ocr = menu("Churro OCR")
        self.toolbar.addSeparator()
        for op, label in [
            ("page", "Hele pagina|Full page"),
            ("left", "Links|Left"),
            ("right", "Rechts|Right"),
            ("top", "Boven|Top"),
            ("bottom", "Onder|Bottom"),
            ("crop", "Selectie|Selection"),
            ("again", "Uitsnede opnieuw|Repeat crop"),
            ("both", "Beide delen|Both parts"),
            ("all", "Alle pagina’s|All pages"),
        ]:
            on_toolbar = op in ("page", "crop", "both")
            item = action(ocr, label, lambda op=op: self.start(op), "", on_toolbar)
            if on_toolbar:
                self.toolbar.widgetForAction(item).setProperty("ocrStart", True)
        from .batch import Batch

        self.profile = PREF.value("profile", "--graph")
        self.batch = Batch(self, tr2)
        central = self.takeCentralWidget()
        self.setCentralWidget(panel(central, self.batch.panel))
        action(
            ocr,
            "Segmenten transcriberen|Transcribe segments",
            self.segments,
            "Ctrl+G",
            True,
        )
        action(
            ocr, "Segmentresultaten|Segment results", self.results, "Ctrl+Shift+G", True
        )
        action(ocr, "Model laden|Load model", self.batch.load)
        action(
            ocr,
            "Model ontladen|Unload model",
            lambda: (
                self.batch.unload()
                if not self.busy
                else self.warn("Annuleer eerst OCR.|Cancel OCR first.")
            ),
        )
        self.airs = combo(statuses())
        self.airs.activated.connect(self.check_segment)
        self.airs_label = QLabel(tr2("Segmentstatus|Segment status"))
        self.document_label = QLabel(tr2("Documentstatus|Document status"))
        self.tabs.widget(4).layout().insertWidget(0, self.document_label)
        self.tabs.widget(4).layout().insertWidget(0, self.airs)
        self.tabs.widget(4).layout().insertWidget(0, self.airs_label)
        self.stop = action(ocr, "Annuleren|Cancel", self.cancel, "Esc", True)
        self.stop.setEnabled(False)
        self.progress = Message()
        self.version_notice = QLabel()
        self.statusBar().addWidget(self.version_notice)
        self.statusBar().addWidget(self.progress, 1)
        self.gpu = QLabel("HF · churro-3B · CUDA")
        self.statusBar().addPermanentWidget(self.gpu)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(1000)
        self.monitor = QProcess(self)
        self.monitor.finished.connect(self.gpu_result)
        self.monitor.errorOccurred.connect(
            lambda: self.gpu.setText("HF · churro-3B · GPU ?")
        )
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.backup)
        self.light = self.contrast = 100
        self.resize(1380, 840)
        if PREF.contains("geometry"):
            self.restoreGeometry(PREF.value("geometry"))
        if PREF.contains("split"):
            self.splitter.restoreState(PREF.value("split"))
        self.lock = False
        self.refresh()
        self.theme()
        self.tick()

    def eventFilter(self, obj, event):
        if (
            obj is self.grid
            and event.type() == QEvent.KeyPress
            and event.matches(QKeySequence.Copy)
        ):
            self.copy()
            return True
        return super().eventFilter(obj, event)

    def theme(self):
        dark = PREF.value("theme", "Dark") == "Dark"
        bg, base, fg, line, accent, alt = (
            ("#181d25", "#222a35", "#ebeff5", "#394555", "#62d6be", "#293342")
            if dark
            else ("#eef2f5", "#ffffff", "#192633", "#ccd6de", "#087a69", "#f2f6fa")
        )
        app = QApplication.instance()
        app.setFont(QFont("Segoe UI", int(PREF.value("font", 10))))
        app.setStyleSheet(f"""
        QWidget {{color:{fg};background:{bg};}}
        QMenu,QComboBox,QSpinBox,QLineEdit,QPlainTextEdit,QTableWidget,QHeaderView::section,QPushButton,QTabBar::tab {{background:{base};alternate-background-color:{alt};border:1px solid {line};padding:5px;border-radius:4px;selection-background-color:#246e75;selection-color:white;}}
        QToolButton,QMenuBar::item,QMenu::item {{padding:7px;}}
        QToolButton:hover,QMenu::item:selected,QPushButton:hover,QTabBar::tab:selected {{color:{accent};background:{alt};}}
        QTabBar::tab:selected {{border-bottom:2px solid {accent};}}
        QToolBar,QTabWidget::pane {{border:0;}}
        QToolButton:disabled {{color:#828994;}}
        QToolButton[ocrStart="true"] {{background:#346b56;color:white;border:1px solid transparent;border-radius:4px;}}
        QToolButton[ocrStart="true"]:hover:enabled {{background:#407e65;color:white;}}
        QToolButton[ocrStart="true"]:disabled {{background:#344a42;color:#acbdb6;}}
        QSplitter::handle {{background:{line};}}
        """)

    def retranslate(self):
        # Only update presentation. Rebuilding the record would clear editor history.
        for menu in self.menuBar().actions():
            for action in [menu, *menu.menu().actions()]:
                if key := action.property("translation"):
                    action.setText(tr2(key))
        for button in self.splitter.findChildren(QPushButton):
            if key := button.property("translation"):
                button.setText(tr2(key))
        for i, label in enumerate(TAB_LABELS):
            self.tabs.setTabText(i, tr2(label))
        for control in (self.tools, self.status, self.verify, self.airs):
            labels = [tr2(key) for key in TOOL_LABELS] if control is self.tools else statuses()
            with QSignalBlocker(control):
                for i, label in enumerate(labels):
                    control.setItemText(i, label)
        self.airs_label.setText(tr2("Segmentstatus|Segment status"))
        self.airs.setToolTip(self.airs_label.text())
        self.document_label.setText(tr2("Documentstatus|Document status"))
        self.notes.setPlaceholderText(tr2("Opmerkingen|Notes"))
        self.links.setPlaceholderText(tr2("Regio’s|Regions"))
        with QSignalBlocker(self.pick):
            for i, record in enumerate(self.project["records"]):
                self.pick.setItemText(i, self.record_label(i, record))
        for i, link in enumerate((self.rec or {}).get("links", [])):
            self.links.setItemText(i, str(i+1)+" · "+link["fragment"][:24]+self.review(link))
        with QSignalBlocker(self.tables):
            for i in range(self.tables.count()):
                _, _, suffix = self.tables.itemText(i).partition(" ")
                self.tables.setItemText(i, tr2("Tabel|Table") + " " + suffix)
        with QSignalBlocker(self.grid):
            for i in range(self.grid.rowCount()):
                state = self.rec["rows"].get(f"{self.t}:{i}", "unverified")
                self.grid.verticalHeaderItem(i).setToolTip(statuses()[STATES.index(state)])
        self.progress.retranslate()
        self.batch.retranslate()
        self.title()

    def settings(self):
        panel = BackendPanel(self)
        panel.setEnabled(not self.busy)
        profile = combo(["CUDA Graphs · BF16", "Standard · BF16"])
        profile.setCurrentIndex(int(self.profile == "--stable"))
        profile.setEnabled(not self.busy)
        profile.setMinimumContentsLength(21)
        lang = combo(["NL", "EN"])
        lang.setCurrentText(preferred_language())
        theme = combo([tr2("Donker|Dark"), tr2("Licht|Light")])
        theme.setCurrentIndex(int(PREF.value("theme", "Dark") == "Light"))
        font = QSpinBox()
        font.setRange(8, 24)
        font.setValue(int(PREF.value("font", 10)))
        dialog = self.dialog(
            "Instellingen|Settings",
            [
                ("Taal|Language", lang),
                ("Thema|Theme", theme),
                ("Lettergrootte|Font size", font),
                ("OCR-profiel|OCR profile", profile),
                ("", panel),
            ],
        )
        dialog.finished.connect(panel.stop_probe)
        if dialog.exec():
            backend_changed = not self.busy and panel.save()
            chosen = "--stable" if profile.currentIndex() else "--graph"
            language = lang.currentText()
            color = ("Dark", "Light")[theme.currentIndex()]
            size = font.value()
            changed = language != preferred_language()
            restyle = color != PREF.value("theme", "Dark") or size != int(PREF.value("font", 10))
            if not self.busy and (backend_changed or chosen != self.profile):
                self.batch.unload()
                self.profile = chosen
                PREF.setValue("profile", chosen)
            PREF.setValue("theme", color)
            PREF.setValue("language", language)
            PREF.setValue("font", size)
            PREF.sync()
            if changed:
                self.retranslate()
            if restyle:
                self.theme()

    def dialog(self, title, fields):
        d = QDialog(self)
        d.setWindowTitle(tr2(title))
        layout = QFormLayout(d)
        for label, widget in fields:
            layout.addRow(tr2(label), widget)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        layout.addRow(buttons)
        # The caller owns the dialog through exec() and the subsequent field reads.
        return d

    def ask(self, s):
        return (
            QMessageBox.question(
                self, APP, tr2(s), QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            == QMessageBox.Yes
        )

    def warn(self, s):
        QMessageBox.warning(self, APP, tr2(s))

    def mark(self, what=""):
        if self.lock:
            return
        if (
            what
            and self.rec
            and "segment" in self.rec
            and what not in ("verification", "link", "import / OCR")
        ):
            self.rec["verification"] = 0
            self.airs.setCurrentIndex(0)
        self.dirty = True
        self.project["modified"] = now()
        if what:
            self.project["changes"].append([now(), self.pick.currentIndex(), what])
        self.timer.start(600)
        self.title()

    def show_version(self):
        record = self.rec
        self.version_notice.setText(
            tr2("Transcriptie|Transcript") + self.version_label(record) + self.review(record)
            if record else ""
        )

    def title(self):
        self.show_version()
        self.setWindowTitle(
            ("* " if self.dirty else "")
            + (Path(self.project["source"]).name or tr2("Nieuw|New"))
            + "   ·   "
            + APP
            + "   0.4.2"
            + self.active_label()
        )

    def backup(self):
        if self.dirty:
            save(self.recovery, dump(self.project))

    def leave(self):
        if self.busy:
            self.warn("Annuleer eerst de OCR.|Cancel OCR first.")
            return False
        if self.dirty:
            answer = QMessageBox.question(
                self,
                APP,
                tr2("Wijzigingen opslaan?|Save changes?"),
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if answer == QMessageBox.Cancel or (
                answer == QMessageBox.Save and not self.save_project()
            ):
                return False
        self.timer.stop()
        self.recovery.unlink(missing_ok=True)
        return True

    def closeEvent(self, e):
        if not self.leave():
            e.ignore()
            return
        PREF.setValue("geometry", self.saveGeometry())
        PREF.setValue("split", self.splitter.saveState())
        self.batch.unload()
        self.batch.timer.stop()
        self.clock.stop()
        self.monitor.kill()
        self.monitor.waitForFinished(1000)
        e.accept()

    def target(self, path, data):
        if not path:
            return False
        dest = Path(path).resolve()
        sources = [
            self.project["source"],
            *(r["source"] for r in self.project["records"]),
        ]
        if (
            any(s and dest == Path(s).resolve() for s in sources)
            or dest == self.recovery
            or protected(dest)
        ):
            self.warn("Beschermde bron|Protected source")
            return False
        if dest.exists() and not self.ask(
            "Bestaand bestand vervangen?|Replace existing file?"
        ):
            return False
        save(dest, data)
        return True

    def save_project(self, other=False):
        path = self.path
        if other or not path:
            path = QFileDialog.getSaveFileName(
                self,
                APP,
                str(
                    PROJECTS
                    / (
                        (Path(self.project["source"]).stem or "Project")
                        + ".churro.json"
                    )
                ),
                "Churro (*.json)",
                options=QFileDialog.DontConfirmOverwrite,
            )[0]
        if self.target(path, dump(self.project)):
            self.path = path
            self.dirty = False
            self.timer.stop()
            self.recovery.unlink(missing_ok=True)
            self.title()
            return True

    def choose(self, add=False, attach=False):
        images = "*.jpg *.jpeg *.png *.tif *.tiff *.webp *.pdf"
        types = (
            "*.txt *.xml"
            if add
            else images
            if attach
            else images + " *.txt *.xml *.json"
        )
        path = QFileDialog.getOpenFileName(
            self, APP, PREF.value("folder", str(PROJECTS)), f"Document ({types})"
        )[0]
        if path:
            self.open_path(path, add, attach)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()]
        for p in sorted(paths, key=lambda p: p.lower().endswith((".txt", ".xml"))):
            if p:
                self.open_path(
                    p, p.lower().endswith((".txt", ".xml")) and bool(self.im)
                )

    def open_path(self, path, add=False, attach=False, recover=False):
        if self.busy:
            return
        p = Path(path)
        PREF.setValue("folder", str(p.parent))
        suffix = p.suffix.lower()
        if suffix in (".xml", ".txt"):
            raw = p.read_bytes().decode("utf8")
            if not add:
                if not self.leave():
                    return
                self.__init_project()
            self.append(
                dict(
                    raw=raw,
                    source=str(p),
                    source_hash=digest(p),
                    model="import",
                    revision=None,
                    imported=now(),
                    box=None,
                    page=self.page.value(),
                )
            )
            return
        if suffix == ".json":
            project = json.loads(p.read_bytes())
            if project.get("studio") != 1:
                raise ValueError(tr2("Ongeldig Churro-project|Invalid Churro project"))
            source = project["source"]
            if source and (
                not Path(source).is_file() or digest(source) != project["hash"]
            ):
                raise ValueError(
                    tr2(
                        "Bron ontbreekt of SHA-256 wijkt af.|Missing source or SHA-256 mismatch."
                    )
                )
        else:
            source = str(p)
            project = None
        index = project["page"] if project else 0
        image, count = load_image(source, index) if source else (None, 1)
        if not recover and not attach and not self.leave():
            return
        if attach and self.project["source"]:
            return self.warn("Er is al een bron.|Source already present.")
        if not attach:
            self.__init_project()
        if project:
            self.project = project
            self.path = None if recover else path
        else:
            self.project.update(
                source=source, hash=digest(p), size=image.size, pages=count
            )
        self.lock = True
        self.page.setRange(1, count)
        self.page.setValue(index + 1)
        self.pages.setText("/ " + str(count))
        self.lock = False
        self.display(image)
        self.refresh()
        if recover or attach:
            self.mark()

    def __init_project(self):
        self.project = dict(
            studio=1,
            source="",
            hash="",
            records=[],
            notes="",
            status=0,
            regions=[],
            changes=[],
            created=now(),
            page=0,
        )
        self.path = None
        self.dirty = False
        self.lock = True
        self.page.setRange(1, 1)
        self.pages.setText("/ 1")
        self.lock = False
        self.display(None)

    def display(self, image):
        self.source_frame = image
        if image:
            try:
                image = self.active_source(image, self.page.value())
            except Exception as exc:
                self.entry(self.page.value())["active"] = False
                self.warn(tr2("Restauratie niet geladen. Origineel actief.|Restoration unavailable. Original active.") + "\n" + str(exc))
                self.mark()
        self.original = image
        self.im = render(image, self.image_steps()) if image else None
        self.view.box = None
        self.view.angle = 0
        self.view.fitmode = "page"
        self.view.fraction = 0.5
        self.light = self.contrast = 100
        self.view.show_image(self.im)

    def navigate(self, n):
        if self.lock:
            return
        self.project["page"] = n - 1
        self.display(load_image(self.project["source"], n - 1)[0])
        self.refresh()

    def append(self, r):
        r.update(
            xml=r["raw"], text=readable(r["raw"]), rows={}, links=[], independent=False
        )
        self.project["records"].append(r)
        self.refresh(len(self.project["records"]) - 1)
        self.mark("import / OCR")

    def record_label(self, index, record):
        kind = record.get("kind")
        description = tr2(JOB_LABELS[kind]) if kind in JOB_LABELS else kind or Path(record["source"]).name
        return f"{index + 1} · p.{record['page']} · {description}" + self.version_label(record) + self.review(record)

    def refresh(self, index=None):
        self.lock = True
        self.notes.setPlainText(self.project["notes"])
        self.status.setCurrentIndex(self.project["status"])
        self.pick.clear()
        selected = -1
        for i, r in enumerate(self.project["records"]):
            self.pick.addItem(self.record_label(i, r))
            if r["page"] == self.page.value():
                selected = i
        self.pick.setCurrentIndex(selected if index is None else index)
        self.lock = False
        self.select(self.pick.currentIndex())
        self.title()

    def select(self, i):
        if self.lock:
            return
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.rec = self.project["records"][i] if i >= 0 else None
        if self.rec and self.page.value() != self.rec["page"]:
            self.lock = True
            self.page.setValue(self.rec["page"])
            self.project["page"] = self.page.value() - 1
            self.display(load_image(self.project["source"], self.page.value() - 1)[0])
            self.lock = False
            self.title()
        self.view.box = self.mapped_box(self.rec)
        self.view.draw()
        self.load_record()
        self.show_version()

    def load_record(self):
        self.lock = True
        r = self.rec or {}
        self.airs.setVisible("segment" in r)
        self.airs_label.setVisible("segment" in r)
        self.airs.setCurrentIndex(r.get("verification", 0))
        self.airs.setToolTip(tr2("Segmentstatus|Segment status"))
        self.text.setReadOnly(not r)
        self.xml.setReadOnly(not r)
        for name in ("text", "xml", "raw"):
            getattr(self, name).setPlainText(r.get(name, ""))
        self.links.clear()
        self.links.addItems(
            [
                str(i + 1) + " · " + l["fragment"][:24] + self.review(l)
                for i, l in enumerate(r.get("links", []))
            ]
        )
        self.links.setPlaceholderText(tr2("Regio’s|Regions"))
        self.info.setPlainText(
            dump(
                {
                    **{k: v for k, v in self.project.items() if k != "records"},
                    "record": {
                        k: v for k, v in r.items() if k not in ("raw", "text", "xml")
                    },
                }
            )
        )
        self.lock = False
        self.rebuild()
        if r.get("pending"):
            self.grid.setEnabled(False)
            self.progress.message("XML toepassen voor tabelweergave|Apply XML to view table")

    def update_info(self):
        if self.tabs.currentIndex() == 4:
            self.info.setPlainText(
                dump(
                    {
                        **{k: v for k, v in self.project.items() if k != "records"},
                        "record": {
                            k: v
                            for k, v in (self.rec or {}).items()
                            if k not in ("raw", "text", "xml")
                        },
                    }
                )
            )

    def restore_region(self):
        options = [r for r in self.project["regions"] if r["page"] == self.page.value()]
        if not options:
            return self.warn("Geen regio op deze pagina.|No region on this page.")
        labels = [
            f"{i + 1} · {r['box'] or ''} / {r['split']:.1%}"
            + self.review(r)
            for i, r in enumerate(options)
        ]
        item, ok = QInputDialog.getItem(
            self, APP, tr2("Regio|Region"), labels, 0, False
        )
        if ok:
            region = options[labels.index(item)]
            self.view.box = self.mapped_box(region)
            self.view.fraction = split_position(region, self.original.size, self.image_steps())
            self.tools.setCurrentIndex(3 if region["horizontal"] else 2)
            self.view.draw()

    def metadata(self):
        if self.lock:
            return
        self.project.update(
            notes=self.notes.toPlainText(), status=self.status.currentIndex()
        )
        self.mark()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.view.mode == "select":
            self.tools.setCurrentIndex(0)
            event.accept()
            return
        super().keyPressEvent(event)

    def tool(self, n):
        self.view.horizontal = n == 3
        self.view.tool(["pan", "select", "split", "split"][n])

    def center_split(self):
        self.view.fraction = 0.5
        self.tools.setCurrentIndex(2)
        self.selection()
        self.view.draw()

    def rotate_view(self):
        self.view.angle = (self.view.angle + 90) % 360
        self.view.fit("page")

    def selection(self):
        if self.im:
            self.project["regions"].append(
                dict(
                    page=self.page.value(),
                    box=self.view.box,
                    restoration=self.active_recipe(self.page.value()),
                    image_steps=self.image_steps(),
                    split=self.view.fraction,
                    horizontal=self.view.horizontal,
                )
            )
            self.mark()

    def boxes(self, op):
        w, h = self.im.size
        v = self.view
        f = v.fraction
        x, y = round(w * f), round(h * f)
        parts = dict(
            left=[0, 0, x, h],
            right=[x, 0, w, h],
            top=[0, 0, w, y],
            bottom=[0, y, w, h],
            page=[0, 0, w, h],
            crop=v.box,
            again=self.mapped_box(self.rec),
        )
        keys = (
            (["top", "bottom"] if v.horizontal else ["left", "right"])
            if op == "both"
            else [op]
        )
        if not all(parts[k] for k in keys):
            raise ValueError(tr2("Selecteer eerst een gebied.|Select a region first."))
        return [(k, parts[k]) for k in keys]

    def preview(self):
        if not self.im:
            return
        from PIL.ImageQt import ImageQt

        for k, box in self.boxes("both" if self.tools.currentIndex() > 1 else "crop"):
            label = QLabel()
            label.setPixmap(
                QPixmap.fromImage(
                    ImageQt(
                        self.view.image.crop(box).rotate(-self.view.angle, expand=True)
                    )
                ).scaled(700, 500, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            dialog = self.dialog("Voorbeeld|Preview", [(str(box), label)])
            if not dialog.exec():
                break

    def tick(self):
        if self.monitor.state() == QProcess.NotRunning:
            self.monitor.start(
                "nvidia-smi.exe",
                [
                    "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                    "--format=csv,noheader,nounits",
                    "-i",
                    "0",
                ],
            )

    def gpu_result(self):
        result = (
            bytes(self.monitor.readAllStandardOutput())
            .decode(errors="replace")
            .strip()
            .split(", ")
        )
        if len(result) == 4:
            self.gpu.setText(
                f"HF · churro-3B   /   {result[0]}    {result[1]} / {result[2]} MiB · GPU {result[3]}%"
            )

    def start(self, op):
        if self.busy or not self.im:
            return
        if digest(self.project["source"]) != self.project["hash"]:
            raise ValueError(tr2("SHA-256 wijkt af|SHA-256 mismatch"))
        self.jobs = (
            [(i + 1, "page", None) for i in range(self.page.maximum())]
            if op == "all"
            else [(self.page.value(), k, b) for k, b in self.boxes(op)]
        )
        self.params = (self.light, self.contrast, self.view.angle)
        if op == "again":
            self.params = tuple(
                self.rec.get(key, default)
                for key, default in zip(("light", "contrast", "rotation"), self.params)
            )
        jobs = [
            dict(
                page=p,
                kind=k,
                box=b,
                light=self.params[0],
                contrast=self.params[1],
                rotation=self.params[2],
            )
            for p, k, b in self.jobs
        ]
        if op == "again" and self.rec.get("segment"):
            jobs = [self.repeat_job(self.rec)]
        self.batch.begin(jobs)

    def repeat_job(self, r):
        job = {
            key: r[key]
            for key in (
                "page",
                "kind",
                "box",
                "light",
                "contrast",
                "rotation",
                "group",
                "segment",
                "side",
                "total",
            )
        }

        job["box"] = self.mapped_box(r)
        if not job["box"]:
            raise ValueError(tr2("Buiten de uitsnede|Outside the crop"))
        return job

    def check_segment(self, n):
        if self.rec:
            self.rec["verification"] = n
            self.mark("verification")

    def segments(self):
        if not self.im or self.busy:
            return
        from .segments import Planner

        dlg = Planner(self, tr2)
        if dlg.exec():
            self.batch.begin(dlg.jobs)

    def results(self):
        if self.busy:
            return self.warn(
                "Wacht tot de reeks klaar is of annuleer de OCR.|Wait for the batch or cancel OCR."
            )
        from .segments import Results

        Results(self, tr2).exec()

    def cancel(self):
        self.batch.cancel()

    def export_dialog(self):
        if not self.rec:
            return
        formats = combo(["TXT", "XML", "CSV", "Excel", "HTML", "JSON"])
        source = combo([tr2("Gecorrigeerd|Corrected"), tr2("Oorspronkelijk|Original")])
        dialog = self.dialog(
            "Export", [("Formaat|Format", formats), ("Versie|Version", source)]
        )
        if not dialog.exec():
            return
        fmt = formats.currentText()
        original = bool(source.currentIndex())
        if not original and not self.grid.isEnabled() and fmt != "XML":
            return self.warn("Pas eerst de XML toe.|Apply XML first.")
        data = export(self.rec, fmt, original, self.t, STATES[self.project["status"]])
        ext = "csv" if fmt == "Excel" else fmt.lower()
        name = (
            Path(self.rec["source"]).stem
            + f"_{self.pick.currentIndex() + 1}_"
            + ("original" if original else "corrected")
            + "."
            + ext
        )
        path = QFileDialog.getSaveFileName(
            self,
            APP,
            str(PROJECTS / name),
            f"{fmt} (*.{ext})",
            options=QFileDialog.DontConfirmOverwrite,
        )[0]
        if self.target(path, data):
            self.progress.setText(path)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    guard = QLockFile(str(ROOT / "studio.lock"))
    if not guard.tryLock(100):
        QMessageBox.information(
            None, APP, tr2("Studio is al geopend.|Studio is already running.")
        )
        sys.exit()
    win = Studio()
    win.show()
    if not PREF.value("backend/python"):
        win.settings()
    if win.recovery.exists():
        if win.ask("Niet-opgeslagen werk herstellen?|Recover unsaved work?"):
            win.open_path(str(win.recovery), recover=True)
        else:
            win.recovery.rename(PROJECTS / f"recovery-{time.time_ns()}.json")
    elif len(sys.argv) > 1:
        win.open_path(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
