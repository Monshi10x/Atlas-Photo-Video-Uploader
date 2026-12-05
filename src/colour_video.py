"""Colour-managed final video pass; logo is composited after grading."""
import json,tempfile,shutil
from pathlib import Path
from lazy import lazy_module  # heavy libraries load on first use
np = lazy_module('numpy')
from PIL import Image
ffmpeg = lazy_module('imageio_ffmpeg')
from colour import validate,apply_colour,write_preset,payload

LOGO_CORNERS=('Top left','Top right','Bottom left','Bottom right','Centre')

def logo_box(out_size,mark_size,width_pct,margin_x,margin_y,corner='Top left'):
 """(x, y, w, h) of the logo on an output frame of ``out_size``.

 The logo is ``width_pct`` % of the output width (fitted to the height on very wide
 frames such as 4:1), and sits ``margin_x``/``margin_y`` px in from ``corner``, so it
 keeps its place whatever the proportion. Shared by the preview and the export."""
 ow,oh=out_size;mw,mh=mark_size
 lw=max(1,round(ow*float(width_pct)/100));lh=max(1,round(mh*lw/mw))
 if lh>oh:lw=max(1,round(lw*oh/lh));lh=oh
 mx=int(margin_x);my=int(margin_y)
 if corner=='Centre':x=(ow-lw)//2+mx;y=(oh-lh)//2+my
 else:
  x=ow-lw-mx if corner.endswith('right') else mx
  y=oh-lh-my if corner.startswith('Bottom') else my
 return max(0,min(ow-lw,x)),max(0,min(oh-lh,y)),lw,lh

def prepare_logo(logo,out_size,logo_width,logo_x,logo_y,opacity,corner):
 """The logo resized and faded for an ``out_size`` frame, with its position (export and Full Output)."""
 if corner not in LOGO_CORNERS:raise ValueError('Choose a logo corner.')
 box=logo.getbbox()
 if not box:raise ValueError('Logo is empty.')
 logo=logo.crop(box);lx,ly,lw,lh=logo_box(out_size,logo.size,logo_width,logo_x,logo_y,corner)
 logo=logo.resize((lw,lh),Image.Resampling.LANCZOS);logo.putalpha(logo.getchannel('A').point(lambda a:round(a*opacity/100)))
 return logo,lx,ly

