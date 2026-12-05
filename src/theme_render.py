"""Render Atlas Design System v1.2 surfaces (atlas.css recipes) into images for ttk.

Tk cannot draw CSS borders, radii or box-shadows, but ttk can draw any element from
a nine-slice image. Each recipe here reproduces one CSS rule: rounded rectangle,
1px edge, inset bevel ring, vertical gradient fill and outer shadow/glow, rendered
with 4x supersampling for smooth corners. Images keep real alpha; the theme puts
a background fill element underneath so they blend over the parent colour.
"""
from dataclasses import dataclass, field
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter

SS = 4  # supersampling factor for anti-aliased edges


def rgba(colour, alpha=None):
    """'#rrggbb' or (r,g,b[,a]) -> (r,g,b,a); alpha is 0-1 and overrides."""
    if isinstance(colour, str):
        c = ImageColor.getrgb(colour)
    else:
        c = tuple(colour)
    c = (*c[:3], c[3] if len(c) > 3 else 255)
    return c if alpha is None else (*c[:3], round(alpha * 255))


def mix(colour, over, amount):
    """Opaque colour of ``over`` at ``amount`` opacity on ``colour`` (CSS overlay)."""
    a, b = rgba(colour), rgba(over)
    return '#%02x%02x%02x' % tuple(round(a[i] + (b[i] - a[i]) * amount) for i in range(3))


def _mask(size, box, radius):
    """Anti-aliased rounded-rectangle coverage mask (L) for float box (x0,y0,x1,y1)."""
    w, h = size
    big = Image.new('L', (w * SS, h * SS), 0)
    x0, y0, x1, y1 = box
    if x1 - x0 <= 0 or y1 - y0 <= 0:
        return Image.new('L', size, 0)
    r = max(0, min(radius, (x1 - x0) / 2, (y1 - y0) / 2))
    ImageDraw.Draw(big).rounded_rectangle((x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1), r * SS, fill=255)
    return big.resize(size, Image.Resampling.BOX)


def _paint(size, box, paint):
    """Solid RGBA colour or ('v', top, bottom) vertical gradient across ``box``."""
    w, h = size
    if isinstance(paint, tuple) and paint and paint[0] == 'v':
        # Pure Pillow (no NumPy) so the theme renders without loading heavy libraries.
        top, bottom = rgba(paint[1]), rgba(paint[2])
        y0, y1 = box[1], box[3]
        column = Image.new('RGBA', (1, h))
        column.putdata([tuple(round(top[c] + (bottom[c] - top[c]) * min(1, max(0, (y + .5 - y0) / max(1, y1 - y0))))
                              for c in range(4)) for y in range(h)])
        return column.resize((w, h), Image.Resampling.NEAREST)
    return Image.new('RGBA', size, rgba(paint))


def _put(out, size, box, radius, paint, coverage):
    layer = _paint(size, box, paint)
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'), coverage))
    out.alpha_composite(layer)


@dataclass
class Shadow:
    """CSS box-shadow: x, y offset, blur radius, spread, colour (with alpha)."""
    x: float = 0
    y: float = 0
    blur: float = 0
    spread: float = 0
    colour: tuple = (0, 0, 0, 0)


@dataclass
class Recipe:
    """One surface: radius, layers from the outside in, and outer shadows/rings.

    ``layers`` is a list of (inset, paint). Each layer covers its rounded rect minus
    the next layer's, so translucent fills and 1px edges composite like CSS borders.
    ``rings`` are (outer_expand, inner_expand, colour) outlines outside the box,
    used for the CSS focus outline (2px, offset 3px).
    """
    radius: float
    layers: list
    shadows: list = field(default_factory=list)
    rings: list = field(default_factory=list)
    opacity: float = 1.0
    insets: list = field(default_factory=list)   # CSS inset box-shadows, drawn inside the edge


