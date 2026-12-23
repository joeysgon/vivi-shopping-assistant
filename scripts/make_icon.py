"""Draw the Vivi logo as a Windows icon file (.ico) for the desktop shortcuts.

Usage:  python3 scripts/make_icon.py OUTPUT.ico

No extra packages are needed. The script draws the same shapes as
src/shopping_agent/web/static/assets/vivi-logo.svg on a white rounded tile,
so the icon is visible on light and dark wallpapers, and stores the pictures
as PNG images inside the .ico file.
"""

import math
import struct
import sys
import zlib

BG = (255, 255, 255)       # white tile
OUTLINE = (17, 24, 39)     # bag outline, near black
CHECK = (124, 92, 255)     # #7C5CFF, the purple check mark from the logo
LOGO_SCALE = 0.82          # the logo fills 82% of the tile
SAMPLES = 3                # samples per pixel per direction (smooth edges)


def seg_dist(px, py, ax, ay, bx, by):
    """Distance from a point to a line segment."""
    dx, dy = bx - ax, by - ay
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def rounded_rect_sd(px, py, cx, cy, hx, hy, r):
    """Signed distance to a rounded rectangle (negative inside)."""
    qx = abs(px - cx) - (hx - r)
    qy = abs(py - cy) - (hy - r)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - r


def handle_dist(px, py):
    """Bag handle: path M22 18 v-4 a10 10 0 0 1 20 0 v4."""
    d = min(seg_dist(px, py, 22, 18, 22, 14), seg_dist(px, py, 42, 18, 42, 14))
    if py <= 14:  # the upper half circle, centre (32, 14), radius 10
        d = min(d, abs(math.hypot(px - 32, py - 14) - 10))
    return d


def colour_at(x, y):
    """Colour at a point in the 64x64 logo space, or None (transparent)."""
    if rounded_rect_sd(x, y, 32, 32, 32, 32, 14) > 0:
        return None
    # Logo coordinates, shrunk towards the centre so there is a margin.
    lx = (x - 32) / LOGO_SCALE + 32
    ly = (y - 32) / LOGO_SCALE + 32
    check = min(seg_dist(lx, ly, 23, 31, 32, 45), seg_dist(lx, ly, 32, 45, 41, 31))
    if check <= 2.5:  # stroke-width 5
        return CHECK
    bag = abs(rounded_rect_sd(lx, ly, 32, 37, 24, 19, 10))  # rect x8 y18 w48 h38 rx10
    if bag <= 2.0 or handle_dist(lx, ly) <= 2.0:  # stroke-width 4
        return OUTLINE
    return BG


def render(size):
    """RGBA rows for an image of size x size pixels."""
    rows = []
    step = 64.0 / size
    n = SAMPLES * SAMPLES
    for py in range(size):
        row = bytearray()
        for px in range(size):
            r = g = b = count = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    c = colour_at((px + (sx + 0.5) / SAMPLES) * step,
                                  (py + (sy + 0.5) / SAMPLES) * step)
                    if c is not None:
                        r += c[0]
                        g += c[1]
                        b += c[2]
                        count += 1
            if count:
                row += bytes((r // count, g // count, b // count, round(255 * count / n)))
            else:
                row += b"\x00\x00\x00\x00"
        rows.append(bytes(row))
    return rows


def png_bytes(size, rows):
    """A PNG file (RGBA, 8 bit) in memory."""
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def ico_bytes(images):
    """An .ico file holding PNG images. `images` is a list of (size, png)."""
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        dim = 0 if size >= 256 else size  # 0 means 256 in the ICO format
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        blobs += data
    return out + entries + blobs


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 scripts/make_icon.py OUTPUT.ico")
    images = [(s, png_bytes(s, render(s))) for s in (256, 48, 32, 16)]
    with open(sys.argv[1], "wb") as handle:
        handle.write(ico_bytes(images))
    print("Wrote", sys.argv[1])


if __name__ == "__main__":
    main()
