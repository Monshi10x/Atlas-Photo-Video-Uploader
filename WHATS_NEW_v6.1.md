# What's new in Photo & Video Studio 6.1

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

The interface now follows `Atlas_Tools_Design_System_v1.2/` (tokens in `tokens.json`). It's implemented in `theme.py`, which maps the tokens to ttk styles:

- Canvas `#050505`. Every step panel uses the v1.2 primary container: solid `#111111` with a 1px `#333333` edge. This replaces the previous warm `#3a3324` edge, which is now kept for secondary panels only.
- Gold `#f5a900` marks brand, the active tab, table headings, keyboard focus and the **one primary action** per workflow:
  - *Export selected* in the photo workspace.
  - *Find best loop points* and *Export looping MP4* in the video studio.
  - *Apply & save defaults* in Colour Studio.

  *Colour Studio*, *Apply to all images* and *Precision shaft lock* are now secondary outline buttons.
- Secondary buttons are outlined on dark and turn gold on hover and focus. Fields are near-black with a `#333333` edge and a gold edge on focus. Supporting text is muted `#b9b9b9`. The status bar is muted rather than gold, because gold isn't a warning colour.
- Compact application header (*ATLAS TOOLS* / *PHOTO & VIDEO STUDIO*), with no marketing hero. Uppercase display headings use **Bebas Neue** when it's installed on the PC. Body text uses Arial, from the guide's Helvetica/Arial stack.

### Documented deviations from the reference

Tk/ttk can't reproduce every web recipe in the design system:

| Reference | In this app |
|---|---|
| 10px card / 8px button and field radii | Square corners. ttk has no border radius. |
| Layered card shadow (`0 18px 34px` black .36 + inset white .035) | Flat 1px `#333333` edge. ttk has no shadows. |
| Metallic gold gradient on primary buttons | Solid `#f5a900`, hover `#ffc33d`, pressed `#d08a00`. |
| Hover lift (-2px buttons, -5px cards) and sheen/glint motion | None. Hover changes border and text colour only. |
| Bebas Neue display font | Used only if installed locally; otherwise bold Arial at a smaller size. The font isn't bundled. |
| Tabular figures for numbers | Not available in Tk; numbers use the body font. |
| Secondary frames (story, contact, product, glints) | Not used. Every container is the primary type-card recipe. |

Layouts, controls and workflows are otherwise unchanged.
