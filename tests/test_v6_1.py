"""v6.1: light previews, cached background masks and the Design System theme."""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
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



class StartupTests(unittest.TestCase):
    def test_ui_modules_import_without_heavy_libraries(self):
        import subprocess
        code = ("import sys, studio_v5; heavy=[m for m in ('numpy','cv2','scipy','requests','imageio_ffmpeg') if m in sys.modules];"
                "print(','.join(heavy))")
        root = Path(__file__).resolve().parents[1] / 'src'
        out = subprocess.run([sys.executable, '-c', code], cwd=root, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), '', 'heavy libraries were imported at start-up')

    def test_lazy_module_behaves_like_module(self):
        from lazy import lazy_module, lazy_function
        m = lazy_module('json')
        self.assertEqual(m.dumps([1]), '[1]')
        m.custom_attr = 5                      # writes reach the real module (mock.patch relies on this)
        import json
        self.assertEqual(json.custom_attr, 5)
        del m.custom_attr
        self.assertFalse(hasattr(json, 'custom_attr'))
        self.assertEqual(lazy_function('math', 'sqrt')(9), 3)



class SelectionTests(unittest.TestCase):
    def test_more_than_five_photos_can_be_included(self):
        from types import SimpleNamespace
        import legacy_ui
        photos = [{'path': f'p{i}.jpg', 'view': f'View {i}', 'use': False} for i in range(8)]
        state = {'i': 0}
        app = SimpleNamespace(busy=False, photos=photos, current=lambda: state['i'], refresh=lambda i=None: None)
        with mock.patch.object(legacy_ui.messagebox, 'showinfo') as info:
            for i in range(8):
                state['i'] = i
                legacy_ui.App.toggle(app)
        info.assert_not_called()
        self.assertEqual(sum(p['use'] for p in photos), 8)


