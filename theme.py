"""Atlas Tools Design System v1.2 mapped onto Tk/ttk.

Token values come from Atlas_Tools_Design_System_v1.2/tokens.json and recipes from
atlas.css. Surfaces (cards, buttons, fields, tabs, tables) are rendered to images by
theme_render.py and used as ttk image elements, so they keep the reference radii,
edges, bevels, gradients and shadows. See WHATS_NEW_v6.1.md for remaining deviations.
"""
import tkinter as tk
from tkinter import ttk, font as tkfont
from PIL import Image, ImageTk
from theme_render import Recipe, Shadow, render, draw_mark, glint, rgba, mix

# Colours (tokens.json -> colors / frames.typeCard)
CANVAS = '#050505'        # main canvas
PREVIEW = '#030303'       # image preview wells
CARD = '#111111'          # primary container (Shop by Type card)
FIELD = '#0b0b0b'         # input background
BORDER = '#333333'        # primary container / field border
WARM_BORDER = '#3a3324'   # secondary panels only
GOLD = '#f5a900'
GOLD_HOVER = '#ffc33d'
GOLD_PRESSED = '#d08a00'
SELECT = '#4b3510'        # gold-tinted selection for lists and tables
TEXT = '#f4f4f4'
MUTED = '#b9b9b9'
SOFT = '#8f8f8f'
ERROR = '#ffb0a8'
DISABLED = '#5c5c5c'

# Old names still imported by other modules.
BG = CANVAS
PANEL = CARD
INK = TEXT

BODY_FAMILY = 'Arial'     # Helvetica/Arial stack; Helvetica is not on Windows
_display_family = None


def display_family(root=None):
    """Bebas Neue when it is installed locally, otherwise bold Arial."""
    global _display_family
    if _display_family is None:
        try:
            families = set(tkfont.families(root))
        except tk.TclError:
            families = set()
        _display_family = next((f for f in ('Bebas Neue', 'Bebas Neue Regular', 'BebasNeue') if f in families), '')
    return _display_family


def display_font(size, root=None):
    family = display_family(root)
    return (family, size) if family else (BODY_FAMILY, max(8, round(size * .72)), 'bold')


def body_font(size=10, weight='normal'):
    return (BODY_FAMILY, size, weight) if weight != 'normal' else (BODY_FAMILY, size)


# --- Surface recipes (atlas.css / tokens.json frames) --------------------------------
CARD_MARGINS = (8, 3, 8, 12)   # room around each card for its drop shadow (left, top, right, bottom)
_scale = 1.0


def card_padding(inner=10, inner_y=None):
    """Padding for a card-styled LabelFrame/Frame: shadow margin + 1px edge + bevel + inner space.

    ttk does not take an image element's padding into account for a labelframe's
    interior, so callers pass this as the widget's ``padding``.
    """
    iy = inner if inner_y is None else inner_y
    l, t, r, b = CARD_MARGINS
    return tuple(round((m + 2 + i) * _scale) for m, i in ((l, inner), (t, iy), (r, inner), (b, iy)))

FIELD_BASE = '#101010'
_W = '#ffffff'


def _brighten(colour, k):
    r, g, b, _ = rgba(colour)
    return '#%02x%02x%02x' % tuple(min(255, round(v * k)) for v in (r, g, b))


