from PySide6.QtCore import QTranslator
from PySide6.QtWidgets import QLabel

from .backend import PREF


def preferred_language():
    return PREF.value("language", "EN")


def tr2(label):
    parts = label.split("|")
    return parts[-1] if preferred_language() == "EN" else parts[0]


STATES = ["unverified", "partial", "verified", "uncertain", "illegible"]


def statuses():
    return [
        tr2(x)
        for x in [
            "Niet gecontroleerd|Unchecked",
            "Deels gecontroleerd|Partly checked",
            "Gecontroleerd|Verified",
            "Onzeker|Uncertain",
            "Onleesbaar|Illegible",
        ]
    ]


JOB_LABELS = {
    "page": "Pagina|Page",
    "left": "Links|Left",
    "right": "Rechts|Right",
    "top": "Boven|Top",
    "bottom": "Onder|Bottom",
    "crop": "Selectie|Selection",
    "again": "Herhaling|Repeat",
}


class Message(QLabel):
    """Retain the translation key separately from paths, model IDs and timings."""

    key = None

    def setText(self, text):
        self.key = None
        super().setText(text)

    def message(self, key, suffix=""):
        self.key, self.suffix = key, suffix
        self.retranslate()

    def retranslate(self):
        if self.key:
            super().setText(tr2(self.key) + self.suffix)


class StandardButtons(QTranslator):
    """Translate Qt's built-in dialog actions using the Studio preference."""

    labels = {"Cancel": "Annuleren", "Yes": "Ja", "No": "Nee",
              "Save": "Opslaan", "Discard": "Verwerpen", "Close": "Sluiten",
              "Open": "Openen", "Show Details...": "Details tonen..."}

    def isEmpty(self):
        return False

    def translate(self, context, source, disambiguation=None, n=-1):
        if context in ("QPlatformTheme", "QDialogButtonBox", "QMessageBox"):
            key = source.replace("&", "")
            if key in self.labels:
                return self.labels[key] if preferred_language() == "NL" else source
        return None
