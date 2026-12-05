"""Draw the Atlas Photo & Video Studio icon and write every size the app uses.

Run from the project folder:  .venv\\Scripts\\python.exe tools\\make_icon.py

The mark: a dark rounded tile (the app's card style: #161616-ish gradient, black edge,
white inset highlight) holding the Atlas man (design/brand/atlas-man.png) carrying a
camera, with his gear-ringed globe as its lens. Sizes of 32 px and below show only the
camera (gold top plate and lens ring), since the man isn't readable that small. Also writes a document icon for .AtlasPhotoStudio project files.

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


# --- Atlas man carrying a camera ------------------------------------------------------------
# The brand artwork (design/brand/atlas-man.png, from the Atlas "Man Only2" logo) has the man
# holding a globe in a gear ring. Here the globe-in-gear becomes the lens of a camera: a
# black lens barrel and a camera body (gold top plate and viewfinder, black leatherette,
# shutter button) are drawn behind the artwork, so he carries the camera on his shoulders.
MAN = Path(__file__).resolve().parents[1] / 'design' / 'brand' / 'atlas-man.png'
GEAR_CENTRE, GEAR_RADIUS = (754, 483), 528         # in atlas-man.png pixels
_COMPOSITE = None


def rounded(S, box, radius):
    m = Image.new('L', S, 0); ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255); return m


def metal(mask, seed=3):
    """Polished gold over the mask's own height (bright edge, dark band, warm reflection) with
    a fine horizontal brush, to sit next to the rendered gold of the Atlas artwork."""
    box = mask.getbbox()
    if not box: return Image.new('RGB', mask.size)
    h = box[3] - box[1]
    band = gradient((1, max(2, h)), [(0, (255, 236, 160)), (.12, (240, 186, 60)), (.42, (150, 96, 12)), (.6, (205, 142, 28)),
                                     (.82, (250, 206, 96)), (1, (160, 104, 14))])
    import random
    rnd = random.Random(seed); w = mask.size[0]
    brush = Image.new('L', (max(1, w // 40), max(2, h)))
    brush.putdata([rnd.randint(-14, 14) + 128 for _ in range(brush.width * brush.height)])
    brush = brush.resize((w, h), Image.Resampling.BILINEAR)
    fill = band.resize((w, h))
    fill = ImageChops.add(fill, Image.merge('RGB', [brush] * 3), scale=1, offset=-128)
    out = Image.new('RGB', mask.size); out.paste(fill, (0, box[1])); return out


def paint_metal(canvas, mask, seed=3):
    paint(canvas, mask, metal(mask, seed))


def camera_body(canvas, cx, cy, r):
    """Camera body behind a lens of radius ``r`` centred at (cx, cy), drawn on ``canvas``."""
    S = canvas.size; edge = r * .028
    left, right = cx - r * 1.36, cx + r * 1.36; top, bottom = cy - r * .98, cy + r * .74
    plate = top + r * .34                                   # top plate / leatherette split
    hump = (cx - r * .5, top - r * .36, cx + r * .5, top + r * .06)
    # Shadow, black outline, then the parts.
    sh = rounded(S, (left + r * .03, top + r * .05, right + r * .03, bottom + r * .05), r * .2)
    paint(canvas, sh.filter(ImageFilter.GaussianBlur(r * .05)), (0, 0, 0))
    outline = rounded(S, (left - edge, top - edge, right + edge, bottom + edge), r * .2 + edge)
    hm = Image.new('L', S, 0)
    ImageDraw.Draw(hm).polygon([(hump[0] - r * .12 - edge, hump[3] + edge), (hump[0] + r * .1 - edge, hump[1] - edge),
                                (hump[2] - r * .1 + edge, hump[1] - edge), (hump[2] + r * .12 + edge, hump[3] + edge)], fill=255)
    paint(canvas, ImageChops.lighter(outline, hm), (0, 0, 0))
    # Viewfinder hump and top plate: gold.
    hm = Image.new('L', S, 0)
    ImageDraw.Draw(hm).polygon([(hump[0] - r * .12, hump[3] + edge), (hump[0] + r * .1, hump[1]), (hump[2] - r * .1, hump[1]), (hump[2] + r * .12, hump[3] + edge)], fill=255)
    paint_metal(canvas, hm, 1)
    plate_mask = ImageChops.multiply(rounded(S, (left, top, right, bottom), r * .2), rounded(S, (0, 0, S[0], plate), 0))
    paint_metal(canvas, plate_mask, 2)
    # Leatherette: near-black with a fine grain.
    body = ImageChops.multiply(rounded(S, (left, top, right, bottom), r * .2), rounded(S, (0, plate, S[0], S[1]), 0))
    import random
    rnd = random.Random(7); grain = Image.new('L', (S[0] // 6, S[1] // 6))
    grain.putdata([rnd.randint(18, 42) for _ in range(grain.width * grain.height)])
    grain = grain.resize(S, Image.Resampling.BICUBIC)
    paint(canvas, body, Image.merge('RGB', [grain, grain, grain]))
    seam = Image.new('L', S, 0); ImageDraw.Draw(seam).line((left, plate, right, plate), fill=255, width=max(2, round(edge)))
    paint(canvas, ImageChops.multiply(seam, rounded(S, (left, top, right, bottom), r * .2)), (0, 0, 0))
    # Shutter button and dial on the top plate (right), a small window on the left.
    bw = r * .26; bx = right - r * .48
    paint(canvas, rounded(S, (bx - bw / 2 - edge, top - r * .14 - edge, bx + bw / 2 + edge, top + r * .02), r * .05), (0, 0, 0))
    paint_metal(canvas, rounded(S, (bx - bw / 2, top - r * .14, bx + bw / 2, top + r * .02), r * .05), 4)
    wx = left + r * .3
    paint(canvas, rounded(S, (wx - r * .14, top + r * .1, wx + r * .14, top + r * .26), r * .03), (12, 12, 12))
    # Lens barrel behind the globe.
    barrel = Image.new('L', S, 0); rr = r * .9
    ImageDraw.Draw(barrel).ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=255)
    paint(canvas, barrel, (8, 8, 8))


def atlas_camera():
    """The Atlas man carrying the camera, as a large RGBA image cropped to its content."""
    global _COMPOSITE
    if _COMPOSITE is None:
        Image.MAX_IMAGE_PIXELS = None
        man = Image.open(MAN).convert('RGBA')
        ox, oy = 420, 520                                   # room for the body and viewfinder
        canvas = Image.new('RGBA', (man.width + 2 * ox, man.height + oy + 40), (0, 0, 0, 0))
        camera_body(canvas, GEAR_CENTRE[0] + ox, GEAR_CENTRE[1] + oy, GEAR_RADIUS)
        canvas.alpha_composite(man, (ox, oy))
        _COMPOSITE = canvas.crop(canvas.getbbox())
    return _COMPOSITE


def small_camera(im):
    """Simplified camera for 32 px and below: a solid gold camera with a dark lens."""
    S = im.size; c = S[0] / 2; w = S[0] * .7; h = S[0] * .46; top = c - h / 2 + S[0] * .06; r = h * .42
    left, right, bottom = c - w / 2, c + w / 2, top + h
    shape = rounded(S, (left, top, right, bottom), h * .2)
    hump = Image.new('L', S, 0)
    ImageDraw.Draw(hump).polygon([(c - w * .24, top + 1), (c - w * .15, top - h * .26), (c + w * .15, top - h * .26), (c + w * .24, top + 1)], fill=255)
    shape = ImageChops.lighter(shape, hump)
    paint(im, shape.filter(ImageFilter.MaxFilter(5)), (0, 0, 0))                 # dark outline
    paint_metal(im, shape, 6)
    cy = top + h * .55
    lens = Image.new('L', S, 0); ImageDraw.Draw(lens).ellipse((c - r, cy - r, c + r, cy + r), fill=255)
    paint(im, lens, (14, 14, 14))
    ring = Image.new('L', S, 0); rr = r * .62
    ImageDraw.Draw(ring).ellipse((c - rr, cy - rr, c + rr, cy + rr), outline=255, width=max(2, round(r * .2)))
    paint_metal(im, ring, 7)
    glint = Image.new('L', S, 0); g = r * .16; gx, gy = c - r * .32, cy - r * .32
    ImageDraw.Draw(glint).ellipse((gx - g, gy - g, gx + g, gy + g), fill=170)
    paint(im, glint, (255, 255, 255))


def draw(size):
    """The app icon at ``size`` px (drawn large, then downsampled)."""
    simple = size <= 32
    S = max(256, size * 8) if simple else 2048
    inset = S * (.035 if simple else .05); radius = S * (.2 if simple else .19); edge = max(2, S * (.018 if simple else .007))
    im = tile(S, inset, radius, edge)
    if simple:
        small_camera(im)
    else:
        art = atlas_camera(); room = S - 2 * inset - S * .1
        scale = min(room / art.width, room / art.height); art = art.resize((round(art.width * scale), round(art.height * scale)), Image.Resampling.LANCZOS)
        im.alpha_composite(art, (round((S - art.width) / 2), round((S - art.height) / 2 + S * .01)))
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
