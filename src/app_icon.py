"""The app icon: window/taskbar icon, header mark and the Windows Start-menu shortcut.

The images are drawn by tools/make_icon.py into src/assets/ (the .exe build bundles that
folder). Everything here fails quietly: a missing icon never stops the app starting.
"""
import sys
from pathlib import Path

APP_ID = 'AtlasTools.PhotoVideoStudio'          # Windows taskbar identity (groups our windows)
SHORTCUT_NAME = 'Atlas Photo Studio.lnk'

# Writes System.AppUserModel.ID onto the shortcut, so "Pin to taskbar" from the Start menu
# matches the running window (same taskbar button, our icon).
SET_APP_ID_PS = r'''
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPropertyStore { void GetCount(out uint c); void GetAt(uint i, out PropKey k); void GetValue(ref PropKey k, IntPtr v); void SetValue(ref PropKey k, ref PropVar v); void Commit(); }
[StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PropKey { public Guid Fmtid; public uint Pid; }
[StructLayout(LayoutKind.Explicit)] public struct PropVar { [FieldOffset(0)] public ushort Vt; [FieldOffset(8)] public IntPtr Ptr; [FieldOffset(16)] public IntPtr Pad; }
public static class AtlasLink {
  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHGetPropertyStoreFromParsingName(string path, IntPtr bc, int flags, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
  public static void SetAppId(string link, string id) {
    Guid iid = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"); IPropertyStore store;
    SHGetPropertyStoreFromParsingName(link, IntPtr.Zero, 2, ref iid, out store);
    PropKey key = new PropKey { Fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), Pid = 5 };
    PropVar value = new PropVar { Vt = 31, Ptr = Marshal.StringToCoTaskMemUni(id) };
    try { store.SetValue(ref key, ref value); store.Commit(); }
    finally { Marshal.FreeCoTaskMem(value.Ptr); Marshal.ReleaseComObject(store); }
  }
}
"@
'''


def asset(name):
    """Path of a file in src/assets (inside the bundle when running as the .exe)."""
    base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    return base / 'assets' / name


def lasting_icon(name):
    """A copy of asset ``name`` in the app data folder, named by its content hash.

    Windows caches shortcut and file-type icons by path, so a changed icon must get a new
    path to show up. (The .exe also unpacks its assets to a temporary folder, so they need
    a lasting copy anyway.) Older copies of the same icon are removed."""
    import hashlib, os
    source = asset(name); data = source.read_bytes()
    folder = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.config'))) / 'AtlasPhotoStudio' / 'icons'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f'{source.stem}-{hashlib.sha256(data).hexdigest()[:10]}{source.suffix}'
    if not target.is_file(): target.write_bytes(data)
    for old in folder.glob(f'{source.stem}-*{source.suffix}'):
        if old != target:
            try: old.unlink()
            except OSError: pass
    return target


def set_app_id():
    """Give the process its own taskbar identity, so Windows shows the app icon instead of
    Python's and doesn't group the window with other Python programs. Call before any window."""
    if sys.platform != 'win32': return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def apply_icon(root):
    """Set the icon on ``root``; dialogs and pop-ups (Toplevels) inherit it."""
    try:
        ico = asset('app.ico')
        if sys.platform == 'win32' and ico.is_file(): root.iconbitmap(default=str(ico))   # crisp title bar / taskbar sizes
        import tkinter as tk
        photos = [tk.PhotoImage(master=root, file=str(asset(f'app-{s}.png'))) for s in (256, 64, 48, 32, 16) if asset(f'app-{s}.png').is_file()]
        if photos:
            root.iconphoto(True, *photos); root._icon_photos = photos      # keep references alive
    except Exception:
        pass


def header_mark(master, size=32):
    """The icon as a Tk image for the app header (None if it can't be loaded)."""
    try:
        import tkinter as tk
        path = asset(f'app-{size}.png')
        return tk.PhotoImage(master=master, file=str(path)) if path.is_file() else None
    except Exception:
        return None


def launch_command():
    """(program, arguments) that start the app without a console window."""
    if getattr(sys, 'frozen', False): return sys.executable, ''
    exe = Path(sys.executable); windowed = exe.with_name('pythonw.exe')
    return str(windowed if windowed.is_file() else exe), f'"{Path(__file__).resolve().with_name("app.py")}"'


def ensure_start_menu_shortcut():
    """Add (or repair) "Atlas Photo Studio" in the user's Start menu, with the app icon.

    Per user, no admin rights. Only rewritten when missing or pointing somewhere else,
    so later starts cost one small file read.
    """
    if sys.platform != 'win32': return False
    try:
        import os, subprocess
        programs = Path(os.environ['APPDATA']) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs'
        link = programs / SHORTCUT_NAME
        target, args = launch_command()
        icon = str(lasting_icon('app.ico'))
        stamp = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.config'))) / 'AtlasPhotoStudio' / 'start-menu-shortcut.txt'   # what the shortcut was last written with
        wanted = '\n'.join((target, args, icon))
        if link.is_file() and stamp.is_file() and stamp.read_text(encoding='utf-8') == wanted: return False
        workdir = str(Path(target).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1])
        quote = lambda s: "'" + s.replace("'", "''") + "'"
        script = (f'$s=(New-Object -ComObject WScript.Shell).CreateShortcut({quote(str(link))})\n'
                  f'$s.TargetPath={quote(target)}; $s.Arguments={quote(args)}; $s.WorkingDirectory={quote(workdir)}\n'
                  f'$s.IconLocation={quote(icon + ",0")}; $s.Description={quote("Atlas Tools Photo & Video Studio")}; $s.Save()\n'
                  + SET_APP_ID_PS + f'[AtlasLink]::SetAppId({quote(str(link))}, {quote(APP_ID)})\n')
        programs.mkdir(parents=True, exist_ok=True)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            ps1 = Path(tmp) / 'shortcut.ps1'; ps1.write_text(script, encoding='utf-8-sig')
            subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(ps1)], check=True, timeout=60,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), capture_output=True)
        stamp.parent.mkdir(parents=True, exist_ok=True); stamp.write_text(wanted, encoding='utf-8')
        return True
    except Exception:
        return False
