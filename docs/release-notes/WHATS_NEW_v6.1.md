# What's new in Photo & Video Studio 6.1

## Video loop studio: four steps in order

The tab is split in two: **steps 1–4 on the left** (scroll if needed) and a **large preview on the right**. Drag the divider to make the preview larger or smaller. The preview can show any stage (**Show**: full recording, loop, after step 2, after step 3) as a **Join check** (start, return frame and their difference, arranged to use the space) or a **Single frame** with a scrubber, and can play across the join or the whole loop. Preview frames come from a larger cache decoded in the background (up to 720 px); until it's ready the 256 px proxy is shown.

Playback shows **every frame at the loop's real frame rate** (measured 60 fps on a 1080p/60 loop with a colour grade). The first play of a loop renders its frames once, with crop, grade and logo, in parallel worker threads (a few seconds, shown as *Preparing smooth playback*); after that, playback and replays come from that cache. Previously each frame was graded on the fly (about 150 ms with a grade), so playback skipped roughly 9 of every 10 frames.

1. **Find & cut the loop.** Open the video, find loop points, pick a candidate and check the join, then click **Use this loop**. This cuts the loop out of the recording (a crop in time) and can also lower the **frame rate** (e.g. 60 → 30 fps) and the **working size**. The start and matching return frames are kept exactly, so the checked join stays seamless; the frames in between are spaced evenly. Steps 2–4 then work on this loop only. **Change loop** goes back to the full recording.
2. **Steady the tool**, applied on its own with **Apply step 2**: one choice of *None*, *Stabilize*, *Smart Aim* or *Precision shaft lock* (they replace each other). **Settings…** opens the chosen method's options; tool detection for Stabilize/Smart Aim (background colour and tolerance) is now there. The second pass and pass comparison are available with shaft lock. Check the result in the preview before step 3.
3. **Remove the background**, applied on its own with **Apply step 3**, to the step 2 result (or the cut loop if step 2 isn't used). It now uses the **same AI as photo background removal** on every frame: *Fast AI* (ISNet, about 1 s per frame, the default), *Quality AI* (BiRefNet, about 15 s per frame), the *offline fallback* (GrabCut), or the older *colour key* for plain backgrounds. Threshold, grow/shrink and edge softness work as for photos; **Reduce flicker** averages each frame's mask with its neighbours. The panel shows a time estimate, and asks before anything over 3 minutes. Untick the step to export the step 2 result instead. Re-applying step 2 discards an older step 3 result.
4. **Crop, brand & export** the latest stage (the note under step 4 says which), without its matching return frame. Colour Studio sits here; its grade is applied during export.

## Any number of photos

Include as many photos as you like and Export selected exports them all. *Suggest 5* and *AI angles* still propose five views.

## Approve & upload: choose which images

A dropdown next to **Approve & upload** (step 06) chooses what's uploaded: **Selected images only** (the default) or **All images**.

- If the last export matches that choice and nothing has changed since, those exported files are uploaded.
- If there's no up-to-date export of that choice, the app offers to export it now and then carries on with the upload. It keeps the logo choice of your last export (with logo if you haven't exported yet).
- The confirmation names the scope, the image count, the product and the store before anything is published.

## Video export: photo naming and Shopify upload

Step 4 of the video loop studio now names and uploads the video the same way as the photos.

- **Name and alt text:** built from the same filename and alt-text blocks as the photos, without the view and sequence blocks, with **360 ROTATION VIDEO** at the end, e.g. `Atlas Fluted Bit 12mm - 360 ROTATION VIDEO.mp4`.
- **Where it's saved:** **Export looping video** saves straight into the photo export folder (no save dialog). The colour preset and loop report go in its `edit settings` subfolder, like the photos' sidecars. An existing file is never overwritten: a second export becomes `… - 02 - 360 ROTATION VIDEO.mp4`.
- **Approve & upload video:** uploads the export to the Shopify product chosen in Photo workspace step 01, with the alt text above. If there's no up-to-date export, the app offers to export first.
  - The video always takes the **second position** in the product's media, after the first photo (first only if the product has no other media). A later photo upload puts the new photos first and keeps the video second.
  - The app waits up to 10 minutes for Shopify to finish processing the video. If processing takes longer, the video still appears on the product once it finishes.
  - The same upload ledger as the photos prevents duplicate uploads.