class LoopCutTests(unittest.TestCase):
    """Step 1 of the video studio cuts the loop before steps 2-3 process it."""
    @classmethod
    def setUpClass(cls):
        import math
        import imageio_ffmpeg as ff
        cls.tmp = tempfile.TemporaryDirectory()
        cls.source = Path(cls.tmp.name) / 'spin.mp4'
        writer = ff.write_frames(str(cls.source), (160, 120), fps=30, codec='libx264', output_params=['-crf', '0'])
        writer.send(None)
        for i in range(90):
            im = Image.new('RGB', (160, 120), 'white'); d = ImageDraw.Draw(im)
            half = 20 * abs(math.cos(2 * math.pi * i / 30)) + 4
            d.rectangle((80 - half, 20, 80 + half, 100), fill=(60, 60, 70))
            writer.send(np.asarray(im).tobytes())
        writer.close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_full_output_frame_matches_export(self):
        import imageio_ffmpeg as ff
        from video_core import VideoClip
        from colour_video import export_colour_loop, output_frame
        clip = VideoClip(self.source)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                logo = Path(tmp) / 'logo.png'; Image.new('RGBA', (40, 20), (255, 0, 0, 255)).save(logo)
                args = ({'contrast': 20}, (20, 10, 120, 100), 128, str(logo), 20, 6, 6, 100)
                out = Path(tmp) / 'loop.mp4'
                export_colour_loop(clip, 0, 30, out, *args, logo_corner='Bottom right')
                im = output_frame(clip, 5, *args, logo_corner='Bottom right')
                gen = ff.read_frames(str(out), pix_fmt='rgb24'); meta = next(gen)
                frames = [np.frombuffer(d, np.uint8).reshape(meta['size'][1], meta['size'][0], 3) for d in gen]
                self.assertEqual(im.size, tuple(meta['size']))
                diff = np.abs(np.asarray(im.convert('RGB'), np.int16) - frames[5].astype(np.int16))
                self.assertLess(diff.mean(), 4)                    # only H.264 / 4:2:0 differences
        finally:
            clip.close()

    def test_step3_on_one_frame_is_full_resolution(self):
        from video_core import VideoClip
        from video_background import BackgroundSettings
        from colour_video import output_frame
        from colour import DEFAULT
        clip = VideoClip(self.source)
        try:
            s = BackgroundSettings(engine='colour_key', key_color='#000000', tolerance=30, background='transparent')
            im = output_frame(clip, 3, dict(DEFAULT), None, max(128, max(clip.size)), background=s)
            self.assertEqual(im.size, clip.size)
            self.assertEqual(im.mode, 'RGBA')
        finally:
            clip.close()

    def test_frame_box_is_clamped(self):
        import tkinter as tk
        from types import SimpleNamespace
        from full_output import frame_index
        root = tk.Tk(); root.withdraw()
        try:
            panel = SimpleNamespace(test_frame=tk.StringVar(root, '999'), frame_no=tk.IntVar(root, 4))
            clip = SimpleNamespace(count=31)
            self.assertEqual(frame_index(panel, clip), 30); self.assertEqual(panel.test_frame.get(), '30')
            panel.test_frame.set('-5'); self.assertEqual(frame_index(panel, clip), 0)
            panel.test_frame.set('abc'); self.assertEqual(frame_index(panel, clip), 4)   # falls back to the scrubber
        finally:
            root.destroy()

    def test_cut_keeps_frames_and_grid(self):
        from video_core import VideoClip, trim_clip
        full = VideoClip(self.source)
        loop = trim_clip(full, 12, 42)
        try:
            self.assertEqual(loop.count, 31)                       # start..matching return frame, inclusive
            self.assertEqual(loop.fps, full.fps)
            self.assertEqual((loop.loop_start, loop.loop_end), (12, 42))
            self.assertEqual(Path(loop.original_source), Path(self.source).resolve())
            for k in (0, 15, 30):
                diff = np.abs(np.asarray(loop.frame(k), float) - np.asarray(full.frame(12 + k), float)).mean()
                self.assertLess(diff, 4, f'loop frame {k} does not match source frame {12 + k}')
        finally:
            loop.close(); full.close()

    def test_processing_a_cut_loop_keeps_source_name(self):
        from video_core import VideoClip, trim_clip
        from video_effects import Effects, process_clip
        full = VideoClip(self.source); loop = trim_clip(full, 0, 30)
        try:
            out = process_clip(loop, Effects(stabilize=True, remove_background=True, edge=160))
            try:
                self.assertEqual(out.count, loop.count)
                self.assertEqual(Path(out.original_source), Path(self.source).resolve())
            finally:
                out.close()
        finally:
            loop.close(); full.close()

    def test_frame_rate_reduction_keeps_join_frames(self):
        from video_core import loop_frame_indices
        idx = loop_frame_indices(10, 129, 60, 30)
        self.assertEqual((idx[0], idx[-1], len(idx)), (10, 129, 61))         # exact start and return frames
        steps = {b - a for a, b in zip(idx, idx[1:])}
        self.assertTrue(steps <= {1, 2, 3})                                  # evenly spaced
        self.assertEqual(loop_frame_indices(0, 30, 30, 60), list(range(31)))  # never raises the frame rate

    def test_cut_with_lower_fps_and_size(self):
        from video_core import VideoClip, trim_clip
        full = VideoClip(self.source)
        loop = trim_clip(full, 0, 60, fps=15, edge=80)
        try:
            self.assertEqual((loop.count, loop.fps), (31, 15.0))
            self.assertEqual(max(loop.size), 80)
            self.assertEqual((loop.source_frames[0], loop.source_frames[-1]), (0, 60))
        finally:
            loop.close(); full.close()

    def test_playback_frames_render_off_the_main_thread(self):
        """render_frame is pure (no Tk), so playback frames can be prepared in worker threads."""
        import json
        from concurrent.futures import ThreadPoolExecutor
        from video_core import VideoClip
        from video_ui import render_frame
        clip = VideoClip(self.source)
        try:
            params = {'crop': (0, 0, *clip.size), 'colour': json.dumps({'exposure': .3, 'clarity': 20}), 'logo': None}
            with ThreadPoolExecutor(4) as pool:
                frames = list(pool.map(lambda i: render_frame(clip, i, params, (400, 300)), range(clip.count)))
            self.assertEqual(len(frames), clip.count)
            self.assertTrue(all(max(f.size[0] / 400, f.size[1] / 300) > .98 for f in frames))   # fitted (upscaled) to the box
            plain = render_frame(clip, 0, {'crop': None, 'colour': None, 'logo': None})
            self.assertGreater(np.asarray(frames[0]).mean(), np.asarray(plain.resize(frames[0].size)).mean())  # grade applied
        finally:
            clip.close()

    def test_too_short_loop_is_rejected(self):
        from video_core import VideoClip, trim_clip
        full = VideoClip(self.source)
        try:
            with self.assertRaises(ValueError):
                trim_clip(full, 0, 5)                               # 6 frames = 0.2 s
        finally:
            full.close()



