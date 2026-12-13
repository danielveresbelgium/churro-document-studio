from .backend import PREF


def tr2(label):
    parts = label.split("|")
    return parts[-1] if PREF.value("language", "NL") == "EN" else parts[0]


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
