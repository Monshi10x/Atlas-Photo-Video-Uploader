"""Deferred imports for heavy libraries (NumPy, OpenCV, SciPy, requests, imageio-ffmpeg).

Loading them at start-up took ~0.8 s before the window could appear. A module
proxy imports the real library the first time one of its attributes is used, so
``np = lazy_module('numpy')`` behaves like ``import numpy as np`` without the
start-up cost. ``preload`` warms them up in a background thread once the window
is showing, so the first photo import doesn't pause either.
"""
import importlib
import threading


class _LazyModule:
    __slots__ = ('_name', '_module')

    def __init__(self, name):
        object.__setattr__(self, '_name', name)
        object.__setattr__(self, '_module', None)

    def _load(self):
        module = object.__getattribute__(self, '_module')
        if module is None:
            module = importlib.import_module(object.__getattribute__(self, '_name'))
            object.__setattr__(self, '_module', module)
        return module

    def __getattr__(self, attr):
        return getattr(self._load(), attr)

    # Writes go to the real module, exactly as with a normal import (mock.patch relies on this).
    def __setattr__(self, attr, value):
        setattr(self._load(), attr, value)

    def __delattr__(self, attr):
        delattr(self._load(), attr)

    def __dir__(self):
        return dir(self._load())

    def __repr__(self):
        loaded = object.__getattribute__(self, '_module') is not None
        return f"<lazy module {object.__getattribute__(self, '_name')!r}{' (loaded)' if loaded else ''}>"


def lazy_module(name):
    """Return a proxy for module ``name`` that imports it on first attribute access."""
    return _LazyModule(name)


def lazy_function(module, name):
    """Return a callable that imports ``module`` and calls its ``name`` on first use."""
    proxy = _LazyModule(module)

    def call(*args, **kwargs):
        return getattr(proxy, name)(*args, **kwargs)
    call.__name__ = name
    call.__qualname__ = name
    return call


HEAVY = ('numpy', 'cv2', 'scipy.ndimage', 'requests', 'imageio_ffmpeg')


def preload(names=HEAVY):
    """Import ``names`` in a daemon thread (Python's import lock makes this safe)."""
    def work():
        for name in names:
            try:
                importlib.import_module(name)
            except Exception:
                pass  # the real use reports a clear error later
    threading.Thread(target=work, name='atlas-preload', daemon=True).start()