def output_size(crop,edge):
 cw,ch=crop[2],crop[3];scale=min(1,edge/max(cw,ch))
 return max(2,int(cw*scale)//2*2),max(2,int(ch*scale)//2*2)

def output_frame(clip,index,recipe,crop=None,edge=1080,logo_path='',logo_width=18,logo_x=0,logo_y=0,opacity=100,logo_corner='Top left',background=None):
 """One frame exactly as the export renders it: full resolution, crop, output size, grade and logo.

 ``background`` (video_background.BackgroundSettings) removes the background from this
 one frame first, to check step 3 settings before running them on the whole loop."""
 from core import load_image
 recipe=validate(recipe);index=int(index)
 if not 0<=index<clip.count:raise ValueError('Frame is outside this video.')
 w,h=clip.size;x,y,cw,ch=map(int,crop or (0,0,w,h))
 if x<0 or y<0 or cw<2 or ch<2 or x+cw>w or y+ch>h:raise ValueError('Crop must fit inside the video.')
 if not 128<=int(edge)<=3840:raise ValueError('Output edge must be 128–3840.')
 ow,oh=output_size((x,y,cw,ch),int(edge))
 vf=f'fps={clip.fps:.8f},trim=start_frame={index}:end_frame={index+1},setpts=PTS-STARTPTS'
 reader=ffmpeg.read_frames(clip.path,pix_fmt='rgba',bits_per_pixel=32,output_params=['-vf',vf,'-an']);meta=next(reader)
 try:data=next(reader)
 except StopIteration:raise ValueError('Could not read that frame.') from None
 finally:reader.close()
 fw,fh=meta['size'];frame=np.frombuffer(data,np.uint8).reshape(fh,fw,4)
 if (fw,fh)!=(w,h):frame=np.asarray(Image.fromarray(frame,'RGBA').resize((w,h),Image.Resampling.BICUBIC))
 if background is not None:
  from video_background import _raw_mask,_composite
  background.validate();rgb=np.ascontiguousarray(frame[:,:,:3]);mask,_=_raw_mask(rgb,background,None)
  frame=_composite(rgb,mask,background)
 im=Image.fromarray(np.ascontiguousarray(frame[y:y+ch,x:x+cw]),'RGBA')
 if im.size!=(ow,oh):im=im.resize((ow,oh),Image.Resampling.BICUBIC)   # ffmpeg's default scaler is bicubic too
 im=apply_colour(im,recipe)
 if logo_path:
  if not 1<=logo_width<=95 or not 0<=opacity<=100:raise ValueError('Invalid logo settings.')
  logo,lx,ly=prepare_logo(load_image(logo_path),(ow,oh),logo_width,logo_x,logo_y,opacity,logo_corner)
  im.alpha_composite(logo,(lx,ly))
 return im

def export_colour_loop(clip,start,end,destination,recipe,crop=None,edge=1080,logo_path='',logo_width=18,logo_x=0,logo_y=0,opacity=100,progress=lambda text:None,sidecar_dir=None,logo_corner='Top left'):
 """``sidecar_dir`` holds the .colour.json and .loop.json files (default: next to the video)."""
 from core import load_image
 recipe=validate(recipe);clip.validate_bounds(start,end);dest=Path(destination)
 transparent=bool(getattr(clip,'effects',None) and clip.effects.remove_background and clip.effects.background=='transparent')
 ext='.mov' if transparent else '.mp4'
 if dest.suffix.lower()!=ext:raise ValueError(f'This export requires {ext}.')
 if dest.exists() or dest.resolve()==Path(clip.path).resolve():raise ValueError('Choose a new output filename. Existing videos are never overwritten.')
 stat=Path(clip.path).stat()
 if (stat.st_size,stat.st_mtime_ns)!=clip.source_stamp:raise ValueError('Source changed; reopen and reprocess it.')
 w,h=clip.size;x,y,cw,ch=map(int,crop or (0,0,w,h))
 if x<0 or y<0 or cw<2 or ch<2 or x+cw>w or y+ch>h:raise ValueError('Crop must fit inside the video.')
 if not 128<=int(edge)<=3840:raise ValueError('Output edge must be 128–3840.')
 ow,oh=output_size((x,y,cw,ch),edge)
 logo=None
 if logo_path:
  if not 1<=logo_width<=95 or not 0<=opacity<=100:raise ValueError('Invalid logo settings.')
  logo=load_image(logo_path);box=logo.getbbox()
  if not box:raise ValueError('Logo is empty.')
  logo,lx,ly=prepare_logo(logo,(ow,oh),logo_width,logo_x,logo_y,opacity,logo_corner)
 count=end-start;dest.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='atlas-colour-export-') as tmp:
  path=Path(tmp)/('render'+ext)
  vf=f'fps={clip.fps:.8f},trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,crop={cw}:{ch}:{x}:{y}:exact=1,scale={ow}:{oh}'
  reader=ffmpeg.read_frames(clip.path,pix_fmt='rgba',bits_per_pixel=32,output_params=['-vf',vf,'-fps_mode','passthrough','-an']);next(reader)
  writer=ffmpeg.write_frames(str(path),(ow,oh),pix_fmt_in='rgba',pix_fmt_out='yuva444p10le' if transparent else 'yuv420p',fps=clip.fps,codec='prores_ks' if transparent else 'libx264',macro_block_size=1,output_params=['-profile:v','4','-alpha_bits','16'] if transparent else ['-crf','18','-movflags','+faststart']);writer.send(None)
  actual=0
  try:
   for data in reader:
    im=apply_colour(Image.frombytes('RGBA',(ow,oh),data),recipe)
    if logo:im.alpha_composite(logo,(lx,ly))
    writer.send(im.tobytes());actual+=1
    if actual%max(1,round(clip.fps))==0:progress(f'Grading and exporting: {actual}/{count} frames')
  finally:reader.close();writer.close()
  verified,_=ffmpeg.count_frames_and_secs(str(path))
  if actual!=count or verified!=count:raise ValueError(f'Frame count verification failed: expected {count}, decoded {actual}, encoded {verified}; no output was published.')
  # Sidecar collisions must not silently overwrite another edit's recipe.
  side=Path(sidecar_dir) if sidecar_dir else dest.parent
  preset=side/(dest.name+'.colour.json');report=side/(dest.stem+'.loop.json')
  if preset.exists() or report.exists():raise ValueError('A settings sidecar already exists for this name; choose another filename.')
  with dest.open('xb') as out,path.open('rb') as source:shutil.copyfileobj(source,out)
 write_preset(preset,recipe)
 info={'file':str(dest),'source':getattr(clip,'original_source',clip.path),'start_frame':start,'matching_return_frame_excluded':end,'output_frames':count,'fps':clip.fps,'duration_seconds':count/clip.fps,'output_size':[ow,oh],'crop_source_pixels':[x,y,cw,ch],'logo_corner':logo_corner if logo_path else None,'bytes':dest.stat().st_size,'transparent':transparent,'audio':'removed','colour':payload(recipe),'effects':getattr(clip,'effect_report',None)}
 with report.open('x',encoding='utf-8') as out:json.dump(info,out,indent=2)
 return info
