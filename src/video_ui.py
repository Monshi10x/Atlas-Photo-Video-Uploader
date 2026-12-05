"""Video loop studio: steps on the left, a resizable preview on the right.

Step 1 finds the loop and cuts it (time crop, optional frame-rate and size reduction).
Steps 2 (steady the tool) and 3 (remove the background) are added by video_ui_v4 and
are applied separately. Step 4 exports. The preview shows any stage of the pipeline.
"""
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageChops
from video_core import VideoClip
from core import load_proxy
from crop_geometry import largest_ratio_box
from colour_video import LOGO_CORNERS

# Step 4 output proportions (width / height). Free keeps the crop as typed.
PROPORTIONS = {'Free': None, '1:1 Square': 1, '16:9 Wide': 16 / 9, '9:16 Tall': 9 / 16, '4:3': 4 / 3, '3:4': 3 / 4,
               '4:5 Portrait': 4 / 5, '2:1': 2, '3:1': 3, '4:1 Banner': 4}
from theme import GOLD, CARD, CANVAS, style_canvas, card_padding

PREVIEW_EDGE = 720          # long side of the preview frame cache (decoded in the background)
FRAME_RATES = (50, 30, 25, 24, 20, 15)
WORK_SIZES = (2160, 1440, 1080, 720)
STAGES = ('Full recording', 'Loop (step 1)', 'After step 2', 'After step 3')


_CHECKERS = {}


def checker(size):
    """Grey checkerboard shown behind transparent frames (cached per size)."""
    if size not in _CHECKERS:
        if len(_CHECKERS) > 8: _CHECKERS.clear()
        tile = Image.new('RGB', (24, 24), (45, 45, 45)); tile.paste((70, 70, 70), (0, 0, 12, 12)); tile.paste((70, 70, 70), (12, 12, 24, 24))
        board = Image.new('RGB', size)
        for ty in range(0, size[1], 24):
            for tx in range(0, size[0], 24): board.paste(tile, (tx, ty))
        _CHECKERS[size] = board
    return _CHECKERS[size]


