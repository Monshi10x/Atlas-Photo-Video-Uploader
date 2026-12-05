"""Video steps 2 and 3, each applied separately.

Step 2 steadies the cut loop (one choice: none / stabilize / Smart Aim / precision shaft
lock, plus the optional shaft-lock second pass). Step 3 removes the background from the
step 2 result (or the cut loop) with the same AI segmentation used for photos.
"""
import json
from dataclasses import asdict, replace
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser
from lazy import lazy_module  # heavy libraries load on first use
np = lazy_module('numpy')
from PIL import Image, ImageTk
from video_ui import VideoPanel as V3, STAGES, PREVIEW_EDGE
from video_effects import Effects, mask_frame, pose, process_clip, plan_transforms, apply_transform
from video_background import BackgroundSettings, ENGINES, remove_background_clip
from legacy_ui import DATA
from theme import GOLD, style_toplevel, style_canvas, card_padding

STEADYING = {'none': 'None — keep the motion as filmed',
             'stabilize': 'Stabilize — smooth position jitter, keep the deliberate rotation',
             'smart_aim': 'Smart Aim — hold the tool’s axis vertical at a target point',
             'shaft': 'Precision shaft lock — lock a straight shank to a fixed vertical axis'}
# Measured on this kind of PC. The AI models always run at their own 1024 px input, so their
# time per frame doesn't depend on the frame size; GrabCut and the colour key scale with area.
SECONDS_PER_FRAME = {'ai_fast': 1.1, 'ai_quality': 15.0, 'grabcut': 0.7, 'colour_key': 0.05}
MODEL_LOAD_SECONDS = {'ai_fast': 4, 'ai_quality': 21}


def estimate_seconds(engine, count, size):
    per = SECONDS_PER_FRAME[engine] * (1 if engine.startswith('ai_') else size[0] * size[1] / (1080 * 1080))
    return MODEL_LOAD_SECONDS.get(engine, 0) + per * count
BACKGROUND_FILE = DATA / 'video-background.json'


