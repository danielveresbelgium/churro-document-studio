import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QInputDialog,
    QLineEdit,
    QTableWidgetItem,
)

from .records import (
    ET,
    cell,
    children,
    element,
    grid,
    parse,
    readable,
    serialize,
    setcell,
    tables,
)
from .translations import STATES, statuses, tr2


class Editor:
    def text_change(self):
        if not self.lock and self.rec:
            self.rec.update(text=self.text.toPlainText(), independent=True)
            self.status.setCurrentIndex(0)
            self.mark("text")
            self.progress.message(
                "Leestekst apart · tabel en XML blijven onafhankelijk|Separate text · table and XML independent"
            )

    def xml_change(self):
        if not self.lock and self.rec:
            self.rec["xml"] = self.xml.toPlainText()
            self.rec["pending"] = True
            self.status.setCurrentIndex(0)
            self.grid.setEnabled(False)
            self.progress.message(
                "Pas XML toe om de tabel bij te werken|Apply XML to update the table"
            )
            self.mark("XML")

    def reset_text(self):
        if self.rec and self.ask(
            "Leestekst vervangen vanuit XML?|Replace reading text from XML?"
        ):
            self.checkpoint()
            self.rec.update(text=readable(self.rec["xml"]), independent=False)
            self.load_record()
            self.mark("reset text")

    def apply_xml(self):
        if not self.rec:
            return
        ET.fromstring(self.rec["xml"])
        if self.rec["rows"] and not self.ask(
            "Rijstatussen wissen na XML-wijziging?|Clear row checks after XML edit?"
        ):
            return
        self.rec["pending"] = False
        self.rec["rows"] = {}
        for link in self.rec["links"]:
            link.pop("cell", None)
        if not self.rec["independent"]:
            self.rec["text"] = readable(self.rec["xml"])
        self.load_record()
        self.mark("apply XML")

    def rebuild(self):
        self.tree = parse(self.rec["xml"]) if self.rec else None
        self.ts = tables(self.tree)
        self.lock = True
        idx = max(0, self.tables.currentIndex())
        self.tables.clear()
        for i, t in enumerate(self.ts):
            self.tables.addItem(tr2("Tabel|Table") + f" {i + 1} · {len(grid(t))}")
        self.tables.setCurrentIndex(min(idx, len(self.ts) - 1))
        self.lock = False
        self.grid.setEnabled(True)
        self.render_table()
        self.progress.message(
            "Open een document of transcriptie|Open a document or transcript"
            if not self.rec
            else "Geen geldige XML · bron bewaard|No valid XML · original retained"
            if self.tree is None
            else "Leestekst apart bewerkt|Text edited independently"
            if self.rec["independent"]
            else "Gereed|Ready"
        )

    def render_table(self):
        if self.lock:
            return
        self.lock = True
        g = self.grid
        g.clear()
        g.setRowCount(0)
        g.setColumnCount(0)
        self.t = self.tables.currentIndex()
        if self.t >= 0:
            rows = grid(self.ts[self.t])
            g.setColumnCount(max(map(len, rows), default=0))
            g.setRowCount(len(rows))
            for i, values in enumerate(rows):
                state = self.rec["rows"].get(f"{self.t}:{i}", "unverified")
                label = QTableWidgetItem(
                    str(i + 1) + " " + ["·", "◐", "✓", "?", "×"][STATES.index(state)]
                )
                label.setToolTip(statuses()[STATES.index(state)])
                g.setVerticalHeaderItem(i, label)
                for j, v in enumerate(values):
                    item = QTableWidgetItem(v)
                    if state != "unverified":
                        item.setBackground(
                            QColor(48, 180, 158, 45)
                            if state == "verified"
                            else QColor(235, 168, 59, 48)
                        )
                    g.setItem(i, j, item)
            g.resizeColumnsToContents()
            for j in range(g.columnCount()):
                g.setColumnWidth(j, min(300, max(90, g.columnWidth(j))))
            g.resizeRowsToContents()
        self.lock = False

    def current(self, i, j, *args):
        if self.lock or i < 0:
            return
        self.verify.setCurrentIndex(
            STATES.index(self.rec["rows"].get(f"{self.t}:{i}", "unverified"))
        )
        for link in self.rec["links"]:
            if (
                link.get("cell") == [self.t, i, j]
                and self.grid.item(i, j)
                and self.grid.item(i, j).text() == link["fragment"]
            ):
                self.highlight(link)

    def checkpoint(self):
        self.undo_stack.append(copy.deepcopy(self.rec))
        self.undo_stack = self.undo_stack[-60:]
        self.redo_stack.clear()

    def history(self, redo):
        editor = self.editor()
        if editor and (
            editor.document().isRedoAvailable()
            if redo
            else editor.document().isUndoAvailable()
        ):
            return editor.redo() if redo else editor.undo()
        stack, other = (
            (self.redo_stack, self.undo_stack)
            if redo
            else (self.undo_stack, self.redo_stack)
        )
        if stack and self.rec:
            other.append(copy.deepcopy(self.rec))
            self.rec.update(stack.pop())
            self.load_record()
            self.mark("redo" if redo else "undo")

    def verify_row(self, n):
        i = self.grid.currentRow()
        if i < 0 or not self.grid.isEnabled():
            return
        self.checkpoint()
        self.rec["rows"][f"{self.t}:{i}"] = STATES[n]
        self.render_table()
        self.mark("row " + str(i + 1) + " " + STATES[n])

    def edit_cell(self, item):
        if self.lock:
            return
        i, j = item.row(), item.column()
        self.checkpoint()
        try:
            r = children(self.ts[self.t], "TableRow")[i]
            while len(children(r, "TableCell")) <= j:
                r.append(element(r, "TableCell"))
            c = children(r, "TableCell")[j]
            before = cell(c)
            setcell(c, item.text())
            self.commit(i, j, f"{self.t + 1}/{i + 1}/{j + 1}: {before} → {item.text()}")
        except Exception:
            self.rec.update(self.undo_stack.pop())
            self.load_record()
            raise

    def commit(self, i, j, reason):
        s = serialize(self.tree)
        self.rec["xml"] = s
        self.rec["pending"] = False
        if not self.rec["independent"]:
            self.rec["text"] = readable(s)
        self.rec["rows"].pop(f"{self.t}:{i}", None)
        self.project["status"] = 0
        self.mark(reason)
        self.load_record()
        self.status.setCurrentIndex(0)
        self.grid.setCurrentCell(i, j)

    def structure(self, op):
        g = self.grid
        i, j = g.currentRow(), g.currentColumn()
        if i < 0 or self.t < 0 or not g.isEnabled():
            return self.warn("Selecteer eerst een cel.|Select a cell first.")
        t = self.ts[self.t]
        rows = children(t, "TableRow")
        r = rows[i]
        cols = children(r, "TableCell")
        if j >= len(cols):
            return
        c = cols[j]
        if op in ("repeat", "uncertain", "illegible"):
            v = cell(c)
            if op == "repeat":
                v, ok = QInputDialog.getText(
                    self,
                    "Churro Document Studio",
                    tr2("Uitgeschreven waarde|Expanded value"),
                    text=v,
                )
                if not ok:
                    return
            else:
                v += " [?]" if op == "uncertain" else " […]"
            g.item(i, j).setText(v)
            return
        if op in ("r-", "c-") and not self.ask(
            "Selectie verwijderen?|Remove selection?"
        ):
            return
        if op == "r-" and len(rows) == 1 or op == "c-" and len(cols) == 1:
            return
        if op in ("up", "down", "left", "right"):
            delta = -1 if op in ("up", "left") else 1
            if op in ("up", "down") and not 0 <= i + delta < len(rows):
                return
            if op in ("left", "right") and not 0 <= j + delta < len(cols):
                return
        if op in ("left", "right", "c-", "c+") and any(
            len(children(row, "TableCell")) != len(cols) for row in rows
        ):
            return self.warn("Ongelijke rijlengtes. Gebruik XML.|Uneven rows. Use XML.")
        if op == "move":
            targets = [
                x for x in g.selectedIndexes() if (x.row(), x.column()) != (i, j)
            ]
            if len(targets) != 1:
                return self.warn(
                    "Ctrl-klik eerst het doel, dan de bron.|Ctrl-click destination then source."
                )
            x = targets[0]
            dst = children(rows[x.row()], "TableCell")[x.column()]
            if cell(dst) and not self.ask("Celinhoud omwisselen?|Swap contents?"):
                return
        self.checkpoint()
        if op == "move":
            c[:], dst[:] = list(dst), list(c)
            c.text, dst.text = dst.text, c.text
        elif op == "r+":
            new = element(r, "TableRow")
            for _ in cols:
                new.append(element(c, "TableCell"))
            t.insert(list(t).index(r) + 1, new)
            i += 1
        elif op == "r-":
            t.remove(r)
        elif op in ("up", "down"):
            target = list(t).index(rows[i + delta])
            t.remove(r)
            t.insert(target, r)
            i += delta
        else:
            for row_ in rows:
                cells = children(row_, "TableCell")
                pos = list(row_).index(cells[j])
                if op == "c+":
                    row_.insert(pos + 1, element(c, "TableCell"))
                elif op == "c-":
                    row_.remove(cells[j])
                else:
                    target = list(row_).index(cells[j + delta])
                    row_.remove(cells[j])
                    row_.insert(target, cells[j])
        self.rec["rows"] = {
            k: v
            for k, v in self.rec["rows"].items()
            if not k.startswith(str(self.t) + ":")
        }
        for link in self.rec["links"]:
            if link.get("cell", [None])[0] == self.t:
                link.pop("cell")
        self.commit(i, j, op)

    def editor(self):
        return [self.text, None, self.raw, self.xml, self.notes][
            self.tabs.currentIndex()
        ]

    def copy(self):
        if self.editor():
            return self.editor().copy()
        QApplication.clipboard().setText(
            "\n".join(x.data() or "" for x in self.grid.selectedIndexes())
        )

    def find(self):
        a, b = QLineEdit(), QLineEdit()
        replace = QCheckBox(tr2("Alles vervangen|Replace all"))
        replace.setEnabled(self.editor() != self.raw)
        dialog = self.dialog(
            "Zoeken|Find", [("Zoek|Find", a), ("Door|With", b), ("", replace)]
        )
        if not dialog.exec() or not a.text():
            return
        ed = self.editor()
        if ed:
            if replace.isChecked():
                cursor = ed.textCursor()
                cursor.select(QTextCursor.Document)
                cursor.insertText(ed.toPlainText().replace(a.text(), b.text()))
            elif not ed.find(a.text()):
                ed.moveCursor(QTextCursor.Start)
                ed.find(a.text())
        else:
            for i, j in [
                (x.row(), x.column())
                for x in self.grid.findItems(
                    a.text(), Qt.MatchContains | Qt.MatchCaseSensitive
                )
            ]:
                item = self.grid.item(i, j)
                if not replace.isChecked():
                    self.grid.setCurrentItem(item)
                    break
                item.setText(item.text().replace(a.text(), b.text()))

    def link(self):
        if not self.rec or not self.view.box:
            return self.warn("Selecteer beeld en tekst.|Select image and text.")
        data = dict(
            box=self.view.box.copy(),
            restoration=self.active_recipe(self.page.value()),
            image_steps=self.image_steps(),
            page=self.page.value(),
            tab=self.tabs.currentIndex(),
        )
        if self.editor() and self.editor() != self.notes:
            data["fragment"] = self.editor().textCursor().selectedText()
        elif self.grid.currentItem():
            data.update(
                cell=[self.t, self.grid.currentRow(), self.grid.currentColumn()],
                fragment=self.grid.currentItem().text(),
            )
        if not data.get("fragment"):
            return self.warn("Selecteer een fragment.|Select a fragment.")
        self.rec["links"].append(data)
        self.links.addItem(str(len(self.rec["links"])) + " · " + data["fragment"][:24])
        self.mark("link")

    def highlight(self, l):
        self.view.box = self.mapped_box(l)
        self.view.draw()
        if self.view.box:
            self.view.centerOn(self.view.rectitem)

    def goto_link(self, n):
        l = self.rec["links"][n]
        self.tabs.setCurrentIndex(l["tab"])
        if "cell" in l:
            t, i, j = l["cell"]
            self.tables.setCurrentIndex(t)
            self.grid.setCurrentCell(i, j)
        elif self.editor():
            self.editor().moveCursor(QTextCursor.Start)
            self.editor().find(l["fragment"].replace("\u2029", "\n"))
        self.highlight(l)
