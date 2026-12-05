"""Preview Full Output: a preflight render of one photo or one video frame.

The normal previews are low resolution for speed, which can hide halos from background
removal, banding from a colour grade or a soft logo. Preview Full Output renders a single
photo (or the current video frame) through the real export pipeline, at the full export
size, and shows it in a window you can zoom to 100 % and pan.
"""
import io
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
from dataclasses import replace
from PIL import Image, ImageTk
from theme import CANVAS, GOLD, MUTED, style_toplevel, style_canvas


def checkerboard(size, tile=16):
    board = Image.new('RGB', size, (58, 58, 58))
    dark = Image.new('RGB', (tile, tile), (40, 40, 40))
    for y in range(0, size[1], tile):
        for x in range((y // tile) % 2 * tile, size[0], tile * 2): board.paste(dark, (x, y))
    return board


class FullOutputWindow(tk.Toplevel):
    """Shows one full-size render. Fit / 100 % / 200 %, mouse-wheel zoom and drag to pan."""
    def __init__(self, app, title, image, info):
        super().__init__(app); style_toplevel(self); self.title('Preview Full Output • ' + title)
        self.image = image; self.zoom = None; self.photo = None; self.offset = [0, 0]; self.drag = None
        w = min(self.winfo_screenwidth() - 120, max(700, image.width + 40)); h = min(self.winfo_screenheight() - 160, max(520, image.height + 110))
        self.geometry(f'{w}x{h}+40+40')
        bar = ttk.Frame(self, padding=(12, 8)); bar.pack(fill='x')
        ttk.Label(bar, text=info, style='Gold.TLabel').pack(side='left')
        for text, zoom in (('200 %', 2), ('100 %', 1), ('Fit', None)):
            ttk.Button(bar, text=text, command=lambda z=zoom: self.set_zoom(z)).pack(side='right', padx=(6, 0))
        self.zoom_label = ttk.Label(bar, text='', style='Muted.TLabel'); self.zoom_label.pack(side='right', padx=10)
        self.canvas = style_canvas(tk.Canvas(self, bg=CANVAS, cursor='fleur')); self.canvas.pack(fill='both', expand=True, padx=12, pady=(0, 12))
        flat = image
        if image.mode == 'RGBA':
            flat = checkerboard(image.size).convert('RGBA'); flat.alpha_composite(image)
        self.flat = flat.convert('RGB')
        self.canvas.bind('<Configure>', lambda e: self.draw())
        self.canvas.bind('<ButtonPress-1>', lambda e: setattr(self, 'drag', (e.x, e.y, *self.offset)))
        self.canvas.bind('<B1-Motion>', self.pan)
        self.canvas.bind('<MouseWheel>', lambda e: self.set_zoom(max(.05, min(8, self.scale() * (1.25 if e.delta > 0 else .8)))))
        self.bind('<Escape>', lambda e: self.destroy())
        self.focus_set()

    def scale(self):
        if self.zoom: return self.zoom
        cw = max(50, self.canvas.winfo_width() - 8); ch = max(50, self.canvas.winfo_height() - 8)
        return min(1, cw / self.flat.width, ch / self.flat.height)

    def set_zoom(self, zoom):
        self.zoom = zoom; self.offset = [0, 0]; self.draw()

    def pan(self, e):
        if self.drag:
            x0, y0, ox, oy = self.drag; self.offset = [ox + e.x - x0, oy + e.y - y0]; self.draw(crop_only=True)

    def draw(self, crop_only=False):
        cw = self.canvas.winfo_width(); ch = self.canvas.winfo_height()
        if cw < 10 or ch < 10: return
        s = self.scale(); w = max(1, round(self.flat.width * s)); h = max(1, round(self.flat.height * s))
        # Only the visible part is scaled and drawn, so 200 % of a 4000 px image stays quick.
        x0 = max(0, (w - cw) / 2 - self.offset[0]); y0 = max(0, (h - ch) / 2 - self.offset[1])
        x0 = min(x0, max(0, w - cw)); y0 = min(y0, max(0, h - ch))
        self.offset = [((w - cw) / 2 - x0) if w > cw else 0, ((h - ch) / 2 - y0) if h > ch else 0]
        box = (x0 / s, y0 / s, min(self.flat.width, (x0 + cw) / s), min(self.flat.height, (y0 + ch) / s))
        view = self.flat.crop(tuple(round(v) for v in box))
        size = (max(1, round((box[2] - box[0]) * s)), max(1, round((box[3] - box[1]) * s)))
        view = view.resize(size, Image.Resampling.NEAREST if s >= 1 else Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(view)
        self.canvas.delete('all'); self.canvas.create_image(max(0, (cw - w) // 2), max(0, (ch - h) // 2), anchor='nw', image=self.photo)
        self.zoom_label.configure(text=f'{s * 100:.0f} %' + ('  •  drag to pan' if w > cw or h > ch else ''))


# --- Photo ---------------------------------------------------------------------------------
def photo(app):
    """Render the selected photo exactly as Export would (full size, encoded), then show it."""
    if app.busy: return
    i = app.current()
    if i is None: messagebox.showinfo('Preview Full Output', 'Select a photo first.'); return
    try:
        from core import render, encode
        s = app.get_settings(); path = app.photos[i]['path']; main = app.is_main(path)
        include_logo = Path(s.logo_path).is_file() and getattr(app, 'export_includes_logo', True)
        fmt = 'PNG' if main else s.format
    except Exception as e: messagebox.showerror('Preview Full Output', str(e)); return

    def work():
        start = time.perf_counter()
        im = render(path, s, main=main, include_logo=include_logo)
        data, size = encode(im, replace(s, format=fmt))
        out = Image.open(io.BytesIO(data)); out.load()
        return out, len(data), time.perf_counter() - start

    def done(result):
        out, size, seconds = result
        info = (f'{Path(path).name}  •  {out.width} × {out.height} px  •  {"PNG" if fmt == "PNG" else "JPEG"} {size / 1e6:.2f} MB  •  '
                f'{"mainshot, " if main else ""}{"with" if include_logo else "no"} logo  •  rendered in {seconds:.1f} s')
        FullOutputWindow(app, Path(path).name, out, info)
        app.status.set('Full output rendered for one photo. This is exactly what Export writes for it.')
    app.run_job(f'Rendering the full-size output for {Path(path).name}…', work, done)


# --- Video ---------------------------------------------------------------------------------
def video(panel):
    """Render the current frame of the export stage at full output size (step 3 settings
    are tried on this frame when background removal is ticked but not yet applied)."""
    app = panel.app
    if app.busy: return
    clip = panel.export_clip()
    if clip is None: messagebox.showinfo('Preview Full Output', 'Open a video first.'); return
    try:
        crop = panel.current_crop()
        if crop is None: raise ValueError('Crop must be whole numbers.')
        edge = int(panel.edge.get()); lw = float(panel.logo_width.get()); lx = int(panel.logo_x.get()); ly = int(panel.logo_y.get())
        opacity = float(panel.opacity.get()); corner = panel.logo_corner.get()
        logo = app.vars['logo_path'].get() if panel.logo_on.get() else ''
        if logo and not Path(logo).is_file(): raise ValueError('Choose the default logo in Photo workspace, or untick Atlas logo.')
        recipe = app.vars['colour_json'].get()
        background = None; note = ''
        bg_on = getattr(panel, 'bg_on', None) is not None and panel.bg_on.get()
        if bg_on:
            s = panel.step3_settings()
            if panel.processed is None or panel.processed.background_settings != s:
                # Step 3 not applied yet (or its settings changed): try the settings on this one frame.
                clip = panel.step3_source(); background = s
                note = '  •  step 3 settings tried on this frame'
        index = max(0, min(clip.count - 1, int(panel.frame_no.get())))
    except ValueError as e: messagebox.showerror('Preview Full Output', str(e)); return

    def work():
        from colour_video import output_frame
        start = time.perf_counter()
        im = output_frame(clip, index, recipe, crop, edge, logo, lw, lx, ly, opacity, corner, background)
        return im, time.perf_counter() - start

    def done(result):
        im, seconds = result
        info = f'Frame {index}  •  {im.width} × {im.height} px (export size){note}  •  rendered in {seconds:.1f} s'
        FullOutputWindow(app, f'video frame {index}', im, info)
        app.status.set('Full output rendered for one frame. The export renders every frame the same way.')
    app.run_job(f'Rendering frame {index} at full output size…', work, done)
