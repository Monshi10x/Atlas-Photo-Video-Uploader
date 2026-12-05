"""Saved projects (.AtlasPhotoStudio files).

A project is a small JSON file that stores *references* to the source photos, the source
video and the logo (path, size and modified time), never copies, plus every setting
needed to rebuild the work: photo list, views and order, naming blocks, crops, colour
grade, Shopify product, and the video steps 1–4.

Opening a project relinks files that moved: it looks next to the project file first, then
in folders the user points to (matched by file name, preferring the same size).
Video step 1 (the loop cut) and step 2 (steadying) are recomputed automatically from the
source video. Step 3 (background removal) can take minutes, so its settings are restored
and it is applied again only when the user clicks Apply step 3.
"""
import json
import os
import time
from dataclasses import asdict
from pathlib import Path

EXT = '.AtlasPhotoStudio'
FORMAT = 'atlas-photo-studio-project'
VERSION = 1
SEARCH_LIMIT = 50_000          # files looked at per relink folder search


# --- References ---------------------------------------------------------------------
def ref(path):
    """Reference to a file: absolute path plus size and modified time (to spot changes)."""
    p = Path(path)
    try:
        st = p.stat(); return {'path': str(p.resolve()), 'size': st.st_size, 'mtime_ns': st.st_mtime_ns}
    except OSError:
        return {'path': str(p), 'size': None, 'mtime_ns': None}


def iter_refs(data):
    """Every file reference in a project dict, as (label, ref) pairs."""
    for p in data.get('photos', []): yield 'Photo', p['file']
    logo = data.get('logo')
    if logo: yield 'Logo', logo
    video = data.get('video') or {}
    if video.get('source'): yield 'Video', video['source']


def missing(data):
    return [(label, r) for label, r in iter_refs(data) if not Path(r['path']).is_file()]


def changed(data):
    """References whose file exists but whose size differs from when the project was saved."""
    out = []
    for label, r in iter_refs(data):
        p = Path(r['path'])
        if p.is_file() and r.get('size') is not None and p.stat().st_size != r['size']: out.append((label, r))
    return out


def relink(data, folder, limit=SEARCH_LIMIT):
    """Look for missing files under ``folder`` (by name; same size preferred). Returns how many were found."""
    wanted = {}
    for _, r in missing(data): wanted.setdefault(Path(r['path']).name.casefold(), []).append(r)
    if not wanted: return 0
    found = {}; seen = 0
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d.casefold() not in ('$recycle.bin', 'node_modules')]
        for name in files:
            seen += 1
            key = name.casefold()
            if key in wanted:
                found.setdefault(key, []).append(Path(root) / name)
            if seen >= limit: break
        if seen >= limit: break
    count = 0
    for key, refs in wanted.items():
        candidates = found.get(key, [])
        for r in refs:
            if not candidates: continue
            same = [c for c in candidates if r.get('size') is not None and c.stat().st_size == r['size']]
            pick = (same or candidates)[0]
            rename(data, r['path'], str(pick.resolve())); count += 1
    return count


def rename(data, old, new):
    """Point every use of ``old`` at ``new`` (references and per-photo crop boxes)."""
    for _, r in iter_refs(data):
        if r['path'] == old:
            r['path'] = new
            try: st = Path(new).stat(); r['size'] = st.st_size; r['mtime_ns'] = st.st_mtime_ns
            except OSError: pass
    settings = data.get('settings', {})
    try:
        boxes = json.loads(settings.get('crop_boxes') or '{}')
        if old in boxes: boxes[new] = boxes.pop(old); settings['crop_boxes'] = json.dumps(boxes)
    except ValueError:
        pass
    if settings.get('logo_path') == old: settings['logo_path'] = new


def relink_near(data, project_path):
    """Automatic first try: the project's own folder and the folder above it."""
    base = Path(project_path).resolve().parent
    total = 0
    for folder in (base, base.parent):
        if not missing(data): break
        total += relink(data, folder, limit=10_000)
    return total


# --- Save / load -------------------------------------------------------------------------
def capture(app):
    """Everything needed to rebuild the current work, as a JSON-ready dict."""
    settings = {k: v.get() for k, v in app.vars.items()}
    settings['square'] = bool(app.square.get())
    data = {'format': FORMAT, 'version': VERSION, 'saved_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'product_name': app.name.get(), 'shopify_product': app.product,
            'settings': settings, 'logo': ref(settings['logo_path']) if settings.get('logo_path') else None,
            'photos': [{'file': ref(p['path']), 'view': p['view'], 'use': bool(p['use'])} for p in app.photos],
            'video': capture_video(getattr(app, 'video', None))}
    return data