class VideoBackgroundTests(unittest.TestCase):
    """Video step 3: per-frame background removal (colour key, and the AI path with a mocked model)."""
    @classmethod
    def setUpClass(cls):
        import math
        import imageio_ffmpeg as ff
        cls.tmp = tempfile.TemporaryDirectory()
        cls.source = Path(cls.tmp.name) / 'spin.mp4'
        writer = ff.write_frames(str(cls.source), (160, 120), fps=30, codec='libx264', output_params=['-crf', '0'], macro_block_size=1)
        writer.send(None)
        for i in range(20):
            im = Image.new('RGB', (160, 120), (230, 230, 230)); d = ImageDraw.Draw(im)
            half = 20 * abs(math.cos(2 * math.pi * i / 20)) + 6
            d.rectangle((80 - half, 15, 80 + half, 105), fill=(60, 60, 70))
            writer.send(np.asarray(im).tobytes())
        writer.close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_colour_key_replaces_background(self):
        from video_core import VideoClip
        from video_background import BackgroundSettings, remove_background_clip
        clip = VideoClip(self.source)
        try:
            out = remove_background_clip(clip, BackgroundSettings(engine='colour_key', key_color='#e6e6e6', background='#00ff00'))
            try:
                frame = np.asarray(out.frame(0))
                self.assertEqual(out.count, clip.count)
                self.assertGreater(frame[3, 3, 1], 200); self.assertLess(frame[3, 3, 0], 40)    # green corner
                self.assertLess(abs(int(frame[60, 80, 0]) - 60), 25)                            # tool kept
                self.assertTrue(out.effects.remove_background)
            finally:
                out.close()
        finally:
            clip.close()

    def test_ai_engine_runs_per_frame_with_transparency(self):
        from video_core import VideoClip
        from video_background import BackgroundSettings, remove_background_clip
        calls = []
        def fake(im, engine):
            calls.append(engine); a = np.asarray(im.convert('L'))
            return np.where(a < 128, 255, 0).astype(np.uint8)
        clip = VideoClip(self.source)
        try:
            with mock.patch.object(core, '_ai_background_mask', fake):
                out = remove_background_clip(clip, BackgroundSettings(engine='ai_fast', background='transparent', smooth=True))
            try:
                self.assertEqual(len(calls), clip.count)                 # one model run per frame
                self.assertEqual(set(calls), {'ai_fast'})
                alpha = np.asarray(out.preview_rgba(5))[:, :, 3]
                self.assertEqual(alpha[2, 2], 0); self.assertEqual(alpha[alpha.shape[0] // 2, alpha.shape[1] // 2], 255)
                self.assertEqual(out.effects.background, 'transparent')
            finally:
                out.close()
        finally:
            clip.close()

    def test_step3_runs_on_step2_result(self):
        from video_core import VideoClip
        from video_effects import Effects, process_clip
        from video_background import BackgroundSettings, remove_background_clip
        clip = VideoClip(self.source)
        try:
            steadied = process_clip(clip, Effects(stabilize=True, remove_background=False, key_color='#e6e6e6', edge=160))
            try:
                out = remove_background_clip(steadied, BackgroundSettings(engine='colour_key', key_color='#e6e6e6'))
                try:
                    self.assertEqual(out.count, steadied.count)
                    self.assertTrue(out.effects.stabilize and out.effects.remove_background)   # step 2 settings carried through
                finally:
                    out.close()
            finally:
                steadied.close()
        finally:
            clip.close()

class UploadScopeTests(unittest.TestCase):
    """Approve & upload uploads the scope chosen in its dropdown."""
    def make_app(self, scope, export_all, signature_matches=True):
        from types import SimpleNamespace
        import legacy_ui
        client = SimpleNamespace(shop='atlas.myshopify.com', upload=mock.Mock())
        app = SimpleNamespace(busy=False, UPLOAD_SCOPES=legacy_ui.App.UPLOAD_SCOPES,
                              upload_scope=SimpleNamespace(get=lambda: scope),
                              product={'id': 'gid://shopify/Product/1', 'title': 'Bit', 'shop': 'atlas.myshopify.com'},
                              client=lambda: client, exports=[{'file': 'a.png'}], export_all_images=export_all,
                              export_includes_logo=True, export_signature='sig', events=mock.Mock(),
                              batch_signature=lambda logo, all_images: 'sig' if signature_matches else 'other',
                              export=mock.Mock(), run_job=mock.Mock(), status=mock.Mock())
        app.upload_all_images = lambda: legacy_ui.App.upload_all_images(app)
        app.upload = lambda: legacy_ui.App.upload(app)
        return app, legacy_ui

    def test_all_images_after_selected_export_offers_export_then_upload(self):
        app, legacy_ui = self.make_app('All images', export_all=False)
        with mock.patch.object(legacy_ui.messagebox, 'askyesno', return_value=True) as ask:
            legacy_ui.App.upload(app)
        self.assertIn('all images', ask.call_args[0][1])
        args, kwargs = app.export.call_args
        self.assertEqual(args, (True, True))          # keep the logo choice, export ALL images
        self.assertIsNotNone(kwargs['then'])           # ...then continue the upload
        app.run_job.assert_not_called()

    def test_selected_scope_with_current_export_uploads(self):
        app, legacy_ui = self.make_app('Selected images only', export_all=False)
        with mock.patch.object(legacy_ui.messagebox, 'askyesno', return_value=True) as ask:
            legacy_ui.App.upload(app)
        self.assertIn('the selected images', ask.call_args[0][1])
        app.export.assert_not_called()
        self.assertEqual(app.run_job.call_args[0][0], 'Uploading to Shopify…')

    def test_stale_export_is_never_uploaded(self):
        app, legacy_ui = self.make_app('Selected images only', export_all=False, signature_matches=False)
        with mock.patch.object(legacy_ui.messagebox, 'askyesno', return_value=False):
            legacy_ui.App.upload(app)
        app.run_job.assert_not_called(); app.export.assert_not_called()

class TokenRecordTests(unittest.TestCase):
    def test_token_validity(self):
        from shopify_api import save_token_record, read_token_record, token_valid
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'token.json'
            save_token_record(path, 'https://Atlas.myshopify.com/', 'shpat_abc', 10_000)
            record = read_token_record(path)
            self.assertNotIn('shpat_abc', path.read_text())               # never stores the token
            self.assertTrue(token_valid(record, 'atlas.myshopify.com', 'shpat_abc', now=5_000))
            self.assertFalse(token_valid(record, 'atlas.myshopify.com', 'shpat_abc', now=9_800))   # within 5 min of expiry
            self.assertFalse(token_valid(record, 'atlas.myshopify.com', 'shpat_other', now=5_000))
            self.assertFalse(token_valid(record, 'other.myshopify.com', 'shpat_abc', now=5_000))
            self.assertFalse(token_valid(None, 'atlas.myshopify.com', 'shpat_abc', now=5_000))
            self.assertIsNone(read_token_record(Path(tmp) / 'missing.json'))

    def test_request_token_details(self):
        import shopify_api
        response = mock.Mock(ok=True); response.json.return_value = {'access_token': 'tok', 'expires_in': 86399}
        with mock.patch('shopify_api.requests.post', return_value=response):
            self.assertEqual(shopify_api.request_access_token('atlas.myshopify.com', 'id', 'secret'), 'tok')
            self.assertEqual(shopify_api.request_access_token('atlas.myshopify.com', 'id', 'secret', details=True), ('tok', 86399))


class VideoNamingTests(unittest.TestCase):
    def test_video_name_uses_photo_blocks_with_suffix(self):
        s = Settings()
        stem, alt = core.video_names(s, 'Atlas Fluted Bit 12mm')
        self.assertEqual(stem, 'Atlas Fluted Bit 12mm - 360 ROTATION VIDEO')
        self.assertEqual(alt, 'Atlas Fluted Bit 12mm - 360 ROTATION VIDEO')
        custom = Settings(filename_blocks='[{"kind":"text","value":"ATLAS","enabled":true},{"kind":"name","value":"","enabled":true},{"kind":"view","value":"","enabled":true}]')
        self.assertEqual(core.video_names(custom, 'Bit')[0], 'ATLAS - Bit - 360 ROTATION VIDEO')
        # Photo names are unchanged, and the mainshot suffix still wins for the first photo.
        self.assertEqual(core.build_name(s.filename_blocks, 'Bit', 'Side', 2, ' - ', False, True), 'Bit - 02 - Side')
        self.assertTrue(core.build_name(s.filename_blocks, 'Bit', 'Main', 1, ' - ', True, True).endswith(' - MAINSHOT CLOSEUP'))

    def test_video_destination_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Settings(output_dir=tmp)
            dest, alt, sidecars = core.video_destination(s, 'Bit', '.mp4')
            self.assertEqual(dest.name, 'Bit - 360 ROTATION VIDEO.mp4'); self.assertEqual(sidecars.name, 'edit settings')
            dest.write_bytes(b'x')
            self.assertEqual(core.video_destination(s, 'Bit', '.mp4')[0].name, 'Bit - 02 - 360 ROTATION VIDEO.mp4')
            with self.assertRaisesRegex(ValueError, 'export folder'): core.video_destination(Settings(), 'Bit', '.mp4')

    def test_video_upload_stages_video_and_verifies_alt(self):
        import hashlib, shopify_api
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'Bit - 360 ROTATION VIDEO.mp4'; p.write_bytes(b'video')
            client = shopify_api.Shopify('atlas.myshopify.com', 'test'); alt = 'Bit - 360 ROTATION VIDEO'
            calls = {}

            def gql(query, variables):
                if 'mutation Stage' in query:
                    calls['stage'] = variables['input'][0]
                    return {'stagedUploadsCreate': {'stagedTargets': [{'url': 'https://upload.test', 'resourceUrl': 'https://res.test/v', 'parameters': []}], 'userErrors': []}}
                if 'mutation Attach' in query:
                    calls['attach'] = variables['media'][0]; return {'productUpdate': {'userErrors': [], 'product': {'id': 'pid'}}}
                if 'mutation Reorder' in query:
                    calls['moves'] = variables['moves']; return {'productReorderMedia': {'job': None, 'mediaUserErrors': []}}
                self.fail('Unexpected operation: ' + query)
            video = {'id': 'gid://shopify/Video/1', 'alt': alt, 'mediaContentType': 'VIDEO'}
            a = {'id': 'img1', 'alt': 'Main', 'status': 'READY'}; b = {'id': 'img2', 'alt': 'Side', 'status': 'READY'}
            media = [('Bit', [a, b]), ('Bit', [a, b, {**video, 'status': 'PROCESSING'}]), ('Bit', [a, b, {**video, 'status': 'READY'}]),
                     ('Bit', [a, b, {**video, 'status': 'READY'}]), ('Bit', [a, {**video, 'status': 'READY'}, b])]
            item = {'file': str(p), 'alt': alt, 'sha256': hashlib.sha256(b'video').hexdigest()}
            with mock.patch.object(client, 'media', side_effect=media), mock.patch.object(client, 'gql', side_effect=gql),                     mock.patch('shopify_api.requests.post', return_value=mock.Mock(ok=True)), mock.patch('shopify_api.time.sleep'):
                self.assertEqual(client.upload_video('pid', item, Path(tmp) / 'ledger.json', lambda m: None), 'ready')
            self.assertEqual(calls['stage']['resource'], 'VIDEO'); self.assertEqual(calls['stage']['mimeType'], 'video/mp4')
            self.assertEqual(calls['stage']['fileSize'], '5')
            self.assertEqual(calls['attach']['mediaContentType'], 'VIDEO'); self.assertEqual(calls['attach']['alt'], alt)
            self.assertEqual(calls['moves'], [{'id': 'img1', 'newPosition': '0'}, {'id': 'gid://shopify/Video/1', 'newPosition': '1'}])
            self.assertEqual(shopify_api.media_type('a.MOV'), ('VIDEO', 'video/quicktime'))
            self.assertEqual(shopify_api.media_type('a.png'), ('IMAGE', 'image/png'))

    def test_photo_upload_keeps_video_second(self):
        import hashlib, shopify_api
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.jpg'; p.write_bytes(b'photo'); digest = hashlib.sha256(b'photo').hexdigest()
            client = shopify_api.Shopify('atlas.myshopify.com', 'test'); pid = 'pid'
            key = hashlib.sha256((client.shop + pid + digest + 'Main').encode()).hexdigest()
            ledger = Path(tmp) / 'ledger.json'; ledger.write_text(json.dumps({key: {'id': 'img1'}}))
            vid = {'id': 'vid', 'alt': 'V', 'status': 'READY', 'mediaContentType': 'VIDEO'}; img = {'id': 'img1', 'alt': 'Main', 'status': 'READY'}
            moves = []

            def gql(query, variables):
                moves.append(variables['moves']); return {'productReorderMedia': {'job': None, 'mediaUserErrors': []}}
            with mock.patch.object(client, 'media', side_effect=[('Bit', [vid, img]), ('Bit', [vid, img]), ('Bit', [img, vid])]), mock.patch.object(client, 'gql', side_effect=gql):
                client.upload(pid, [{'file': str(p), 'sha256': digest, 'alt': 'Main'}], ledger, lambda m: None)
            self.assertEqual(moves, [[{'id': 'img1', 'newPosition': '0'}, {'id': 'vid', 'newPosition': '1'}]])

    def test_sidecars_go_to_edit_settings(self):
        import colour_video, inspect
        self.assertIn('sidecar_dir', inspect.signature(colour_video.export_colour_loop).parameters)


class VideoProportionTests(unittest.TestCase):
    def test_largest_ratio_box(self):
        from crop_geometry import largest_ratio_box
        self.assertEqual(largest_ratio_box((1920, 1080), 1), (420, 0, 1080, 1080))
        self.assertEqual(largest_ratio_box((1920, 1080), 4), (0, 300, 1920, 480))
        self.assertEqual(largest_ratio_box((1920, 1080), 9 / 16), (656, 0, 608, 1080))
        self.assertEqual(largest_ratio_box((1920, 1080), None), (0, 0, 1920, 1080))
        # Centred on the current crop where it fits, clamped inside the frame.
        self.assertEqual(largest_ratio_box((1920, 1080), 1, (1800, 540)), (840, 0, 1080, 1080))
        for ratio in (1, 16 / 9, 4, 4 / 5, 3):
            x, y, w, h = largest_ratio_box((1918, 1078), ratio)
            self.assertEqual((w % 2, h % 2), (0, 0)); self.assertLessEqual(x + w, 1918); self.assertLessEqual(y + h, 1078)

    def test_logo_box_follows_corner(self):
        from colour_video import logo_box
        self.assertEqual(logo_box((1000, 250), (200, 100), 20, 24, 24, 'Top left'), (24, 24, 200, 100))
        self.assertEqual(logo_box((1000, 250), (200, 100), 20, 24, 24, 'Bottom right'), (776, 126, 200, 100))
        self.assertEqual(logo_box((1000, 250), (200, 100), 20, 0, 0, 'Centre'), (400, 75, 200, 100))
        # A logo taller than a 4:1 banner is fitted to its height.
        self.assertEqual(logo_box((1000, 250), (100, 200), 50, 0, 0, 'Top right'), (875, 0, 125, 250))

    def test_preview_and_export_place_the_logo_alike(self):
        import video_ui
        with tempfile.TemporaryDirectory() as tmp:
            logo = Path(tmp) / 'logo.png'; Image.new('RGBA', (40, 20), (255, 0, 0, 255)).save(logo)
            clip = mock.Mock(size=(400, 400)); del clip.preview_rgba; del clip.alpha_proxy
            clip.preview_frame.return_value = Image.new('RGB', (400, 400), (0, 0, 0))
            params = {'crop': (0, 100, 400, 100), 'colour': None,
                      'logo': {'path': str(logo), 'edge': 400, 'width': 10, 'x': 10, 'y': 10, 'opacity': 100, 'corner': 'Bottom right'}}
            im = np.asarray(video_ui.render_frame(clip, 0, params))
            ys, xs = np.nonzero(im[:, :, 0] > 128)
            self.assertEqual((xs.min(), xs.max(), ys.min(), ys.max()), (350, 389, 70, 89))


class ProjectTests(unittest.TestCase):
    def data(self, root):
        import project
        photos = [root / 'a' / 'one.jpg', root / 'a' / 'two.jpg']
        for p in photos: p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b'x' * 10)
        return {'format': project.FORMAT, 'version': 1, 'settings': {'crop_boxes': json.dumps({str(photos[0]): [0, 0, 1, 1]}), 'logo_path': ''},
                'photos': [{'file': project.ref(p), 'view': 'V', 'use': True} for p in photos], 'logo': None, 'video': None}

    def test_relink_moved_files_and_crop_boxes(self):
        import project, shutil
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); data = self.data(root); old = data['photos'][0]['file']['path']
            shutil.move(str(root / 'a'), str(root / 'b' / 'c'))
            self.assertEqual(len(project.missing(data)), 2)
            self.assertEqual(project.relink(data, root), 2); self.assertEqual(project.missing(data), [])
            self.assertTrue(data['photos'][0]['file']['path'].endswith(str(Path('b/c/one.jpg'))))
            boxes = json.loads(data['settings']['crop_boxes'])
            self.assertNotIn(old, boxes); self.assertIn(data['photos'][0]['file']['path'], boxes)

    def test_relink_prefers_same_size(self):
        import project
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); data = self.data(root)
            for p in (root / 'a').iterdir(): p.unlink()
            (root / 'x').mkdir(); (root / 'x' / 'one.jpg').write_bytes(b'y' * 3)
            (root / 'y').mkdir(); (root / 'y' / 'one.jpg').write_bytes(b'z' * 10)
            project.relink(data, root)
            self.assertIn(str(Path('y/one.jpg')), data['photos'][0]['file']['path'])

    def test_load_rejects_other_files(self):
        import project
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / 'x.AtlasPhotoStudio'; bad.write_text('{"hello": 1}')
            with self.assertRaisesRegex(ValueError, 'not an Atlas'): project.load(bad)