def render_frame(clip, index, params, box=None):
    """One finished preview frame: step 4's crop, colour grade and logo, fitted into ``box``.

    Pure function (no Tk access) so playback frames can be rendered in worker threads.
    ``params`` comes from VideoPanel.render_params() on the main thread. Grading runs at
    the display size when that's smaller than the preview frame.
    """
    im = clip.preview_rgba(index) if hasattr(clip, 'preview_rgba') else None
    if im is None: im = clip.rgba_frame(index) if hasattr(clip, 'alpha_proxy') else clip.preview_frame(index)
    crop = params.get('crop')
    if crop:
        w, h = clip.size; x, y, cw, ch = crop
        im = im.crop((round(x / w * im.width), round(y / h * im.height), max(1, round((x + cw) / w * im.width)), max(1, round((y + ch) / h * im.height))))
    if box and min(box[0] / im.width, box[1] / im.height) < 1:
        im = fit(im, *box)                       # downscale first: grading is the costly part
    if params.get('colour'):
        from colour import apply_colour
        im = apply_colour(im, params['colour'])
    logo = params.get('logo')
    if logo and crop:
        cw, ch = crop[2], crop[3]
        from colour_video import logo_box
        mark = load_proxy(logo['path']); mark = mark.crop(mark.getbbox())
        sc = min(1, logo['edge'] / max(cw, ch)); ow = max(2, int(cw * sc) // 2 * 2); oh = max(2, int(ch * sc) // 2 * 2)
        lx, ly, lw, lh = logo_box((ow, oh), mark.size, logo['width'], logo['x'], logo['y'], logo.get('corner', 'Top left'))
        mark = mark.resize((max(1, round(lw * im.width / ow)), max(1, round(lh * im.height / oh))))
        opacity = logo['opacity']; mark.putalpha(mark.getchannel('A').point(lambda a: round(a * max(0, min(100, opacity)) / 100)))
        im = im.convert('RGBA'); im.alpha_composite(mark, (round(lx * im.width / ow), round(ly * im.height / oh)))
    if im.mode == 'RGBA':
        board = checker(im.size).convert('RGBA'); board.alpha_composite(im); im = board
    im = im.convert('RGB')
    if box and (im.width < box[0] - 1 and im.height < box[1] - 1):
        im = fit(im, *box)                       # upscale last
    return im


class ScrollColumn(ttk.Frame):
    """A vertically scrolling column (the steps), scrolled with the mouse wheel when hovered."""
    def __init__(self, parent):
        super().__init__(parent, style='Canvas.TFrame')
        self.canvas = tk.Canvas(self, bg=CANVAS, highlightthickness=0, borderwidth=0)
        bar = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y'); self.canvas.pack(side='left', fill='both', expand=True)
        self.inner = ttk.Frame(self.canvas, style='Canvas.TFrame')
        window = self.canvas.create_window((0, 0), window=self.inner, anchor='nw')
        self.inner.bind('<Configure>', lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(window, width=e.width))
        for w in (self.canvas, self.inner):
            w.bind('<Enter>', lambda e: self.canvas.bind_all('<MouseWheel>', self.wheel))
            w.bind('<Leave>', lambda e: self.canvas.unbind_all('<MouseWheel>'))

    def wheel(self, event):
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(int(-event.delta / 120), 'units')


def fit(im, width, height):
    """Scale ``im`` to fit (up or down) inside width × height."""
    scale = min(width / im.width, height / im.height)
    size = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
    return im if size == im.size else im.resize(size, Image.Resampling.BILINEAR)


class VideoPanel(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=(0, 4, 0, 0), style='Canvas.TFrame')
        self.app = app; self.clip = None; self.candidates = []; self.playing = False; self.play_id = None; self.images = []
        self.full = None; self.original = None; self.steadied = None; self.processed = None; self.loop_source = None
        self.path = tk.StringVar(); self.target = tk.StringVar(value='7'); self.tolerance = tk.StringVar(value='1.5')
        self.start = tk.StringVar(value='0'); self.end = tk.StringVar(value='210'); self.fixed_start = tk.BooleanVar(value=False)
        self.loop_fps = tk.StringVar(); self.loop_size = tk.StringVar()
        self.logo_on = tk.BooleanVar(value=True); self.logo_x = tk.StringVar(value='24'); self.logo_y = tk.StringVar(value='24')
        self.logo_width = tk.StringVar(value='18'); self.opacity = tk.StringVar(value='100'); self.edge = tk.StringVar(value='1080')
        self.crop = {k: tk.StringVar(value='0') for k in ('X', 'Y', 'Width', 'Height')}
        saved = self.load_export_settings()
        self.proportion = tk.StringVar(value=saved.get('proportion') if saved.get('proportion') in PROPORTIONS else 'Free')
        self.logo_corner = tk.StringVar(value=saved.get('logo_corner') or 'Top left')
        self.info = tk.StringVar(value='Open a rotating product video. Analysis and export run locally.')
        self.stage = tk.StringVar(value=STAGES[0]); self.view_mode = tk.StringVar(value='join'); self.frame_no = tk.IntVar(value=0)
        self.test_frame = tk.StringVar(value='0'); self.frame_spins = []   # frame for the one-frame renders
        self.step1_controls = []

        split = ttk.Panedwindow(self, orient='horizontal'); split.pack(fill='both', expand=True)
        column = ScrollColumn(split); preview = ttk.Frame(split, style='Canvas.TFrame')
        split.add(column, weight=1); split.add(preview, weight=1)
        self.split = split
        steps = column.inner

        # STEP 1 ---------------------------------------------------------------------------
        top = self.group(steps, 'STEP 1 / FIND & CUT THE LOOP'); top.pack(fill='x', pady=(0, 8), padx=(0, 6))
        row = ttk.Frame(top); row.pack(fill='x')
        ttk.Entry(row, textvariable=self.path, state='readonly').pack(side='left', fill='x', expand=True)
        b = ttk.Button(row, text='Open video', command=self.open); b.pack(side='left', padx=(8, 0)); self.step1_controls.append(b)
        ttk.Label(top, textvariable=self.info, style='Muted.TLabel').pack(anchor='w', pady=(4, 0))
        row = ttk.Frame(top); row.pack(fill='x', pady=6)
        for label, var in [('Target seconds', self.target), ('Search ±', self.tolerance)]:
            ttk.Label(row, text=label).pack(side='left', padx=(0, 4)); e = ttk.Entry(row, textvariable=var, width=5); e.pack(side='left', padx=(0, 10)); self.step1_controls.append(e)
        c = ttk.Checkbutton(row, text='Keep start frame', variable=self.fixed_start); c.pack(side='left'); self.step1_controls.append(c)
        b = ttk.Button(row, text='Find best loop points', command=self.find); b.pack(side='right'); self.step1_controls.append(b)
        self.results = ttk.Treeview(top, columns=('duration', 'frames', 'error'), show='headings', height=5, selectmode='browse')
        for key, label, width in [('duration', 'Seconds', 80), ('frames', 'Start → return', 140), ('error', 'Error ↓ (lower = closer match)', 180)]:
            self.results.heading(key, text=label); self.results.column(key, width=width)
        self.results.pack(fill='x'); self.results.bind('<<TreeviewSelect>>', self.choose)
        row = ttk.Frame(top); row.pack(fill='x', pady=(8, 0))
        for label, var in [('Start frame', self.start), ('Matching return frame', self.end)]:
            ttk.Label(row, text=label).pack(side='left', padx=(0, 4)); e = ttk.Entry(row, textvariable=var, width=6); e.pack(side='left'); self.step1_controls.append(e)
            for text, delta in [('−1', -1), ('+1', 1)]:
                b = ttk.Button(row, text=text, width=3, command=lambda v=var, d=delta: self.nudge(v, d)); b.pack(side='left', padx=2); self.step1_controls.append(b)
            ttk.Frame(row, width=10).pack(side='left')
        row = ttk.Frame(top); row.pack(fill='x', pady=(8, 0))
        ttk.Label(row, text='Loop frame rate').pack(side='left', padx=(0, 4))
        self.fps_box = ttk.Combobox(row, textvariable=self.loop_fps, state='readonly', width=16); self.fps_box.pack(side='left', padx=(0, 12)); self.step1_controls.append(self.fps_box)
        ttk.Label(row, text='Working size').pack(side='left', padx=(0, 4))
        self.size_box = ttk.Combobox(row, textvariable=self.loop_size, state='readonly', width=20); self.size_box.pack(side='left'); self.step1_controls.append(self.size_box)
        ttk.Label(top, text='Lower frame rate and size make steps 2–3 and the export faster. The start and return frames are kept exactly.',
                  style='Muted.TLabel', wraplength=640).pack(anchor='w', pady=(4, 0))
        row = ttk.Frame(top); row.pack(fill='x', pady=(8, 0))
        self.use_loop_button = ttk.Button(row, text='Use this loop', style='Gold.TButton', command=self.use_loop); self.use_loop_button.pack(side='left')
        self.change_loop_button = ttk.Button(row, text='Change loop', command=self.change_loop, state='disabled'); self.change_loop_button.pack(side='left', padx=8)
        self.loop_status = ttk.Label(top, text='', style='Muted.TLabel', wraplength=640); self.loop_status.pack(anchor='w', pady=(6, 0))

        # STEPS 2 and 3 (filled by video_ui_v4) ------------------------------------------
        self.step2 = self.group(steps, 'STEP 2 / STEADY THE TOOL'); self.step2.pack(fill='x', pady=(0, 8), padx=(0, 6))
        self.step3 = self.group(steps, 'STEP 3 / REMOVE THE BACKGROUND (OPTIONAL)'); self.step3.pack(fill='x', pady=(0, 8), padx=(0, 6))

        # STEP 4 ---------------------------------------------------------------------------
        out = self.group(steps, 'STEP 4 / CROP, BRAND & EXPORT'); out.pack(fill='x', padx=(0, 6))
        row = ttk.Frame(out); row.pack(fill='x', pady=4)
        ttk.Label(row, text='Proportion').pack(side='left', padx=(0, 4))
        box = ttk.Combobox(row, textvariable=self.proportion, values=list(PROPORTIONS), state='readonly', width=12); box.pack(side='left', padx=(0, 12))
        box.bind('<<ComboboxSelected>>', lambda e: self.change_proportion())
        ttk.Label(row, text='Output long edge px').pack(side='left', padx=(0, 4)); ttk.Entry(row, textvariable=self.edge, width=6).pack(side='left')
        row = ttk.Frame(out); row.pack(fill='x', pady=4); ttk.Label(row, text='Crop px').pack(side='left', padx=(0, 8))
        for key, var in self.crop.items():
            ttk.Label(row, text=key).pack(side='left', padx=(0, 4)); entry = ttk.Entry(row, textvariable=var, width=5); entry.pack(side='left', padx=(0, 8))
            if key in ('Width', 'Height'):
                for event in ('<FocusOut>', '<Return>'): entry.bind(event, lambda e, k=key: self.keep_proportion(k))
        ttk.Button(row, text='Reset', command=self.reset_crop).pack(side='left')
        row = ttk.Frame(out); row.pack(fill='x', pady=4)
        ttk.Checkbutton(row, text='Atlas logo', variable=self.logo_on, command=self.redraw).pack(side='left', padx=(0, 8))
        corner = ttk.Combobox(row, textvariable=self.logo_corner, values=LOGO_CORNERS, state='readonly', width=12); corner.pack(side='left')
        corner.bind('<<ComboboxSelected>>', lambda e: (self.save_export_settings(), self.redraw()))
        for label, var in [('Margin X', self.logo_x), ('Margin Y', self.logo_y), ('Width %', self.logo_width), ('Opacity %', self.opacity)]:
            ttk.Label(row, text=label).pack(side='left', padx=(8, 4)); ttk.Entry(row, textvariable=var, width=5).pack(side='left')
        self.export_note = ttk.Label(out, text='', style='Muted.TLabel', wraplength=640); self.export_note.pack(anchor='w', pady=4)
        row = ttk.Frame(out); row.pack(fill='x', pady=5)
        ttk.Button(row, text='Export looping video', style='Gold.TButton', command=self.export).pack(side='left')
        ttk.Button(row, text='Approve & upload video', command=self.upload).pack(side='left', padx=(8, 0))
        self.colour_slot = ttk.Frame(row); self.colour_slot.pack(side='left', padx=8)   # Colour Studio button (studio_v5)

        # PREVIEW ------------------------------------------------------------------------------
        card = self.group(preview, 'PREVIEW'); card.pack(fill='both', expand=True, padx=(6, 0))
        row = ttk.Frame(card); row.pack(fill='x')
        ttk.Label(row, text='Show').pack(side='left', padx=(0, 4))
        self.stage_box = ttk.Combobox(row, textvariable=self.stage, values=(STAGES[0],), state='readonly', width=16); self.stage_box.pack(side='left', padx=(0, 14))
        self.stage_box.bind('<<ComboboxSelected>>', lambda e: self.show_stage(self.stage.get()))
        for text, value in (('Join check', 'join'), ('Single frame', 'frame')):
            ttk.Radiobutton(row, text=text, value=value, variable=self.view_mode, command=self.redraw).pack(side='left', padx=(0, 10))
        self.canvas = style_canvas(tk.Canvas(card, height=360)); self.canvas.pack(fill='both', expand=True, pady=6)
        self.canvas.bind('<Configure>', lambda e: self.schedule_compare())
        row = ttk.Frame(card); row.pack(fill='x')
        ttk.Label(row, text='Frame').pack(side='left', padx=(0, 6))
        self.scrub = ttk.Scale(row, from_=0, to=1, variable=self.frame_no, command=lambda v: self.scrubbed()); self.scrub.pack(side='left', fill='x', expand=True)
        self.frame_label = ttk.Label(row, text='', style='Muted.TLabel', width=16); self.frame_label.pack(side='left', padx=(8, 0))
        self.detail = ttk.Label(card, text='Drag the divider to make the preview larger or smaller.', style='Muted.TLabel'); self.detail.pack(anchor='w', pady=(6, 0))
        row = ttk.Frame(card); row.pack(fill='x', pady=(6, 0))
        for text, cmd in [('Play across join', lambda: self.play(True)), ('Play loop', lambda: self.play(False)), ('Stop', self.stop)]:
            ttk.Button(row, text=text, command=cmd).pack(side='left', padx=(0, 8))
        row = ttk.Frame(card); row.pack(fill='x', pady=(6, 0))
        ttk.Button(row, text='Preview One Finished Frame', command=lambda: __import__('full_output').video(self)).pack(side='right')
        self.frame_spinbox(row).pack(side='right', padx=(4, 8)); ttk.Label(row, text='Frame').pack(side='right')
        ttk.Label(row, text='Full export size and quality, one frame', style='Muted.TLabel').pack(side='left')

        self.build_steps(self.step2, self.step3)
        self.set_loop_state(False)
        for var in (self.start, self.end, *self.crop.values(), self.logo_x, self.logo_y, self.logo_width, self.opacity, self.edge):
            var.trace_add('write', lambda *a: self.schedule_compare())
        self.after_idle(self.place_divider)

    def place_divider(self):
        """Start with the preview taking the right half."""
        try:
            width = self.split.winfo_width()
            if width > 100: self.split.sashpos(0, width // 2)
            else: self.after(200, self.place_divider)
        except tk.TclError:
            pass

    def group(self, parent, title):
        return ttk.LabelFrame(parent, text=title, padding=card_padding(10, 6), style='Step.TLabelframe')

    def build_steps(self, step2, step3):
        """Filled in by video_ui_v4.VideoPanel."""

    def stages_changed(self):
        """Hook for video_ui_v4: refresh step 2-3 status."""

    # --- Pipeline stages ---------------------------------------------------------------------
    def stage_clips(self):
        return {STAGES[0]: self.full, STAGES[1]: self.original, STAGES[2]: self.steadied, STAGES[3]: self.processed}

    def show_stage(self, name):
        """Preview one stage of the pipeline (full recording, loop, after step 2, after step 3)."""
        clip = self.stage_clips().get(name)
        if clip is None: return
        self.stop(redraw=False); self.clip = clip; self.stage.set(name)
        self.frame_no.set(min(self.frame_no.get(), clip.count - 1)); self.scrub.configure(to=max(1, clip.count - 1))
        self.sync_frame_spins()
        if not getattr(clip, 'preview_thread', None):
            clip.start_preview(PREVIEW_EDGE, on_ready=lambda c: self.app.events.put(('call', self.redraw)))
        self.redraw()

    def refresh_stages(self, show=None):
        """Update the stage selector after a stage is added or removed, and show ``show``."""
        available = [name for name, clip in self.stage_clips().items() if clip is not None]
        self.stage_box.configure(values=available)
        target = show if show in available else (self.stage.get() if self.stage.get() in available else (available[-1] if available else STAGES[0]))
        if available: self.show_stage(target)
        self.stages_changed(); self.update_export_note()

    def export_clip(self):
        """The latest stage: what step 4 exports."""
        return self.processed or self.steadied or self.original or self.full

    def update_export_note(self):
        clip = self.export_clip()
        if clip is None: text = 'Open a video to begin.'
        elif clip is self.full: text = 'Exports the checked loop straight from the full recording (no loop cut yet).'
        else:
            name = {id(self.original): 'the loop as cut (step 1)', id(self.steadied): 'the loop after step 2',
                    id(self.processed): 'the loop after step 3'}.get(id(clip), 'the loop')
            text = f'Exports {name}, without its matching return frame. The Colour Studio grade is applied during export.'
        if clip is not None: text += ' Saved to the photo export folder, named like the photos with "360 ROTATION VIDEO" at the end; Approve & upload adds it to the Shopify product from step 01.'
        self.export_note.configure(text=text)

    # --- Step 1 --------------------------------------------------------------------------
    def open(self):
        if self.app.busy: return
        path = filedialog.askopenfilename(title='Open original rotating product video', filetypes=[('Video', '*.mp4 *.mov *.m4v *.avi *.mkv *.webm')])
        if path: self.open_path(path)

    def open_path(self, path):
        """Open a source video (also used when a saved project is restored)."""
        if self.app.busy: return
        self.stop(redraw=False)

        def done(clip):
            for old in {self.full, self.original, self.steadied, self.processed}:
                if old: old.close()
            self.full = clip; self.original = self.steadied = self.processed = None; self.loop_source = None
            self.path.set(clip.path); self.start.set('0'); self.end.set(str(min(clip.count - 1, max(2, round(7 * clip.fps)))))
            self.results.delete(*self.results.get_children()); self.candidates = []
            self.info.set(f'{clip.size[0]} × {clip.size[1]} • {clip.duration:.2f} s • {clip.fps:.4g} fps • {clip.count} frames')
            rates = [f'{clip.fps:.4g} fps (original)'] + [f'{r} fps' for r in FRAME_RATES if r < clip.fps - .5]
            self.fps_box.configure(values=rates); self.loop_fps.set(rates[0])
            long = max(clip.size); sizes = [f'Original ({clip.size[0]} × {clip.size[1]})'] + [f'{e} px long side' for e in WORK_SIZES if e < long]
            self.size_box.configure(values=sizes); self.loop_size.set(next((s for s in sizes if s.startswith('1080')), sizes[0]))
            self.set_loop_state(False); self.reset_crop(clip); self.refresh_stages(STAGES[0])
            self.app.status.set('Video ready. Find loop points, check the join in the preview, then click Use this loop.')
        self.app.run_job('Preparing video proxies…', lambda: VideoClip(path, lambda m: self.app.events.put(('log', m))), done)

    def find(self):
        if self.full is None or self.app.busy or self.original is not None: return
        self.stop(redraw=False)
        try: target = float(self.target.get()); tol = float(self.tolerance.get()); hint = int(self.start.get()) if self.fixed_start.get() else None
        except ValueError: messagebox.showerror('Loop search', 'Enter valid numbers.'); return
        clip = self.full

        def done(candidates):
            self.candidates = candidates; self.results.delete(*self.results.get_children())
            for i, c in enumerate(candidates): self.results.insert('', 'end', iid=str(i), values=(f'{c.seconds:.4f}', f'{c.start} → {c.end}', f'{c.error:.6f}'))
            self.results.selection_set('0'); self.choose(); self.app.status.set('Loop candidates ready. Check the join in the preview, nudge frames if needed, then click Use this loop.')
        self.app.run_job('Comparing rotation phases and motion around potential joins…', lambda: clip.find_loops(target, tol, hint), done)

    def choose(self, e=None):
        if self.original is not None: return
        selected = self.results.selection()
        if selected:
            c = self.candidates[int(selected[0])]; self.start.set(str(c.start)); self.end.set(str(c.end)); self.view_mode.set('join'); self.stop()

    def nudge(self, var, delta):
        if self.full is None: return
        try: var.set(str(max(0, min(self.full.count - 1, int(var.get()) + delta))))
        except ValueError: pass

    def source_bounds(self):
        """Step 1 start / matching return frames on the full recording."""
        if self.full is None: raise ValueError('Open a video first.')
        a, b = int(self.start.get()), int(self.end.get()); self.full.validate_bounds(a, b); return a, b

    def bounds(self, clip=None):
        """Loop start / return frame of ``clip``: step 1's frames on the full recording, else the whole cut loop."""
        clip = clip or self.clip
        if clip is None: raise ValueError('Open a video first.')
        return self.source_bounds() if clip is self.full else (0, clip.count - 1)

    def chosen_fps(self):
        text = self.loop_fps.get()
        return None if not text or 'original' in text else float(text.split()[0])

    def chosen_edge(self):
        text = self.loop_size.get()
        return None if not text or text.startswith('Original') else int(text.split()[0])

    def set_loop_state(self, active):
        """Lock step 1 while a cut loop is in use; Change loop unlocks it."""
        for w in self.step1_controls:
            w.configure(state=('readonly' if isinstance(w, ttk.Combobox) and not active else 'disabled' if active else 'normal'))
        self.results.configure(selectmode='none' if active else 'browse')
        self.use_loop_button.configure(state='disabled' if active else 'normal'); self.change_loop_button.configure(state='normal' if active else 'disabled')
        if active and self.loop_source and self.original:
            a, b = self.loop_source; loop = self.original
            self.loop_status.configure(text=f'Loop in use: source frames {a} → {b} • {loop.count - 1} frames at {loop.fps:.4g} fps ({(loop.count - 1) / loop.fps:.2f} s) • '
                                            f'{loop.size[0]} × {loop.size[1]}. Steps 2–4 work on this loop only.', style='Gold.TLabel')
        else:
            self.loop_status.configure(text='No loop chosen yet. Find and check a loop, then click Use this loop.', style='Muted.TLabel')

    def use_loop(self):
        """Step 1 result: cut the checked loop out of the recording (time crop, frame rate and size)."""
        if self.app.busy: return
        if self.full is None: messagebox.showinfo('Use this loop', 'Open a video and find a loop first.'); return
        try: a, b = self.source_bounds()
        except ValueError as e: messagebox.showerror('Loop bounds', str(e)); return
        self.stop(redraw=False); full = self.full; fps = self.chosen_fps(); edge = self.chosen_edge()

        def done(loop):
            self.original = loop; self.loop_source = (a, b); self.set_loop_state(True); self.reset_crop(loop)
            self.refresh_stages(STAGES[1])
            self.app.status.set('Loop cut. Step 2: choose how to steady the tool and apply it (or skip to step 3 or 4).')
        from video_core import trim_clip
        self.app.run_job('Cutting the chosen loop…', lambda: trim_clip(full, a, b, lambda m: self.app.events.put(('log', m)), fps=fps, edge=edge), done)

    def change_loop(self):
        if self.app.busy or self.original is None: return
        if (self.steadied or self.processed) and not messagebox.askyesno('Change loop', 'Discard the step 2 and step 3 results and choose a different loop?'): return
        self.stop(redraw=False)
        for old in {self.processed, self.steadied, self.original}:
            if old: old.close()
        self.processed = self.steadied = self.original = None
        self.set_loop_state(False); self.reset_crop(self.full); self.refresh_stages(STAGES[0])
        self.app.status.set('Back on the full recording. Find or adjust the loop, then click Use this loop.')

    # --- Preview -----------------------------------------------------------------------------
    def reset_crop(self, clip=None):
        """Largest centred crop of the chosen proportion (the whole frame for Free)."""
        clip = clip or self.export_clip()
        if clip: self.set_crop(largest_ratio_box(clip.size, PROPORTIONS.get(self.proportion.get())))

    def set_crop(self, box):
        for key, v in zip(('X', 'Y', 'Width', 'Height'), box): self.crop[key].set(str(int(v)))

    def current_crop(self):
        try: return tuple(int(self.crop[k].get()) for k in ('X', 'Y', 'Width', 'Height'))
        except ValueError: return None

    def change_proportion(self):
        """New proportion: the largest crop of it, centred where the current crop is."""
        self.save_export_settings(); clip = self.export_clip()
        if clip is None: return
        crop = self.current_crop(); w, h = clip.size
        centre = (crop[0] + crop[2] / 2, crop[1] + crop[3] / 2) if crop and crop[2] > 0 and crop[3] > 0 else (w / 2, h / 2)
        self.set_crop(largest_ratio_box(clip.size, PROPORTIONS.get(self.proportion.get()), centre))

    def keep_proportion(self, changed):
        """After Width or Height is typed, set the other side to keep the proportion (shrunk to fit)."""
        ratio = PROPORTIONS.get(self.proportion.get()); clip = self.export_clip(); crop = self.current_crop()
        if not ratio or clip is None or crop is None: return
        w, h = clip.size; x, y, cw, ch = crop
        x = max(0, min(w - 2, x)); y = max(0, min(h - 2, y))
        if changed == 'Width': ch = cw / ratio
        else: cw = ch * ratio
        scale = min(1, (w - x) / max(1, cw), (h - y) / max(1, ch)); cw = max(2, int(cw * scale) // 2 * 2); ch = max(2, int(ch * scale) // 2 * 2)
        self.set_crop((x, y, cw, ch))

    def load_export_settings(self):
        try:
            from legacy_ui import DATA
            import json
            data = json.loads((DATA / 'video-export.json').read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
        except Exception: return {}

    def save_export_settings(self):
        """Remember the proportion and logo corner for next time."""
        try:
            from legacy_ui import DATA
            import json
            (DATA / 'video-export.json').write_text(json.dumps({'proportion': self.proportion.get(), 'logo_corner': self.logo_corner.get()}), encoding='utf-8')
        except OSError: pass

    def schedule_compare(self):
        if hasattr(self, 'compare_id'):
            try: self.after_cancel(self.compare_id)
            except tk.TclError: pass
        self.compare_id = self.after(80, self.redraw)

    def render_params(self, clip):
        """Snapshot of step 4's crop, grade and logo (read from Tk on the main thread)."""
        params = {'crop': None, 'colour': None, 'logo': None}
        if clip is not self.export_clip(): return params
        try:
            w, h = clip.size; x, y, cw, ch = [int(self.crop[k].get()) for k in ('X', 'Y', 'Width', 'Height')]
            if not (0 <= x and 0 <= y and cw >= 2 and ch >= 2 and x + cw <= w and y + ch <= h): return params
            params['crop'] = (x, y, cw, ch)
            from colour import validate, DEFAULT
            recipe = self.app.vars['colour_json'].get()
            if validate(recipe) != DEFAULT: params['colour'] = recipe
            if self.logo_on.get() and Path(self.app.vars['logo_path'].get()).is_file():
                params['logo'] = {'path': self.app.vars['logo_path'].get(), 'edge': int(self.edge.get()), 'width': float(self.logo_width.get()),
                                  'x': int(self.logo_x.get()), 'y': int(self.logo_y.get()), 'opacity': float(self.opacity.get()),
                                  'corner': self.logo_corner.get()}
        except (ValueError, TypeError):
            pass
        return params

    def visual_frame(self, index, clip=None, box=None):
        """Preview frame ``index`` of ``clip`` with step 4's crop, grade and logo."""
        clip = clip or self.clip
        return render_frame(clip, index, self.render_params(clip), box)

    def show_compare(self):
        self.redraw()

    def redraw(self):
        """Draw the preview: the join check (start / return / difference) or a single frame."""
        if not self.clip or self.playing: return
        cw = max(240, self.canvas.winfo_width()); ch = max(160, self.canvas.winfo_height())
        self.canvas.delete('all'); self.images = []
        try: a, b = self.bounds()
        except (ValueError, OSError): a, b = 0, self.clip.count - 1
        quality = 'preview' if getattr(self.clip, 'preview_ready', False) else 'low-res proxy (preview loading…)'
        if self.view_mode.get() == 'frame':
            i = max(0, min(self.clip.count - 1, int(self.frame_no.get())))
            im = self.visual_frame(i, box=(cw - 16, ch - 30)); photo = ImageTk.PhotoImage(im); self.images.append(photo)
            self.canvas.create_text(cw / 2, 12, text=f'FRAME {i}', fill=GOLD); self.canvas.create_image(cw / 2, ch / 2 + 8, image=photo)
            self.frame_label.configure(text=f'{i} / {self.clip.count - 1}')
            self.detail.configure(text=f'{self.stage.get()} • {self.clip.size[0]} × {self.clip.size[1]} • {self.clip.fps:.4g} fps • {quality}')
            return
        try: first = self.visual_frame(a); last = self.visual_frame(b)
        except (ValueError, OSError): return
        diff = ImageChops.difference(first, last).point(lambda p: min(255, p * 4))
        frames = [('START (included)', first), ('RETURN (excluded)', last), ('DIFFERENCE ×4', diff)]
        # Choose the grid (3 across, 2 × 2 or 3 down) that shows the frames largest.
        best = None
        for cols, rows in ((3, 1), (2, 2), (1, 3)):
            cell_w, cell_h = cw / cols - 12, ch / rows - 28
            scale = min(cell_w / first.width, cell_h / first.height)
            if best is None or scale > best[0]: best = (scale, cols, rows, cell_w, cell_h)
        _, cols, rows, cell_w, cell_h = best
        for n, (label, im) in enumerate(frames):
            col, row = n % cols, n // cols
            cx = (col + .5) * cw / cols; top = row * ch / rows
            im = fit(im, cell_w, cell_h); photo = ImageTk.PhotoImage(im); self.images.append(photo)
            self.canvas.create_text(cx, top + 12, text=label, fill=GOLD); self.canvas.create_image(cx, top + 24 + cell_h / 2, image=photo)
        rms = self.clip.compare(a, b) if b < self.clip.count else 0
        self.frame_label.configure(text=f'{int(self.frame_no.get())} / {self.clip.count - 1}')
        self.detail.configure(text=f'{self.stage.get()} • frames [{a}, {b}) → {b - a} frames / {(b - a) / self.clip.fps:.3f} s • '
                                   f'join RMS {rms:.6f} • {quality}')

    def scrubbed(self):
        if self.playing: self.stop(redraw=False)
        self.view_mode.set('frame'); self.schedule_compare()
        source = self.finished_frames_clip()
        if source is not None and self.clip is not None and self.clip.count == source.count:
            self.test_frame.set(str(int(self.frame_no.get())))   # the Frame boxes follow the scrubber

    # --- One-frame renders (Preview One Finished Frame, Apply Step 3 to Frame) ---------------
    def frame_spinbox(self, parent):
        """A Frame box for the one-frame renders, kept between 0 and the last frame."""
        box = ttk.Spinbox(parent, textvariable=self.test_frame, from_=0, to=0, increment=1, width=6)
        box.bind('<FocusOut>', lambda e: self.clamp_test_frame()); box.bind('<Return>', lambda e: self.clamp_test_frame())
        self.frame_spins.append(box)
        return box

    def finished_frames_clip(self):
        """The clip the one-frame renders read (the step 3 source when step 3 isn't applied)."""
        clip = self.export_clip()
        if getattr(self, 'bg_on', None) is not None and self.bg_on.get() and getattr(self, 'processed', None) is None:
            clip = self.step3_source() or clip
        return clip

    def clamp_test_frame(self):
        clip = self.finished_frames_clip()
        if clip is None: return
        try: index = int(float(self.test_frame.get()))
        except ValueError: index = int(self.frame_no.get())
        self.test_frame.set(str(max(0, min(clip.count - 1, index))))

    def sync_frame_spins(self):
        clip = self.finished_frames_clip()
        if clip is None or not self.frame_spins: return
        for box in self.frame_spins: box.configure(to=max(0, clip.count - 1))
        self.clamp_test_frame()

    def stop(self, redraw=True):
        self.playing = False
        if self.play_id:
            try: self.after_cancel(self.play_id)
            except tk.TclError: pass
            self.play_id = None
        if redraw: self.redraw()

    def play(self, seam):
        """Play the join (last and first 12 frames) or the whole loop at its real frame rate.

        Frames are rendered once (crop, grade, logo at display size) in worker threads and
        cached, so playback shows every frame; a short "Preparing playback" runs first.
        """
        if not self.clip: return
        try: a, b = self.bounds()
        except ValueError as e: messagebox.showerror('Loop bounds', str(e)); return
        self.stop(redraw=False); clip = self.clip
        frames = (list(range(max(a, b - 12), b)) + list(range(a, min(b, a + 12)))) if seam else list(range(a, b))
        cw = max(200, self.canvas.winfo_width()); ch = max(120, self.canvas.winfo_height()); box = (cw - 16, ch - 16)
        params = self.render_params(clip)
        key = (id(clip), getattr(clip, 'preview_ready', False), tuple(frames), box, repr(sorted(params.items())))
        cache = getattr(self, 'play_cache', None)
        if not cache or cache['key'] != key:
            for future in (cache or {}).get('futures', []): future.cancel()
            cache = self.play_cache = {'key': key, 'images': {}, 'photos': {}, 'futures': []}
            if not hasattr(self, 'render_pool'):
                import os
                from concurrent.futures import ThreadPoolExecutor
                self.render_pool = ThreadPoolExecutor(max_workers=max(2, min(8, (os.cpu_count() or 4) - 1)), thread_name_prefix='atlas-play')
            images = cache['images']

            def work(i):
                images[i] = render_frame(clip, i, params, box)   # numpy/PIL release the GIL
            cache['futures'] = [self.render_pool.submit(work, i) for i in dict.fromkeys(frames)]
        self.playing = True; self.play_start = None; self.play_frames = frames
        self.canvas.delete('all'); self.play_item = self.canvas.create_image(cw / 2, ch / 2)
        self.play_note = self.canvas.create_text(cw / 2, ch / 2, text='', fill=GOLD)

        def tick():
            if not self.playing or self.play_cache is not cache: return
            photos = cache['photos']; needed = len(dict.fromkeys(frames))
            if len(photos) < needed:
                pending = [i for i in list(cache['images']) if i not in photos]
                for i in pending[:12]: photos[i] = ImageTk.PhotoImage(cache['images'][i])   # convert a few per tick
                if len(photos) < needed:
                    self.canvas.itemconfigure(self.play_note, text=f'Preparing smooth playback… {len(photos)}/{needed} frames')
                    if photos: self.canvas.itemconfigure(self.play_item, image=next(iter(photos.values())))
                    self.play_id = self.after(30, tick); return
                self.canvas.itemconfigure(self.play_note, text='')
            now = time.perf_counter()
            if self.play_start is None: self.play_start = now; self.play_shown = -1
            step = int((now - self.play_start) * clip.fps); k = step % len(frames); i = frames[k]
            if step != self.play_shown:
                self.canvas.itemconfigure(self.play_item, image=photos[i]); self.play_shown = step
                if step % 6 == 0: self.frame_label.configure(text=f'{i} / {clip.count - 1}')   # label text is costly; update a few times a second
            # Wake for the next frame's due time (no drift from a fixed delay).
            due = self.play_start + (step + 1) / clip.fps
            self.play_id = self.after(max(1, int((due - time.perf_counter()) * 1000)), tick)
        tick()

    # --- Step 4 --------------------------------------------------------------------------
    def export_job(self):
        """Read step 4 and the photo naming settings on the main thread.

        Returns (signature, work) where ``work`` runs the export in a worker thread, or
        raises ValueError with a message for the user."""
        clip = self.export_clip()
        if clip is None: raise ValueError('Open a video first.')
        a, b = self.bounds(clip); crop = tuple(int(self.crop[k].get()) for k in ('X', 'Y', 'Width', 'Height'))
        edge = int(self.edge.get()); lx = int(self.logo_x.get()); ly = int(self.logo_y.get()); lw = float(self.logo_width.get()); opacity = float(self.opacity.get())
        logo = self.app.vars['logo_path'].get() if self.logo_on.get() else ''
        if self.logo_on.get() and not Path(logo).is_file(): raise ValueError('Choose the default logo in Photo workspace, or untick Atlas logo.')
        settings = self.app.get_settings(); product = self.app.name.get()
        from core import video_names
        video_names(settings, product)                     # naming errors show now, not in the worker
        if not str(settings.output_dir).strip(): raise ValueError('Choose an export folder in Photo workspace first.')
        transparent = bool(getattr(clip, 'effects', None) and clip.effects.remove_background and clip.effects.background == 'transparent')
        recipe = self.app.vars['colour_json'].get()
        corner = self.logo_corner.get()
        signature = repr((id(clip), a, b, crop, edge, logo, lw, lx, ly, opacity, corner, recipe, product, settings.filename_blocks,
                          settings.alt_blocks, settings.separator, settings.output_dir))

        def work():
            import hashlib
            from core import video_destination
            from colour_video import export_colour_loop
            dest, alt, sidecars = video_destination(settings, product, '.mov' if transparent else '.mp4')
            info = export_colour_loop(clip, a, b, dest, recipe, crop, edge, logo, lw, lx, ly, opacity,
                                      progress=lambda m: self.app.events.put(('log', m)), sidecar_dir=sidecars, logo_corner=corner)
            digest = hashlib.sha256()
            with open(dest, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''): digest.update(chunk)
            return {**info, 'file': str(dest), 'alt': alt, 'sha256': digest.hexdigest()}
        return signature, work

    def export(self, then=None):
        """Export the loop into the photo export folder, named like the photos with
        "360 ROTATION VIDEO" at the end. ``then`` runs after a successful export."""
        if self.app.busy: return
        try: signature, work = self.export_job()
        except ValueError as e: messagebox.showerror('Video export', str(e)); return
        self.stop(redraw=False)

        def done(info):
            self.video_export = info; self.video_export_signature = signature
            self.app.status.set(f'Exported {Path(info["file"]).name} • {info["output_frames"]} frames • {info["bytes"] / 1e6:.2f} MB')
            self.app.after_export()
            if then: self.after_idle(then)
        self.app.run_job('Grading, exporting and verifying the loop…', work, done)

    def upload(self):
        """Upload the exported video to the Shopify product chosen in Photo workspace step 01."""
        if self.app.busy: return
        try:
            client = self.app.client(); product = self.app.product
            if not product or product['shop'] != client.shop: raise ValueError('Search and select a Shopify product in Photo workspace step 01 first.')
            signature, _ = self.export_job()
        except Exception as e: messagebox.showerror('Upload video', str(e)); return
        video = getattr(self, 'video_export', None)
        if not video or getattr(self, 'video_export_signature', None) != signature or not Path(video['file']).is_file():
            if messagebox.askyesno('Approve & upload video', 'There is no up-to-date export of this video.\n\nExport it now, then upload?'):
                self.export(then=self.upload)
            return
        if not messagebox.askyesno('Approve upload', f'Upload the 360 rotation video to:\n{product["title"]}\n{client.shop}\n\n'
                                   f'File: {Path(video["file"]).name}\nAlt text: {video["alt"]}\n\n'
                                   "It goes in the second position of the product's media. Continue?"): return
        from legacy_ui import DATA
        pid = product['id']; item = {k: video[k] for k in ('file', 'alt', 'sha256')}

        def done(state):
            self.app.status.set('Video uploaded and verified on Shopify.' if state == 'ready'
                                else 'Video uploaded. Shopify is still processing it; it appears on the product when done.')
        self.app.run_job('Uploading the video to Shopify…', lambda: client.upload_video(pid, item, DATA / 'uploads.json', lambda m: self.app.events.put(('log', m))), done)

    def clear_video(self):
        """Forget the video and its steps (Reset). Step settings and export options are kept."""
        self.stop(redraw=False)
        for clip in {self.full, self.original, self.steadied, self.processed}:
            if clip: clip.close()
        self.full = self.original = self.steadied = self.processed = None; self.loop_source = None; self.clip = None
        self.play_cache = None; self.tested = None
        self.path.set(''); self.info.set('Open a rotating product video. Analysis and export run locally.')
        self.results.delete(*self.results.get_children()); self.candidates = []
        self.start.set('0'); self.end.set('0'); self.frame_no.set(0); self.test_frame.set('0')
        self.set_loop_state(False)
        self.stage.set(STAGES[0]); self.stage_box.configure(values=(STAGES[0],))
        self.canvas.delete('all'); self.images = []
        self.frame_label.configure(text=''); self.detail.configure(text='Drag the divider to make the preview larger or smaller.')
        self.stages_changed(); self.update_export_note()

    def close(self):
        self.stop(redraw=False)
        if hasattr(self, 'render_pool'): self.render_pool.shutdown(wait=False, cancel_futures=True)
        if hasattr(self, 'compare_id'):
            try: self.after_cancel(self.compare_id)
            except tk.TclError: pass
            del self.compare_id
        for clip in {self.full, self.original, self.steadied, self.processed}:
            if clip: clip.close()