- **Transparent exports:** these upload as ProRes `.mov`. Shopify transcodes uploaded videos, so the transparency isn't kept on the storefront. For Shopify, a solid background colour in step 3 is the better choice.

## Video proportions and logo corner

Step 4 has a **Proportion** choice: Free, 1:1 Square, 16:9 Wide, 9:16 Tall, 4:3, 3:4, 4:5 Portrait, 2:1, 3:1 and 4:1 Banner.

- **Crop:** choosing a proportion sets the crop to the largest box of that shape, centred where the current crop is. You can still move it with X / Y.
- **Typing a size:** with a proportion chosen, typing a Width (or Height) sets the other side to match when you press Enter or leave the box. **Reset** goes back to the largest centred crop of the proportion.
- **Output size:** "Output long edge px" sets the longest side, e.g. 1080 gives 1080 × 1080 for Square and 1080 × 270 for 4:1. The app never upscales past the crop size.
- **Logo corner:** a new corner choice (Top left, Top right, Bottom left, Bottom right, Centre) places the logo in relation to the cropped frame.
  - X / Y are now margins in from that corner.
  - Width % is a percentage of the output width. On very wide frames such as 4:1, the logo is shrunk to fit the height.
  - The preview and the export use the same placement code.
- The proportion and logo corner are remembered between sessions. The default, Free with the logo top left, works exactly as before.

## Projects (.AtlasPhotoStudio)

Every photo or video export also saves the project as `<product name>.AtlasPhotoStudio` in the export folder. Double-clicking that file opens the app with the work restored. There are also **Open project…** and **Save project** buttons in the header.

**What it stores:** references to the source photos, the source video and the logo (path, size and modified time), never copies, so a project is only a few kilobytes. It also keeps:
- the photo list, views, order and selection, and the mainshot crops
- every export, naming and colour setting
- the chosen Shopify product
- the video steps 1–4

**Moved or missing files:** opening a project searches the project's folder and the folder above it, including subfolders. Files are matched by name, preferring the same size. Anything still missing is listed, and you can pick folders to search. Files whose size changed since the save are reported in the status bar.

**Restoring the video:** the app reopens the source video and recomputes step 1 (the loop cut, at the saved frame rate and working size) and step 2 (steadying). Step 3 settings and step 4 (proportion, crop, logo) are restored too. Background removal can take minutes, so step 3 is applied again only when you click **Apply step 3**; the status bar says when that's needed, and also when a shaft-lock second pass needs running again.

**Opening on double-click:** on start-up the app registers `.AtlasPhotoStudio` for the current Windows user (HKCU; no admin rights needed), so double-clicking a project opens it.

## Preview One Finished Image / Frame, and Apply Step 3 to Frame

These buttons render one item through the real export pipeline at final quality and open it in a pop-up. Fit, 100 % and 200 % zoom are available, along with mouse-wheel zoom and drag to pan, and transparency shows over a checkerboard. Use them to judge edges, grading and the logo, which the fast low-resolution previews can hide.

- **Preview One Finished Image (photo step 04):** the selected photo at its exact export size, after PNG/JPEG encoding, with the file size shown.
- **Preview One Finished Frame (video preview card):** the frame typed in the **Frame** box next to it, at the export size, with crop, grade and logo. The box only accepts frames that exist (0 to the last frame) and follows the scrubber. If background removal is ticked but step 3 isn't applied yet, or its settings have changed, the step 3 settings are tried on that frame.
- **Apply Step 3 to Frame (video step 3):** background removal on the chosen frame only, at the full working resolution, uncropped, with no grade or logo, so the cutout edge itself can be judged. It shares the Frame box with the preview card. Use it to settle the settings before **Apply step 3** runs them on every frame. Apply step 3 asks for confirmation when the current settings haven't been checked on a frame, and step 3's status shows the last frame checked.

## AI background removal on the graphics card (DirectML)

The AI background models (photo background removal, Colour Studio previews and video step 3) now run on the graphics card through DirectML, which works with any recent Windows graphics card and needs no extra drivers. If the card can't run a model, the app falls back to the CPU automatically: it tests the GPU with a warm-up run when the model loads, so a failure never reaches a real frame.

