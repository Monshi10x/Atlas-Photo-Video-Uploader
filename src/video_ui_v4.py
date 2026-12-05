import json
from dataclasses import asdict,replace
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,colorchooser
from lazy import lazy_module  # heavy libraries load on first use
np = lazy_module('numpy')
from PIL import Image,ImageTk
from video_ui import VideoPanel as V3
from video_effects import Effects,mask_frame,pose,process_clip,plan_transforms,apply_transform
from colour_video import export_colour_loop
from legacy_ui import DATA
from theme import GOLD,style_toplevel,style_canvas,card_padding

STEADYING={'none':'None — keep the motion as filmed',
           'stabilize':'Stabilize — smooth position jitter, keep the deliberate rotation',
           'smart_aim':'Smart Aim — hold the tool’s axis vertical at a target point',
           'shaft':'Precision shaft lock — lock a straight shank to a fixed vertical axis'}


class TrackingDialog(tk.Toplevel):
    """Step 2 settings for Stabilize and Smart Aim: strength limits and the tracking target."""
    def __init__(self,panel):
        super().__init__(panel);self.panel=panel;self.title('Step 2 settings • Stabilize / Smart Aim');self.geometry('1050x760');style_toplevel(self);self.transient(panel.app)
        s=panel.saved_effects
        self.v={k:tk.StringVar(value=str(getattr(s,k))) for k in ('strength','smoothing','max_shift','max_angle','border_crop','target_x','target_y')}
        self.roi=[tk.StringVar(value=str(round(n,5))) for n in s.roi]
        footer=ttk.Frame(self,padding=12);footer.pack(side='bottom',fill='x')
        ttk.Button(footer,text='Preview mask / vertical aim',command=self.preview).pack(side='left');ttk.Button(footer,text='Save settings',style='Gold.TButton',command=self.apply).pack(side='right')
        body=ttk.Frame(self,padding=16);body.pack(fill='both',expand=True)
        group=ttk.LabelFrame(body,text='STRENGTH & SAFETY LIMITS',padding=card_padding(10,6));group.pack(fill='x',pady=5)
        row=ttk.Frame(group);row.pack(fill='x',pady=4)
        for k,label in [('strength','Strength %'),('smoothing','Smooth seconds'),('max_shift','Max shift %'),('max_angle','Max aim angle °'),('border_crop','Safety crop %')]:ttk.Label(row,text=label).pack(side='left',padx=(0,4));ttk.Entry(row,textvariable=self.v[k],width=6).pack(side='left',padx=(0,12))
        ttk.Label(group,text='Smooth seconds applies to Stabilize; Max aim angle to Smart Aim. All modes use rigid 2D alignment.',style='Muted.TLabel').pack(anchor='w')
        group=ttk.LabelFrame(body,text='TRACKING RECTANGLE & INITIAL TARGET',padding=card_padding(10,6));group.pack(fill='x',pady=5)
        ttk.Label(group,text='Tracking rectangle: normalized X, Y, Width, Height (0–1). Include the entire tool and its movement.').pack(anchor='w')
        row=ttk.Frame(group);row.pack(fill='x',pady=6)
        for label,var in zip(('X','Y','Width','Height'),self.roi):ttk.Label(row,text=label).pack(side='left',padx=(0,5));ttk.Entry(row,textvariable=var,width=7).pack(side='left',padx=(0,12))
        row=ttk.Frame(group);row.pack(fill='x')
        for k,label in [('target_x','Target X (0–1)'),('target_y','Target Y (0–1)')]:ttk.Label(row,text=label).pack(side='left');ttk.Entry(row,textvariable=self.v[k],width=7).pack(side='left',padx=7)
        ttk.Button(row,text='Capture initial tool location',command=self.capture).pack(side='left',padx=10)
        ttk.Label(group,text='−1 automatically uses the initial measured centre. Short/round silhouettes skip axis correction. The tool is found with the step 3 key colour and tolerance.',style='Muted.TLabel').pack(anchor='w',pady=4)
        self.canvas=style_canvas(tk.Canvas(body,height=210));self.canvas.pack(fill='both',expand=True,pady=8)
        self.note=ttk.Label(body,text='Preview shows the loop’s first frame / tool mask / vertical target.',style='Muted.TLabel');self.note.pack(side='bottom',anchor='w',before=self.canvas)
    def settings(self):
        s=replace(self.panel.recipe(validate=False),**{k:float(v.get()) for k,v in self.v.items()},roi=tuple(float(v.get()) for v in self.roi))
        s.validate();return s
    def capture(self):
        try:
            s=self.settings();im=np.asarray(self.panel.original.frame(0));p=pose(mask_frame(im,s))
            if p is None:raise ValueError('No tool found. Adjust the step 3 key colour/tolerance or the tracking rectangle.')
            self.v['target_x'].set(str(round(p[0][0]/im.shape[1],5)));self.v['target_y'].set(str(round(p[0][1]/im.shape[0],5)));self.preview()
        except Exception as e:messagebox.showerror('Initial target',str(e),parent=self)
    def preview(self):
        try:
            s=self.settings();rgb=np.asarray(self.panel.original.frame(0));alpha=mask_frame(rgb,s);p=pose(alpha)
            if p is None:raise ValueError('No target found. Adjust the step 3 key colour, tolerance or the rectangle.')
            aim=replace(s,smart_aim=True);matrices,_=plan_transforms([p],(rgb.shape[1],rgb.shape[0]),self.panel.original.fps,aim)
            ideal=Image.fromarray(apply_transform(rgb,alpha,matrices[0],'#404040',s.key_color)).convert('RGB')
            ims=[Image.fromarray(rgb),Image.fromarray((alpha*255).astype('uint8')).convert('RGB'),ideal];self.photos=[];self.canvas.delete('all');w=max(600,self.canvas.winfo_width());h=max(120,self.canvas.winfo_height())
            for i,(label,im) in enumerate(zip(('LOOP START','MASK','VERTICAL TARGET'),ims)):
                im.thumbnail((w//3-16,h-28));ph=ImageTk.PhotoImage(im);self.photos.append(ph);self.canvas.create_text((i+.5)*w/3,12,text=label,fill=GOLD);self.canvas.create_image((i+.5)*w/3,h/2+10,image=ph)
            self.note.configure(text=f'Initial axis {p[1]:.2f}° from vertical; centre {p[0][0]:.1f}, {p[0][1]:.1f} proxy px. Max-angle safety limit applies.')
        except Exception as e:messagebox.showerror('Mask preview',str(e),parent=self)
    def apply(self):
        try:s=self.settings()
        except Exception as e:messagebox.showerror('Step 2 settings',str(e),parent=self);return
        keys=('strength','smoothing','max_shift','max_angle','border_crop','target_x','target_y','roi')
        self.panel.store_settings({k:getattr(s,k) for k in keys});self.destroy()


class VideoPanel(V3):
    def __init__(self,parent,app):
        try:self.saved_effects=Effects(**json.loads((DATA/'video-effects.json').read_text()))
        except (OSError,ValueError,TypeError):self.saved_effects=Effects()
        super().__init__(parent,app)
    # --- Steps 2 and 3 ------------------------------------------------------------------
    def build_steps(self,step2,step3):
        s=self.saved_effects
        self.steady=tk.StringVar(value='shaft' if s.axis_lock else 'smart_aim' if s.smart_aim else 'stabilize' if s.stabilize else 'none')
        ttk.Label(step2,text='Choose one way to steady the tool. They can’t be combined: each replaces the others.',style='Muted.TLabel').pack(anchor='w',pady=(0,4))
        for key,label in STEADYING.items():ttk.Radiobutton(step2,text=label,value=key,variable=self.steady,command=self.steady_changed).pack(anchor='w',pady=1)
        row=ttk.Frame(step2);row.pack(fill='x',pady=(8,0))
        self.steady_settings=ttk.Button(row,text='Settings…',command=self.steady_dialog);self.steady_settings.pack(side='left')
        self.second_button=ttk.Button(row,text='Second pass…',command=self.second_dialog);self.second_button.pack(side='left',padx=8)
        self.compare_button=ttk.Button(row,text='Compare first / second pass',command=self.compare_passes);self.compare_button.pack(side='left')
        self.axis_status=ttk.Label(step2,text='',style='Muted.TLabel');self.axis_status.pack(anchor='w',pady=(6,0))
        self.bg_on=tk.BooleanVar(value=s.remove_background);self.transparent=tk.BooleanVar(value=s.background=='transparent')
        self.bg={k:tk.StringVar(value=str(getattr(s,k))) for k in ('key_color','background','tolerance','feather','edge')}
        if s.background=='transparent':self.bg['background'].set('#ffffff')
        ttk.Checkbutton(step3,text='Remove the background in every frame of the loop',variable=self.bg_on,command=self.background_changed).pack(anchor='w',pady=(0,4))
        self.bg_widgets=[]
        row=ttk.Frame(step3);row.pack(fill='x',pady=3)
        for key,label in [('key_color','Original background'),('background','Replacement colour')]:
            ttk.Label(row,text=label).pack(side='left');e=ttk.Entry(row,textvariable=self.bg[key],width=9);e.pack(side='left',padx=5)
            b=ttk.Button(row,text='Choose',command=lambda k=key:self.choose_colour(k));b.pack(side='left',padx=(0,10));self.bg_widgets+=[e,b]
        row=ttk.Frame(step3);row.pack(fill='x',pady=3)
        for key,label in [('tolerance','Colour tolerance'),('feather','Feather px')]:
            ttk.Label(row,text=label).pack(side='left');e=ttk.Entry(row,textvariable=self.bg[key],width=7);e.pack(side='left',padx=(5,12));self.bg_widgets.append(e)
        c=ttk.Checkbutton(row,text='Transparent background (exports ProRes 4444 MOV)',variable=self.transparent);c.pack(side='left',padx=(6,0));self.bg_widgets.append(c)
        ttk.Label(step3,text='Colour-seeded segmentation keeps the largest tool silhouette. Works best on a plain, contrasting background.',style='Muted.TLabel',wraplength=620).pack(anchor='w',pady=(2,6))
        row=ttk.Frame(step3);row.pack(fill='x',pady=(4,0))
        ttk.Button(row,text='Apply steps 2 & 3 to the loop',style='Gold.TButton',command=self.apply_steps).pack(side='left')
        ttk.Label(row,text='Processing px').pack(side='left',padx=(12,4));ttk.Entry(row,textvariable=self.bg['edge'],width=6).pack(side='left')
        ttk.Button(row,text='Original / processed',command=self.use_original).pack(side='left',padx=8)
        self.effect_status=ttk.Label(step3,text='',style='Gold.TLabel');self.effect_status.pack(anchor='w',pady=(6,0))
        self.steady_changed();self.background_changed();self.loop_changed()
    def steady_changed(self):
        mode=self.steady.get()
        self.steady_settings.configure(state='disabled' if mode=='none' else 'normal',text='Shaft lock settings…' if mode=='shaft' else 'Settings…')
        for b in (self.second_button,self.compare_button):b.configure(state='normal' if mode=='shaft' else 'disabled')
    def background_changed(self):
        for w in self.bg_widgets:w.configure(state='normal' if self.bg_on.get() else 'disabled')
    def choose_colour(self,key):
        c=colorchooser.askcolor(self.bg[key].get(),parent=self)[1]
        if c:self.bg[key].set(c)
    def recipe(self,validate=True):
        """The single processing recipe: step 2 choice + step 3 options + saved settings."""
        mode=self.steady.get()
        try:
            bg={'key_color':self.bg['key_color'].get().strip(),'background':'transparent' if self.transparent.get() else self.bg['background'].get().strip(),
                'tolerance':float(self.bg['tolerance'].get()),'feather':float(self.bg['feather'].get()),'edge':int(float(self.bg['edge'].get()))}
        except ValueError:raise ValueError('Step 3: tolerance, feather and processing px must be numbers.') from None
        s=replace(self.saved_effects,stabilize=mode=='stabilize',smart_aim=mode=='smart_aim',axis_lock=mode=='shaft',remove_background=self.bg_on.get(),**bg)
        if validate:s.validate()
        return s
    def store_settings(self,values):
        """Keep settings from a step 2 dialog in the recipe (and remember them)."""
        self.saved_effects=replace(self.saved_effects,**values)
        try:(DATA/'video-effects.json').write_text(json.dumps(asdict(self.saved_effects),indent=2))
        except OSError:pass
        self.app.status.set('Step 2 settings saved. Click Apply steps 2 & 3 to the loop to process it.')
    def needs_loop(self,action):
        if self.original is None:
            messagebox.showinfo(action,'Choose the loop first: find and check it in step 1, then click Use this loop.');return True
        return False
    def steady_dialog(self):
        if self.app.busy or self.needs_loop('Step 2 settings'):return
        self.stop()
        if self.steady.get()=='shaft':
            from shaft_ui import ShaftDialog
            ShaftDialog(self)
        elif self.steady.get()!='none':TrackingDialog(self)
    def shaft_dialog(self):
        self.steady.set('shaft');self.steady_changed();self.steady_dialog()
    def apply_steps(self):
        """Process the cut loop with steps 2 and 3 in one pass."""
        if self.app.busy or self.needs_loop('Apply steps 2 & 3'):return
        try:s=self.recipe()
        except ValueError as e:messagebox.showerror('Steps 2 & 3',str(e));return
        if not (s.stabilize or s.smart_aim or s.axis_lock or s.remove_background):
            self.stop()
            if self.processed:self.processed.close()
            self.processed=None;self.clip=self.original;self.saved_effects=s
            self.loop_changed();self.show_compare()
            self.app.status.set('Steps 2 and 3 are off, so the loop is used as cut. Continue to step 4 to export.');return
        self.apply_effects(s)
    def apply_effects(self,s):
        if self.app.busy:return
        self.stop();original=self.original
        self.app.run_job('Steps 2 & 3: tracking and processing the loop…',lambda:process_clip(original,s,lambda m:self.app.events.put(('log',m))),lambda clip:self.accept_processed(clip,s))
    def accept_processed(self,clip,s):
        if self.processed and getattr(clip,'first_pass',None) is not self.processed:self.processed.close()
        self.processed=clip;self.clip=clip;self.saved_effects=s
        try:(DATA/'video-effects.json').write_text(json.dumps(asdict(s),indent=2))
        except OSError:pass
        self.start.set('0');self.end.set(str(clip.count-1))
        shaft=clip.effect_report.get('shaft_lock');second=clip.effect_report.get('second_pass')
        tracking=(shaft or {}).get('advanced_tracking',{})
        self.axis_status.configure(text=(f'{s.axis_strategy} • {s.render_quality} • {tracking.get("fallback_frames",0)} mask fallbacks' if tracking else '')+(' • fixed vertical finish' if second and s.second_mode=='lock' else ''))
        self.loop_changed()
        self.app.status.set('Steps 2 & 3 applied to the loop. Check the join, then export in step 4.');self.show_compare()
        limited=(shaft or {}).get('safety_limited_frames',0)+(second or {}).get('safety_limited_frames',0)
        if limited:messagebox.showwarning('Stabilization safety limits',f'{limited} frame-limit events were recorded across the passes. Some movement may remain. Review the result and adjust the limits if needed.')
    def loop_changed(self):
        if not hasattr(self,'effect_status'):return
        if self.original is None:text='Step 1 first: cut a loop, then apply steps 2 & 3 to it.'
        elif self.processed is None:text='Loop as cut • steps 2 & 3 not applied'
        else:
            r=self.processed.effect_report;mode='two-pass shaft lock' if r.get('second_pass') else 'shaft lock' if r.get('shaft_lock') else 'Smart Aim' if self.processed.effects.smart_aim else 'stabilized' if self.processed.effects.stabilize else 'not steadied'
            bg=(' • background transparent' if self.processed.effects.background=='transparent' else ' • background replaced') if self.processed.effects.remove_background else ''
            view='showing processed' if self.clip is self.processed else 'showing loop as cut'
            text=f'Processed: {mode}{bg} • {r["tracked_frames"]}/{self.processed.count} frames tracked • {view}'
        self.effect_status.configure(text=text)
    def second_dialog(self):
        if self.app.busy:return
        if self.processed is None or not self.processed.effects.axis_lock:
            messagebox.showinfo('Second pass','Choose Precision shaft lock in step 2 and click Apply steps 2 & 3 to the loop first. The second pass reads that processed loop.');return
        if self.processed.effect_report.get('second_pass'):
            messagebox.showinfo('Second pass','Second pass is already applied. Use Compare first / second pass to inspect it. Reapply shaft lock to change its settings.');return
        self.stop()
        from jitter_ui import JitterDialog
        JitterDialog(self)
    def apply_second_pass(self,s):
        if self.app.busy or self.processed is None:return
        from jitter_pass import second_pass_clip
        self.stop();first=self.processed
        self.app.run_job('Second pass: analysing the completed first-pass video…',lambda:second_pass_clip(first,s,lambda m:self.app.events.put(('log',m))),lambda clip:self.accept_processed(clip,s))
    def compare_passes(self):
        if self.app.busy:return
        first=getattr(self.processed,'first_pass',None)
        if first is None:
            messagebox.showinfo('Compare passes','Complete both passes first.');return
        self.stop();self.clip=first if self.clip is self.processed else self.processed
        self.results.delete(*self.results.get_children());self.candidates=[];self.reset_crop()
        self.loop_changed();self.effect_status.configure(text='Showing first pass only' if self.clip is first else 'Showing second pass • final processed loop');self.show_compare()
    def use_original(self):
        if self.app.busy or self.original is None:return
        self.stop()
        self.clip=self.processed if self.clip is self.original and self.processed else self.original
        self.loop_changed();self.show_compare()
    def open(self):
        if self.app.busy:return
        path=filedialog.askopenfilename(title='Open original rotating product video',filetypes=[('Video','*.mp4 *.mov *.m4v *.avi *.mkv *.webm')])
        if not path:return
        self.stop()
        from video_core import VideoClip
        def done(clip):
            for old in {self.clip,self.full,self.original,self.processed}:
                if old:old.close()
            self.processed=None;self.original=None;self.full=clip;self.clip=clip;self.loop_source=None;self.set_loop_state(False);self.loop_changed();self.path.set(clip.path);self.start.set('0');self.end.set(str(min(clip.count-1,max(2,round(7*clip.fps)))));self.reset_crop();self.results.delete(*self.results.get_children());self.candidates=[]
            self.info.set(f'{clip.size[0]} × {clip.size[1]} • {clip.duration:.2f}s • {clip.fps:.4f} fps • {clip.count} frames');self.show_compare()
            self.app.status.set('Video ready. Find loop points, check the join, then click Use this loop.')
            self.axis_status.configure(text='')
        self.app.run_job('Preparing original video proxies…',lambda:VideoClip(path,lambda m:self.app.events.put(('log',m))),done)
    def export(self):
        if self.app.busy:return
        try:
            a,b=self.bounds();crop=tuple(int(self.crop[k].get()) for k in ('X','Y','Width','Height'));edge=int(self.edge.get());lx=int(self.logo_x.get());ly=int(self.logo_y.get());lw=float(self.logo_width.get());opacity=float(self.opacity.get());logo=self.app.vars['logo_path'].get() if self.logo_on.get() else ''
            if self.logo_on.get() and not Path(logo).is_file():raise ValueError('Choose the default logo or disable the logo overlay.')
        except ValueError as e:messagebox.showerror('Video export',str(e));return
        transparent=bool(getattr(self.clip,'effects',None) and self.clip.effects.remove_background and self.clip.effects.background=='transparent');ext='.mov' if transparent else '.mp4'
        dest=filedialog.asksaveasfilename(title='Export loop with alpha' if transparent else 'Export loop',defaultextension=ext,initialfile=Path(getattr(self.clip,'original_source',self.clip.path)).stem+' - LOOP'+ext,filetypes=[('ProRes 4444 MOV' if transparent else 'H.264 MP4','*'+ext)])
        if not dest:return
        self.stop();clip=self.clip
        recipe=self.app.vars['colour_json'].get()
        self.app.run_job('Grading, exporting and verifying loop…',lambda:export_colour_loop(clip,a,b,dest,recipe,crop,edge,logo,lw,lx,ly,opacity,progress=lambda m:self.app.events.put(('log',m))),lambda info:self.app.status.set(f'Exported {dest} • {info["output_frames"]} frames • {info["bytes"]/1e6:.2f} MB'))
    def close(self):
        for old in {self.full,self.original,self.processed}:
            if old and old is not self.clip:old.close()
        super().close()