def _recipes():
    card_ring = mix(CARD, _W, .035)                       # inset 0 0 0 1px rgba(255,255,255,.035)
    field_top, field_bottom = mix(FIELD_BASE, _W, .035), mix(FIELD_BASE, _W, .008)
    field_ring = ('v', mix(field_top, _W, .025), mix(field_bottom, _W, .025))
    card_shadow = Shadow(0, 18, 34, 0, rgba('#000000', .36))
    focus_ring = [(4, 2, GOLD)]                           # 2px outline (offset 2px; CSS uses 3px)
    primary = lambda top, bottom, glow, **kw: Recipe(8, [(0, GOLD), (1, ('v', top, bottom))],
                                                   [Shadow(0, 0, 24, 0, rgba(GOLD, glow))], **kw)
    secondary = lambda fill, **kw: Recipe(8, [(0, GOLD), (1, fill)], **kw)
    field = lambda edge, **kw: Recipe(8, [(0, edge), (1, field_ring), (2, ('v', field_top, field_bottom))], **kw)
    return {
        'card': Recipe(10, [(0, BORDER), (1, card_ring), (2, CARD)], [card_shadow]),
        'table': Recipe(10, [(0, WARM_BORDER), (1, CARD)]),
        'primary': primary('#ffc33d', GOLD, .16),
        'primary_hover': primary(_brighten('#ffc33d', 1.04), _brighten(GOLD, 1.04), .26),
        'primary_pressed': primary(GOLD, GOLD_PRESSED, .16),
        'primary_focus': primary('#ffc33d', GOLD, .16, rings=focus_ring),
        'primary_focus_hover': primary(_brighten('#ffc33d', 1.04), _brighten(GOLD, 1.04), .26, rings=focus_ring),
        'primary_disabled': primary('#ffc33d', GOLD, 0, opacity=.55),
        'secondary': secondary(rgba('#000000', .36)),
        'secondary_hover': secondary(rgba('#f5b500', .10)),
        'secondary_pressed': secondary(rgba('#f5b500', .18)),
        'secondary_focus': secondary(rgba('#000000', .36), rings=focus_ring),
        'secondary_focus_hover': secondary(rgba('#f5b500', .10), rings=focus_ring),
        'secondary_disabled': secondary(rgba('#000000', .36), opacity=.55),
        'field': field(BORDER, shadows=[Shadow(0, 14, 26, 0, rgba('#000000', .18))]),
        'field_focus': field(GOLD, shadows=[Shadow(0, 0, 22, 0, rgba(GOLD, .08))], rings=[(1, 0, rgba(GOLD, .18))]),
        'field_disabled': field(BORDER, opacity=.55),
        'tab': Recipe(8, [(0, (0, 0, 0, 0))]),
        'tab_hover': Recipe(8, [(0, rgba(GOLD, .06))]),
        'tab_selected': Recipe(8, [(0, '#59431a'), (1, '#211a0d')]),   # app sidebar aria-current
        'box': Recipe(4, [(0, '#4a4a4a'), (1, FIELD_BASE)]),
        'box_hover': Recipe(4, [(0, GOLD), (1, FIELD_BASE)]),
        'box_on': Recipe(4, [(0, GOLD), (1, ('v', '#ffc33d', GOLD))]),
        'round': Recipe(8, [(0, '#4a4a4a'), (1, FIELD_BASE)]),
        'round_hover': Recipe(8, [(0, GOLD), (1, FIELD_BASE)]),
        'round_on': Recipe(8, [(0, GOLD), (1, FIELD_BASE)]),
        'trough': Recipe(3, [(0, BORDER), (1, FIELD_BASE)]),
        'thumb': Recipe(8, [(0, '#ffd564'), (1, ('v', '#ffc33d', GOLD_PRESSED))]),
        'thumb_hover': Recipe(8, [(0, '#fff2b8'), (1, ('v', '#ffd564', GOLD))]),
    }


class _Images:
    """Renders recipes once per Tk root and keeps the PhotoImages alive."""
    def __init__(self, root):
        self.root = root
        try:
            self.scale = max(1.0, float(root.winfo_fpixels('1i')) / 96)
        except tk.TclError:
            self.scale = 1.0
        self.recipes = _recipes()
        self.keep = []

    def px(self, v):
        return round(v * self.scale)

    def photo(self, image):
        ph = ImageTk.PhotoImage(image, master=self.root)
        self.keep.append(ph)
        return ph

    def surface(self, name, box, margins=(0, 0, 0, 0), mark=None, mark_colour=None):
        im = render(self.recipes[name], box, margins, self.scale)
        if mark:
            draw_mark(im, mark, mark_colour, self.scale)
        return self.photo(im)

    def solid(self, colour):
        return self.photo(Image.new('RGBA', (4, 4), rgba(colour)))


def _nine(images, margins, corner):
    """(left, top, right, bottom) slice borders: margin + corner on each side."""
    return tuple(images.px(m + corner) for m in margins)


def _states(style, name, images, default, states, border, padding, size, sticky='nsew'):
    style.element_create(name, 'image', default, *states, border=border, padding=padding,
                         width=size[0], height=size[1], sticky=sticky)


def _on(fill, children):
    """Wrap a layout in a parent-colour fill so the surface images blend over it."""
    return [('Atlas.fill.' + fill, {'sticky': 'nswe', 'children': children})]