- **Step 3's progress** shows which one is in use, e.g. `Step 3 (Fast AI, GPU): 30/120 frames`.
- **Measured on a GTX 1070 Ti / i7-8700K**, full step 3 on a 30-frame 1920×1088 clip, including loading the model:

  | Engine | CPU | GPU |
  |---|---|---|
  | Fast AI (ISNet) | 1.19 s/frame | 0.46 s/frame (2.6×) |
  | Quality AI (BiRefNet) | 13.3 s/frame | 7.8 s/frame (1.7×) |

  The model alone is about 11× (ISNet) and 2.8× (BiRefNet) faster on the GPU. GPU and CPU output matched (at most 2/255 difference on any pixel).
- **Step 3 works on several frames at once:** two threads prepare the next frames' masks while the current frame is composited and encoded, and the model itself runs one frame at a time. Fast AI on the GPU then takes **0.205 s/frame** (120-frame loop in 24.5 s, was 0.40 s/frame), with identical output. A third thread gave no further gain. This is for **Fast AI only**: Quality AI got no faster with it (9.8 s/frame against 7.8–8.5 s/frame one at a time, as its model is most of the time), and colour key needs each frame's previous result, so both stay one frame at a time.
- **Package:** `onnxruntime-directml` 1.22.0 replaces `onnxruntime` on Windows. START.bat removes the old CPU package on the next start, since the two share files. 1.22.0 is pinned because 1.23.0 can't load BiRefNet, and 1.20.1 ran BiRefNet barely faster than the CPU.
- **BiRefNet runs with graph optimisations off** on the GPU. With them on, DirectML fails at a fused node.
- **To force the CPU** (for troubleshooting), set the environment variable `ATLAS_AI_DEVICE=cpu` before starting the app.

## Progress bar and Reset

**Progress bar:** while a job runs, a green progress bar appears at the right of the status line whenever the status shows a count (`120/457 frames`, `3 / 12 seconds`) or a percentage (`85 %`), with the percentage beside it. When a message holds several, the last one is used. It disappears when the job finishes.

**Reset** (top right of the header) clears everything for the next product, after a confirmation:
- the photo list, exports list and mainshot crops
- the video and all its steps (step settings are kept)
- the Shopify product and the product name
- the link to the current project file, so the next export saves a new project

Settings are kept: naming blocks, logo, colour grade, export folder and the step 2–4 settings. Nothing on disk is deleted: source files, exports and saved projects stay.

## App icon

The icon is the **Atlas man carrying a camera**. It's built from the Atlas "Man Only" logo artwork (kept at `design/brand/atlas-man.png`): his gear-ringed globe becomes the camera's lens, with a camera body drawn behind it in black leatherette and polished gold, on a dark rounded tile in the container style. At 32 px and below, where the man can't be made out, the icon is a solid gold camera with a dark lens.

It appears in:
- **Every window:** the title bar of the main window and every dialog and pop-up.
- **The taskbar:** the app has its own taskbar identity (`AtlasTools.PhotoVideoStudio`), so it shows this icon and is no longer grouped with other Python programs.
- **The app header:** next to ATLAS TOOLS (48 px). The PREPARE / REVIEW / PUBLISH tagline hides when the window is too narrow for it, so the header buttons always fit.
- **Project files:** `.AtlasPhotoStudio` files show a dark page icon with a gold folded corner and the mark.
- **The Start menu:** on start-up the app adds an **Atlas Photo Studio** shortcut to the current user's Start menu (no admin rights). It opens the app without a console window. Right-click it and choose Pin to taskbar or Pin to Start; the pinned icon and the running window share one taskbar button. The shortcut is rewritten only when the app folder moves.
- **The .exe build:** `tools/BUILD_EXE.bat` embeds the icon and bundles `src/assets`.

The images in `src/assets/` are generated by `tools/make_icon.py`. Edit that script and run it again to change the icon. Windows caches shortcut and file-type icons by file path, so the app points them at copies in `%LOCALAPPDATA%\AtlasPhotoStudio\icons` that are named after their contents: a changed icon gets a new name and shows up on the next start.

## Container styling

Cards follow the supplied product-description styling:
- 16 px rounded corners, a 1 px black edge and #161616 fill
- an `inset 0 1px 2px rgba(255,255,255,.5)` top highlight
- a `5px 8px 10px rgba(0,0,0,.5)` drop shadow

