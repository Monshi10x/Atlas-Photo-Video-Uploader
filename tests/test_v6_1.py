"""v6.1: light previews, cached background masks and the Design System theme."""
import sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core
from core import Settings, render, smart_remove_background, subject_mask


class PreviewSpeedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.photo = Path(self.tmp.name) / 'tool.png'
        im = Image.new('RGB', (400, 300), 'white')
        ImageDraw.Draw(im).rectangle((150, 60, 250, 260), fill=(60, 60, 70))
        im.save(self.photo)
        core._base_preview.cache_clear(); core._preview_mask.cache_clear()
        self.s = Settings(background_mode='smart_subject', background_apply_all='Yes', background_engine='ai_fast', preview_edge=360)

    def tearDown(self):
        core._base_preview.cache_clear(); core._preview_mask.cache_clear()
        self.tmp.cleanup()

    def fake_mask(self, calls):
        def fake(im, engine):
            calls.append(engine)
            a = np.zeros((im.height, im.width), np.uint8); a[:, im.width // 3:2 * im.width // 3] = 255
            return a
        return fake

    def test_model_runs_once_while_refinement_changes(self):
        calls = []
        with mock.patch.object(core, '_ai_background_mask', self.fake_mask(calls)):
            for threshold in (128, 90, 200):
                self.s.background_threshold = threshold
                render(str(self.photo), self.s, preview=True, include_logo=False)
            self.s.background_grow = 3
            render(str(self.photo), self.s, preview=True, include_logo=False)
        self.assertEqual(calls, ['ai_fast'])

    def test_light_preview_skips_background_removal(self):
        calls = []
        with mock.patch.object(core, '_ai_background_mask', self.fake_mask(calls)):
            light = render(str(self.photo), self.s, main=True, preview=True, include_logo=False, background=False)
            self.assertEqual(calls, [])
            self.assertEqual(np.asarray(light)[:, :, 3].min(), 255)
            full = render(str(self.photo), self.s, main=True, preview=True, include_logo=False)
            self.assertEqual(calls, ['ai_fast'])
            self.assertEqual(np.asarray(full)[:, :, 3].min(), 0)

    def test_light_white_key_mainshot(self):
        s = Settings(preview_edge=360)
        light = render(str(self.photo), s, main=True, preview=True, include_logo=False, background=False)
        full = render(str(self.photo), s, main=True, preview=True, include_logo=False)
        self.assertEqual(np.asarray(light)[:, :, 3].min(), 255)
        self.assertEqual(np.asarray(full)[:, :, 3].min(), 0)

    def test_precomputed_mask_matches_grabcut(self):
        im = Image.open(self.photo)
        direct = smart_remove_background(im, 6, 'grabcut', 128, 2, 4)
        cached = smart_remove_background(im, 6, 'grabcut', 128, 2, 4, mask=subject_mask(im, 'grabcut', 6))
        np.testing.assert_array_equal(np.asarray(direct), np.asarray(cached))

    def test_background_applies(self):
        self.assertTrue(core.background_applies(Settings(), main=True))
        self.assertFalse(core.background_applies(Settings(), main=False))
        self.assertTrue(core.background_applies(self.s, main=False))


class ThemeTests(unittest.TestCase):
    def test_apply_theme(self):
        import tkinter as tk
        from tkinter import ttk
        import theme
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'No display: {error}')
        try:
            root.withdraw(); theme.apply_theme(root)
            style = ttk.Style(root)
            self.assertEqual(style.lookup('Canvas.TFrame', 'background'), theme.CANVAS)
            self.assertIn('Atlas.primary.card.button', str(style.layout('Gold.TButton')))
            self.assertIn('Atlas.Card.canvas.border', str(style.layout('Step.TLabelframe')))
            self.assertIn('Atlas.field', str(style.layout('TEntry')))
            # Widgets build without errors using the image-based styles.
            ttk.LabelFrame(root, text='T', style='Step.TLabelframe', padding=theme.card_padding()).pack()
            for cls, kw in ((ttk.Button, {'style': 'Gold.TButton'}), (ttk.Entry, {}), (ttk.Combobox, {}),
                            (ttk.Checkbutton, {}), (ttk.Radiobutton, {}), (ttk.Scale, {}), (ttk.Treeview, {})):
                cls(root, **kw).pack()
            root.update_idletasks()
        finally:
            root.destroy()

    def test_resize_is_throttled(self):
        import time, tkinter as tk
        from tkinter import ttk
        import theme
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'No display: {error}')
        try:
            root.geometry('400x300'); theme.apply_theme(root)
            shell = ttk.Frame(root); theme.throttle_resize(root, shell, delay=50)
            root.update()
            self.assertEqual(shell.winfo_width(), root.winfo_width())
            root.geometry('500x350'); root.update()
            self.assertNotEqual(shell.winfo_width(), root.winfo_width())   # frozen while resizing
            end = time.time() + 2
            while shell.winfo_width() != root.winfo_width() and time.time() < end:
                root.update()
            self.assertEqual((shell.winfo_width(), shell.winfo_height()), (root.winfo_width(), root.winfo_height()))
        finally:
            root.destroy()

    def test_card_recipe_matches_reference(self):
        from theme_render import render, Recipe, Shadow
        im = render(Recipe(10, [(0, '#333333'), (1, '#191919'), (2, '#111111')], [Shadow(0, 18, 34, 0, (0, 0, 0, 92))]),
                    (100, 100), (8, 3, 8, 12))
        self.assertEqual(im.size, (116, 115))
        self.assertEqual(im.getpixel((8 + 50, 3))[:3], (0x33, 0x33, 0x33))      # 1px edge
        self.assertEqual(im.getpixel((8 + 50, 4))[:3], (0x19, 0x19, 0x19))      # inset bevel
        self.assertEqual(im.getpixel((8 + 50, 50)), (0x11, 0x11, 0x11, 255))    # card fill
        self.assertLess(im.getpixel((8, 3))[3], 255)                            # rounded corner
        self.assertGreater(im.getpixel((8 + 50, 3 + 100 + 4))[3], 0)            # drop shadow below


if __name__ == '__main__':
    unittest.main()
