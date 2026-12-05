"""Local video analysis and deterministic, frame-exclusive loop exports."""
from __future__ import annotations
import json, math, os, shutil, subprocess, tempfile
from pathlib import Path
from dataclasses import dataclass
from lazy import lazy_module  # heavy libraries load on first use
np = lazy_module('numpy')
from PIL import Image
ffmpeg = lazy_module('imageio_ffmpeg')

@dataclass
class LoopCandidate:
    start:int
    end:int  # Matching return frame; NOT included in the export.
    seconds:float
    error:float

class VideoClip:
    def __init__(self,path,progress=lambda text:None,fps=None):
        self.path=str(Path(path).resolve());stat=Path(self.path).stat();self.source_stamp=(stat.st_size,stat.st_mtime_ns);self.cache=tempfile.TemporaryDirectory(prefix='atlas-video-');self.closed=False
        self.features=[];self.count=0
        try:
            g=ffmpeg.read_frames(self.path);meta=next(g);g.close()
            self.source_fps=float(meta['fps']);self.duration=float(meta['duration']);self.size=tuple(meta['size'])
            if not .5<=self.duration<=90:raise ValueError('Use a product clip between 0.5 and 90 seconds.')
            if not 1<=self.source_fps<=120:raise ValueError('Unsupported frame rate. Convert to a normal 24/25/30/60 fps clip first.')
            # All preview/analysis/export indices use this SAME constant-frame-rate grid.
            self.fps=min(self.source_fps,60.0) if fps is None else float(fps)  # a trimmed loop keeps its parent's grid
            if self.size[0]<2 or self.size[1]<2:raise ValueError('Invalid video dimensions.')
            ratio=min(1,256/max(self.size));self.proxy_size=(max(2,round(self.size[0]*ratio)),max(2,round(self.size[1]*ratio)))
            self.frame_bytes=self.proxy_size[0]*self.proxy_size[1]*3
            self.raw=Path(self.cache.name)/'frames.rgb'
            gen=ffmpeg.read_frames(self.path,pix_fmt='rgb24',output_params=['-vf',f'fps={self.fps:.8f},scale={self.proxy_size[0]}:{self.proxy_size[1]}','-an'])
            next(gen)
            try:
                with self.raw.open('wb') as out:
                    for data in gen:
                        if self.count>=math.ceil(91*self.fps):raise ValueError('Decoded clip exceeded the 90-second limit.')
                        out.write(data)
                        im=Image.frombytes('RGB',self.proxy_size,data).resize((40,40),Image.Resampling.BILINEAR).convert('L')
                        a=np.asarray(im,dtype=np.float32)/255
                        gy,gx=np.gradient(a)
                        # Gradients emphasize tool detail rather than large white backgrounds.
                        feature=np.concatenate(((a-a.mean()).ravel()*.35,gx.ravel()*2,gy.ravel()*2))
                        self.features.append(feature);self.count+=1
                        if self.count%max(1,round(self.fps))==0:progress(f'Preparing video: {self.count/self.fps:.0f} / {self.duration:.0f} seconds')
            finally:gen.close()
            if self.count<4:raise ValueError('Not enough decodable frames.')
            self.features=np.asarray(self.features,dtype=np.float32)
            stat=Path(self.path).stat()
            if (stat.st_size,stat.st_mtime_ns)!=self.source_stamp:raise ValueError('Source video changed during analysis. Open it again.')
            self.duration=self.count/self.fps
            self.motion=float(np.sqrt(np.mean(np.diff(self.features,axis=0)**2)))
        except Exception:
            self.cache.cleanup();raise
    def frame(self,index):
        if not 0<=int(index)<self.count:raise ValueError('Frame is outside this video.')
        with self.raw.open('rb') as f:f.seek(int(index)*self.frame_bytes);data=f.read(self.frame_bytes)
        return Image.frombytes('RGB',self.proxy_size,data)
    def compare(self,start,end):
        self.validate_bounds(start,end)
        a=self.features[start];b=self.features[end]
        return float(np.sqrt(np.mean((a-b)**2)))
    def validate_bounds(self,start,end):
        if not 0<=int(start)<int(end)<self.count:raise ValueError(f'Use start < matching return frame, within 0–{self.count-1}.')
        if end-start<2:raise ValueError('Select at least two output frames.')
    def find_loops(self,target=7,tolerance=1.5,start_hint=None):
        if not .1<float(target)<=self.duration:raise ValueError('Target duration must fit inside the clip.')
        if not 0<=float(tolerance)<=min(15,self.duration):raise ValueError('Search tolerance must be 0–15 seconds.')
        if self.motion<.00001:raise ValueError('The clip appears static. No reliable rotating loop can be detected.')
        low=max(2,round((target-tolerance)*self.fps));high=min(self.count-1,round((target+tolerance)*self.fps));raw=[]
        velocity=np.diff(self.features,axis=0)
        energy=np.concatenate(([0.0],np.cumsum(np.mean(velocity*velocity,axis=1))))
        for lag in range(low,high+1):
            delta=self.features[lag:]-self.features[:-lag]
            err=np.mean(delta*delta,axis=1)
            # A five-frame neighborhood rejects coincidental single-frame matches.
            n=len(err);kernel=np.ones(min(5,n),dtype=np.float32)
            smoothed=np.convolve(err,kernel,mode='same')/np.convolve(np.ones(n),kernel,mode='same')
            # Penalize an abrupt change of angular velocity at the join.
            if n>1:
                vm=np.mean((velocity[lag:]-velocity[:-lag])**2,axis=1)
                smoothed[:-1]+=vm*.3
            segment_motion=(energy[lag:]-energy[:-lag])/lag
            smoothed[segment_motion<max(self.motion*self.motion*.15,1e-10)]=np.inf
            if start_hint is not None:
                starts=[max(0,min(n-1,int(start_hint)))]
            else:starts=np.argsort(smoothed)[:3]
            for a in starts:
                score=float(smoothed[a])
                if not np.isfinite(score):continue
                raw.append((score,int(a),int(a+lag)))
        result=[]
        for score,a,b in sorted(raw,key=lambda c:(c[0],abs((c[2]-c[1])/self.fps-target),c[1])):
            if any(abs(a-c.start)<self.fps*.5 and abs(b-c.end)<self.fps*.5 for c in result):continue
            result.append(LoopCandidate(a,b,(b-a)/self.fps,math.sqrt(score)))
            if len(result)>=8:break
        if not result:raise ValueError('No candidate found. Widen the duration search or use a longer clip.')
        return result
    # --- Larger preview frames ---------------------------------------------------------
    # The 256 px analysis proxy stays unchanged (loop search and tracking use it). A
    # separate, larger preview cache is decoded in a background thread on request, so
    # opening a video is no slower; until it's ready the proxy is shown instead.
    PREVIEW_BUDGET=600_000_000  # bytes of preview frames kept on disk per clip
    def start_preview(self,edge=720,on_ready=None):
        import threading
        if getattr(self,'preview_thread',None) or self.closed:return
        w,h=self.size;ratio=min(w,h)/max(w,h)
        edge=int(min(edge,max(w,h),(self.PREVIEW_BUDGET/(3*max(1,self.count)*ratio))**.5))
        if edge<=max(self.proxy_size):return  # the proxy is already as large
        s=edge/max(w,h);self.preview_size=(max(2,round(w*s)),max(2,round(h*s)));self.preview_ready=False;self.preview_stop=False
        self.preview_raw=Path(self.cache.name)/'preview.rgb'
        def work():
            pw,ph=self.preview_size;n=0
            try:
                gen=ffmpeg.read_frames(self.path,pix_fmt='rgb24',output_params=['-vf',f'fps={self.fps:.8f},scale={pw}:{ph}','-an']);next(gen)
                try:
                    with self.preview_raw.open('wb') as out:
                        for data in gen:
                            if self.preview_stop or n>=self.count:break
                            out.write(data);n+=1
                finally:gen.close()
                if n==self.count and not self.preview_stop:
                    self.preview_ready=True
                    if on_ready:on_ready(self)
            except Exception:
                pass  # preview falls back to the analysis proxy
        self.preview_thread=threading.Thread(target=work,name='atlas-video-preview',daemon=True);self.preview_thread.start()
    def preview_frame(self,index):
        """Best available preview frame: the larger cache when ready, else the 256 px proxy."""
        if not getattr(self,'preview_ready',False):return self.frame(index)
        if not 0<=int(index)<self.count:raise ValueError('Frame is outside this video.')
        pw,ph=self.preview_size;size=pw*ph*3
        with self.preview_raw.open('rb') as f:f.seek(int(index)*size);data=f.read(size)
        return Image.frombytes('RGB',self.preview_size,data)
    def close(self):
        if self.closed:return
        thread=getattr(self,'preview_thread',None)
        if thread:
            self.preview_stop=True;thread.join(timeout=10)
        self.cache.cleanup();self.closed=True