def apply_theme(root):
    """Configure every ttk style used by the app. Call once on the Tk root.

    Containers, buttons, fields, tabs, tables, checkboxes and sliders are drawn
    from images rendered from the atlas.css recipes (theme_render.py), so they get
    the real radii, 1px edges, inset bevels, gradients, shadows and gold glows.
    """
    style = ttk.Style(root)
    style.theme_use('clam')
    root.configure(bg=CANVAS)
    root.option_add('*TCombobox*Listbox.background', FIELD_BASE)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', SELECT)
    root.option_add('*TCombobox*Listbox.selectForeground', TEXT)
    global _scale
    images = _Images(root)
    _scale = images.scale
    root._atlas_theme_images = images                      # keep PhotoImages alive
    px = images.px

    style.configure('.', background=CARD, foreground=TEXT, fieldbackground=FIELD_BASE, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER, troughcolor=CARD, focuscolor=GOLD,
                    selectbackground=SELECT, selectforeground=TEXT, insertcolor=TEXT, font=body_font(10))
    style.map('.', foreground=[('disabled', DISABLED)])

    # Parent-colour fills that every surface sits on.
    for key, colour in (('canvas', CANVAS), ('card', CARD)):
        style.element_create('Atlas.fill.' + key, 'image', images.solid(colour), sticky='nsew')

    # --- Primary container: the Shop by Type card ----------------------------------
    card_m = CARD_MARGINS
    big = 140                                               # large enough for an even 34px blur
    _states(style, 'Atlas.Card.border', images, images.surface('card', (big, big), card_m), [],
            _nine(images, card_m, 14), tuple(px(m + 2) for m in card_m), (px(60), px(60)))
    style.configure('TFrame', background=CARD)
    style.configure('Canvas.TFrame', background=CANVAS)
    style.layout('Card.TFrame', _on('canvas', [('Atlas.Card.border', {'sticky': 'nswe'})]))
    for name, fill, colour in (('Step.TLabelframe', 'canvas', CANVAS), ('TLabelframe', 'card', CARD)):
        style.layout(name, _on(fill, [('Atlas.Card.border', {'sticky': 'nswe'})]))
        style.configure(name, background=colour, borderwidth=0, labeloutside=True,
                        labelmargins=(px(card_m[0] + 2), 0, 0, 0))
        style.configure(name + '.Label', background=colour, foreground=GOLD, font=display_font(16, root))

    # --- Text --------------------------------------------------------------------
    style.configure('TLabel', background=CARD, foreground=TEXT)
    style.configure('Muted.TLabel', foreground=MUTED)
    style.configure('Soft.TLabel', foreground=SOFT)
    style.configure('Error.TLabel', foreground=ERROR)
    style.configure('Gold.TLabel', foreground=GOLD)
    style.configure('Heading.TLabel', foreground=GOLD, font=display_font(26, root))
    style.configure('Section.TLabel', foreground=GOLD, font=display_font(20, root))
    style.configure('Brand.TLabel', background=CANVAS, foreground=GOLD, font=display_font(24, root))
    style.configure('Product.TLabel', background=CANVAS, foreground=TEXT, font=display_font(19, root))
    style.configure('Canvas.TLabel', background=CANVAS, foreground=MUTED)
    style.configure('CanvasGold.TLabel', background=CANVAS, foreground=GOLD)
    style.configure('Status.TLabel', background=CANVAS, foreground=MUTED)

    # --- Buttons: .btn (primary, metallic gold) and .btn.secondary (gold outline) ----
    btn_m = (4, 4, 4, 4)
    btn_box = (64, 30)
    btn_border = (px(4 + 10), px(4 + 14), px(4 + 10), px(4 + 15))
    btn_pad = tuple(px(m + 1) for m in btn_m)
    for kind in ('primary', 'secondary'):
        img = lambda suffix='': images.surface(kind + suffix, btn_box, btn_m)
        _states(style, 'Atlas.%s.button' % kind, images, img(),
                [('disabled', img('_disabled')), ('pressed', img('_pressed')), ('focus', 'active', img('_focus_hover')),
                 ('focus', img('_focus')), ('active', img('_hover'))],
                btn_border, btn_pad, (px(40), px(38)))
    button_children = lambda kind: [('Atlas.%s.button' % kind, {'sticky': 'nswe', 'children': [
        ('Button.padding', {'sticky': 'nswe', 'children': [('Button.label', {'sticky': 'nswe'})]})]})]
    style.layout('TButton', _on('card', button_children('secondary')))
    style.layout('Canvas.TButton', _on('canvas', button_children('secondary')))
    style.layout('Gold.TButton', _on('card', button_children('primary')))
    style.configure('TButton', foreground=TEXT, padding=(px(10), px(4)), anchor='center', font=body_font(10, 'bold'))
    style.map('TButton', foreground=[('disabled', SOFT)])
    style.configure('Gold.TButton', foreground=CANVAS, font=body_font(10, 'bold'))
    style.map('Gold.TButton', foreground=[('disabled', '#3a2a00'), ('active', CANVAS)])
    # Glyph-only buttons (↺) need a symbol font; Arial lacks some arrows.
    style.configure('Icon.TButton', padding=(px(2), px(2)), font=('Segoe UI Symbol', 10))

    # --- Fields: 8px radius, #333 edge, gradient fill, gold focus with glow --------
    fld_m = (3, 3, 3, 3)
    fld_box = (60, 26)
    field_states = [('disabled', images.surface('field_disabled', fld_box, fld_m)),
                    ('focus', images.surface('field_focus', fld_box, fld_m))]
    _states(style, 'Atlas.field', images, images.surface('field', fld_box, fld_m), field_states,
            (px(3 + 10), px(3 + 12), px(3 + 10), px(3 + 13)), tuple(px(m + 1) for m in fld_m), (px(30), px(32)))
    chevron = lambda colour: images.photo(draw_mark(Image.new('RGBA', (px(20), px(14)), (0, 0, 0, 0)), 'chevron', colour, images.scale))
    style.element_create('Atlas.downarrow', 'image', chevron(GOLD), ('disabled', chevron(SOFT)), sticky='')
    style.layout('TEntry', _on('card', [('Atlas.field', {'sticky': 'nswe', 'children': [
        ('Entry.padding', {'sticky': 'nswe', 'children': [('Entry.textarea', {'sticky': 'nswe'})]})]})]))
    style.layout('TCombobox', _on('card', [('Atlas.field', {'sticky': 'nswe', 'children': [
        ('Atlas.downarrow', {'side': 'right', 'sticky': ''}),
        ('Combobox.padding', {'sticky': 'nswe', 'children': [('Combobox.textarea', {'sticky': 'nswe'})]})]})]))
    for name in ('TEntry', 'TCombobox'):
        style.configure(name, foreground=TEXT, insertcolor=TEXT, padding=(px(5), px(2)),
                        selectbackground=SELECT, selectforeground=TEXT)
        style.map(name, foreground=[('disabled', DISABLED)], selectbackground=[('readonly', SELECT)],
                  selectforeground=[('readonly', TEXT)])

    # --- Checkbox and radio ---------------------------------------------------------
    for kind, off, hover, on, mark, mark_colour in (('check', 'box', 'box_hover', 'box_on', 'check', CANVAS),
                                                     ('radio', 'round', 'round_hover', 'round_on', 'dot', GOLD)):
        im = lambda name, m=None: images.surface(name, (16, 16), (0, 0, 7, 0), m, mark_colour)
        on_img = im(on, mark)
        style.element_create('Atlas.%s.indicator' % kind, 'image', im(off),
                             ('selected', on_img), ('active', im(hover)), sticky='')
    for name, kind in (('TCheckbutton', 'check'), ('TRadiobutton', 'radio')):
        cls = name[1:]
        style.layout(name, _on('card', [(cls + '.padding', {'sticky': 'nswe', 'children': [
            ('Atlas.%s.indicator' % kind, {'side': 'left', 'sticky': ''}),
            (cls + '.focus', {'side': 'left', 'sticky': 'w', 'children': [(cls + '.label', {'sticky': 'nswe'})]})]})]))
        style.configure(name, foreground=TEXT, padding=(px(2), px(3)), focuscolor=CARD)
        style.map(name, foreground=[('disabled', DISABLED), ('active', GOLD)])

    # --- Navigation tabs: app sidebar active state (#211a0d fill, #59431a edge, gold) --
    tab_m = (0, 0, 4, 0)
    tab_box = (40, 30)
    _states(style, 'Atlas.tab', images, images.surface('tab', tab_box, tab_m),
            [('selected', images.surface('tab_selected', tab_box, tab_m)), ('active', images.surface('tab_hover', tab_box, tab_m))],
            (px(10), px(14), px(14), px(15)), (px(1), px(1), px(5), px(1)), (px(24), px(30)))
    tab_layout = [('Atlas.tab', {'sticky': 'nswe', 'children': [
        ('Notebook.padding', {'sticky': 'nswe', 'children': [('Notebook.label', {'sticky': 'nswe'})]})]})]
    for prefix, fill, colour in (('', 'canvas', CANVAS), ('Card.', 'card', CARD)):
        style.configure(prefix + 'TNotebook', background=colour, bordercolor=colour, lightcolor=colour, darkcolor=colour,
                        borderwidth=0, tabmargins=(0, 0, 0, px(8)))
        style.layout(prefix + 'TNotebook.Tab', _on(fill, tab_layout))
        style.configure(prefix + 'TNotebook.Tab', foreground=MUTED, padding=(px(14), px(6)), font=body_font(10, 'bold'))
        style.map(prefix + 'TNotebook.Tab', foreground=[('selected', GOLD), ('active', TEXT)], expand=[('selected', (0, 0, 0, 0))])

    # --- Tables: .table-wrap (radius 10, #3a3324) with a gold header --------------
    _states(style, 'Atlas.table', images, images.surface('table', (60, 60)), [],
            (px(12),) * 4, (px(4),) * 4, (px(30), px(30)))
    style.layout('Treeview', _on('card', [('Atlas.table', {'sticky': 'nswe', 'children': [
        ('Treeview.padding', {'sticky': 'nswe', 'children': [('Treeview.treearea', {'sticky': 'nswe'})]})]})]))
    style.configure('Treeview', background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=px(28))
    style.map('Treeview', background=[('selected', SELECT)], foreground=[('selected', TEXT)])
    style.configure('Treeview.Heading', background=GOLD, foreground=CANVAS, bordercolor=GOLD, lightcolor=GOLD,
                    darkcolor=GOLD, relief='flat', padding=(px(8), px(5)), font=body_font(10, 'bold'))
    style.map('Treeview.Heading', background=[('active', GOLD_HOVER)])

    # --- Sliders: rounded field trough, metallic gold thumb -------------------------
    trough = images.surface('trough', (40, 6), (0, 5, 0, 5))
    style.element_create('Atlas.Scale.trough', 'image', trough, border=(px(4), px(7), px(4), px(8)), sticky='ew')
    style.element_create('Atlas.Scale.slider', 'image', images.surface('thumb', (16, 16)),
                         ('active', images.surface('thumb_hover', (16, 16))), sticky='')
    style.layout('Horizontal.TScale', _on('card', [('Atlas.Scale.trough', {'sticky': 'nswe', 'children': [
        ('Atlas.Scale.slider', {'side': 'left', 'sticky': ''})]})]))

    style.configure('TScrollbar', background='#262626', troughcolor=CARD, bordercolor=CARD, arrowcolor=SOFT,
                    lightcolor='#262626', darkcolor='#262626', gripcount=0)
    style.map('TScrollbar', background=[('active', '#3a3324')], arrowcolor=[('active', GOLD)])
    style.configure('TPanedwindow', background=CANVAS)
    style.configure('Sash', sashthickness=px(10), gripcount=0, background=CANVAS)
    style.configure('TSeparator', background=BORDER)
    style.configure('TProgressbar', background=GOLD, troughcolor=FIELD_BASE, bordercolor=BORDER)
    return style


def make_glint(parent, height=9):
    """The .glint section divider (gold gradient line with glow) as a resizing canvas."""
    canvas = tk.Canvas(parent, height=height, bg=CANVAS, highlightthickness=0, borderwidth=0)

    def redraw(event):
        canvas._img = ImageTk.PhotoImage(glint(event.width, height), master=canvas)
        canvas.delete('all')
        canvas.create_image(0, 0, anchor='nw', image=canvas._img)
    canvas.bind('<Configure>', redraw)
    return canvas


def style_listbox(widget):
    widget.configure(bg=FIELD_BASE, fg=TEXT, selectbackground=SELECT, selectforeground=TEXT, highlightthickness=1,
                     highlightbackground=BORDER, highlightcolor=GOLD, relief='flat', borderwidth=0, font=body_font(10))
    return widget


def style_canvas(widget, bg=PREVIEW):
    widget.configure(bg=bg, highlightthickness=1, highlightbackground=BORDER, highlightcolor=BORDER)
    return widget


def style_toplevel(window):
    """Dialogs are one card: the whole window uses the card colour."""
    window.configure(bg=CARD)
    return window
