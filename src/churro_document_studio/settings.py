from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
)

from .backend import KEYS, PREF, command, current, defaults, detect
from .translations import tr2


class BackendPanel(QGroupBox):
    def __init__(self, parent):
        super().__init__("Churro OCR", parent)
        form = QFormLayout(self)
        self.fields = []
        for i, label in enumerate(
            (
                "Installatie|Installation",
                "Python.exe",
                "Modelmap|Model folder",
                "HF-cache|HF cache",
            )
        ):
            field = QLineEdit()
            field.setMinimumWidth(310)
            browse = QPushButton("…")
            browse.clicked.connect(lambda _, index=i: self.choose(index))
            line = QHBoxLayout()
            line.addWidget(field)
            line.addWidget(browse)
            form.addRow(tr2(label), line)
            self.fields.append(field)
        self.fields[0].editingFinished.connect(self.refresh_root)
        self.fields[2].setPlaceholderText(tr2("Leeg = uit cache|Empty = from cache"))
        scan = QPushButton(tr2("Automatisch zoeken|Detect"))
        scan.clicked.connect(self.scan)
        self.test = QPushButton(tr2("Verbinding testen|Test connection"))
        self.test.clicked.connect(self.probe)
        self.process = QProcess(self)
        self.process.finished.connect(self.probe_finished)
        self.process.errorOccurred.connect(self.probe_error)
        form.addRow(scan, self.test)
        self.info = QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        self.info.setMinimumWidth(420)
        form.addRow(self.info)
        if current()[1]:
            self.fill(current())
        else:
            self.scan()

    def fill(self, values):
        self.root = values[0]
        for field, value in zip(self.fields, values):
            field.setText(value)
        self.info.setText(
            tr2("Controleer Python voor gebruik.|Verify Python before use.")
            if values[1]
            else tr2(
                "Churro niet gevonden. Kies Python.|Churro missing. Choose Python."
            )
        )

    def scan(self):
        self.fill(detect())

    def refresh_root(self):
        root = self.fields[0].text().strip()
        if root and root != self.root:
            self.fill(defaults(root))

    def choose(self, index):
        path = (
            QFileDialog.getOpenFileName(self, "Python", "", "Python (*.exe)")[0]
            if index == 1
            else QFileDialog.getExistingDirectory(self)
        )
        if path:
            self.fields[index].setText(path)
            self.refresh_root()

    def values(self):
        return [field.text().strip() for field in self.fields]

    def save(self):
        values = self.values()
        if values == current():
            return False
        for key, value in zip(KEYS, values):
            PREF.setValue("backend/" + key, value)
        PREF.sync()
        return True

    def probe(self):
        exe, args = command(self.values(), "--probe")
        if not Path(exe).is_file():
            self.info.setText(tr2("Kies Churro Python.|Choose Churro Python."))
            return
        self.test.setEnabled(False)
        self.info.setText(tr2("Controleren…|Checking…"))
        self.process.start(exe, args)

    def stop_probe(self):
        # The probe belongs to this dialog, not the resident OCR worker.
        if self.process.state() != QProcess.NotRunning:
            self.process.kill()
            self.process.waitForFinished(2000)

    def probe_error(self, error):
        if error == QProcess.FailedToStart:
            self.probe_finished(-1)

    def probe_finished(self, code):
        result = bytes(self.process.readAllStandardOutput()).decode("utf8", "replace")
        details = bytes(self.process.readAllStandardError()).decode("utf8", "replace")
        if code:
            result += tr2(
                "Controleer Python, CUDA en lokaal model.|Check Python, CUDA and local model."
            )
            result += "\n" + details[-230:]
        self.info.setText(result)
        self.test.setEnabled(True)