class StatusProgressTests(unittest.TestCase):
    def test_reads_counts_and_percentages(self):
        from status_progress import fraction
        self.assertAlmostEqual(fraction('Step 3 (Fast AI): 120/457 frames'), 120 / 457)
        self.assertAlmostEqual(fraction('Preparing video: 3 / 12 seconds'), .25)
        self.assertAlmostEqual(fraction('Uploading: 85 % sent'), .85)
        self.assertAlmostEqual(fraction('Grading and exporting: 30/30 frames'), 1)

    def test_ignores_text_without_progress(self):
        from status_progress import fraction
        for text in ('Cutting the loop: frames 0 → 30 at 15 fps (31 frames, 320 × 240)', 'Step 3 applied.', 'Bad: 9/4', 'Ratio 4:1 Banner', 'Over 150 %'):
            self.assertIsNone(fraction(text), text)

    def test_uses_the_last_value(self):
        from status_progress import fraction
        self.assertAlmostEqual(fraction('Pass 1/2 — measuring: 50/100'), .5)


class AppIconTests(unittest.TestCase):
    def test_icon_files_have_every_size(self):
        from PIL import Image
        from app_icon import asset
        for name in ('app.ico', 'project.ico'):
            with Image.open(asset(name)) as ico:
                self.assertTrue({(16, 16), (32, 32), (48, 48), (256, 256)} <= set(ico.info['sizes']), name)
        for size in (16, 32, 48, 256):
            with Image.open(asset(f'app-{size}.png')) as im:
                self.assertEqual(im.size, (size, size)); self.assertEqual(im.mode, 'RGBA')

    def test_icon_applies_to_window_and_header(self):
        import tkinter as tk
        import app_icon
        root = tk.Tk(); root.withdraw()
        try:
            app_icon.apply_icon(root)
            self.assertTrue(getattr(root, '_icon_photos', None))
            mark = app_icon.header_mark(root, 32)
            self.assertEqual((mark.width(), mark.height()), (32, 32))
        finally:
            root.destroy()