class TrackingDialog(tk.Toplevel):
    """Step 2 settings for Stabilize and Smart Aim: tool detection, strength limits and target."""
    def __init__(self, panel):
        super().__init__(panel); self.panel = panel; self.title('Step 2 settings • Stabilize / Smart Aim'); self.geometry('1050x800'); style_toplevel(self); self.transient(panel.app)
        s = panel.saved_effects
        self.v = {k: tk.StringVar(value=str(getattr(s, k))) for k in ('strength', 'smoothing', 'max_shift', 'max_angle', 'border_crop', 'target_x', 'target_y', 'key_color', 'tolerance')}
        self.roi = [tk.StringVar(value=str(round(n, 5))) for n in s.roi]
        footer = ttk.Frame(self, padding=12); footer.pack(side='bottom', fill='x')
        ttk.Button(footer, text='Preview mask / vertical aim', command=self.preview).pack(side='left')
        ttk.Button(footer, text='Save settings', style='Gold.TButton', command=self.apply).pack(side='right')
        body = ttk.Frame(self, padding=16); body.pack(fill='both', expand=True)
        group = ttk.LabelFrame(body, text='TOOL DETECTION', padding=card_padding(10, 6)); group.pack(fill='x', pady=5)
        row = ttk.Frame(group); row.pack(fill='x', pady=4)
        ttk.Label(row, text='Background colour').pack(side='left'); ttk.Entry(row, textvariable=self.v['key_color'], width=9).pack(side='left', padx=5)
        ttk.Button(row, text='Choose', command=self.choose).pack(side='left', padx=(0, 14))
        ttk.Label(row, text='Colour tolerance').pack(side='left'); ttk.Entry(row, textvariable=self.v['tolerance'], width=6).pack(side='left', padx=5)
        ttk.Label(group, text='Used only to track where the tool is for steadying. Background removal is step 3.', style='Muted.TLabel').pack(anchor='w')
        group = ttk.LabelFrame(body, text='STRENGTH & SAFETY LIMITS', padding=card_padding(10, 6)); group.pack(fill='x', pady=5)
        row = ttk.Frame(group); row.pack(fill='x', pady=4)
        for k, label in [('strength', 'Strength %'), ('smoothing', 'Smooth seconds'), ('max_shift', 'Max shift %'), ('max_angle', 'Max aim angle °'), ('border_crop', 'Safety crop %')]:
            ttk.Label(row, text=label).pack(side='left', padx=(0, 4)); ttk.Entry(row, textvariable=self.v[k], width=6).pack(side='left', padx=(0, 12))
        ttk.Label(group, text='Smooth seconds applies to Stabilize; Max aim angle to Smart Aim. All modes use rigid 2D alignment.', style='Muted.TLabel').pack(anchor='w')
        group = ttk.LabelFrame(body, text='TRACKING RECTANGLE & INITIAL TARGET', padding=card_padding(10, 6)); group.pack(fill='x', pady=5)
        ttk.Label(group, text='Tracking rectangle: normalized X, Y, Width, Height (0–1). Include the entire tool and its movement.').pack(anchor='w')
        row = ttk.Frame(group); row.pack(fill='x', pady=6)
        for label, var in zip(('X', 'Y', 'Width', 'Height'), self.roi):
            ttk.Label(row, text=label).pack(side='left', padx=(0, 5)); ttk.Entry(row, textvariable=var, width=7).pack(side='left', padx=(0, 12))
        row = ttk.Frame(group); row.pack(fill='x')
        for k, label in [('target_x', 'Target X (0–1)'), ('target_y', 'Target Y (0–1)')]:
            ttk.Label(row, text=label).pack(side='left'); ttk.Entry(row, textvariable=self.v[k], width=7).pack(side='left', padx=7)
        ttk.Button(row, text='Capture initial tool location', command=self.capture).pack(side='left', padx=10)
        ttk.Label(group, text='−1 automatically uses the initial measured centre. Short/round silhouettes skip axis correction.', style='Muted.TLabel').pack(anchor='w', pady=4)
        self.canvas = style_canvas(tk.Canvas(body, height=210)); self.canvas.pack(fill='both', expand=True, pady=8)
        self.note = ttk.Label(body, text='Preview shows the loop’s first frame / tool mask / vertical target.', style='Muted.TLabel'); self.note.pack(side='bottom', anchor='w', before=self.canvas)

    def choose(self):
        c = colorchooser.askcolor(self.v['key_color'].get(), parent=self)[1]
        if c: self.v['key_color'].set(c)

    def settings(self):
        values = {k: (v.get().strip() if k == 'key_color' else float(v.get())) for k, v in self.v.items()}
        s = replace(self.panel.step2_recipe(validate=False), **values, roi=tuple(float(v.get()) for v in self.roi))
        s.validate(); return s

    def capture(self):
        try:
            s = self.settings(); im = np.asarray(self.panel.original.frame(0)); p = pose(mask_frame(im, s))
            if p is None: raise ValueError('No tool found. Adjust the background colour/tolerance or the tracking rectangle.')
            self.v['target_x'].set(str(round(p[0][0] / im.shape[1], 5))); self.v['target_y'].set(str(round(p[0][1] / im.shape[0], 5))); self.preview()
        except Exception as e: messagebox.showerror('Initial target', str(e), parent=self)

    def preview(self):
        try:
            s = self.settings(); rgb = np.asarray(self.panel.original.frame(0)); alpha = mask_frame(rgb, s); p = pose(alpha)
            if p is None: raise ValueError('No target found. Adjust the background colour, tolerance or the rectangle.')
            aim = replace(s, smart_aim=True); matrices, _ = plan_transforms([p], (rgb.shape[1], rgb.shape[0]), self.panel.original.fps, aim)
            ideal = Image.fromarray(apply_transform(rgb, alpha, matrices[0], '#404040', s.key_color)).convert('RGB')
            ims = [Image.fromarray(rgb), Image.fromarray((alpha * 255).astype('uint8')).convert('RGB'), ideal]; self.photos = []; self.canvas.delete('all')
            w = max(600, self.canvas.winfo_width()); h = max(120, self.canvas.winfo_height())
            for i, (label, im) in enumerate(zip(('LOOP START', 'TOOL MASK', 'VERTICAL TARGET'), ims)):
                im.thumbnail((w // 3 - 16, h - 28)); ph = ImageTk.PhotoImage(im); self.photos.append(ph)
                self.canvas.create_text((i + .5) * w / 3, 12, text=label, fill=GOLD); self.canvas.create_image((i + .5) * w / 3, h / 2 + 10, image=ph)
            self.note.configure(text=f'Initial axis {p[1]:.2f}° from vertical; centre {p[0][0]:.1f}, {p[0][1]:.1f} proxy px. Max-angle safety limit applies.')
        except Exception as e: messagebox.showerror('Mask preview', str(e), parent=self)

    def apply(self):
        try: s = self.settings()
        except Exception as e: messagebox.showerror('Step 2 settings', str(e), parent=self); return
        keys = ('strength', 'smoothing', 'max_shift', 'max_angle', 'border_crop', 'target_x', 'target_y', 'roi', 'key_color', 'tolerance')
        self.panel.store_settings({k: getattr(s, k) for k in keys}); self.destroy()


class VideoPanel(V3):
    def __init__(self, parent, app):
        try: self.saved_effects = Effects(**json.loads((DATA / 'video-effects.json').read_text()))
        except (OSError, ValueError, TypeError): self.saved_effects = Effects()
        try: self.saved_background = BackgroundSettings(**json.loads(BACKGROUND_FILE.read_text()))
        except (OSError, ValueError, TypeError): self.saved_background = BackgroundSettings()
        super().__init__(parent, app)

    # --- Layout ----------------------------------------------------------------------
    def build_steps(self, step2, step3):
        s = self.saved_effects
        self.steady = tk.StringVar(value='shaft' if s.axis_lock else 'smart_aim' if s.smart_aim else 'stabilize' if s.stabilize else 'none')
        ttk.Label(step2, text='Choose one way to steady the tool (they replace each other), then apply it and check the preview before step 3.',
                  style='Muted.TLabel', wraplength=640).pack(anchor='w', pady=(0, 4))
        for key, label in STEADYING.items():
            ttk.Radiobutton(step2, text=label, value=key, variable=self.steady, command=self.steady_changed).pack(anchor='w', pady=1)
        row = ttk.Frame(step2); row.pack(fill='x', pady=(8, 0))
        ttk.Button(row, text='Apply step 2', style='Gold.TButton', command=self.apply_step2).pack(side='left')
        self.steady_settings = ttk.Button(row, text='Settings…', command=self.steady_dialog); self.steady_settings.pack(side='left', padx=8)
        self.second_button = ttk.Button(row, text='Second pass…', command=self.second_dialog); self.second_button.pack(side='left')
        self.compare_button = ttk.Button(row, text='Compare passes', command=self.compare_passes); self.compare_button.pack(side='left', padx=8)
        self.step2_status = ttk.Label(step2, text='', style='Muted.TLabel', wraplength=640); self.step2_status.pack(anchor='w', pady=(6, 0))

        b = self.saved_background
        self.bg_on = tk.BooleanVar(value=True)
        self.bg = {k: tk.StringVar(value=str(getattr(b, k))) for k in ('threshold', 'grow', 'softness', 'key_color', 'tolerance')}
        self.bg_colour = tk.StringVar(value='#ffffff' if b.background == 'transparent' else b.background)
        self.transparent = tk.BooleanVar(value=b.background == 'transparent'); self.smooth = tk.BooleanVar(value=b.smooth)
        self.engine = tk.StringVar(value=ENGINES[b.engine])
        ttk.Checkbutton(step3, text='Remove the background (export uses step 3 when ticked)', variable=self.bg_on, command=self.background_changed).pack(anchor='w', pady=(0, 4))
        self.bg_widgets = []
        row = ttk.Frame(step3); row.pack(fill='x', pady=3)
        ttk.Label(row, text='Method').pack(side='left', padx=(0, 5))
        box = ttk.Combobox(row, textvariable=self.engine, values=list(ENGINES.values()), state='readonly', width=34); box.pack(side='left'); self.bg_widgets.append(box)
        box.bind('<<ComboboxSelected>>', lambda e: self.background_changed())
        row = ttk.Frame(step3); row.pack(fill='x', pady=3)
        for key, label, width in [('threshold', 'Threshold', 5), ('grow', 'Grow / shrink px', 4), ('softness', 'Edge softness px', 4)]:
            ttk.Label(row, text=label).pack(side='left'); e = ttk.Entry(row, textvariable=self.bg[key], width=width); e.pack(side='left', padx=(5, 12)); self.bg_widgets.append(e)
        c = ttk.Checkbutton(row, text='Reduce flicker', variable=self.smooth); c.pack(side='left'); self.bg_widgets.append(c)
        self.key_row = ttk.Frame(step3)
        ttk.Label(self.key_row, text='Original background').pack(side='left'); e = ttk.Entry(self.key_row, textvariable=self.bg['key_color'], width=9); e.pack(side='left', padx=5); self.bg_widgets.append(e)
        ttk.Label(self.key_row, text='Tolerance').pack(side='left', padx=(8, 0)); e = ttk.Entry(self.key_row, textvariable=self.bg['tolerance'], width=5); e.pack(side='left', padx=5); self.bg_widgets.append(e)
        self.replace_row = row = ttk.Frame(step3); row.pack(fill='x', pady=3)
        ttk.Label(row, text='Replacement colour').pack(side='left'); e = ttk.Entry(row, textvariable=self.bg_colour, width=9); e.pack(side='left', padx=5); self.bg_widgets.append(e)
        b2 = ttk.Button(row, text='Choose', command=self.choose_colour); b2.pack(side='left', padx=(0, 10)); self.bg_widgets.append(b2)
        c = ttk.Checkbutton(row, text='Transparent (ProRes 4444 MOV)', variable=self.transparent); c.pack(side='left'); self.bg_widgets.append(c)
        ttk.Label(step3, text='Same AI as photo background removal, run on every frame of the loop locally. Higher threshold removes more; shrink the edge if a halo remains.',
                  style='Muted.TLabel', wraplength=640).pack(anchor='w', pady=(2, 6))
        row = ttk.Frame(step3); row.pack(fill='x')
        ttk.Label(row, text='Frame').pack(side='left'); spin = self.frame_spinbox(row); spin.pack(side='left', padx=(4, 6)); self.bg_widgets.append(spin)
        self.apply3_frame = ttk.Button(row, text='Apply Step 3 to Frame', command=lambda: __import__('full_output').step3_frame(self))
        self.apply3_frame.pack(side='left', padx=(0, 8))
        self.apply3 = ttk.Button(row, text='Apply step 3', style='Gold.TButton', command=self.apply_step3); self.apply3.pack(side='left')
        self.estimate = ttk.Label(row, text='', style='Muted.TLabel'); self.estimate.pack(side='left', padx=10)
        ttk.Label(step3, text='Apply Step 3 to Frame shows the chosen frame at final quality, so you can settle the settings before running them on every frame.',
                  style='Muted.TLabel', wraplength=640).pack(anchor='w', pady=(4, 0))
        self.tested = None   # (settings, frame) last tried with Apply Step 3 to Frame
        self.step3_status = ttk.Label(step3, text='', style='Muted.TLabel', wraplength=640); self.step3_status.pack(anchor='w', pady=(6, 0))
        self.steady_changed(); self.background_changed()

    def steady_changed(self):
        mode = self.steady.get()
        self.steady_settings.configure(state='disabled' if mode == 'none' else 'normal', text='Shaft lock settings…' if mode == 'shaft' else 'Settings…')
        for b in (self.second_button, self.compare_button): b.configure(state='normal' if mode == 'shaft' else 'disabled')

    def engine_key(self):
        return next(k for k, v in ENGINES.items() if v == self.engine.get())

    def background_changed(self):
        on = self.bg_on.get()
        for w in self.bg_widgets: w.configure(state=('readonly' if isinstance(w, ttk.Combobox) else 'normal') if on else 'disabled')
        for b in (self.apply3, self.apply3_frame): b.configure(state='normal' if on else 'disabled')
        self.sync_frame_spins()
        if self.engine_key() == 'colour_key':
            if not self.key_row.winfo_manager(): self.key_row.pack(fill='x', pady=3, before=self.replace_row)
        elif self.key_row.winfo_manager(): self.key_row.pack_forget()
        self.update_estimate(); self.update_export_note()

    def choose_colour(self):
        c = colorchooser.askcolor(self.bg_colour.get(), parent=self)[1]
        if c: self.bg_colour.set(c)

    # --- Recipes ---------------------------------------------------------------------
    def step2_recipe(self, validate=True):
        """Step 2 only: the chosen steadying (background removal is step 3)."""
        mode = self.steady.get(); loop = self.original
        edge = min(2160, max(loop.size)) if loop else self.saved_effects.edge
        s = replace(self.saved_effects, stabilize=mode == 'stabilize', smart_aim=mode == 'smart_aim', axis_lock=mode == 'shaft', remove_background=False, edge=edge)
        if validate: s.validate()
        return s

    def recipe(self, validate=True):  # older name, used by the shaft-lock dialog
        return self.step2_recipe(validate)

    def step3_settings(self):
        try:
            s = BackgroundSettings(engine=self.engine_key(), threshold=int(float(self.bg['threshold'].get())), grow=int(float(self.bg['grow'].get())),
                                   softness=int(float(self.bg['softness'].get())), background='transparent' if self.transparent.get() else self.bg_colour.get().strip(),
                                   smooth=self.smooth.get(), key_color=self.bg['key_color'].get().strip(), tolerance=float(self.bg['tolerance'].get()))
        except ValueError: raise ValueError('Step 3: threshold, grow, softness and tolerance must be numbers.') from None
        s.validate(); return s

    def store_settings(self, values):
        """Keep settings from a step 2 dialog (and remember them)."""
        self.saved_effects = replace(self.saved_effects, **values)
        try: (DATA / 'video-effects.json').write_text(json.dumps(asdict(self.saved_effects), indent=2))
        except OSError: pass
        self.app.status.set('Step 2 settings saved. Click Apply step 2 to process the loop.')

    def needs_loop(self, action):
        if self.original is None:
            messagebox.showinfo(action, 'Cut the loop first: find and check it in step 1, then click Use this loop.'); return True
        return False

    # --- Step 2 --------------------------------------------------------------------------
    def steady_dialog(self):
        if self.app.busy or self.needs_loop('Step 2 settings'): return
        self.stop(redraw=False)
        if self.steady.get() == 'shaft':
            from shaft_ui import ShaftDialog
            ShaftDialog(self)
        elif self.steady.get() != 'none': TrackingDialog(self)

    def apply_step2(self):
        if self.app.busy or self.needs_loop('Apply step 2'): return
        if self.processed and not messagebox.askyesno('Apply step 2', 'Re-applying step 2 discards the current step 3 result (it was made from the previous step 2). Continue?'): return
        try: s = self.step2_recipe()
        except ValueError as e: messagebox.showerror('Step 2', str(e)); return
        self.stop(redraw=False)
        if not (s.stabilize or s.smart_aim or s.axis_lock):
            self.drop_stage('processed'); self.drop_stage('steadied'); self.saved_effects = s
            self.refresh_stages(STAGES[1]); self.app.status.set('Step 2 set to None: the loop is used as cut. Continue with step 3 or export.'); return
        original = self.original
        self.app.run_job('Step 2: tracking and steadying the loop…', lambda: process_clip(original, s, lambda m: self.app.events.put(('log', m))),
                         lambda clip: self.accept_step2(clip, s))

    def accept_step2(self, clip, s):
        self.drop_stage('processed')
        if self.steadied and getattr(clip, 'first_pass', None) is not self.steadied: self.steadied.close()
        self.steadied = clip; self.saved_effects = s
        try: (DATA / 'video-effects.json').write_text(json.dumps(asdict(s), indent=2))
        except OSError: pass
        self.reset_crop(clip); self.refresh_stages(STAGES[2])
        self.app.status.set('Step 2 applied. Check the preview (play the loop), then continue with step 3 or export.')
        r = clip.effect_report; shaft = r.get('shaft_lock'); second = r.get('second_pass')
        limited = (shaft or {}).get('safety_limited_frames', 0) + (second or {}).get('safety_limited_frames', 0)
        if limited: messagebox.showwarning('Steadying safety limits', f'{limited} frame-limit events were recorded. Some movement may remain. Review the result and adjust the limits if needed.')

    def second_dialog(self):
        if self.app.busy: return
        if self.steadied is None or not self.steadied.effects.axis_lock:
            messagebox.showinfo('Second pass', 'Apply step 2 with Precision shaft lock first. The second pass reads that result.'); return
        if self.steadied.effect_report.get('second_pass'):
            messagebox.showinfo('Second pass', 'The second pass is already applied. Use Compare passes to inspect it, or apply step 2 again to change it.'); return
        self.stop(redraw=False)
        from jitter_ui import JitterDialog
        JitterDialog(self)

    def apply_second_pass(self, s):
        if self.app.busy or self.steadied is None: return
        from jitter_pass import second_pass_clip
        self.stop(redraw=False); first = self.steadied
        self.app.run_job('Second pass: analysing the step 2 result…', lambda: second_pass_clip(first, s, lambda m: self.app.events.put(('log', m))),
                         lambda clip: self.accept_step2(clip, s))

    def compare_passes(self):
        if self.app.busy: return
        first = getattr(self.steadied, 'first_pass', None)
        if first is None: messagebox.showinfo('Compare passes', 'Apply step 2 with shaft lock and run the second pass first.'); return
        self.stop(redraw=False); showing_first = self.clip is first
        self.clip = self.steadied if showing_first else first
        if not getattr(self.clip, 'preview_thread', None): self.clip.start_preview(PREVIEW_EDGE, on_ready=lambda c: self.app.events.put(('call', self.redraw)))
        self.step2_status.configure(text='Preview: second pass (final step 2 result)' if showing_first else 'Preview: first pass only (before the second pass)')
        self.redraw()

    # --- Step 3 --------------------------------------------------------------------------
    def step3_source(self):
        return self.steadied or self.original

    def update_estimate(self):
        source = self.step3_source() if hasattr(self, 'original') else None
        if not source or not self.bg_on.get(): self.estimate.configure(text=''); return
        seconds = estimate_seconds(self.engine_key(), source.count, source.size)
        self.estimate.configure(text=f'About {self.duration_text(seconds)} for {source.count} frames')

    @staticmethod
    def duration_text(seconds):
        return f'{max(1, round(seconds))} s' if seconds < 90 else f'{seconds / 60:.0f} min'

    def apply_step3(self):
        if self.app.busy or self.needs_loop('Apply step 3'): return
        try: s = self.step3_settings()
        except ValueError as e: messagebox.showerror('Step 3', str(e)); return
        source = self.step3_source()
        seconds = estimate_seconds(s.engine, source.count, source.size)
        untested = not self.tested or self.tested[0] != s
        if untested or seconds > 180:
            notes = []
            if untested: notes.append("These settings haven't been checked on a frame yet. Apply Step 3 to Frame shows one frame at final quality first.")
            if seconds > 180: notes.append(f'{ENGINES[s.engine]} on {source.count} frames will take about {self.duration_text(seconds)}. '
                                           'Fast AI, a lower loop frame rate or a smaller working size (step 1) are quicker.')
            if not messagebox.askyesno('Apply step 3', '\n\n'.join(notes) + f'\n\nApply step 3 to all {source.count} frames?'): return
        self.saved_background = s
        try: BACKGROUND_FILE.write_text(json.dumps(asdict(s), indent=2))
        except OSError: pass
        self.stop(redraw=False)
        self.app.run_job(f'Step 3: removing the background ({ENGINES[s.engine].split(" (")[0]})…',
                         lambda: remove_background_clip(source, s, lambda m: self.app.events.put(('log', m)), PREVIEW_EDGE),
                         self.accept_step3)

    def frame_tested(self, settings, index):
        """Remember which step 3 settings were checked on a frame (Apply step 3 asks otherwise)."""
        self.tested = (settings, index); self.stages_changed()

    def accept_step3(self, clip):
        self.drop_stage('processed'); self.processed = clip; self.reset_crop(clip); self.refresh_stages(STAGES[3])
        self.app.status.set('Step 3 applied. Check the preview, then export in step 4.')

    # --- Stage bookkeeping -----------------------------------------------------------
    def drop_stage(self, name):
        clip = getattr(self, name)
        if clip is not None:
            clip.close(); setattr(self, name, None)

    def export_clip(self):
        if self.processed and getattr(self, 'bg_on', None) is not None and self.bg_on.get(): return self.processed
        return self.steadied or self.original or self.full

    def stages_changed(self):
        if not hasattr(self, 'step2_status'): return
        if self.original is None: two = 'Cut the loop in step 1 first.'
        elif self.steadied is None: two = 'Not applied: the loop is used as cut.'
        else:
            r = self.steadied.effect_report; e = self.steadied.effects
            mode = 'two-pass shaft lock' if r.get('second_pass') else 'shaft lock' if r.get('shaft_lock') else 'Smart Aim' if e.smart_aim else 'Stabilize'
            two = f'Applied: {mode} • {r.get("tracked_frames", self.steadied.count)}/{self.steadied.count} frames tracked.'
        self.step2_status.configure(text=two, style='Gold.TLabel' if self.steadied else 'Muted.TLabel')
        if self.original is None: three = 'Cut the loop in step 1 first.'
        elif self.processed is None: three = 'Not applied.' + (' It will use the step 2 result.' if self.steadied else ' It will use the loop as cut.')
        else:
            b = self.processed.background_settings
            three = f'Applied: {ENGINES[b.engine].split(" (")[0]} • ' + ('transparent' if b.background == 'transparent' else f'background {b.background}') + f' • {self.processed.count} frames.'
        if getattr(self, 'tested', None) and self.original is not None: three += f' Settings last checked on frame {self.tested[1]}.'
        self.step3_status.configure(text=three, style='Gold.TLabel' if self.processed else 'Muted.TLabel')
        self.update_estimate()
