import xml.etree.ElementTree as ET


from .translations import tr2


def tag(e):
    return e.tag.split("}")[-1]


def children(e, name):
    return [c for c in e if tag(c) == name]


def element(e, name):
    return ET.Element(e.tag[: -len(tag(e))] + name)


def parse(s):
    try:
        return ET.fromstring(s)
    except ET.ParseError:
        return None


def serialize(root):
    if root.tag.startswith("{"):
        ET.register_namespace("", root.tag[1:].split("}")[0])
    return ET.tostring(root, encoding="unicode")


def tables(root):
    return [] if root is None else [e for e in root.iter() if tag(e) == "Table"]


def content(e):
    return "".join(e.itertext()).strip()


def cell(e):
    lines = [content(x) for x in e.iter() if tag(x) == "Line"]
    return "\n".join(lines) if lines else content(e)


def setcell(e, value):
    if any(tag(c) != "Line" or len(c) for c in e):
        raise ValueError(tr2("Bewerk complexe cel in XML|Edit complex cell in XML"))
    if not len(e) and e.text is not None:
        e.text = value
        return
    lines = value.split("\n")
    for c in list(e)[len(lines) :]:
        e.remove(c)
    for i, line in enumerate(lines):
        if i >= len(e):
            e.append(element(e, "Line"))
        e[i].text = line


def grid(table):
    return [
        [cell(c) for c in children(row, "TableCell")]
        for row in children(table, "TableRow")
    ]


def readable(s):
    root = parse(s)
    if root is None:
        return s

    def visit(e):
        if tag(e) == "Metadata":
            return []
        if tag(e) == "TableRow":
            return ["\t".join(cell(c) for c in children(e, "TableCell"))]
        if tag(e) == "Line" or not len(e):
            return [content(e)]
        return [v for c in e for v in visit(c)]

    return "\n".join(visit(root))
