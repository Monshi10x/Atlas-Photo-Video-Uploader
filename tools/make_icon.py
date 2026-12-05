"""Draw the Atlas Photo & Video Studio icon and write every size the app uses.

Run from the project folder:  .venv\\Scripts\\python.exe tools\\make_icon.py

The mark: a dark rounded tile (the app's card style: #161616-ish gradient, black edge,
white inset highlight) holding a gold 360° rotation arrow around a camera lens with an
aperture. Sizes of 32 px and below use a simplified drawing (thicker arrow, solid lens)
so they stay readable. Also writes a document icon for .AtlasPhotoStudio project files.

Outputs (src/assets/):
  app.ico            16–256 px, window / taskbar / exe icon
  project.ico        16–256 px, icon for .AtlasPhotoStudio files
  app-<n>.png        16, 24, 32, 48, 64, 128, 256, 512, 1024 px (Tk iconphoto, header, docs)
"""
import math
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / 'src' / 'assets'
GOLD_TOP, GOLD_MID, GOLD_BOTTOM = (255, 205, 80), (245, 169, 0), (196, 128, 0)
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]


def gradient(size, stops):
    """Vertical gradient through ``stops`` [(pos 0–1, rgb)]."""
    w, h = size; col = Image.new('RGB', (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                k = (t - p0) / max(1e-9, p1 - p0)
                col.putpixel((0, y), tuple(round(a + (b - a) * k) for a, b in zip(c0, c1))); break
    return col.resize((w, h))


def gold(size):
    return gradient(size, [(0, GOLD_TOP), (.45, GOLD_MID), (1, GOLD_BOTTOM)])


def paint(base, mask, fill):
    """Composite ``fill`` (image or colour) onto ``base`` through ``mask``."""
    if not isinstance(fill, Image.Image): fill = Image.new('RGB', base.size, fill)
    layer = fill.convert('RGBA'); layer.putalpha(mask); base.alpha_composite(layer)


def tile(S, inset, radius, edge):
    """The card tile: shadow, black edge, dark gradient, top inset highlight."""
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    box = (inset, inset, S - inset, S - inset)
    shadow = Image.new('L', (S, S), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((box[0] + S * .012, box[1] + S * .022, box[2] + S * .012, box[3] + S * .022), radius, fill=150)
    paint(im, shadow.filter(ImageFilter.GaussianBlur(S * .014)), (0, 0, 0))
    outer = Image.new('L', (S, S), 0); ImageDraw.Draw(outer).rounded_rectangle(box, radius, fill=255)
    paint(im, outer, (0, 0, 0))
    inner_box = tuple(v + (edge if i < 2 else -edge) for i, v in enumerate(box))
    inner = Image.new('L', (S, S), 0); ImageDraw.Draw(inner).rounded_rectangle(inner_box, radius - edge, fill=255)
    paint(im, inner, gradient((S, S), [(0, (46, 46, 46)), (.5, (26, 26, 26)), (1, (12, 12, 12))]))
    # Inset highlight: a thin light band just inside the top edge, fading towards the sides.
    hl = Image.new('L', (S, S), 0)
    ImageDraw.Draw(hl).rounded_rectangle(inner_box, radius - edge, outline=255, width=max(1, round(edge * .9)))
    fade = gradient((S, S), [(0, (150, 150, 150)), (.12, (60, 60, 60)), (.3, (0, 0, 0)), (1, (0, 0, 0))]).convert('L')
    paint(im, ImageChops.multiply(hl, fade), (255, 255, 255))
    return im


def arrow(im, c, r, width, start, end, head):
    """Clockwise arc from ``start`` to ``end`` degrees (PIL angles) with an arrowhead at ``end``."""
    S = im.width; mask = Image.new('L', (S, S), 0); d = ImageDraw.Draw(mask)
    d.arc((c - r - width / 2, c - r - width / 2, c + r + width / 2, c + r + width / 2), start, end, fill=255, width=round(width))
    # Round cap at the tail.
    a = math.radians(start); tx, ty = c + r * math.cos(a), c + r * math.sin(a)
    d.ellipse((tx - width / 2, ty - width / 2, tx + width / 2, ty + width / 2), fill=255)
    a = math.radians(end); px, py = c + r * math.cos(a), c + r * math.sin(a)
    tangent = (-math.sin(a), math.cos(a)); normal = (math.cos(a), math.sin(a))
    back = head * .15
    base = (px - tangent[0] * back, py - tangent[1] * back)
    tip = (px + tangent[0] * head, py + tangent[1] * head)
    d.polygon([tip, (base[0] + normal[0] * head * .85, base[1] + normal[1] * head * .85),
               (base[0] - normal[0] * head * .85, base[1] - normal[1] * head * .85)], fill=255)
    paint(im, mask, gold(im.size))


def lens(im, c, r, simple):
    S = im.width; d = ImageDraw.Draw(mask := Image.new('L', (S, S), 0))
    if simple:
        d.ellipse((c - r, c - r, c + r, c + r), fill=255)
        paint(im, mask, gold(im.size))
        hole = Image.new('L', (S, S), 0); rr = r * .42
        ImageDraw.Draw(hole).ellipse((c - rr, c - rr, c + rr, c + rr), fill=255)
        paint(im, hole, (20, 20, 20)); return
    ring = r * .19
    d.ellipse((c - r, c - r, c + r, c + r), fill=255)
    d.ellipse((c - r + ring, c - r + ring, c + r - ring, c + r - ring), fill=0)
    # Aperture: a hexagon whose sides run on to the ring, like closed iris blades.
    inner = r - ring; hexr = inner * .42; blade = max(2, round(r * .075))
    pts = [(c + hexr * math.cos(math.radians(30 + 60 * k)), c + hexr * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
    for k in range(6):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 6]
        dx, dy = x1 - x0, y1 - y0; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
        # Extend the side until it meets the ring.
        b = 2 * ((x0 - c) * dx + (y0 - c) * dy); cc = (x0 - c) ** 2 + (y0 - c) ** 2 - inner ** 2
        t = (-b + math.sqrt(b * b - 4 * cc)) / 2
        d.line((x0, y0, x0 + dx * t, y0 + dy * t), fill=255, width=blade)
    paint(im, mask, gold(im.size))
    glint = Image.new('L', (S, S), 0); g = r * .16; gx, gy = c - inner * .48, c - inner * .48
    ImageDraw.Draw(glint).ellipse((gx - g, gy - g, gx + g, gy + g), fill=120)
    paint(im, glint.filter(ImageFilter.GaussianBlur(g * .35)), (255, 255, 255))


def draw(size):
    """The app icon at ``size`` px (drawn 4× larger, then downsampled)."""
    simple = size <= 32
    S = max(256, size * 4) if simple else 2048
    inset = S * (.035 if simple else .06); radius = S * (.2 if simple else .19); edge = max(2, S * (.018 if simple else .007))
    im = tile(S, inset, radius, edge); c = S / 2
    if simple:
        arrow(im, c, S * .29, S * .1, -62, 222, S * .13)
        lens(im, c, S * .14, True)
    else:
        arrow(im, c, S * .315, S * .062, -64, 226, S * .085)
        lens(im, c, S * .2, False)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def document(size):
    """Project-file icon: a dark page with a gold folded corner and the mark."""
    S = max(256, size * 4) if size <= 32 else 2048
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    left, top, right, bottom = S * .14, S * .04, S * .86, S * .96; fold = S * .2
    page = [(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)]
    shadow = Image.new('L', (S, S), 0); ImageDraw.Draw(shadow).polygon([(x + S * .015, y + S * .02) for x, y in page], fill=150)
    paint(im, shadow.filter(ImageFilter.GaussianBlur(S * .012)), (0, 0, 0))
    m = Image.new('L', (S, S), 0); ImageDraw.Draw(m).polygon(page, fill=255); paint(im, m, (0, 0, 0))
    e = max(2, S * .012)
    m = Image.new('L', (S, S), 0)
    ImageDraw.Draw(m).polygon([(left + e, top + e), (right - fold - e * .4, top + e), (right - e, top + fold + e * .4), (right - e, bottom - e), (left + e, bottom - e)], fill=255)
    paint(im, m, gradient((S, S), [(0, (44, 44, 44)), (1, (14, 14, 14))]))
    m = Image.new('L', (S, S), 0); ImageDraw.Draw(m).polygon([(right - fold, top), (right - fold, top + fold), (right, top + fold)], fill=255)
    paint(im, m, gold((S, S)))
    mark = draw(round(S * .62)); im.alpha_composite(mark, (round(S / 2 - mark.width / 2), round(S * .58 - mark.height / 2)))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def write_ico(path, render):
    images = [render(s) for s in ICO_SIZES]
    images[-1].save(path, format='ICO', sizes=[(s, s) for s in ICO_SIZES], append_images=images[:-1])


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for s in (16, 24, 32, 48, 64, 128, 256, 512, 1024): draw(s).save(OUT / f'app-{s}.png', optimize=True)
    write_ico(OUT / 'app.ico', draw)
    write_ico(OUT / 'project.ico', document)
    print('Wrote icons to', OUT)