Buttons and the selected tab are the lighter front-level containers: #2a2a2a chips with the same edge, highlight and a smaller drop shadow. Hovering a secondary button tints it gold. On the near-black app background the drop shadow is subtle by nature.

## Connect Shopify

Step 01 (*Match the Shopify product*) shows a green **Connect Shopify** button whenever there's no valid 24-hour access token.

- If the store domain, Client ID and Client Secret are filled in (in **Connections & setup** or saved in Credential Manager), it fetches a new 24-hour token straight away.
- Otherwise it opens **Connections & setup** and the status bar names the missing fields.
- Once connected, the button disappears and step 01 shows the store and the token's expiry time. The button comes back automatically within a minute of the token expiring (5 minutes early, so an upload doesn't start on a token that's about to lapse), or if the store domain or token changes.
- The app remembers the expiry in `%LOCALAPPDATA%\AtlasPhotoStudio\shopify-token.json`: the store, the expiry time and a short fingerprint of the token. The token itself is never written there. A token pasted in by hand, or one saved before 6.1, has no expiry record, so the button asks you to connect once to get a tracked token.

## Faster start-up

- NumPy, OpenCV, SciPy, requests and imageio-ffmpeg now load the first time they're needed (`src/lazy.py`), and are preloaded in the background once the window is showing.
- Saved credentials are read in the background.
- The theme's rendered surfaces are cached as PNGs in `%LOCALAPPDATA%\AtlasPhotoStudio\theme-cache` (rebuilt automatically when the theme changes).

The window is ready in about 1.0 s, down from 1.7 s; imports take 0.16 s instead of 0.8 s.

## Folder layout

The project folder now holds only **START.bat**. Source is in `src/`, docs in `docs/`, the design system in `design/`, presets and examples in `resources/`, and the EXE build script in `tools/`. See the README's *Folder layout* section.


## Faster photo previews: View edit

Background removal (Quality AI, Fast AI, GrabCut or white key) is the slowest edit. Before 6.1, every time you selected a photo or changed a setting, the preview reran it. With **Apply to all images** on, clicking through a batch meant waiting for the AI model on every photo.

From 6.1:

- **Light preview by default.** Selecting a photo shows its crop, logo and colour grade immediately. The summary under the preview reads **LIGHT PREVIEW • background removal not shown, press View edit**.
- **View edit** (step 04, next to *Finished preview*) computes the full edit, including background removal, for the **selected photo only**. The summary then reads **FULL EDIT**. Selecting another photo returns to the light preview, so no other photo is processed.
- **The model runs once per photo.** The raw AI/GrabCut mask is cached separately from the refinement controls. After the first View edit, changing mask threshold, grow/shrink, edge softness, mainshot trim, background colour, colour grade or logo is fast.
- **Colour Studio** caches its background mask the same way, so colour sliders no longer rerun the AI model. Only the first render, or switching the detection engine, does. After **Apply & save defaults** or **Apply to all images**, the selected photo shows its full edit.
- **Exports are unchanged.** Export still applies every edit to every exported photo at full resolution.

Photos whose background isn't changed (non-mainshot photos without *Apply to all images*) show the full edit straight away, because nothing slow applies to them.

## Atlas Tools Design System v1.2

The interface now follows `design/Atlas_Tools_Design_System_v1.2/` (tokens in `tokens.json`). It's implemented in `theme.py`, which maps the tokens to ttk styles:

- Canvas `#050505`. Every step panel uses the v1.2 primary container: solid `#111111` with a 1px `#333333` edge. This replaces the previous warm `#3a3324` edge, which is now kept for secondary panels only.
- Gold `#f5a900` marks brand, the active tab, table headings, keyboard focus and the **one primary action** per workflow:
  - *Export selected* in the photo workspace.
  - *Find best loop points* and *Export looping MP4* in the video studio.
  - *Apply & save defaults* in Colour Studio.

  *Colour Studio*, *Apply to all images* and *Precision shaft lock* are now secondary outline buttons.
- Supporting text is muted `#b9b9b9`. The status bar is muted rather than gold, because gold isn't a warning colour.
- Compact application header (*ATLAS TOOLS* / *PHOTO & VIDEO STUDIO*), with no marketing hero. Uppercase display headings use **Bebas Neue** when it's installed on the PC. Body text uses Arial, from the guide's Helvetica/Arial stack.

