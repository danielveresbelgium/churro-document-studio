import json
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QProcess, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .translations import JOB_LABELS, Message
from .backend import ROOT, command, current
from .imaging import project_box, render
from .projects import digest, enhance, load_image, now


class Batch:
    def __init__(self, w, tr):
        self.w, self.tr = w, tr
        self.proc = None
        self.ready = False
        self.paused = False
        self.keep = QCheckBox(tr("Geladen houden|Keep loaded"))
        self.keep.setChecked(True)
        self.keep.toggled.connect(
            lambda keep: self.unload() if not keep and not self.active else None
        )
        self.model = Message()
        self.model.message("Ontladen|Unloaded")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.state = Message()
        self.speed = QLabel()
        self.live = QPlainTextEdit()
        self.log = QPlainTextEdit()
        self.details = QTabWidget()
        for field, title in [
            (self.live, "Live XML"),
            (self.log, "Technisch log|Technical log"),
        ]:
            field.setReadOnly(True)
            field.setMaximumBlockCount(3000)
            self.details.addTab(field, tr(title))
        self.details.hide()
        self.details.setMaximumHeight(210)
        self.pause = QPushButton(tr("Pauzeren|Pause"))
        self.pause.clicked.connect(self.toggle)
        self.pause.setEnabled(False)
        expand = QPushButton("XML / Log ▾")
        expand.clicked.connect(
            lambda: self.details.setVisible(not self.details.isVisible())
        )
        layout = QVBoxLayout()
        line = QHBoxLayout()
        for item in [self.model, self.keep, self.bar, self.speed, self.pause, expand]:
            line.addWidget(item)
        layout.addLayout(line)
        layout.addWidget(self.state)
        layout.addWidget(self.details)
        self.panel = QWidget()
        self.panel.setLayout(layout)
        self.panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.active = False
        self.timer = QTimer(w)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)

    def retranslate(self):
        self.keep.setText(self.tr("Geladen houden|Keep loaded"))
        self.model.retranslate()
        self.details.setTabText(1, self.tr("Technisch log|Technical log"))
        self.pause.setText(self.tr("Hervatten|Resume") if self.active and self.paused
                           else self.tr("Pauzeren|Pause"))
        self.state.retranslate()
        self.tick()

    def load(self):
        if self.proc:
            return
        self.model.message("Model laden…|Loading model…")
        self.proc = QProcess(self.w)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.readyReadStandardError.connect(self.stderr)
        self.proc.finished.connect(self.ended)
        self.proc.errorOccurred.connect(
            lambda e: self.ended(1) if e == QProcess.FailedToStart else None
        )
        exe, args = command(
            current(), "--stable" if getattr(self, "retry", False) else self.w.profile
        )
        if not exe or not Path(exe).is_file():
            self.log.appendPlainText(
                self.tr(
                    "Kies Churro Python in Instellingen.|Select Churro Python in Settings."
                )
            )
            self.ended(1)
            return
        self.proc.start(exe, args)

    def stderr(self):
        self.log.appendPlainText(
            bytes(self.proc.readAllStandardError()).decode("utf8", "replace")
        )

    def ended(self, code):
        if not self.proc:
            return
        self.stderr()
        self.proc.deleteLater()
        self.proc = None
        retry = (
            code
            and self.ready
            and self.active
            and self.segment_start
            and self.graph
            and not getattr(self, "intentional", False)
        )
        self.ready = False
        if retry:
            self.log.appendPlainText("CUDA Graphs interrupted → Standard BF16")
            self.tmp.cleanup()
            self.jobs.insert(0, self.job)
            self.segment_start = None
            self.retry = True
            self.update_bar()
            self.load()
            return
        self.retry = False
        self.model.message("Ontladen|Unloaded")
        if self.active:
            self.finish(
                "Geannuleerd|Cancelled"
                if getattr(self, "intentional", False)
                else "Onderbroken|Interrupted"
            )
        if code and not getattr(self, "intentional", False):
            self.w.warn(
                self.tr("OCR gestopt. Zie log.|OCR stopped. See log.")
                + "\n"
                + self.log.toPlainText()[-500:]
            )
        self.intentional = False

    def unload(self):
        if self.proc:
            self.intentional = True
            self.proc.kill()
            self.proc.waitForFinished(4000)

    def begin(self, jobs):
        w = self.w
        if w.busy or not jobs:
            return
        if digest(w.project["source"]) != w.project["hash"]:
            raise ValueError(self.tr("SHA-256 wijkt af|SHA-256 mismatch"))
        self.jobs = list(jobs)
        self.times = []
        self.started = time.monotonic()
        self.segment_start = None
        self.paused = False
        self.active = w.busy = True
        self.pause.setEnabled(True)
        w.stop.setEnabled(True)
        self.total = len(jobs)
        self.update_bar()
        self.speed.clear()
        self.live.clear()
        self.tick()
        if self.ready:
            try:
                self.send()
            except Exception:
                self.interrupt()
                raise
        else:
            self.load()

    def update_bar(self):
        # A token count has no reliable denominator. Let Qt animate a single
        # active job, and count only committed results for a queue.
        waiting = self.paused and self.segment_start is None
        busy = self.active and self.total == 1 and not waiting
        self.bar.setRange(0, 0 if busy else self.total)
        self.bar.setValue(len(self.times))

    def send(self):
        if self.paused or not self.active:
            return
        w = self.w
        self.job = self.jobs.pop(0).copy()
        j = self.job
        j["restoration"] = w.active_recipe(j["page"])
        j["image_steps"] = w.image_steps(j["page"])
        if w.page.value() == j["page"]:
            source, im = w.original, w.im
        else:
            source = load_image(w.project["source"], j["page"] - 1)[0]
            source = w.active_source(source, j["page"])
            im = render(source, j["image_steps"])
        j["box"] = j.get("box") or [0, 0, *im.size]
        j["source"] = w.project["source"]
        j["overlaps"] = []
        for i, r in enumerate(w.project["records"]):
            if r["page"] != j["page"] or not r.get("box"):
                continue
            a = j["box"]
            b = project_box(r["box"], source.size, r.get("image_steps", []), j["image_steps"])
            if not b:
                continue
            area = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
                0, min(a[3], b[3]) - max(a[1], b[1])
            )
            if area:
                j["overlaps"].append(dict(record=i + 1, pixels=area))
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT)
        path = Path(self.tmp.name) / "input.png"
        enhance(im.crop(j["box"]), j["light"], j["contrast"]).rotate(
            -j["rotation"], expand=True
        ).save(path)
        if w.page.value() == j["page"]:
            w.view.box = j["box"]
            w.view.draw()
        self.segment_start = time.monotonic()
        self.live.clear()
        self.speed.clear()
        self.log.appendPlainText(f"{now()}  {j['kind']}  {j['box']}")
        self.proc.write((json.dumps(str(path)) + "\n").encode())
        self.tick()

    def receive(self):
        try:
            while self.proc and self.proc.canReadLine():
                event = json.loads(bytes(self.proc.readLine()))
                if "ready" in event:
                    self.graph = event["profile"] == "CUDA Graphs"
                    self.ready = True
                    self.model.message(
                        "Geladen · |Loaded · ", event["profile"]
                    )
                    self.send()
                elif self.active and "delta" in event:
                    self.live.moveCursor(QTextCursor.End)
                    self.live.insertPlainText(event["delta"])
                    n = event["tokens"]
                    if n > 1 and event["elapsed"] > 0:
                        self.speed.setText(
                            f"{n} tokens · {(n - 1) / event['elapsed']:.1f} tok/s"
                        )
                elif self.active and "raw" in event:
                    self.tmp.cleanup()
                    self.segment_start = None
                    self.log.appendPlainText(
                        f"{self.job['kind']} · {event['seconds']} s · {event['peakMiB']} MiB"
                    )
                    self.w.append(dict(**self.job, **event, date=now()))
                    kind = self.job["kind"]
                    self.w.progress.message(
                        JOB_LABELS.get(kind, kind), f" · {event['seconds']:.2f} s"
                    )
                    self.w.backup()
                    self.times.append(event["seconds"])
                    if not self.jobs:
                        self.finish("Voltooid|Complete")
                    else:
                        self.update_bar()
                        if self.paused:
                            self.tick()
                        else:
                            self.send()
        except Exception as exc:
            self.log.appendPlainText(str(exc))
            self.interrupt()
            self.w.warn(str(exc))

    def toggle(self):
        if not self.active:
            return
        self.paused = not self.paused
        self.update_bar()
        self.pause.setText(
            self.tr("Hervatten|Resume") if self.paused else self.tr("Pauzeren|Pause")
        )
        if not self.paused and not self.segment_start and self.ready:
            try:
                self.send()
            except Exception:
                self.interrupt()
                raise
        self.tick()

    def tick(self):
        if not self.active:
            return
        elapsed = time.monotonic() - self.started
        phase = self.model.text()
        if self.segment_start:
            kind = self.job["kind"]
            label = self.tr(JOB_LABELS.get(kind, kind))
            phase = f"{label} · {time.monotonic() - self.segment_start:.0f} s"
        if self.paused:
            phase += (
                self.tr(" · pauze na segment| · pausing after segment")
                if self.segment_start
                else " · ⏸"
            )
        eta = ""
        if len(self.times) >= 2 and not self.paused:
            mean = sum(self.times) / len(self.times)
            estimate = len(self.jobs) * mean
            if self.segment_start:
                estimate += max(0, mean - (time.monotonic() - self.segment_start))
            if estimate > 1:
                eta = f" · ETA ≈ {estimate:.0f} s"
        self.state.setText(
            f"{phase}   ·   {len(self.times)}/{self.total}   ·   {elapsed:.0f} s{eta}"
        )

    def finish(self, msg):
        self.active = self.w.busy = False
        self.paused = False
        self.update_bar()
        self.pause.setEnabled(False)
        self.pause.setText(self.tr("Pauzeren|Pause"))
        self.w.stop.setEnabled(False)
        self.duration = round(time.monotonic() - self.started, 2)
        self.state.message(
            msg, f" · {len(self.times)}/{self.total} · {self.duration} s"
        )
        if hasattr(self, "tmp"):
            self.tmp.cleanup()
        if not self.keep.isChecked() and self.proc:
            self.unload()

    def interrupt(self, message="Onderbroken|Interrupted"):
        # Mark inactive before kill/wait can deliver a buffered final result.
        running = self.active
        self.active = False
        self.unload()
        if running:
            self.finish(message)

    def cancel(self):
        self.interrupt("Geannuleerd|Cancelled")
