"""Video step 3: remove the background from every frame of the (steadied) loop.

Uses the same local AI segmentation as photo background removal (core.subject_mask:
BiRefNet "Quality AI", ISNet "Fast AI", or the GrabCut offline fallback), with the
same threshold / grow / edge-softness refinement. Raw masks are averaged with their
neighbouring frames (1-2-1 weights) to reduce flicker before refinement. The older
colour-key segmentation stays available as a fast option for plain backgrounds.
"""
import tempfile
from contextlib import closing
from dataclasses import dataclass, asdict, replace
from pathlib import Path
from lazy import lazy_module
np = lazy_module('numpy')
cv2 = lazy_module('cv2')
ffmpeg = lazy_module('imageio_ffmpeg')
from PIL import Image, ImageColor

ENGINES = {'ai_fast': 'Fast AI (ISNet)', 'ai_quality': 'Quality AI (BiRefNet, slower)',
           'grabcut': 'Offline fallback (GrabCut)', 'colour_key': 'Colour key (plain backgrounds, fastest)'}


@dataclass
class BackgroundSettings:
    engine: str = 'ai_fast'
    threshold: int = 128          # mask threshold, higher removes more
    grow: int = 0                 # grow (+) / shrink (-) edge, px
    softness: int = 4             # edge softness, px
    background: str = '#ffffff'   # replacement colour, or 'transparent'
    smooth: bool = True           # average each mask with its neighbours to reduce flicker
    key_color: str = '#ffffff'    # colour-key engine only
    tolerance: float = 35         # colour-key engine only

    def validate(self):
        if self.engine not in ENGINES: raise ValueError('Choose a background detection method.')
        if not 0 <= int(self.threshold) <= 255: raise ValueError('Mask threshold must be 0–255.')
        if not -20 <= int(self.grow) <= 20: raise ValueError('Grow / shrink must be -20–20 px.')
        if not 0 <= int(self.softness) <= 50: raise ValueError('Edge softness must be 0–50 px.')
        if self.background != 'transparent':
            try: ImageColor.getrgb(self.background)
            except ValueError: raise ValueError('Replacement colour must be #RRGGBB or a colour name.') from None
        if self.engine == 'colour_key':
            try: ImageColor.getrgb(self.key_color)
            except ValueError: raise ValueError('Original background colour must be #RRGGBB.') from None
            if not 1 <= float(self.tolerance) <= 180: raise ValueError('Colour tolerance must be 1–180.')


def _raw_mask(rgb, s, previous):
    """Raw subject mask (uint8, 0-255) for one frame, before refinement."""
    if s.engine == 'colour_key':
        from video_effects import Effects, mask_frame
        e = Effects(key_color=s.key_color, tolerance=float(s.tolerance), feather=0)
        alpha = mask_frame(rgb, e, previous)
        return (np.clip(alpha, 0, 1) * 255).astype(np.uint8), alpha
    from core import subject_mask
    mask = np.asarray(subject_mask(Image.fromarray(rgb), s.engine, 15))
    if mask.shape[:2] != rgb.shape[:2]:
        mask = cv2.resize(mask, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LINEAR)
    return mask.astype(np.uint8), None


def _masked_frames(frames, s, workers=2, ahead=4):
    """(rgb, raw mask) for each frame, in order.

    Fast AI computes the masks of the next frames in ``workers`` threads while the caller
    composites and encodes the current one, so the image resizing in rembg and the
    compositing run alongside the model (core runs the model itself one frame at a time).
    The first frame is done here first, so the model loads once.
    Quality AI stays one frame at a time: its model is most of the time, and the extra
    threads made it no faster (9.8 against 7.8-8.5 s/frame on a GTX 1070 Ti). Colour key needs
    the previous frame's result, and GrabCut gains nothing, so they stay sequential too."""
    frames = iter(frames)
    if s.engine != 'ai_fast':
        previous = None
        for rgb in frames:
            mask, previous = _raw_mask(rgb, s, previous); yield rgb, mask
        return
    first = next(frames, None)
    if first is None: return
    yield first, _raw_mask(first, s, None)[0]
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(workers, thread_name_prefix='step3-mask'); queue = deque()
    try:
        for rgb in frames:
            queue.append((rgb, pool.submit(_raw_mask, rgb, s, None)))
            if len(queue) > ahead:
                rgb, job = queue.popleft(); yield rgb, job.result()[0]
        while queue:
            rgb, job = queue.popleft(); yield rgb, job.result()[0]
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _composite(rgb, mask, s):
    """Refine ``mask`` and return the RGBA frame (alpha kept, or flattened onto the colour)."""
    from core import _refine_mask
    alpha = _refine_mask(mask, int(s.threshold), int(s.grow), int(s.softness))
    rgba = np.dstack((rgb, alpha)).astype(np.uint8)
    if s.background != 'transparent':
        colour = np.array(ImageColor.getrgb(s.background)[:3], np.float32)
        a = alpha[:, :, None].astype(np.float32) / 255
        rgba[:, :, :3] = np.rint(rgb * a + colour * (1 - a)).astype(np.uint8)
        rgba[:, :, 3] = 255
    return rgba