def capture_video(v):
    if v is None or v.full is None: return None
    loop = v.loop_source
    try: start, end = loop if loop else (int(v.start.get()), int(v.end.get()))
    except ValueError: start, end = 0, 0
    step3 = {'on': bool(v.bg_on.get()), 'applied': v.processed is not None, 'engine': v.engine_key(),
             'background_colour': v.bg_colour.get(), 'transparent': bool(v.transparent.get()), 'smooth': bool(v.smooth.get()),
             **{k: var.get() for k, var in v.bg.items()}}
    step4 = {'proportion': v.proportion.get(), 'crop': list(v.current_crop() or ()), 'edge': v.edge.get(), 'logo_on': bool(v.logo_on.get()),
             'logo_corner': v.logo_corner.get(), 'logo_x': v.logo_x.get(), 'logo_y': v.logo_y.get(),
             'logo_width': v.logo_width.get(), 'opacity': v.opacity.get()}
    second = bool(v.steadied is not None and (getattr(v.steadied, 'effect_report', {}) or {}).get('second_pass'))
    return {'source': ref(v.full.path), 'start': start, 'end': end, 'loop_cut': v.original is not None,
            'loop_fps': v.loop_fps.get(), 'loop_size': v.loop_size.get(),
            'step2': {'mode': v.steady.get(), 'applied': v.steadied is not None, 'second_pass': second, 'effects': asdict(v.saved_effects)},
            'step3': step3, 'step4': step4}


def project_path(app, folder=None):
    from core import clean_name
    folder = Path(folder or app.vars['output_dir'].get()).expanduser()
    return folder / (clean_name(app.name.get() or 'Untitled')[:120] + EXT)


def save(app, path=None):
    """Write the project (replacing an older save of the same project). Returns its path."""
    path = Path(path) if path else project_path(app)
    if path.suffix != EXT: path = path.with_name(path.name + EXT)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(capture(app), indent=2), encoding='utf-8'); temp.replace(path)
    return path


def load(path):
    try: data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as e: raise ValueError(f'Could not read the project file: {e}') from None
    if not isinstance(data, dict) or data.get('format') != FORMAT: raise ValueError('This is not an Atlas Photo Studio project.')
    if int(data.get('version', 0)) > VERSION: raise ValueError('This project was saved by a newer version of the app.')
    return data


# --- Windows file association --------------------------------------------------------------
def register_file_type():
    """Open .AtlasPhotoStudio files with this app when double-clicked, and show them with the
    project icon (per user, no admin).

    Only writes the registry when the command differs, so it costs nothing on later starts.
    """
    import sys
    if sys.platform != 'win32': return False
    try:
        import winreg
        if getattr(sys, 'frozen', False):
            command = f'"{sys.executable}" "%1"'
        else:
            exe = Path(sys.executable)
            windowed = exe.with_name('pythonw.exe')
            command = f'"{windowed if windowed.is_file() else exe}" "{Path(__file__).with_name("app.py").resolve()}" "%1"'
        from app_icon import asset
        icon_file = asset('project.ico')
        if getattr(sys, 'frozen', False):
            # The .exe unpacks its files to a temporary folder, so keep a lasting copy of the icon.
            import os, shutil
            lasting = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'AtlasPhotoStudio' / 'project.ico'
            lasting.parent.mkdir(parents=True, exist_ok=True)
            if not lasting.is_file() or lasting.read_bytes() != icon_file.read_bytes(): shutil.copyfile(icon_file, lasting)
            icon_file = lasting
        icon = f'"{icon_file}",0'
        prog = 'AtlasPhotoStudio.Project'
        key = rf'Software\Classes\{prog}\shell\open\command'
        icon_key = rf'Software\Classes\{prog}\DefaultIcon'
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k, winreg.OpenKey(winreg.HKEY_CURRENT_USER, icon_key) as i:
                if winreg.QueryValueEx(k, '')[0] == command and winreg.QueryValueEx(i, '')[0] == icon: return False
        except OSError:
            pass
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf'Software\Classes\{EXT}') as k: winreg.SetValueEx(k, '', 0, winreg.REG_SZ, prog)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf'Software\Classes\{prog}') as k: winreg.SetValueEx(k, '', 0, winreg.REG_SZ, 'Atlas Photo Studio project')
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k: winreg.SetValueEx(k, '', 0, winreg.REG_SZ, command)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, icon_key) as k: winreg.SetValueEx(k, '', 0, winreg.REG_SZ, icon)
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)   # SHCNE_ASSOCCHANGED
        return True
    except Exception:
        return False