### How the reference look is reproduced

Tk can't draw CSS borders, radii or shadows directly. `theme_render.py` renders each `atlas.css` recipe to an image with 4× anti-aliasing, and `theme.py` uses those images as nine-slice ttk elements:

- **Cards and panels** (every numbered step, and the dialog groups) use the v1.2 Shop by Type recipe: 10px radius, 1px `#333333` edge, inset 1px white bevel at 3.5%, solid `#111111`, and the `0 18px 34px` black drop shadow at 36%. Step titles sit above each card in Bebas Neue.
- **Primary button** (`.btn`): 8px radius, gold edge, `#ffc33d → #f5a900` metallic gradient, and a soft gold glow, brighter on hover (`brightness(1.04)`, glow 26%). Pressed darkens to `#d08a00`. Disabled is 55% opacity.
- **Secondary buttons** (`.btn.secondary`): 8px radius, gold edge, translucent black fill, with a gold wash on hover.
- **Keyboard focus**: a 2px gold outline around the focused button.
- **Fields and dropdowns**: 8px radius, `#333333` edge, subtle white gradient over `#101010` and an inset bevel. On focus they get a gold edge, an outer gold ring and a glow. Dropdowns use a gold chevron.
- **Tabs** use the app-sidebar active state: `#211a0d` fill, `#59431a` edge, gold text.
- **Tables** use `.table-wrap`: 10px radius, `#3a3324` edge, solid gold header with dark text.
- **Checkboxes, radios and sliders**: rounded boxes, a gold check or dot, and metallic gold slider thumbs.
- A gold **glint** divider sits under the app header.

### Layout changes made for space

- The **Colour Studio** button moved from a strip above step 01 into the app header.
- The Shopify search results list only appears once a search returns products.
- On tall screens the window opens up to 1250 px high (it was always 1050 px), so the photo list and preview get room.

### Rendering performance

| Measured on a 1480×1250 window | Before | Now |
|---|---|---|
| Start-up (build + first paint) | ~21 s | ~1.7 s |
| Each step while dragging the window edge | 15–23 s | ~4 ms |
| Relayout after the drag stops | — | ~0.2 s (once, 90 ms after release) |
| Switching tabs | 6.5 s | ~0.13 s |

Before 6.1, resizing `main` already took about 0.25 s per step. The causes and fixes:

- **Tiny tiled fill.** The parent-colour fill under every widget was a 4×4 image, and ttk tiles images, so each repaint drew tens of thousands of tiles. It's now a native solid fill.
- **Alpha blending.** Surface images had semi-transparent pixels, which Tk blends in software over their whole area. They're now flattened onto their known background (canvas or card) and fully opaque, and rendered large enough that stretching needs few tiles.
- **Full-window repaints.** Tk's Windows window classes use `CS_HREDRAW | CS_VREDRAW`, so every resize repainted every widget, even unchanged ones. The theme clears those two class flags. Widgets that do change size still redraw themselves.
- **Relayout during drags.** While a window edge is dragged, the content holds its last size and relayouts once 90 ms after the drag stops (`theme.throttle_resize`), so dragging stays smooth.

The remaining start-up time is mostly loading OpenCV, SciPy and NumPy (~0.7 s).

### Remaining deviations from the reference

| Reference | In this app |
|---|---|
| Hover lift (-2px buttons, -5px interactive cards), sheen sweep and other motion | No motion. Hover changes the surface image (brighter gradient, gold wash) instead. |
| Card drop shadow extends ~50px | Rendered faithfully but clipped to a 12px margin below each card and faded out. On the `#050505` canvas the clipped part is effectively invisible (it is in the web reference too). |
| Focus outline offset 3px | Offset 2px, to keep button rows compact. |
| Uppercase, letter-spaced 13px button labels | Button labels keep their existing wording and case (bold Arial 10). |
| Preview canvases and the Shopify results list | Square corners with a 1px `#333333` edge: they are plain Tk widgets, not ttk. |
| Bebas Neue | Used when installed locally; otherwise bold Arial. The font isn't bundled. |
| Tabular figures | Not available in Tk; numbers use the body font. |
| Secondary frames (story, contact, product, idle glints) | Not used, per v1.2: every container uses the primary type-card recipe. |