def render(recipe, box_size, margins=(0, 0, 0, 0), scale=1.0, fade=True):
    """Render ``recipe`` as an RGBA image: a box of ``box_size`` inside ``margins``.

    Shadows are clipped to the margins and faded to zero at the image edge so a
    clipped shadow never ends in a hard line.
    """
    s = scale
    ml, mt, mr, mb = (round(m * s) for m in margins)
    bw, bh = (round(v * s) for v in box_size)
    size = (ml + bw + mr, mt + bh + mb)
    box = (ml, mt, ml + bw, mt + bh)
    radius = recipe.radius * s
    out = Image.new('RGBA', size, (0, 0, 0, 0))

    if recipe.shadows:
        glow = Image.new('RGBA', size, (0, 0, 0, 0))
        for sh in recipe.shadows:
            sp = sh.spread * s
            shifted = (box[0] + sh.x * s - sp, box[1] + sh.y * s - sp, box[2] + sh.x * s + sp, box[3] + sh.y * s + sp)
            cover = _mask(size, shifted, radius + sp)
            colour = rgba(sh.colour)
            layer = Image.new('RGBA', size, (*colour[:3], 0))
            layer.putalpha(cover.point(lambda a, k=colour[3]: a * k // 255))
            if sh.blur:
                layer = layer.filter(ImageFilter.GaussianBlur(sh.blur * s / 2))  # CSS blur radius = 2 sigma
            glow.alpha_composite(layer)
        if fade and any(margins):
            w, h = size

            def edge_ramp(length, start, end):
                """1 in the middle, falling to ~0 across ``start``/``end`` margin pixels."""
                values = []
                for i in range(length):
                    f = 1.0
                    if start and i < start:
                        f *= min(1, (i + 1) / max(1, start * .7))
                    if end and i >= length - end:
                        f *= min(1, (length - i) / max(1, end * .7))
                    values.append(round(f * 255))
                return values
            row = Image.new('L', (w, 1)); row.putdata(edge_ramp(w, ml, mr))
            col = Image.new('L', (1, h)); col.putdata(edge_ramp(h, mt, mb))
            ramp = ImageChops.multiply(row.resize(size), col.resize(size))
            glow.putalpha(ImageChops.multiply(glow.getchannel('A'), ramp))
        out.alpha_composite(glow)

    for outer, inner, colour in recipe.rings:
        o, i = outer * s, inner * s
        ring = ImageChops.subtract(_mask(size, (box[0] - o, box[1] - o, box[2] + o, box[3] + o), radius + o),
                                   _mask(size, (box[0] - i, box[1] - i, box[2] + i, box[3] + i), radius + i))
        _put(out, size, box, radius, colour, ring)

    layers = recipe.layers
    for n, (inset, paint) in enumerate(layers):
        ins = inset * s
        cover = _mask(size, (box[0] + ins, box[1] + ins, box[2] - ins, box[3] - ins), max(0, radius - ins))
        if n + 1 < len(layers):
            nxt = layers[n + 1][0] * s
            cover = ImageChops.subtract(cover, _mask(size, (box[0] + nxt, box[1] + nxt, box[2] - nxt, box[3] - nxt), max(0, radius - nxt)))
        _put(out, size, box, radius, paint, cover)

    if recipe.insets:
        # CSS inset shadow: the colour shows where the padding box is NOT covered by the
        # shifted, blurred copy of itself (e.g. inset 0 1px 2px white = a top highlight).
        ins = (layers[-1][0] if layers else 0) * s
        inner_box = (box[0] + ins, box[1] + ins, box[2] - ins, box[3] - ins)
        inner = _mask(size, inner_box, max(0, radius - ins))
        for sh in recipe.insets:
            sp = sh.spread * s
            shifted = (inner_box[0] + sh.x * s + sp, inner_box[1] + sh.y * s + sp, inner_box[2] + sh.x * s - sp, inner_box[3] + sh.y * s - sp)
            hole = _mask(size, shifted, max(0, radius - ins - sp))
            if sh.blur: hole = hole.filter(ImageFilter.GaussianBlur(sh.blur * s / 2))
            colour = rgba(sh.colour)
            cover = ImageChops.multiply(inner, ImageChops.invert(hole)).point(lambda a, k=colour[3]: a * k // 255)
            layer = Image.new('RGBA', size, (*colour[:3], 0)); layer.putalpha(cover)
            out.alpha_composite(layer)

    if recipe.opacity < 1:
        out.putalpha(out.getchannel('A').point(lambda a: round(a * recipe.opacity)))
    return out


def draw_mark(image, kind, colour, scale=1.0):
    """Overlay a check tick, radio dot or combobox chevron (anti-aliased)."""
    w, h = image.size
    big = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    c = rgba(colour)
    if kind == 'check':
        pts = [(w * .26, h * .52), (w * .43, h * .69), (w * .75, h * .33)]
        d.line([(x * SS, y * SS) for x, y in pts], fill=c, width=max(1, round(2.2 * scale * SS)), joint='curve')
    elif kind == 'dot':
        r = w * .2
        d.ellipse(((w / 2 - r) * SS, (h / 2 - r) * SS, (w / 2 + r) * SS, (h / 2 + r) * SS), fill=c)
    elif kind == 'chevron':
        cx, cy, a = w / 2, h / 2, min(w, h) * .22
        pts = [(cx - a, cy - a * .5), (cx, cy + a * .5), (cx + a, cy - a * .5)]
        d.line([(x * SS, y * SS) for x, y in pts], fill=c, width=max(1, round(1.7 * scale * SS)), joint='curve')
    image.alpha_composite(big.resize((w, h), Image.Resampling.BOX))
    return image


def glint(width, height=9, scale=1.0):
    """The .glint divider: 1px gold gradient line with a soft 10px gold glow."""
    w, h = max(2, int(width)), max(3, round(height * scale))
    stops = [(0, (245, 169, 0, 0)), (.25, (245, 169, 0, 255)), (.5, (255, 242, 184, 255)), (.75, (245, 169, 0, 255)), (1, (245, 169, 0, 0))]

    def colour_at(x):
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if x <= p1:
                t = (x - p0) / (p1 - p0)
                return tuple(round(c0[i] + (c1[i] - c0[i]) * t) for i in range(4))
        return stops[-1][1]
    line = Image.new('RGBA', (w, 1))
    line.putdata([colour_at(i / max(1, w - 1)) for i in range(w)])
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    out.paste(line, (0, h // 2))
    glow = out.filter(ImageFilter.GaussianBlur(5 * scale))
    glow.putalpha(glow.getchannel('A').point(lambda a: round(a * .25)))
    glow.alpha_composite(out)
    return glow