class ContainerStyleTests(unittest.TestCase):
    def test_inset_highlight_and_offset_shadow(self):
        from theme_render import Recipe, Shadow, render
        r = Recipe(16, [(0, '#000000'), (1, '#161616')], [Shadow(5, 8, 10, 0, (0, 0, 0, 128))], insets=[Shadow(0, 1, 2, 0, (255, 255, 255, 128))])
        im = render(r, (100, 60), (6, 3, 16, 19))
        top = im.getpixel((56, 3 + 1)); middle = im.getpixel((56, 3 + 30))
        self.assertGreater(top[0], middle[0] + 20)               # white highlight along the top edge
        self.assertEqual(im.getpixel((56, 3))[:3], (0, 0, 0))    # 1px black edge
        self.assertGreater(im.getpixel((6 + 100 + 6, 3 + 60 + 6))[3], im.getpixel((2, 1))[3])   # shadow falls right/below


class GpuTests(unittest.TestCase):
    """AI background removal uses DirectML when it works, and always falls back to the CPU."""

    def test_cpu_override(self):
        with mock.patch.dict('os.environ', {'ATLAS_AI_DEVICE': 'cpu'}):
            self.assertIsNone(core._gpu_session('isnet-general-use'))

    def test_no_directml(self):
        import onnxruntime
        with mock.patch.dict('os.environ', {'ATLAS_AI_DEVICE': ''}), \
             mock.patch.object(onnxruntime, 'get_available_providers', return_value=['CPUExecutionProvider']):
            self.assertIsNone(core._gpu_session('isnet-general-use'))

    def test_gpu_failure_falls_back(self):
        import onnxruntime
        from rembg import sessions

        def broken(*a, **k): raise RuntimeError('DmlFusedNode failed')
        fake = mock.Mock(); fake.name.return_value = 'isnet-general-use'; fake.side_effect = broken
        with mock.patch.dict('os.environ', {'ATLAS_AI_DEVICE': ''}), \
             mock.patch.object(onnxruntime, 'get_available_providers', return_value=['DmlExecutionProvider', 'CPUExecutionProvider']), \
             mock.patch.object(sessions, 'sessions_class', [fake]):
            self.assertIsNone(core._gpu_session('isnet-general-use'))

    def test_birefnet_runs_unoptimised_on_gpu(self):
        import onnxruntime
        from rembg import sessions
        seen = {}

        def make(model, opts, providers):
            seen['level'] = opts.graph_optimization_level; seen['providers'] = providers
            inner = mock.Mock(); inner.get_providers.return_value = ['DmlExecutionProvider', 'CPUExecutionProvider']
            inner.get_inputs.return_value = [mock.Mock(shape=[1, 3, 8, 8])]
            return mock.Mock(inner_session=inner)
        fake = mock.Mock(side_effect=make); fake.name.return_value = 'birefnet-general'
        with mock.patch.dict('os.environ', {'ATLAS_AI_DEVICE': ''}), \
             mock.patch.object(onnxruntime, 'get_available_providers', return_value=['DmlExecutionProvider', 'CPUExecutionProvider']), \
             mock.patch.object(sessions, 'sessions_class', [fake]):
            self.assertIsNotNone(core._gpu_session('birefnet-general'))
        self.assertEqual(seen['level'], onnxruntime.GraphOptimizationLevel.ORT_DISABLE_ALL)
        self.assertEqual(seen['providers'][0], 'DmlExecutionProvider')

    def test_masks_in_parallel_keep_frame_order(self):
        import random, threading, time
        from video_background import BackgroundSettings, _masked_frames
        threads = set()

        def slow(rgb, s, previous):
            threads.add(threading.get_ident()); time.sleep(random.random() * .01)
            return np.full((2, 2), rgb[0, 0, 0], np.uint8), None
        frames = [np.full((2, 2, 3), i, np.uint8) for i in range(20)]
        with mock.patch('video_background._raw_mask', slow):
            out = list(_masked_frames(iter(frames), BackgroundSettings(engine='ai_fast')))
        self.assertEqual([int(m[0, 0]) for _, m in out], list(range(20)))
        self.assertEqual([int(r[0, 0, 0]) for r, _ in out], list(range(20)))
        self.assertGreater(len(threads), 1)

    def test_mask_error_reaches_step3(self):
        from video_background import BackgroundSettings, _masked_frames

        def broken(rgb, s, previous):
            if rgb[0, 0, 0] == 5: raise RuntimeError('model failed')
            return np.zeros((2, 2), np.uint8), None
        frames = [np.full((2, 2, 3), i, np.uint8) for i in range(10)]
        with mock.patch('video_background._raw_mask', broken), self.assertRaisesRegex(RuntimeError, 'model failed'):
            list(_masked_frames(iter(frames), BackgroundSettings(engine='ai_fast')))

    def test_colour_key_stays_sequential(self):
        import threading
        from video_background import BackgroundSettings, _masked_frames
        seen = []

        def chained(rgb, s, previous):
            seen.append((threading.get_ident(), previous)); return np.zeros((2, 2), np.uint8), int(rgb[0, 0, 0])
        frames = [np.full((2, 2, 3), i, np.uint8) for i in range(5)]
        with mock.patch('video_background._raw_mask', chained):
            list(_masked_frames(iter(frames), BackgroundSettings(engine='colour_key')))
        self.assertEqual([p for _, p in seen], [None, 0, 1, 2, 3])         # each frame gets the previous one's result
        self.assertEqual(len({t for t, _ in seen}), 1)

    def test_model_runs_one_at_a_time(self):
        import threading, time
        active = []; peak = []

        class Inner:
            def run(self, *a):
                active.append(1); peak.append(len(active)); time.sleep(.01); active.pop(); return 'ok'
            def get_providers(self): return ['CPUExecutionProvider']
        wrapped = core._OneRunAtATime(Inner())
        workers = [threading.Thread(target=wrapped.run) for _ in range(4)]
        for t in workers: t.start()
        for t in workers: t.join()
        self.assertEqual(max(peak), 1); self.assertEqual(wrapped.get_providers(), ['CPUExecutionProvider'])

    def test_device_unknown_until_loaded(self):
        self.assertIsNone(core.ai_device('colour_key'))
        with mock.patch.object(core, '_loaded_models', set()):
            self.assertIsNone(core.ai_device('ai_fast'))


if __name__ == '__main__':
    unittest.main()
