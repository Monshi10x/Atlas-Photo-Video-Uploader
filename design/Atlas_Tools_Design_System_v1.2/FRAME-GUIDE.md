# Atlas Tools — container construction v1.2

Source: published Shopify theme `Style 2 - v1` (ID 155372290236), inspected 25 November 2026. The open Chrome homepage tab confirmed the rendered section names and their order. Its connection returned page text rather than computed styles or screenshots. The numeric CSS recipes below are from the theme's actual Liquid CSS and active JSON template settings. The reference is a portable implementation, not a verified pixel-identical screenshot.

## The non-negotiable visual signature

The Atlas surface is **not a flat black box with a yellow outline**. It is a stack: solid near-black base for primary containers (directional lighting only for secondary containers), 1px neutral/warm edge, very thin inset white bevel, deep soft black elevation, and (only for major frames) short localised gold highlights. Interactive cards acquire gold edges and controlled bloom on hover, not constant neon. Large frames use different recipes from individual cards.

Use `atlas.css` then `atlas-frames.css`. Open `frames.html` to compare the actual recipes, including a deliberately flat comparison. The updated `index.html` also loads the frame library. Use `.card` and `.panel` for the primary Shop by Type default: solid #111111, #333333 border, 10px radius, exact source shadow. No permanent glints or surface gradients. Use `.card-gradient` and named frames as explicit secondary variants. Do not apply `.interactive` to static layout shells.

| Family | Actual source | Border | Shadow recipe | Glints / finish |
|---|---|---|---|---|
| Type card | `atlas-shop-by-type.liquid` | 1px #333333, 10px radius | 0 18px 34px black .36; inset 0 0 0 1px white .035 | Flat #111111 base; animated gold wash only on hover |
| Best seller card | `atlas-best-sellers.liquid` | 1px #3a3324, 10px radius | same as type card | white radial .12 at 50% 22%; vertical .052→.012 |
| Card hover | type/best sellers | 1px #f5a900 | 0 22px 42px black .48; 0 0 34px gold .28; inset 1px gold .22 | translateY(-5px), 220ms, 120° gold wash .08 |
| Best seller frame | `atlas-best-sellers.liquid` | gold .32, radius 14px | 0 18px 48px black .32; inset 1px white .025 | 1px × 260px top/bottom glints; 16px gold glow .75 |
| About story | `atlas-about-story.liquid` | #3a3324, 12px radius | 0 24px 55px black .42; inset 1px white .035 | 180px top and diagonal edge glints, .72 opacity, 8px glow .5 |
| Contact | `atlas-contact-form.liquid` | #f5a90055, 14px radius | 0 30px 70px black .46; inset 1px white .026; inset 70px gold .035 | Corner edge highlights at .75 opacity; 96×2px glints, .82 opacity |
| Main product | `atlas-main-product-feature.liquid` | gold .34, 14px radius, 22px cut | 0 22px 58px black .48; inset 1px white .035 | 1.1px SVG gradient rim; 120/150px glints, .78 opacity; diagonal lines |
| Review | `atlas-customer-reviews.liquid` | #3a3324, 10px radius | 0 18px 34px black .34; inset 1px white .03 | no hover lift; border gold .62 and inset gold .14 on hover |
| Advantage | `atlas-advantage.liquid` | #3a3324, 10px radius | same as reviews | hover -4px; gold border .68; inset gold .15 |
| FAQ | `atlas-faqs.liquid` | #3a3324, 8px radius | 0 18px 34px black .24; inset 1px white .025 | hover/open border gold .6, inset gold .1 |

## Implementation

For web and Electron, use the supplied CSS directly. The actual frame construction is contained in `atlas-frames.css`. For Qt or WPF, map the 1px edges, layered gradients, corner glints and shadow offsets to native painting or layered controls; do not replace them with a generic uniform yellow stroke. Native frameworks without CSS inset shadows require a separate 1px inner stroke. In desktop apps use the Shop by Type recipe for both inner groups and enclosing work areas. Reserve story or contact frames for secondary featured content. Save the chamfered product frame for major focal areas.

```html
<link rel="stylesheet" href="atlas.css">
<link rel="stylesheet" href="atlas-frames.css">
<div class="atlas">
  <section class="frame-contact">
    <span class="edge-glint top" aria-hidden="true"></span>
    <span class="edge-glint bottom" aria-hidden="true"></span>
    <span class="edge-glint right" aria-hidden="true"></span>
    <div class="frame-content">
      <h2>PROJECT <em>SETTINGS</em></h2>
      <div class="card interactive" tabindex="0">Tool options</div>
    </div>
  </section>
</div>
```

Product frame markup includes a non-scaling gradient SVG rim; copy it from `frames.html`. Assign unique gradient IDs when rendering several instances. The outer wrapper's drop shadow is a deliberate portable adaptation to preserve elevation outside the clipped corners. Localised glints are decorative, not status indicators. Ensure focus rings remain visible, reserve spacing for hover lift, and avoid clipping card shadows at scroll edges. `prefers-reduced-motion` removes lift and animation.

## Verification criteria

Compare on a black #050505 canvas at the same viewport and display scale. Ensure no broad solid gold outline at rest; the interior edge is visible but subdued. Compare the falloff of the shadow, edge glint placement, panel curvature, radial lighting, corner cuts, and focus/hover states. The supplied HTML uses illustrative labels rather than storefront imagery. Some app spacing, responsive glint widths, product drop shadow and card content are intentionally adapted. No live theme changes were made.
