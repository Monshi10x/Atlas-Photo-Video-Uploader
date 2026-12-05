import sys
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from studio_v3 import App as V4
from colour_ui import ColourEditor
import project

class App(V4):
 def __init__(self):
  super().__init__();self.title('Atlas Tools | Photo & Video Studio 6.1')
  # Colour Studio lives in the app header so the photo workspace keeps its height for the list and preview.
  ttk.Button(self.header,text='Colour Studio • Photo & Video',style='Canvas.TButton',command=lambda:self.edit_colour(self.colour_source())).pack(side='right',padx=(0,24))
  ttk.Button(self.video.colour_slot,text='Colour Studio…',command=lambda:self.edit_colour('video')).pack(side='left')
  self.vars['colour_json'].trace_add('write',lambda *a:self.schedule_preview())
  for key in ('background_mode','background_colour','background_apply_all','background_engine','background_threshold','background_grow','background_edge_softness','background_mainshot_trim'):self.vars[key].trace_add('write',lambda *a:self.schedule_preview())
  self.colour_editor=None
  ttk.Button(self.header,text='Save project',style='Canvas.TButton',command=self.save_project).pack(side='right',padx=(0,8))
  ttk.Button(self.header,text='Open project…',style='Canvas.TButton',command=self.open_project).pack(side='right',padx=(0,8))
  self.project_file=None
  # Reset sits at the far right of the header (packed before the right-most label).
  right=[w for w in self.header.pack_slaves() if w.pack_info().get('side')=='right']
  self.reset_button=ttk.Button(self.header,text='Reset',style='Canvas.TButton',command=self.reset_all)
  self.reset_button.pack(side='right',padx=(16,0),before=right[0] if right else None)
  # The PREPARE / REVIEW / PUBLISH tagline gives way when the header is too narrow for everything.
  self.tagline=right[0] if right and isinstance(right[0],ttk.Label) else None
  if self.tagline is not None:self.header.bind('<Configure>',lambda e:self.fit_header(),add='+')
  from status_progress import StatusProgress
  self.status_progress=StatusProgress(self)
  # Per-user Windows setup in the background: .AtlasPhotoStudio file type and the Start-menu shortcut (both with icons).
  self.after(1500,lambda:__import__('threading').Thread(target=lambda:(project.register_file_type(),__import__('app_icon').ensure_start_menu_shortcut()),daemon=True).start())
  opened=[a for a in sys.argv[1:] if a.lower().endswith(project.EXT.lower())]
  if opened:self.after(700,lambda:self.open_project(opened[0]))
 def colour_source(self):
  """The header button grades what's on screen: the video on the Video tab, else the selected photo."""
  tabs=self.work.master
  return 'video' if tabs.select()==str(self.video) else 'photo'
 def edit_colour(self,source):
  if self.busy:return
  if self.colour_editor is not None:
   try:
    if self.colour_editor.winfo_exists():
     if self.colour_editor.source==source:self.colour_editor.lift();return
     self.colour_editor.close()   # open for the other source (photo <-> video)
   except Exception:pass
  self.colour_editor=ColourEditor(self,source)

 # --- Projects (.AtlasPhotoStudio) ----------------------------------------------------
 def after_export(self):
  """Every photo or video export also saves the project next to the exported files."""
  try:
   path=project.save(self);self.project_file=str(path)
   self.status.set(self.status.get()+f' Project saved: {path.name}')
  except Exception as e:
   self.status.set(self.status.get()+f' (Project not saved: {e})')
 def save_project(self):
  if self.busy:return
  try:default=project.project_path(self)
  except Exception:default=Path.home()/('Untitled'+project.EXT)
  start=Path(self.project_file) if self.project_file else default
  path=filedialog.asksaveasfilename(title='Save project',defaultextension=project.EXT,initialdir=str(start.parent),initialfile=start.name,
                                    filetypes=[('Atlas Photo Studio project','*'+project.EXT)])
  if not path:return
  try:path=project.save(self,path);self.project_file=str(path);self.status.set(f'Project saved: {path}')
  except Exception as e:messagebox.showerror('Save project',str(e))
 def open_project(self,path=None):
  if self.busy:return
  path=path or filedialog.askopenfilename(title='Open project',filetypes=[('Atlas Photo Studio project','*'+project.EXT)])
  if not path:return
  try:data=project.load(path)
  except ValueError as e:messagebox.showerror('Open project',str(e));return
  if (self.photos or self.video.full) and not messagebox.askyesno('Open project',f'Open {Path(path).name}?\n\nIt replaces the current photo list'+(' and video.' if data.get('video') else '.')):return
  project.relink_near(data,path)
  while project.missing(data):
   lost=project.missing(data)
   names='\n'.join(f'{label}: {r["path"]}' for label,r in lost[:8])+('\n…' if len(lost)>8 else '')
   if not messagebox.askyesno('Relink missing files',f'{len(lost)} file(s) used by this project were not found:\n\n{names}\n\n'
                              'Choose a folder to search for them (subfolders included)?\n\nNo opens the project without them.'):break
   folder=filedialog.askdirectory(title='Folder to search for the missing files')
   if not folder:break
   self.status.set('Searching for the missing files…');self.update_idletasks()
   if project.relink(data,folder)==0:messagebox.showinfo('Relink','None of the missing files were found in that folder.')
  self.apply_project(data,path)
 def apply_project(self,data,path):
  lost={r['path'] for _,r in project.missing(data)};notes=[]
  settings=data.get('settings',{})
  for key,var in self.vars.items():
   if key in settings:var.set(str(settings[key]))
  if 'square' in settings:self.square.set(bool(settings['square']))
  self.name.set(data.get('product_name') or '')
  self.product=data.get('shopify_product')
  if self.product and hasattr(self,'product_label'):self.product_label.configure(text='Upload target: '+self.product['title']+'  |  '+self.product['handle'])
  self.photos=[{'path':p['file']['path'],'view':p['view'],'use':bool(p['use'])} for p in data.get('photos',[]) if p['file']['path'] not in lost]
  self.exports=[];self.export_signature=None;self.edit_view_path=None;self.project_file=str(path)
  self.refresh();self.preview()
  if lost:notes.append(f'{len(lost)} missing file(s) left out')
  if project.changed(data):notes.append(f'{len(project.changed(data))} file(s) changed since the project was saved')
  video=data.get('video')
  summary=f'Project opened: {Path(path).name} • {len(self.photos)} photos'+(' • '+'; '.join(notes) if notes else '')
  if video and video['source']['path'] not in lost:
   self.work.master.select(self.video);self.restore_video(video,summary)
  else:
   self.status.set(summary+('.' if not video else ' • the video was not found, so it was not restored.'))
 def restore_video(self,saved,summary):
  """Reopen the source video and redo steps 1 and 2 in order; restore step 3 and 4 settings."""
  v=self.video;stop=[]
  def opened():
   if v.full is None or Path(v.full.path).resolve()!=Path(saved['source']['path']).resolve():stop.append('the video could not be opened');return False
   v.start.set(str(saved['start']));v.end.set(str(saved['end']))
   for var,box,key in ((v.loop_fps,v.fps_box,'loop_fps'),(v.loop_size,v.size_box,'loop_size')):
    if saved.get(key) in [str(x) for x in box.cget('values')]:var.set(saved[key])
   if saved.get('loop_cut'):v.use_loop()
  def step2():
   if saved.get('loop_cut') and v.original is None:stop.append('the loop could not be cut');return False
   from video_effects import Effects
   from dataclasses import fields
   st=saved.get('step2',{});known={f.name for f in fields(Effects)}
   try:v.saved_effects=Effects(**{k:val for k,val in st.get('effects',{}).items() if k in known})
   except TypeError:pass
   v.steady.set(st.get('mode','none'));v.steady_changed()
   if st.get('applied') and st.get('mode')!='none' and v.original is not None:v.apply_step2()
  def step3():
   from video_background import ENGINES
   st=saved.get('step3',{})
   for key,var in v.bg.items():
    if key in st:var.set(str(st[key]))
   if st.get('engine') in ENGINES:v.engine.set(ENGINES[st['engine']])
   v.bg_colour.set(st.get('background_colour',v.bg_colour.get()));v.transparent.set(bool(st.get('transparent')));v.smooth.set(bool(st.get('smooth',True)))
   v.bg_on.set(bool(st.get('on',True)));v.background_changed()
  def step4():
   st=saved.get('step4',{})
   for key in ('edge','logo_corner','logo_x','logo_y','logo_width','opacity','proportion'):
    if key in st:getattr(v,key).set(str(st[key]))
   v.logo_on.set(bool(st.get('logo_on',True)))
   clip=v.export_clip();crop=st.get('crop') or []
   if clip and len(crop)==4 and crop[0]+crop[2]<=clip.size[0] and crop[1]+crop[3]<=clip.size[1]:v.set_crop(crop)
   else:v.reset_crop()
   v.redraw()
  def finished():
   todo=[]
   if stop:self.status.set(summary+' • video not restored: '+stop[0]+'.');return
   if saved.get('step2',{}).get('second_pass'):todo.append('run Second pass… again (step 2)')
   if saved.get('step3',{}).get('applied') and saved.get('step3',{}).get('on'):todo.append('click Apply step 3 to redo the background removal')
   self.status.set(summary+' • video restored'+(' — to finish: '+'; '.join(todo) if todo else '')+'.')
  self.run_steps([lambda:v.open_path(saved['source']['path']),opened,step2,step3,step4],finished)
 def run_steps(self,steps,done):
  """Run ``steps`` in order, each once the previous one's background job has finished."""
  def go(i=0):
   if self.busy:self.after(150,lambda:go(i));return
   if i>=len(steps):done();return
   if steps[i]() is False:done();return
   self.after(150,lambda:go(i+1))
  go()

 def fit_header(self):
  others=[w for w in self.header.pack_slaves() if w is not self.tagline]
  need=sum(w.winfo_reqwidth() for w in others)+self.tagline.winfo_reqwidth()+40+24*len(others)
  shown=bool(self.tagline.winfo_manager())
  if need>self.header.winfo_width():
   if shown:self.tagline.pack_forget()
  elif not shown:self.tagline.pack(side='right',after=self.reset_button)
 def reset_all(self):
  """Clear the photos, video and product for the next round. Settings are kept."""
  if self.busy:messagebox.showinfo('Reset','Wait for the current operation to finish first.');return
  v=self.video
  if not (self.photos or v.full or self.product) or not messagebox.askyesno('Reset for the next round',
     'Clear the photo list, the video (and its steps) and the Shopify product?\n\n'
     'Your settings (naming, logo, colour grade, export folder, step settings) are kept. '
     'Source files, exports and saved projects are not deleted.'):
   if not (self.photos or v.full or self.product):self.status.set('Nothing to reset.')
   return
  if self.colour_editor is not None:
   try:self.colour_editor.close()
   except Exception:pass
   self.colour_editor=None
  self.photos=[];self.exports=[];self.export_signature=None;self.edit_view_path=None;self.project_file=None
  self.refresh();self.preview()   # empty the list first: the traces below read the selection
  self.vars['crop_boxes'].set('{}')
  self.product=None;self.name.set('');self.view.set('Main')
  if hasattr(self,'product_label'):self.product_label.configure(text='Upload target: none selected')
  v.clear_video()
  self.work.master.select(0)
  self.status.set("Reset. Add the next product's photos and video.")
 def close(self):
  if not self.busy and self.colour_editor is not None:
   try:self.colour_editor.close()
   except Exception:pass
  super().close()
