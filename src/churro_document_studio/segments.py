import collections
import csv
import io
import statistics
import uuid

from PIL import Image, ImageChops, ImageFilter
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .translations import tr2
from .projects import PROJECTS, dump, enhance
from .records import children, grid, parse, tables


def propose(im, n, auto):
    w, h = im.size
    if h < n:
        raise ValueError(tr2("Te weinig pixels|Too few pixels"))
    cuts = [round(h * i / n) for i in range(n + 1)]
    if not auto:
        return cuts
    gray = im.convert("L")
    if w > 1100:
        gray = gray.resize((1100, h))
    background = gray.filter(ImageFilter.BoxBlur(max(3, h // 150)))
    ink = ImageChops.subtract(background, gray).point(lambda v: 255 if v > 24 else 0)
    scores = list(ink.resize((1, h), Image.Resampling.BOX).tobytes())
    # Trim quiet outer margins for the targets only. Crops still cover the whole area.
    baseline = sorted(scores)[h // 3]
    busy = [i for i, v in enumerate(scores) if v > baseline + 2]
    if len(busy) > n * 3:
        start, end = busy[len(busy) // 25], busy[-len(busy) // 25]
        if end - start > h * 0.55:
            cuts[1:-1] = [round(start + (end - start) * i / n) for i in range(1, n)]
    radius = max(1, min(6, h // 500))

    def score(y):
        return sum(scores[max(0, y - radius) : y + radius + 1])

    spread = int(0.31 * min(b - a for a, b in zip(cuts, cuts[1:])))
    for i, y in enumerate(cuts[1:-1], 1):
        choices = range(y - spread, y + spread + 1)
        mid = statistics.median(score(k) for k in choices)
        best = min(
            choices, key=lambda k: score(k) + mid * 0.25 * abs(k - y) / max(1, spread)
        )
        if score(best) < 0.95 * mid:
            cuts[i] = best
    return cuts


def btn(text, fn):
    b = QPushButton(text)
    b.clicked.connect(lambda: fn())
    return b


class Guide(QLabel):
    def __init__(self, parent):
        super().__init__()
        self.owner = parent
        self.setMinimumSize(250, 300)
        self.setCursor(Qt.SizeVerCursor)
        self.drag = None

    def paintEvent(self, e):
        if not hasattr(self, "pix"):
            return
        p = QPainter(self)
        size = self.pix.size().scaled(self.size(), Qt.KeepAspectRatio)
        self.factor = size.height() / self.pix.height()
        self.x = (self.width() - size.width()) // 2
        p.drawPixmap(QRect(self.x, 0, size.width(), size.height()), self.pix)
        for i, y in enumerate(self.owner.cuts[:-1]):
            yy = round(y * self.factor)
            p.setPen(QPen(QColor("#ff7728"), 2))
            p.drawLine(self.x, yy, self.x + size.width(), yy)
            p.fillRect(self.x, yy, 27, 19, QColor("#194d50"))
            p.setPen(Qt.white)
            p.drawText(self.x + 4, yy + 15, str(i + 1))
        p.end()

    def mousePressEvent(self, e):
        y = e.position().y() / self.factor
        cuts = self.owner.cuts
        i = min(range(1, len(cuts) - 1), key=lambda j: abs(cuts[j] - y))
        if abs(cuts[i] - y) * self.factor < 10:
            self.drag = i
        else:
            self.owner.list.setCurrentRow(
                max(0, min(len(cuts) - 2, sum(c <= y for c in cuts) - 1))
            )

    def mouseMoveEvent(self, e):
        if self.drag is None:
            return
        i = self.drag
        cuts = self.owner.cuts
        cuts[i] = max(
            cuts[i - 1] + 1, min(cuts[i + 1] - 1, round(e.position().y() / self.factor))
        )
        self.owner.list.setCurrentRow(i - 1)
        self.owner.preview()
        self.update()

    def mouseReleaseEvent(self, e):
        self.drag = None


class Planner(QDialog):
    def __init__(self, w, tr):
        super().__init__(w)
        self.w, self.tr = w, tr
        self.setWindowTitle(tr("Segmenten transcriberen|Transcribe segments"))
        self.resize(1060, 730)
        self.area = QComboBox()
        self.area.addItems(
            [
                tr(x)
                for x in [
                    "Dubbele pagina|Spread",
                    "Volledig beeld|Whole image",
                    "Links|Left",
                    "Rechts|Right",
                    "Selectie|Selection",
                ]
            ]
        )
        if not w.view.box:
            self.area.model().item(4).setEnabled(False)
        self.area.setCurrentIndex(0 if w.im.width > w.im.height else 1)
        self.mid = QSpinBox()
        self.mid.setRange(1, max(1, w.im.width - 1))
        self.mid.setValue(
            round(w.im.width * (0.5 if w.view.horizontal else w.view.fraction))
        )
        self.count = QSpinBox()
        self.count.setRange(2, 30)
        self.count.setValue(5)
        self.method = QComboBox()
        self.method.addItems(
            [tr("Witruimte zoeken|Find whitespace"), tr("Gelijkmatig|Even spacing")]
        )
        self.side = QComboBox()
        self.guide = Guide(self)
        self.list = QListWidget()
        self.list.setMaximumHeight(195)
        self.thumb = QLabel()
        self.thumb.setMinimumSize(360, 120)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.note = QLabel(
            tr(
                "Sleep de oranje lijnen tussen de regels. Controleer alle delen, ook bij scheve tekst. Vink de gewenste segmenten aan.|Drag orange lines between rows. Check every part, especially slanted text. Tick the segments to run."
            )
        )
        self.note.setWordWrap(True)
        self.note.setMaximumWidth(475)
        layout = QVBoxLayout(self)
        head = QHBoxLayout()
        for x in [
            self.area,
            QLabel(tr("Vouw x|Fold x")),
            self.mid,
            QLabel(tr("Aantal per deel|Count per part")),
            self.count,
            self.method,
        ]:
            head.addWidget(x)
        layout.addLayout(head)
        body = QHBoxLayout()
        body.addWidget(self.guide, 6)
        tools = QVBoxLayout()
        for item in [self.note, self.side, self.list]:
            tools.addWidget(item)
        line = QHBoxLayout()
        line.addWidget(
            btn(tr("+ Splits segment|+ Split segment"), lambda: self.change(True))
        )
        line.addWidget(
            btn(tr("− Grens verwijderen|− Remove boundary"), lambda: self.change(False))
        )
        tools.addLayout(line)
        tools.addWidget(self.thumb)
        self.coords = QLabel()
        tools.addWidget(self.coords)
        self.bound = QSpinBox()
        self.bound.setPrefix(tr("Ondergrens y · |Bottom y · "))
        self.bound.valueChanged.connect(self.adjust_line)
        tools.addWidget(self.bound)
        tools.addWidget(
            btn(tr("Controle voltooid · starten|Review complete · start"), self.submit)
        )
        tools.addWidget(btn(tr("Annuleren|Cancel"), self.reject))
        body.addLayout(tools, 5)
        layout.addLayout(body)
        self.list.currentRowChanged.connect(self.preview)
        self.list.itemChanged.connect(self.check)
        self.side.currentIndexChanged.connect(self.switch)
        for c in [self.area, self.method]:
            c.currentIndexChanged.connect(self.reset)
        for c in [self.count, self.mid]:
            c.valueChanged.connect(self.reset)
        self.reset()

    def reset(self):
        w, h = self.w.im.size
        m = self.mid.value()
        left, right = [0, 0, m, h], [m, 0, w, h]
        idx = self.area.currentIndex()
        self.mid.setEnabled(idx in (0, 2, 3))
        regions = [
            {"L": left, "R": right},
            {"A": [0, 0, w, h]},
            {"L": left},
            {"R": right},
            {"S": self.w.view.box},
        ][idx]
        self.parts = {}
        self.side.blockSignals(True)
        self.side.clear()
        for key, box in regions.items():
            im = self.w.im.crop(box)
            n = min(im.height, self.count.value())
            if n < 2:
                self.side.blockSignals(False)
                self.reject()
                raise ValueError(self.tr("Selectie te klein|Selection too small"))
            self.parts[key] = (
                box,
                im,
                propose(im, n, self.method.currentIndex() == 0),
                [True] * n,
            )
            self.side.addItem(key)
        self.side.blockSignals(False)
        self.switch()

    def switch(self):
        self.box, self.im, self.cuts, self.flags = self.parts[self.side.currentText()]
        self.guide.pix = QPixmap.fromImage(ImageQt(self.im))
        self.refill(0)

    def refill(self, index):
        self.list.blockSignals(True)
        self.list.clear()
        for i, checked in enumerate(self.flags):
            item = QListWidgetItem(f"{self.side.currentText()} · {i + 1}")
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.list.setCurrentRow(index)
        self.guide.update()

    def check(self, item):
        self.flags[self.list.row(item)] = item.checkState() == Qt.Checked

    def change(self, add):
        i = self.list.currentRow()
        if add:
            if len(self.flags) >= 30 or self.cuts[i + 1] - self.cuts[i] < 2:
                return
            self.cuts.insert(i + 1, (self.cuts[i] + self.cuts[i + 1]) // 2)
            self.flags.insert(i + 1, True)
        else:
            if len(self.flags) <= 2:
                return
            i = min(i, len(self.flags) - 2)
            self.cuts.pop(i + 1)
            self.flags.pop(i + 1)
        self.refill(i)

    def adjust_line(self, y):
        i = self.list.currentRow()
        if 0 <= i < len(self.flags) - 1:
            self.cuts[i + 1] = y - self.box[1]
            self.guide.update()
            self.preview()

    def preview(self):
        i = self.list.currentRow()
        if i < 0:
            return
        a, b = self.cuts[i : i + 2]
        self.bound.blockSignals(True)
        self.bound.setEnabled(i < len(self.flags) - 1)
        self.bound.setRange(
            a + 1 + self.box[1],
            (self.cuts[i + 2] - 1 if i < len(self.flags) - 1 else b) + self.box[1],
        )
        self.bound.setValue(b + self.box[1])
        self.bound.blockSignals(False)
        crop = self.im.crop((0, a, self.im.width, b))
        crop = enhance(crop, self.w.light, self.w.contrast).rotate(
            -self.w.view.angle, expand=True
        )
        self.thumb.setPixmap(
            QPixmap.fromImage(ImageQt(crop)).scaled(
                435, 245, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        self.coords.setText(
            f"{i + 1}/{len(self.flags)} · x {self.box[0]}–{self.box[2]} · y {a + self.box[1]}–{b + self.box[1]}"
        )

    def submit(self):
        self.jobs = []
        group = uuid.uuid4().hex
        for key, (box, im, cuts, flags) in self.parts.items():
            for i, enabled in enumerate(flags):
                if enabled:
                    self.jobs.append(
                        dict(
                            page=self.w.page.value(),
                            kind=f"{key} · {i + 1}",
                            segment=i + 1,
                            group=group,
                            side=key,
                            total=len(flags),
                            box=[
                                box[0],
                                box[1] + cuts[i],
                                box[2],
                                box[1] + cuts[i + 1],
                            ],
                            rotation=self.w.view.angle,
                            light=self.w.light,
                            contrast=self.w.contrast,
                        )
                    )
        if self.jobs:
            self.accept()


def mapped(values, rules):
    result = {}
    if len(rules) != len(values):
        raise ValueError(tr2("Kolomaantal|Column count"))
    for value, rule in zip(values, rules):
        targets, separator = rule
        parts = [value]
        if len(targets) > 1:
            if not separator:
                raise ValueError(tr2("Scheidingsteken|Separator"))
            parts = value.split(separator, len(targets) - 1)
        for key, part in zip(targets, parts):
            result.setdefault(key, []).append(part)
    return [
        "\n".join(result.get(i, []))
        for i in range(1, max(k for keys, _ in rules for k in keys) + 1)
    ]


def compile_rows(records, tr):
    rows = []
    seen = {}
    groups = {}
    last = {}
    widths_seen = set()
    versions = collections.Counter((r["side"], r["segment"]) for _, r in records)
    for number, r in records:
        root = parse(r["xml"])
        ts = tables(root)
        segment = r["kind"]
        side = r["side"]
        gap = r["segment"] > last.get(side, 0) + 1
        last[side] = r["segment"]

        def add(t, i, values, flags, block):
            identity = tuple(values)
            if identity in seen and any(values):
                flags.append(
                    tr("Mogelijk dubbel|Possible duplicate") + " " + seen[identity]
                )
            seen[identity] = f"{segment}/{t}/{i}"
            if gap and i == 1 and t == 1:
                flags.append(tr("Segment ontbreekt|Segment gap"))
            if versions[side, r["segment"]] > 1:
                flags.append(tr("Meerdere versies|Multiple versions"))
            rows.append(
                dict(
                    record=number,
                    page=r["page"],
                    segment=segment,
                    table=t,
                    row=i,
                    block=block,
                    flags=flags,
                    values=values,
                    box=r["box"],
                    restoration=r.get("restoration"),
                    image_steps=r.get("image_steps", []),
                    verification=r["rows"].get(f"{t - 1}:{i - 1}", "unverified"),
                )
            )

        if not ts or r.get("pending"):
            add(
                1,
                1,
                [r["text"]],
                [tr("Geen tabel of XML nog toepassen|No table or XML pending")],
                f"{number}.text",
            )
            continue
        for t, table in enumerate(ts, 1):
            values = grid(table)
            if not values:
                add(t, 1, [], [tr("Lege tabel|Empty table")], f"{number}.{t}")
                continue
            cells = children(children(table, "TableRow")[0], "TableCell")
            header = (
                tuple(values[0])
                if cells
                and all(c.get("role") == "header" for c in cells)
                and all(values[0])
                else None
            )
            widths = set(map(len, values))
            mapping = r.get("mappings", {}).get(str(t))
            flags = []
            block = f"{number}.{t}"
            if len(widths) > 1:
                flags.append(tr("Afwijkende rijbreedte|Uneven rows"))
            elif mapping and mapping["width"] == len(cells):
                values = [mapped(v, mapping["rules"]) for v in values]
                block = "M" + str(len(values[0]))
            elif (
                header
                and len(set(header)) == len(header)
                and not any("span" in k.lower() for e in table.iter() for k in e.attrib)
            ):
                block = groups.setdefault(header, f"H{len(groups) + 1}")
                if len(groups) > 1:
                    flags.append(tr("Andere kop|Different header"))
            else:
                flags.append(tr("Kolommen controleren|Check columns"))
            if widths_seen and widths - widths_seen:
                flags.append(tr("Ander kolomaantal|Different column count"))
            widths_seen.update(widths)
            for i, v in enumerate(values, 1):
                notes = flags.copy()
                if not (i == 1 and header):
                    counts = [len(c.splitlines()) for c in v]
                    if not counts or len(set(counts)) > 1 or not all(v):
                        notes.append(
                            tr("Mogelijk ontbrekende regel|Possible missing line")
                        )
                    elif max(counts) > 1:
                        notes.append(tr("Meerdere regels|Multiple lines"))
                add(t, i, v, notes, block)
    for side, segment in last.items():
        if segment < max(r["total"] for _, r in records if r["side"] == side):
            number = next(n for n, r in reversed(records) if r["side"] == side)
            next(row for row in reversed(rows) if row["record"] == number)[
                "flags"
            ].append(tr("Laatste segment ontbreekt|Last segment missing"))
    return rows


def combined_csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    width = max((len(r["values"]) for r in rows), default=0)
    writer.writerow(
        ["Block", "Record", "Page", "Segment", "Table", "Row", "Verification", "Review"]
        + [str(i + 1) for i in range(width)]
    )
    for r in rows:
        writer.writerow(
            [
                r[k]
                for k in (
                    "block",
                    "record",
                    "page",
                    "segment",
                    "table",
                    "row",
                    "verification",
                )
            ]
            + [" / ".join(r["flags"])]
            + r["values"]
            + [""] * (width - len(r["values"]))
        )
    return "\ufeff" + out.getvalue()


class Results(QDialog):
    def __init__(self, w, tr):
        super().__init__(w)
        self.w, self.tr = w, tr
        self.setWindowTitle(tr("Segmentresultaten|Segment results"))
        self.resize(1120, 700)
        self.groups = QComboBox()
        self.all = {}
        self.list = QListWidget()
        self.list.setMaximumWidth(260)
        self.rows = QTableWidget()
        self.rows.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.rows.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.rows.setAlternatingRowColors(True)
        self.source = QPlainTextEdit()
        self.source.setReadOnly(True)
        self.source.setMaximumHeight(155)
        self.note = QLabel(
            tr(
                "H = gelijke koppen · M = handmatig · overige blokken apart. Dubbelklik op een rij om de bron te openen.|H = matching headers · M = manual · other blocks separate. Double-click a row to open its source."
            )
        )
        self.note.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(self.groups)
        layout.addWidget(self.note)
        body = QHBoxLayout()
        body.addWidget(self.list)
        body.addWidget(self.rows)
        layout.addLayout(body)
        layout.addWidget(self.source)
        commands = QHBoxLayout()
        for title, fn in [
            ("Openen|Open", self.open_record),
            ("Opnieuw|Retry", self.repeat),
            ("Kolommen toewijzen|Map columns", self.mapping),
            ("CSV", lambda: self.write("csv")),
            ("JSON + XML", lambda: self.write("json")),
            ("Sluiten|Close", self.close),
        ]:
            commands.addWidget(btn(tr(title), fn))
        layout.addLayout(commands)
        for i, r in enumerate(w.project["records"], 1):
            if r.get("segment"):
                self.all.setdefault(r["group"], []).append((i, r))
        for key, records in self.all.items():
            first = records[0][1]
            self.groups.addItem(
                f"p. {first['page']} · {first['date']} · {key[:8]}", key
            )
        self.groups.currentIndexChanged.connect(self.fill)
        self.list.currentRowChanged.connect(self.show_source)
        self.list.itemChanged.connect(self.recompute)
        self.rows.cellDoubleClicked.connect(self.jump)
        if self.all:
            self.groups.setCurrentIndex(self.groups.count() - 1)
            self.fill()
        else:
            self.note.setText(tr("Nog geen segmenten|No segments yet"))

    def fill(self):
        self.items = sorted(
            self.all[self.groups.currentData()],
            key=lambda pair: (pair[1]["side"], pair[1]["segment"]),
        )
        self.list.blockSignals(True)
        self.list.clear()
        for number, r in self.items:
            label = (
                f"#{number}  {r['kind']}  · {r['seconds']:.1f} s  "
                + ["○", "◐", "✓", "?", "×"][r.get("verification", 0)]
            )
            item = QListWidgetItem(label + self.w.version_label(r) + self.w.review(r))
            item.setCheckState(Qt.Checked if r.get("included", True) else Qt.Unchecked)
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.list.setCurrentRow(0)
        self.recompute()

    def show_source(self, i):
        if i < 0:
            return
        number, r = self.items[i]
        self.w.pick.setCurrentIndex(number - 1)
        self.source.setPlainText(r["raw"])
        self.source.setToolTip(self.tr("Bron-XML|Original XML"))

    def jump(self, i, j):
        self.list.setCurrentRow(
            next(
                k for k, (n, r) in enumerate(self.items) if n == self.data[i]["record"]
            )
        )
        self.open_record()

    def open_record(self):
        if self.list.currentRow() >= 0:
            self.show_source(self.list.currentRow())
            self.accept()

    def repeat(self):
        if self.list.currentRow() < 0 or self.w.busy:
            return
        r = self.items[self.list.currentRow()][1]
        self.accept()
        self.w.batch.begin([self.w.repeat_job(r)])

    def recompute(self):
        self.chosen = []
        for i, (number, r) in enumerate(self.items):
            included = self.list.item(i).checkState() == Qt.Checked
            if included != r.get("included", True):
                r["included"] = included
                self.w.mark()
            if included:
                self.chosen.append((number, r))
        self.data = compile_rows(self.chosen, self.tr)
        g = self.rows
        width = max((len(row["values"]) for row in self.data), default=0)
        g.clear()
        g.setColumnCount(3 + width)
        g.setHorizontalHeaderLabels(
            [self.tr("Blok|Block"), self.tr("Bron|Source"), self.tr("Controle|Review")]
            + [str(i + 1) for i in range(width)]
        )
        g.setRowCount(len(self.data))
        for i, r in enumerate(self.data):
            for j, text in enumerate(
                [
                    r["block"],
                    f"#{r['record']} · {r['segment']}/{r['table']}/{r['row']}",
                    "\n".join(r["flags"]),
                ]
                + r["values"]
            ):
                item = QTableWidgetItem(text)
                if j == 2 and text:
                    item.setBackground(QColor(231, 153, 39, 65))
                g.setItem(i, j, item)
        g.resizeColumnsToContents()
        for j in range(g.columnCount()):
            g.setColumnWidth(j, min(260, max(65, g.columnWidth(j))))
        g.resizeRowsToContents()

    def mapping(self):
        if self.list.currentRow() < 0:
            return
        r = self.items[self.list.currentRow()][1]
        ts = tables(parse(r["xml"]))
        if not ts or r.get("pending"):
            return
        t = 1
        if len(ts) > 1:
            t, ok = QInputDialog.getInt(self, self.tr("Tabel|Table"), "№", 1, 1, len(ts))
            if not ok:
                return
        values = grid(ts[t - 1])
        if not values or len(set(map(len, values))) != 1:
            return self.w.warn(
                "Corrigeer eerst de rijbreedtes.|Correct uneven rows first."
            )
        d = QDialog(self)
        d.setWindowTitle(self.tr("Handmatige toewijzing|Manual mapping"))
        layout = QVBoxLayout(d)
        note = QLabel(
            self.tr(
                "Zelfde doelnummer combineert kolommen. Voor splitsen gebruik bv. 2,3 met een letterlijk scheidingsteken. Gebruik \\n voor een regelovergang. Alle handmatige tabellen met dezelfde doelbreedte delen één blok.|Same target combines columns. To split enter e.g. 2,3 with a literal separator. Use \\n for newline. Manual tables of the same target width share a block."
            )
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        g = QTableWidget(len(values[0]), 3)
        g.setHorizontalHeaderLabels(
            [
                self.tr("Bron|Source"),
                self.tr("Doel|Target"),
                self.tr("Scheiding|Separator"),
            ]
        )
        old = r.get("mappings", {}).get(str(t))
        for i, v in enumerate(values[0]):
            keys, sep = (
                old["rules"][i]
                if old and old["width"] == len(values[0])
                else ([i + 1], "")
            )
            label = QTableWidgetItem(f"{i + 1} · {v[:45]}")
            label.setFlags(Qt.ItemIsEnabled)
            g.setItem(i, 0, label)
            g.setItem(i, 1, QTableWidgetItem(",".join(map(str, keys))))
            g.setItem(i, 2, QTableWidgetItem(sep.replace("\n", "\\n")))
        g.setColumnWidth(0, 250)
        layout.addWidget(g)
        layout.addWidget(btn(self.tr("Toepassen|Apply"), d.accept))
        layout.addWidget(
            btn(self.tr("Toewijzing verwijderen|Remove mapping"), lambda: d.done(2))
        )
        d.resize(580, 450)
        code = d.exec()
        if not code:
            return
        if code == 2:
            r.setdefault("mappings", {}).pop(str(t), None)
        else:
            rules = []
            for i in range(g.rowCount()):
                keys = [int(x) for x in g.item(i, 1).text().split(",")]
                if min(keys) < 1 or max(keys) > 200:
                    raise ValueError("1–200")
                rules.append((keys, g.item(i, 2).text().replace("\\n", "\n")))
            mapped(values[0], rules)
            r.setdefault("mappings", {})[str(t)] = dict(width=len(rules), rules=rules)
        self.w.mark()
        self.recompute()

    def write(self, ext):
        if not getattr(self, "chosen", None):
            return
        path = QFileDialog.getSaveFileName(
            self,
            "Export",
            str(PROJECTS / ("Segments." + ext)),
            f"*.{ext}",
            options=QFileDialog.DontConfirmOverwrite,
        )[0]
        if path:
            self.w.target(
                path,
                combined_csv(self.data)
                if ext == "csv"
                else dump(dict(records=self.chosen, rows=self.data)),
            )
