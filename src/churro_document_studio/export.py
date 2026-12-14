import csv
import html
import io

from .translations import tr2
from .projects import dump
from .records import ET, children, grid, readable, tables


def export(record, fmt, original, idx, status):
    xml = record["raw" if original else "xml"]
    txt = readable(xml) if original else record["text"]
    if fmt == "XML":
        ET.fromstring(xml)
        return xml
    if fmt == "TXT":
        return txt
    if fmt == "JSON":
        return dump(
            dict(
                version="original" if original else "corrected",
                source=record["source"],
                page=record["page"],
                box=record["box"],
                restoration=record.get("restoration"),
                image_steps=record.get("image_steps", []),
                xml=xml,
                text=txt,
                status=status,
                rows={} if original else record["rows"],
            )
        )
    if fmt == "HTML":
        return (
            '<!doctype html><meta charset="utf-8"><title>Churro</title><h2>'
            + ("Original" if original else "Corrected")
            + "</h2><pre>"
            + html.escape(txt)
            + "</pre>"
        )
    ts = tables(ET.fromstring(xml))
    if idx < 0 or idx >= len(ts):
        raise ValueError(tr2("Kies een bestaande tabel|Select an existing table"))
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";" if fmt == "Excel" else ",")
    rows = grid(ts[idx])
    width = max(map(len, rows))
    for i, row in enumerate(rows):
        value = (
            "Verification"
            if i == 0
            and any(
                c.get("role") == "header"
                for c in children(children(ts[idx], "TableRow")[0], "TableCell")
            )
            else (
                "unverified"
                if original
                else record["rows"].get(f"{idx}:{i}", "unverified")
            )
        )
        writer.writerow(row + [""] * (width - len(row)) + [value])
    return ("\ufeff" if fmt == "Excel" else "") + out.getvalue()