def remove_background_clip(clip, s, progress=lambda text: None, preview_edge=720):
    """Process every frame of ``clip``; returns a ProcessedClip with the background removed."""
    from video_effects import ProcessedClip, Effects
    s.validate()
    w, h = clip.size; ow, oh = w // 2 * 2, h // 2 * 2
    transparent = s.background == 'transparent'
    cache = tempfile.TemporaryDirectory(prefix='atlas-background-')
    path = Path(cache.name) / ('background.mov' if transparent else 'background.mp4')
    codec = 'prores_ks' if transparent else 'libx264'
    pix = 'yuva444p10le' if transparent else 'yuv444p'
    params = ['-profile:v', '4', '-alpha_bits', '16'] if transparent else ['-crf', '10', '-movflags', '+faststart']
    ratio = min(1, preview_edge / max(ow, oh)); preview_size = (max(2, round(ow * ratio)), max(2, round(oh * ratio)))
    alpha_preview = Path(cache.name) / 'alpha-preview.rgba'
    name = ENGINES[s.engine].split(' (')[0]
    from core import ai_device
    gen = ffmpeg.read_frames(clip.path, pix_fmt='rgb24', output_params=['-vf', f'fps={clip.fps:.8f},scale={ow}:{oh}', '-an']); next(gen)
    writer = ffmpeg.write_frames(str(path), (ow, oh), pix_fmt_in='rgba', pix_fmt_out=pix, fps=clip.fps, codec=codec,
                                 quality=None, macro_block_size=1, output_params=params); writer.send(None)
    preview_file = alpha_preview.open('wb') if transparent else None
    count = 0; pending = []; last_mask = None

    def emit(rgb, mask):
        nonlocal count
        rgba = _composite(rgb, mask, s)
        if preview_file: preview_file.write(cv2.resize(rgba, preview_size, interpolation=cv2.INTER_AREA).tobytes())
        writer.send(rgba.tobytes()); count += 1
        if count % max(1, round(clip.fps / 2)) == 0:
            device = ai_device(s.engine)
            progress(f'Step 3 ({name}' + (f', {device}' if device else '') + f'): {count}/{clip.count} frames')

    try:
        frames = (np.frombuffer(data, np.uint8).reshape(oh, ow, 3).copy() for _, data in zip(range(clip.count), gen))
        with closing(_masked_frames(frames, s)) as masked:     # closing stops the mask threads on an error
            for rgb, mask in masked:
                if not s.smooth:
                    emit(rgb, mask); continue
                # 1-2-1 temporal average: frame i is written once frame i+1's mask is known.
                pending.append((rgb, mask))
                if len(pending) == 2 and last_mask is None:
                    (r0, m0), (_, m1) = pending
                    emit(r0, ((2 * m0.astype(np.uint16) + m0 + m1) // 4).astype(np.uint8)); last_mask = m0
                elif len(pending) == 3:
                    (_, m0), (r1, m1), (_, m2) = pending
                    emit(r1, ((m0.astype(np.uint16) + 2 * m1.astype(np.uint16) + m2) // 4).astype(np.uint8)); pending.pop(0)
        if s.smooth and pending:
            if len(pending) == 1: emit(*pending[0])
            else:
                (_, m0), (r1, m1) = pending[-2], pending[-1]
                emit(r1, ((m0.astype(np.uint16) + 2 * m1.astype(np.uint16) + m1) // 4).astype(np.uint8))
        writer.close(); gen.close()
        if preview_file: preview_file.close()
        if count != clip.count: raise ValueError(f'Frame count changed during background removal ({count} of {clip.count}).')
        actual, _ = ffmpeg.count_frames_and_secs(str(path))
        if actual != count: raise ValueError('Background removal output verification failed.')
        base = getattr(clip, 'effects', None) or Effects()
        effects = replace(base, remove_background=True, background=s.background)
        report = dict(getattr(clip, 'effect_report', {}) or {})
        report.update({'tracked_frames': report.get('tracked_frames', count), 'total_frames': count,
                       'background_removal': {**asdict(s), 'frames': count}})
        out = ProcessedClip(path, effects, getattr(clip, 'original_source', clip.path), report)
        out.processing_cache = cache; out.background_settings = s; out.steadied_from = clip
        if transparent: out.alpha_preview = str(alpha_preview); out.alpha_preview_size = preview_size
        if out.count != clip.count: out.close(); raise ValueError('Working frame grid changed during background removal.')
        return out
    except Exception:
        gen.close(); writer.close()
        if preview_file: preview_file.close()
        cache.cleanup(); raise
