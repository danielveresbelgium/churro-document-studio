"""Page geometry in pixel-edge coordinates. Positive angles turn counterclockwise."""

from math import ceil, cos, floor, radians, sin

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QTransform

from .projects import enhance


def spatial_steps(operations):
    return [op for op in operations if "adjust" not in op]


def tone(operations):
    return next((tuple(op["adjust"]) for op in operations if "adjust" in op), (0, 0, 0))


def adjust_pixels(image, values):
    brightness, contrast, sharpness = values
    if not (-100 <= brightness <= 100 and -100 <= contrast <= 100 and 0 <= sharpness <= 100):
        raise ValueError("Invalid image adjustments")
    image = enhance(image, 100 + brightness, 100 + contrast)
    if sharpness:
        # Keep the radius below one pixel and ignore low-amplitude paper grain.
        image = image.filter(ImageFilter.UnsharpMask(radius=0.85, percent=sharpness, threshold=5))
    return image


def steps(project, page):
    return project.get("images", {}).get(str(page), {}).get("steps", [])


def geometry(size, operations):
    w, h = size
    matrix = QTransform()
    for op in spatial_steps(operations):
        if "crop" in op:
            x, y, right, bottom = op["crop"]
            if not (0 <= x < right <= w and 0 <= y < bottom <= h):
                raise ValueError("Invalid crop")
            matrix *= QTransform.fromTranslate(-x, -y)
            w, h = right - x, bottom - y
        else:
            angle = op["angle"]
            if not -45 <= angle <= 45:
                raise ValueError("Invalid angle")
            c, s = cos(radians(angle)), sin(radians(angle))
            a, b = ceil(w * c + h * abs(s)), ceil(h * c + w * abs(s))
            matrix *= QTransform(
                c, -s, s, c, (a - c * w - s * h) / 2, (b + s * w - c * h) / 2
            )
            w, h = a, b
        if w * h > max(size[0] * size[1] * 6, 32_000_000):
            raise ValueError("Canvas too large / Canvas te groot")
    return (w, h), matrix


def render(source, operations):
    # Reconstruct geometry once, then apply one absolute set of page adjustments.
    return adjust_pixels(render_geometry(source, spatial_steps(operations)), tone(operations))


def render_geometry(source, operations):
    if not operations:
        return source
    size, matrix = geometry(source.size, operations)
    if all("crop" in op for op in operations):
        x, y = -round(matrix.dx()), -round(matrix.dy())
        return source.crop((x, y, x + size[0], y + size[1]))
    inv = matrix.inverted()[0]
    result = source.transform(
        size,
        Image.Transform.AFFINE,
        (inv.m11(), inv.m21(), inv.dx(), inv.m12(), inv.m22(), inv.dy()),
        Image.Resampling.BICUBIC,
        fillcolor="white",
    )
    # Keep discarded margins hidden even after a later rotation.
    for i, op in enumerate(operations[:-1]):
        if "crop" not in op:
            continue
        (w, h), prior = geometry(source.size, operations[: i + 1])
        to_final = prior.inverted()[0] * matrix
        mask = Image.new("L", size)
        corners = [
            to_final.map(QPointF(x, y)).toTuple()
            for x, y in [(0, 0), (w, 0), (w, h), (0, h)]
        ]
        ImageDraw.Draw(mask).polygon(corners, fill=255)
        result.paste("white", (0, 0, *size), ImageChops.invert(mask))
    return result


def mapping(size, old, new):
    return geometry(size, old)[1].inverted()[0] * geometry(size, new)[1]


def project_box(box, size, old, new):
    if not box or old == new:
        return box
    (w, h), _ = geometry(size, new)
    x, y, r, b = box
    rect = mapping(size, old, new).mapRect(QRectF(x, y, r - x, b - y))
    rect = rect.intersected(QRectF(0, 0, w, h))
    if rect.isEmpty():
        return None
    return [
        floor(round(rect.left(), 7)),
        floor(round(rect.top(), 7)),
        ceil(round(rect.right(), 7)),
        ceil(round(rect.bottom(), 7)),
    ]


def split_position(region, size, new):
    old = region.get("image_steps", [])
    axis = int(region["horizontal"])
    point = [v / 2 for v in geometry(size, old)[0]]
    point[axis] *= 2 * region["split"]
    coord = mapping(size, old, new).map(QPointF(*point)).toTuple()[axis]
    return min(0.99, max(0.01, coord / geometry(size, new)[0][axis]))


def estimate(image):
    # Score horizontal and vertical ink concentrations against local background.
    im = image.convert("L")
    im.thumbnail((720, 720))
    ink = ImageChops.subtract(im.filter(ImageFilter.GaussianBlur(5)), im)
    if ink.getextrema()[1] < 8:
        return 0.0, False

    def score(angle):
        page = ink.rotate(angle, expand=True)
        rows = page.resize((1, page.height), Image.Resampling.BOX).tobytes()
        cols = page.resize((page.width, 1), Image.Resampling.BOX).tobytes()
        return (
            sum(x * x for x in rows) * page.width**2
            + sum(x * x for x in cols) * page.height**2
        )

    coarse = {a: score(a) for a in range(-45, 46)}
    best = max(coarse, key=coarse.get)
    fine = {
        i / 10: score(i / 10)
        for i in range(max(-450, best * 10 - 10), min(450, best * 10 + 10) + 1)
    }
    angle = max(fine, key=fine.get)
    runner = max(v for a, v in coarse.items() if abs(a - angle) > 2)
    return angle, fine[angle] > 1.08 * runner and abs(angle) < 45
