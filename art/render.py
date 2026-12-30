#!/usr/bin/env python3
"""Draw the kilix-os Plymouth assets, the README preview and the screensaver's
kitten offline."""

import argparse
from io import BytesIO
from math import pi
from pathlib import Path

import cairo
import gi
from PIL import Image

gi.require_version("Rsvg", "2.0")
from gi.repository import Rsvg

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
THEME = ROOT / "plymouth" / "kilix-os"
BACKGROUND = (8, 9, 14)
SAMPLES = 4


def drawing(width, height, paint):
    """Supersample at 4x and filter in premultiplied alpha to keep clean edges."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * SAMPLES, height * SAMPLES)
    ctx = cairo.Context(surface)
    ctx.scale(SAMPLES, SAMPLES)
    paint(ctx, width, height)
    buf = BytesIO()
    surface.write_to_png(buf)
    image = Image.open(buf).convert("RGBA")
    return image.resize((width, height), Image.Resampling.LANCZOS)


def svg(filename, glow=True):
    text = (SOURCE / filename).read_text()
    if not glow:
        text = text.replace('fill="url(#heat)"', 'fill="none"')
    handle = Rsvg.Handle.new_from_data(text.encode())

    def paint(ctx, width, height):
        bounds = Rsvg.Rectangle()
        bounds.width, bounds.height = width, height
        handle.render_document(ctx, bounds)

    return paint


def field(ctx, w, h):
    r = 9
    corners = ((w-r-1, r+1), (w-r-1, h-r-1), (r+1, h-r-1), (r+1, r+1))
    for i, (x, y) in enumerate(corners):
        ctx.arc(x, y, r, (i-1) * pi/2, i * pi/2)
    ctx.close_path()
    ctx.set_source_rgb(0.09, 0.095, 0.13)
    ctx.fill_preserve()
    ctx.set_line_width(2)
    ctx.set_source_rgb(1, 0.67, 0.25)
    ctx.stroke()


def lock(ctx, w, h):
    ctx.set_source_rgb(1, 0.72, 0.33)
    ctx.set_line_width(2.5)
    ctx.move_to(4.5, 12)
    ctx.arc(w/2, 8, 5.5, pi, 2*pi)
    ctx.line_to(w-4.5, 12)
    ctx.stroke()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.rectangle(2.5, 11.5, w-5, h-14)
    ctx.stroke_preserve()
    ctx.fill()
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.arc(w/2, 15.5, 2, 0, 2*pi)
    ctx.fill()
    ctx.rectangle(w/2-1, 16, 2, 4)
    ctx.fill()


def dot(ctx, w, h):
    ctx.set_source_rgb(1, 0.95, 0.86)
    ctx.arc(w/2, h/2, w/2, 0, 2*pi)
    ctx.fill()


def over_background(image):
    """Match the two rounding steps in Debian 13 Plymouth, including faint glows."""
    def channel(color, alpha, background):
        # The PNG loader truncates each premultiplied channel to a byte.
        source = int((color / 255) * (alpha / 255) * 255)
        # Integer source-over blend with an opaque destination.
        total = source * 255 + background * (255 - alpha)
        return (total + (total >> 8) + 128) >> 8

    rgb = Image.new("RGB", image.size)
    r, g, b = BACKGROUND
    rgb.putdata([(channel(x, a, r), channel(y, a, g), channel(z, a, b))
                 for x, y, z, a in image.getdata()])
    return rgb


def preview(width, height, kitten, wordmark):
    """The preview displays its pair at 1:1, as in kilix-os.script."""
    frame = Image.new("RGB", (width, height), BACKGROUND)
    y = int((height - kitten.height * 1.05 - wordmark.height) / 2)
    for layer in (kitten, wordmark):
        frame.paste(over_background(layer), ((width - layer.width) // 2, y))
        y += layer.height
    return frame


def images():
    kitten = svg("kitten.svg")
    wordmark = svg("wordmark.svg")
    for suffix, panel, cat_size, name_size in [
        ("", (1366, 768), (330, 308), (162, 34)),
        ("-large", (1920, 1080), (450, 420), (220, 46)),
    ]:
        cat = drawing(*cat_size, kitten)
        name = drawing(*name_size, wordmark)
        yield THEME / f"kitten{suffix}.png", cat
        yield THEME / f"wordmark{suffix}.png", name
        w, h = panel
        if not suffix:
            yield ROOT / "docs" / "boot-splash.png", preview(w, h, cat, name)
    yield THEME / "field.png", drawing(360, 48, field)
    yield THEME / "lock.png", drawing(20, 24, lock)
    yield THEME / "dot.png", drawing(8, 8, dot)


def flames_kitten(width=96, height=90):
    """The kitten as heat: one hex digit per pixel, "." outside it."""
    image = drawing(width, height, svg("kitten.svg", glow=False))
    lines = []
    for y in range(height):
        line = ""
        for x in range(width):
            r, g, b, a = image.getpixel((x, y))
            heat = ((42 * r + 50 * g + 8 * b) / 25500 - 0.05) / 0.9
            line += "." if a < 128 else f"{round(min(max(heat, 0), 1) * 15):x}"
        lines.append(f'    "{line}",\n')
    return (f"/* The Kilix fire kitten as heat, one hex digit a pixel. Made by art/render.py of\n"
            f" * https://github.com/itsmygithubacct/kilix-os from its art/kitten.svg. */\n"
            f"#define KIT_W {width}\n#define KIT_H {height}\n"
            f"static const char *const KITTEN[KIT_H] = {{\n{''.join(lines)}}};\n")


def exports():
    for path, image in images():
        image.info.clear()
        buf = BytesIO()
        image.save(buf, format="PNG", optimize=True)
        yield path, buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare exports without writing")
    parser.add_argument("--flames-kitten", action="store_true",
                        help="only print flames-kitten.h, which the screensaver in Kilix has a copy of")
    args = parser.parse_args()
    if args.flames_kitten:
        print(flames_kitten(), end="")
        return
    if not args.check:
        THEME.mkdir(parents=True, exist_ok=True)
    for path, data in exports():
        if args.check:
            if not path.is_file() or path.read_bytes() != data:
                raise SystemExit(f"Missing or outdated export {path.relative_to(ROOT)}")
        else:
            path.write_bytes(data)
    size = sum(f.stat().st_size for f in THEME.rglob("*") if f.is_file())
    if size >= 1_000_000:
        raise SystemExit("Theme exceeds the size budget")
    print(f"kilix-os theme uses {size:,} bytes")


if __name__ == "__main__":
    main()
