"""Atlas Tools Design System v1.2 mapped onto Tk/ttk.

Token values come from Atlas_Tools_Design_System_v1.2/tokens.json. Tk cannot draw
rounded corners, layered shadows, gradients or hover lift, so those are replaced
by flat equivalents (see WHATS_NEW_v6.1.md for the documented deviations).
"""
import tkinter as tk
from tkinter import ttk, font as tkfont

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


def apply_theme(root):
    """Configure every ttk style used by the app. Call once on the Tk root."""
    style = ttk.Style(root)
    style.theme_use('clam')
    root.configure(bg=CANVAS)
    root.option_add('*TCombobox*Listbox.background', FIELD)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', SELECT)
    root.option_add('*TCombobox*Listbox.selectForeground', TEXT)

    style.configure('.', background=CARD, foreground=TEXT, fieldbackground=FIELD, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER, troughcolor=CARD, focuscolor=GOLD,
                    selectbackground=SELECT, selectforeground=TEXT, insertcolor=TEXT, font=body_font(10))
    style.map('.', foreground=[('disabled', DISABLED)])

    # Widgets default to the card colour because almost everything sits inside a
    # step panel. Outer work areas use the Canvas.* styles to show the black canvas.
    style.configure('TFrame', background=CARD)
    style.configure('Canvas.TFrame', background=CANVAS)
    # Primary container: solid #111111, 1px #333333 edge (Shop by Type card).
    style.configure('Card.TFrame', background=CARD, bordercolor=BORDER, borderwidth=1, relief='solid')
    for name in ('TLabelframe', 'Step.TLabelframe'):
        style.configure(name, background=CARD, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, borderwidth=1, relief='solid')
        style.configure(name + '.Label', background=CARD, foreground=GOLD, font=display_font(16, root))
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
    style.configure('Status.TLabel', background=CANVAS, foreground=MUTED)

    # Secondary button: outline on dark. Gold edge on hover/focus.
    style.configure('TButton', background=CARD, foreground=TEXT, bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD,
                    padding=(10, 5), borderwidth=1, relief='solid', focusthickness=1, focuscolor=GOLD, font=body_font(10, 'bold'))
    style.map('TButton',
              background=[('disabled', CARD), ('pressed', '#1b1b1b'), ('active', '#191919')],
              foreground=[('disabled', DISABLED), ('active', GOLD)],
              bordercolor=[('disabled', '#222222'), ('focus', GOLD), ('active', GOLD)],
              lightcolor=[('active', '#191919')], darkcolor=[('active', '#191919')])

    # Glyph-only buttons (↺) need a symbol font; Arial lacks some arrows.
    style.configure('Icon.TButton', padding=(4, 3), font=('Segoe UI Symbol', 10))

    # Primary button: one per workflow. Solid gold stands in for the metallic gradient.
    style.configure('Gold.TButton', background=GOLD, foreground=CANVAS, bordercolor=GOLD_HOVER, lightcolor=GOLD, darkcolor=GOLD,
                    font=body_font(10, 'bold'))
    style.map('Gold.TButton',
              background=[('disabled', '#3a3324'), ('pressed', GOLD_PRESSED), ('active', GOLD_HOVER)],
              foreground=[('disabled', SOFT), ('active', CANVAS)],
              bordercolor=[('focus', '#fff2b8'), ('active', '#fff2b8')],
              lightcolor=[('active', GOLD_HOVER)], darkcolor=[('active', GOLD_HOVER)])

    # Fields: near-black, #333 edge, gold edge on focus.
    for name in ('TEntry', 'TCombobox', 'TSpinbox'):
        style.configure(name, fieldbackground=FIELD, foreground=TEXT, bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD,
                        insertcolor=TEXT, padding=(6, 3), arrowcolor=GOLD)
        style.map(name, bordercolor=[('focus', GOLD)], lightcolor=[('focus', GOLD)],
                  fieldbackground=[('readonly', FIELD), ('disabled', CARD)], foreground=[('readonly', TEXT), ('disabled', DISABLED)],
                  selectbackground=[('readonly', SELECT)], selectforeground=[('readonly', TEXT)])

    for name in ('TCheckbutton', 'TRadiobutton'):
        style.configure(name, background=CARD, foreground=TEXT, indicatorbackground=FIELD, indicatorforeground=GOLD,
                        upperbordercolor=BORDER, lowerbordercolor=BORDER, focuscolor=GOLD)
        style.map(name, background=[('active', CARD)], foreground=[('active', GOLD)],
                  indicatorbackground=[('selected', GOLD), ('active', '#191919')])

    # Navigation: gold marks the active tab.
    style.configure('TNotebook', background=CANVAS, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure('TNotebook.Tab', background=CARD, foreground=MUTED, bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD,
                    padding=(16, 6), font=body_font(10, 'bold'))
    style.map('TNotebook.Tab', background=[('selected', GOLD), ('active', '#191919')],
              foreground=[('selected', CANVAS), ('active', GOLD)], bordercolor=[('selected', GOLD)],
              lightcolor=[('selected', GOLD)], darkcolor=[('selected', GOLD)])

    # Tables: gold header, dark rows.
    style.configure('Treeview', background=CARD, fieldbackground=CARD, foreground=TEXT, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER, rowheight=28)
    style.map('Treeview', background=[('selected', SELECT)], foreground=[('selected', TEXT)])
    style.configure('Treeview.Heading', background='#181510', foreground=GOLD, bordercolor=BORDER, lightcolor='#181510',
                    darkcolor='#181510', relief='flat', padding=(8, 4), font=body_font(10, 'bold'))
    style.map('Treeview.Heading', background=[('active', '#221d12')])

    style.configure('TScrollbar', background=CARD, troughcolor=CANVAS, bordercolor=BORDER, arrowcolor=SOFT,
                    lightcolor=CARD, darkcolor=CARD)
    style.map('TScrollbar', background=[('active', '#222222')], arrowcolor=[('active', GOLD)])
    style.configure('Horizontal.TScale', background=CARD, troughcolor=FIELD, bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD)
    style.map('Horizontal.TScale', background=[('active', GOLD)])
    style.configure('TPanedwindow', background=CANVAS)
    style.configure('Sash', sashthickness=8, gripcount=0, background=CANVAS)
    style.configure('TSeparator', background=BORDER)
    style.configure('TProgressbar', background=GOLD, troughcolor=FIELD, bordercolor=BORDER)
    return style


def style_listbox(widget):
    widget.configure(bg=FIELD, fg=TEXT, selectbackground=SELECT, selectforeground=TEXT, highlightthickness=1,
                     highlightbackground=BORDER, highlightcolor=GOLD, relief='flat', borderwidth=0, font=body_font(10))
    return widget


def style_canvas(widget, bg=PREVIEW):
    widget.configure(bg=bg, highlightthickness=1, highlightbackground=BORDER, highlightcolor=BORDER)
    return widget


def style_toplevel(window):
    """Dialogs are one card: the whole window uses the card colour."""
    window.configure(bg=CARD)
    return window
