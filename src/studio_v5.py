from tkinter import ttk
from studio_v3 import App as V4
from colour_ui import ColourEditor

class App(V4):
 def __init__(self):
  super().__init__();self.title('Atlas Tools | Photo & Video Studio 6.1')
  # Colour Studio lives in the app header so the photo workspace keeps its height for the list and preview.
  ttk.Button(self.header,text='Colour Studio • Photo & Video',style='Canvas.TButton',command=lambda:self.edit_colour(self.colour_source())).pack(side='right',padx=(0,24))
  ttk.Button(self.video.colour_slot,text='Colour Studio…',command=lambda:self.edit_colour('video')).pack(side='left')
  self.vars['colour_json'].trace_add('write',lambda *a:self.schedule_preview())
  for key in ('background_mode','background_colour','background_apply_all','background_engine','background_threshold','background_grow','background_edge_softness','background_mainshot_trim'):self.vars[key].trace_add('write',lambda *a:self.schedule_preview())
  self.colour_editor=None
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

 def close(self):
  if not self.busy and self.colour_editor is not None:
   try:self.colour_editor.close()
   except Exception:pass
  super().close()
