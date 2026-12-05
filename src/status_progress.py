"""Green progress bar in the status line.

While a job runs, any status text with a count ("Step 3: 120/457 frames", "12 / 40 seconds")
or a percentage ("45 %") shows a green bar at the right of the status line. The last count
or percentage in the text is used. It hides when the job finishes.
"""
import re
import tkinter as tk
from theme import CANVAS, MUTED

GREEN = '#2fb344'
GREEN_TOP = '#5fd36e'
TROUGH = '#1b1b1b'
COUNT = re.compile(r'(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)')
PERCENT = re.compile(r'(\d+(?:\.\d+)?)\s*%')
WIDTH, HEIGHT = 260, 16


def fraction(text):
    """Progress 0–1 from the last 'x/y' or 'n %' in ``text``, or None if there isn't one."""
    found = []
    for m in COUNT.finditer(text):
        done, total = float(m.group(1)), float(m.group(2))
        if total > 0 and 0 <= done <= total: found.append((m.end(), done / total))
    for m in PERCENT.finditer(text):
        value = float(m.group(1))
        if 0 <= value <= 100: found.append((m.end(), value / 100))
    return max(found)[1] if found else None


class StatusProgress:
    """Attach to the app: watches ``app.status`` and draws the bar inside ``app.status_label``."""
    def __init__(self, app):
        self.app = app; self.shown = False; self.check_id = None
        self.canvas = tk.Canvas(app.status_label, width=WIDTH + 52, height=HEIGHT + 4, bg=CANVAS, highlightthickness=0, borderwidth=0)
        app.status.trace_add('write', lambda *a: self.update())

    def update(self):
        value = fraction(self.app.status.get()) if self.app.busy else None
        if value is None: self.hide(); return
        self.draw(value)
        if not self.shown:
            self.canvas.place(relx=1, x=-20, rely=.5, anchor='e'); self.app.status_label.configure(padding=(20, 10, WIDTH + 90, 10)); self.shown = True
        if self.check_id is None: self.check_id = self.app.after(400, self.recheck)

    def recheck(self):
        """Hide once the job is over, even if its last message didn't change the status."""
        self.check_id = None
        if self.shown: self.update()

    def hide(self):
        if self.shown:
            self.canvas.place_forget(); self.app.status_label.configure(padding=(20, 10)); self.shown = False

    def draw(self, value):
        c = self.canvas; c.delete('all'); y0, y1 = 2, HEIGHT + 2; r = HEIGHT / 2
        pill(c, 0, y0, WIDTH, y1, r, fill='#000000')                       # 1px black edge
        pill(c, 1, y0 + 1, WIDTH - 1, y1 - 1, r - 1, fill=TROUGH)
        w = round((WIDTH - 2) * max(0, min(1, value)))
        if w >= 2:
            pill(c, 1, y0 + 1, 1 + max(w, HEIGHT - 2), y1 - 1, r - 1, fill=GREEN)
            c.create_line(1 + r, y0 + 3, max(1 + r, w - r + 1), y0 + 3, fill=GREEN_TOP, width=2, capstyle='round')   # top highlight
        c.create_text(WIDTH + 8, (y0 + y1) / 2, text=f'{value * 100:.0f} %', anchor='w', fill=MUTED, font=('Arial', 9))


def pill(canvas, x0, y0, x1, y1, r, fill):
    """A rounded bar (ends are half circles)."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    canvas.create_oval(x0, y0, x0 + 2 * r, y1, fill=fill, outline='')
    canvas.create_oval(x1 - 2 * r, y0, x1, y1, fill=fill, outline='')
    canvas.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline='')