class TrimmedClip(VideoClip):
    """Step 1 result: the chosen loop (start frame through the matching return frame).

    Kept as a lossless intermediate so steadying and background removal only
    process the loop's frames, never the whole recording. Frame 0 is the loop
    start; the last frame is the matching return frame (excluded from exports).
    The loop may have a lower frame rate and a smaller working size than the source.
    """
    def __init__(self,path,source,start,end,fps,cache,progress=lambda text:None):
        try:super().__init__(path,progress,fps=fps)
        except Exception:
            cache.cleanup();raise
        self.original_source=source;self.loop_start=int(start);self.loop_end=int(end);self.trim_cache=cache
    def close(self):
        super().close();self.trim_cache.cleanup()

def loop_frame_indices(start,end,source_fps,target_fps):
    """Source frames to keep for a loop resampled to ``target_fps``.

    The start and matching return frames are always kept exactly (so the checked
    join stays seamless); frames in between are spaced as evenly as possible.
    """
    span=int(end)-int(start);target=min(float(target_fps),float(source_fps))
    steps=max(2,round(span*target/float(source_fps)))
    return [int(start)+round(i*span/steps) for i in range(steps+1)]

def trim_clip(clip,start,end,progress=lambda text:None,fps=None,edge=None):
    """Cut frames ``start``..``end`` (inclusive) into a new lossless clip.

    ``fps`` lowers the frame rate (e.g. 60 -> 30); ``edge`` limits the long side in px.
    """
    clip.validate_bounds(start,end);start,end=int(start),int(end)
    target=min(float(fps),clip.fps) if fps else clip.fps
    indices=loop_frame_indices(start,end,clip.fps,target);count=len(indices)
    if count/target<.5:raise ValueError('The loop must be at least 0.5 seconds long.')
    stat=Path(clip.path).stat()
    if (stat.st_size,stat.st_mtime_ns)!=clip.source_stamp:raise ValueError('Source video changed after analysis. Open it again.')
    w,h=clip.size;scale=min(1,float(edge)/max(w,h)) if edge else 1
    ow,oh=(w,h) if scale>=1 else (max(2,round(w*scale)//2*2),max(2,round(h*scale)//2*2))
    cache=tempfile.TemporaryDirectory(prefix='atlas-loop-');path=Path(cache.name)/'loop.mp4'
    try:
        progress(f'Cutting the loop: frames {start} → {end} at {target:g} fps ({count} frames, {ow} × {oh})')
        vf=f'fps={clip.fps:.8f},trim=start_frame={start}:end_frame={end+1},setpts=PTS-STARTPTS'+(f',scale={ow}:{oh}:flags=lanczos' if (ow,oh)!=(w,h) else '')
        reader=ffmpeg.read_frames(clip.path,pix_fmt='rgb24',output_params=['-vf',vf,'-an']);next(reader)
        # Lossless H.264 (qp 0, 4:4:4): later steps see exactly these pixels.
        writer=ffmpeg.write_frames(str(path),(ow,oh),fps=target,codec='libx264',pix_fmt_in='rgb24',pix_fmt_out='yuv444p',quality=None,
                                   macro_block_size=1,output_params=['-qp','0','-preset','veryfast']);writer.send(None)
        wanted=set(i-start for i in indices);written=0
        try:
            for k,data in enumerate(reader):
                if k>end-start:break
                if k in wanted:writer.send(data);written+=1
        finally:
            reader.close();writer.close()
        if written!=count:raise RuntimeError(f'Loop cut verification failed: expected {count} frames, decoded {written}.')
    except Exception:
        cache.cleanup();raise
    loop=TrimmedClip(path,getattr(clip,'original_source',clip.path),start,end,target,cache,progress)
    if loop.count!=count:
        loop.close();raise RuntimeError(f'Loop cut verification failed: expected {count} frames, got {loop.count}.')
    loop.source_fps=clip.fps;loop.source_frames=indices
    return loop

def export_loop(clip,start,end,destination,crop=None,edge=1080,logo_path='',logo_width=18,logo_x=0,logo_y=0,opacity=100,crf=18):
    clip.validate_bounds(start,end);destination=Path(destination)
    transparent=bool(getattr(clip,'effects',None) and clip.effects.remove_background and clip.effects.background=='transparent')
    if transparent and destination.suffix.lower()!='.mov':raise ValueError('Transparent video must be saved as .mov (ProRes 4444).')
    stat=Path(clip.path).stat()
    if (stat.st_size,stat.st_mtime_ns)!=clip.source_stamp:raise ValueError('Source video changed after analysis. Open it again before exporting.')
    if destination.resolve()==Path(clip.path).resolve():raise ValueError('Choose a new file; the source video cannot be overwritten.')
    if destination.exists():raise ValueError('That output file already exists. Choose another filename.')
    w,h=clip.size
    if crop is None:crop=(0,0,w,h)
    x,y,cw,ch=map(int,crop)
    if x<0 or y<0 or cw<2 or ch<2 or x+cw>w or y+ch>h:raise ValueError('Spatial crop must fit inside the original video.')
    if not 128<=int(edge)<=3840:raise ValueError('Output edge must be 128–3840 px.')
    scale=min(1,int(edge)/max(cw,ch));ow=max(2,int(cw*scale)//2*2);oh=max(2,int(ch*scale)//2*2)
    if not 0<=float(opacity)<=100 or not 1<=float(logo_width)<=95:raise ValueError('Invalid logo size or opacity.')
    destination.parent.mkdir(parents=True,exist_ok=True)
    flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
    with tempfile.TemporaryDirectory(prefix='atlas-loop-export-') as tmp:
        partial=Path(tmp)/'encoded.mp4'
        cmd=[ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-i',clip.path]
        vf=f'fps={clip.fps:.8f},trim=start_frame={int(start)}:end_frame={int(end)},setpts=PTS-STARTPTS,crop={cw}:{ch}:{x}:{y}:exact=1,scale={ow}:{oh},setsar=1'
        if logo_path:
            from core import load_image
            logo=load_image(logo_path);box=logo.getbbox()
            if not box:raise ValueError('Logo is completely transparent.')
            logo=logo.crop(box);lw=max(1,round(ow*float(logo_width)/100));lh=max(1,round(logo.height*lw/logo.width))
            if lh>oh:lw=max(1,round(lw*oh/lh));lh=oh
            logo=logo.resize((lw,lh),Image.Resampling.LANCZOS);logo.putalpha(logo.getchannel('A').point(lambda a:round(a*float(opacity)/100)))
            overlay=Path(tmp)/'logo.png';logo.save(overlay)
            lx=max(0,min(ow-lw,int(logo_x)));ly=max(0,min(oh-lh,int(logo_y)))
            cmd+=['-loop','1','-i',str(overlay),'-filter_complex',f'[0:v]{vf}[base];[base][1:v]overlay={lx}:{ly}:shortest=1:format=auto[out]','-map','[out]']
        else:cmd+=['-vf',vf]
        count=int(end)-int(start)
        if transparent:
            partial=Path(tmp)/'encoded.mov'
            encoding=['-c:v','prores_ks','-profile:v','4','-alpha_bits','16','-pix_fmt','yuva444p10le']
        else:encoding=['-c:v','libx264','-crf',str(int(crf)),'-preset','medium','-pix_fmt','yuv420p','-movflags','+faststart']
        cmd+=['-frames:v',str(count),'-r',f'{clip.fps:.8f}','-an']+encoding+['-y',str(partial)]
        try:r=subprocess.run(cmd,capture_output=True,timeout=600,**flags)
        except subprocess.TimeoutExpired:raise RuntimeError('Video export exceeded ten minutes; try a shorter clip or smaller output.') from None
        if r.returncode:raise RuntimeError('FFmpeg export failed: '+r.stderr.decode(errors='replace')[-1500:])
        actual,duration=ffmpeg.count_frames_and_secs(str(partial))
        if actual!=count:raise RuntimeError(f'Frame verification failed: expected {count}, got {actual}. No output was published.')
        # Exclusive create prevents races from overwriting an existing file.
        try:
            with destination.open('xb') as out,partial.open('rb') as source:shutil.copyfileobj(source,out)
        except FileExistsError:raise ValueError('Output file was created by another process. Choose a new name.') from None
    info={'source':getattr(clip,'original_source',clip.path),'start_frame':int(start),'matching_return_frame_excluded':int(end),'output_frames':count,'fps':clip.fps,'duration_seconds':count/clip.fps,'crop_source_pixels':list(crop),'output_size':[ow,oh],'bytes':destination.stat().st_size,'join_error':clip.compare(start,end),'audio':'removed','transparent':transparent,'effects':getattr(clip,'effect_report',None)}
    report=destination.with_suffix('.loop.json')
    try:
        with report.open('x',encoding='utf-8') as out:json.dump(info,out,indent=2)
    except FileExistsError:pass
    return info
