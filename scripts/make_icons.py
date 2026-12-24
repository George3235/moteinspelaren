"""Draw logo.ico and logo-recording.ico: the same shape as web/logo.svg.

Run only when the logo changes: uv run python scripts/make_icons.py
Uses Windows' own System.Drawing, so no image library is needed.
"""

import struct
from pathlib import Path

import clr

clr.AddReference("System.Drawing")
from System.Drawing import Bitmap, Color, Graphics, RectangleF, SolidBrush  # noqa: E402
from System.Drawing.Drawing2D import GraphicsPath, SmoothingMode  # noqa: E402
from System.Drawing.Imaging import ImageFormat  # noqa: E402
from System.IO import MemoryStream  # noqa: E402

WEB = Path(__file__).parents[1] / "src" / "moteinspelaren" / "web"
COLORS = {"logo.ico": (86, 69, 212), "logo-recording.ico": (204, 41, 41)}
SIZES = (16, 20, 24, 32, 40, 48, 64, 256)
BARS = ((14, 36), (20, 16), (28, 16), (20, 16), (14, 36))  # top and height of 64
# Bar width and gap in whole pixels where the scaled ones (6 and 3.5 of 64) would blur.
SNAPPED = {16: (2, 1), 20: (2, 1), 24: (2, 2)}


def draw(size: int, color: tuple[int, int, int]) -> Bitmap:
    bitmap = Bitmap(size, size)
    graphics = Graphics.FromImage(bitmap)
    graphics.SmoothingMode = SmoothingMode.AntiAlias
    scale = size / 64
    _rounded(graphics, Color.FromArgb(*color), 0, 0, size, size, 14 * scale)
    width, gap = SNAPPED.get(size, (6 * scale, 3.5 * scale))
    left = (size - 5 * width - 4 * gap) / 2
    for index, (top, height) in enumerate(BARS):
        y, h = top * scale, height * scale
        if size in SNAPPED:
            y, h = round(y), round(h)
        _rounded(graphics, Color.White, left + index * (width + gap), y, width, h, width / 2)
    graphics.Dispose()
    return bitmap


def _rounded(graphics, color, x, y, width, height, radius) -> None:
    path, d = GraphicsPath(), 2 * radius
    path.AddArc(RectangleF(x, y, d, d), 180, 90)
    path.AddArc(RectangleF(x + width - d, y, d, d), 270, 90)
    path.AddArc(RectangleF(x + width - d, y + height - d, d, d), 0, 90)
    path.AddArc(RectangleF(x, y + height - d, d, d), 90, 90)
    path.CloseFigure()
    graphics.FillPath(SolidBrush(color), path)


def image_bytes(bitmap: Bitmap) -> bytes:
    """PNG for 256 pixels, otherwise the classic format that every Windows part can read."""
    size = bitmap.Width
    if size == 256:
        stream = MemoryStream()
        bitmap.Save(stream, ImageFormat.Png)
        return bytes(stream.ToArray())
    rows = []
    for y in reversed(range(size)):
        for x in range(size):
            p = bitmap.GetPixel(x, y)
            rows.append(bytes((p.B, p.G, p.R, p.A)))
    mask = bytes((size + 31) // 32 * 4 * size)  # empty: the alpha channel decides
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    return header + b"".join(rows) + mask


def write_ico(path: Path, color: tuple[int, int, int]) -> None:
    images = [image_bytes(draw(size, color)) for size in SIZES]
    offset = 6 + 16 * len(images)
    entries = b""
    for size, data in zip(SIZES, images, strict=True):
        side = size % 256  # 0 means 256
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path.write_bytes(struct.pack("<HHH", 0, 1, len(images)) + entries + b"".join(images))


if __name__ == "__main__":
    for name, color in COLORS.items():
        write_ico(WEB / name, color)
        print(WEB / name)
