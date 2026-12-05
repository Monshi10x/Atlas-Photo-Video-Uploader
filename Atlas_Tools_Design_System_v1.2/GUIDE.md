<!-- Container policy revised to v1.2 -->
# ATLAS TOOLS | Design & development guide
Version 2026.11.25 — based on published Shopify theme **Style 2 - v1** (theme ID 155372290236).

## 1. Design intent
Premium industrial tooling: almost-black surfaces, warm metallic gold, high-contrast typography, restrained precision linework, realistic product photography. Avoid generic blue SaaS styling, rounded pill-heavy interfaces, excessive gradients, neon outlines and decorative animation on every element. Use gold for priority, not every label. Use white for content and muted greys for supporting text.

## 2. Verified palette and type
| Role | Value | Origin |
|---|---|---|
| Main canvas | #050505 | Most custom sections |
| Category canvas | #030303 | Shop by type |
| Card | #111111 / #101010 | Category and material cards |
| Story panel | #0d0d0d | About story |
| Product panel | #0b0b0b | Main product feature |
| Warm panel border | #3a3324 | Contact, reviews, product |
| Neutral border | #333333 | Type cards, fields |
| Primary gold | #f5a900 | Most new sections |
| Hero gold | #f5b500 | Banner |
| Material gold | #ffb300 | Shop by material |
| Footer gold | #f5aa00 | Atlas footer |
| Legacy gold | #dca101 | Dawn colour schemes, breadcrumb |
| Secondary hero accent | #0076ff | Banner setting; not default app accent |
| Text | #f4f4f4 / #ffffff | Custom section text |
| Muted | #b9b9b9 | Contact |
| Soft | #8f8f8f | Contact field placeholder |
| Error | #ffb0a8 | Contact field errors |

Display: Bebas Neue Regular (theme asset `BebasNeue-Regular.ttf`), uppercase, weight 400, typically .045em tracking; hero .01em; eyebrow .07em. Body: theme generic sans-serif; Helvetica/Arial stack is a portable approximation, not a verified computed browser font. Body 14–18px. Product titles use bold sans-serif, not condensed display; weight 800, -.02em tracking. Product type uses Bebas Neue and .08em tracking. Numeric outputs should use tabular figures. Hero heading 84px / gold highlight 92px, section heading 64px; mobile typically 42px. FAQ 54px desktop, 38px mobile. Hero buttons use display type 22–28px, other CTA labels bold sans-serif, 13px in main product.

## 3. Layout and page recipes (live enabled template order)
**Home** (`templates/index.json`): atlas-new-banner → atlas-shop-by-type → atlas-shop-by-material → atlas-best-sellers → atlas-contact-form → atlas-customer-reviews → atlas-advantage → atlas-faqs. Banner 600px desktop / 290px mobile, content max 420px, desktop padding 70/50, mobile 30/35. Type grid six desktop cards, 12px gap, 340px minimum height, 10px radius, mobile card width 200px and 320px min height; title 16/14px, subtitle 12/11px. Section width 1500px, padding 44/44, mobile 36/30. Material section width 1500px, gap 12px, radius 12px, padding 60/64, mobile 44/44. Best sellers gap 18px, card radius 10px, outer frame 14px, padding 52/52.

**Contact** (`templates/page.contact.json`): atlas-new-banner → atlas-sales-product-advice → atlas-contact-form → atlas-why-contact-us. Contact hero 600/350px, content max 840px, mobile heading 42/48px, 19/18px body, overlay 30%. Advice section width 1500px, two columns gap 28px; team cards radius 9px, min 210px, gap 18px; text panel gradient #111213 to #070808. Form shell width 1580px, radius 14px, column gap 48px, field gap 12px, field radius 8px. Heading 52/40px within form, page heading 64/42px. Why contact max 1600px, cards radius 9px, gap 18px, padding 56/84.

**About** (`templates/page.about-us-page.json`): atlas-new-banner → atlas-about-story → atlas-who-we-support → atlas-why-atlas-stands-out → atlas-contact-form. Story max 1600px, gap 28px, panel radius 12px, story heading 48/36px, padding 56/44. Who we support and why Atlas cards gap 16px, radius 10px; section padding 48/36. About page shares the contact form treatment.

**Product** (`templates/product.json`): breadcrumb2 → atlas-main-product-feature → atlas-must-have-all → atlas-buy-in-kit → atlas-featured-product → atlas-customer-reviews2 → atlas-speeds-feeds → atlas-suitable-materials → atlas-contact-form → rich-text → related-products → custom blocks → collapsible-content. Main product max 1420px, gap 38px, panel radius 14px, padding 28/52, mobile 16/32. Main layout stacks at 1180px. Preserve separate media, product type, name/spec, price, variants, quantity, stock and purchase CTA, technical specs and benefits. Lower sections may be conditional depending on product content. Must-have width 1440px, gap 14px; kit heading 72px and square CTA; featured product width 1520px, gap 24px, card radius 14px; speeds/feeds max 1500px, card radius 10px; suitable materials max 1540px, gap 22px, card radius 14px. Reviews2 uses 4px buttons and fields. These exceptions should remain local, not overwrite the canonical app token.

**Shared chrome**: announcement bar uses legacy gold #dca101 with dark text, rotating every 5 seconds. Header is always sticky on storefront, middle-left logo, centered mobile logo, desktop mega menu, logo configured 220px. Footer `atlas-footer` max 1560px, desktop horizontal padding 36px, top/bottom 108/48px, mobile 72/44px with 16px sides; logo 250px; gold #f5aa00; muted #cfcfcf; divider #353535; CTA radius 6px. Use official logo artwork, not a typeset recreation.

## 4. Component code rules
Import `atlas.css` and scope all styled UI under `.atlas`. CSS custom properties are the primary implementation. `tokens.json` supports native or cross-platform applications. The HTML gallery is a runnable local reference, not Shopify Liquid. No backend services are included.

- Button: `.btn` primary, `.btn secondary` outline, `.btn hero-btn` display CTA, `.btn full` full-width 54px purchase/action control. Hero gradient exactly #ffd564 → #f5b500 (58%) → #d08a00; product gradient #ffc33d → #f5a900; contact gradient #ffc538 → #f5a900. Hero border rgba(255,227,135,.78), inset white highlight .48. Product CTA glow 0 0 24px rgba(245,169,0,.16). Hover -2px, 180ms. Product sheen traverses in 520ms; banner original glint 820ms, contact 780ms. Disable hover lift for disabled controls.
- Card: `.card interactive`, solid #111111, default 10px radius, neutral #333333 border 1px, shadow 0 18px 34px rgba(0,0,0,.36), inset white .035. Hover -5px, gold border, 220ms and glow 0 0 34px rgba(245,169,0,.28). Use noninteractive `.card` for static content. Do not make non-clickable cards look clickable.
- Panel: `.panel`, same primary Shop by Type recipe as `.card`: solid #111111, 1px #333333 border, 10px radius, layered shadow. Use `.frame-story`, `.frame-contact`, `.frame-product` or `.card-gradient` only as secondary opt-in features.
- Divider: `.glint`, horizontal 1px gold gradient transparent → gold → #fff2b8 → gold → transparent, restrained glow. Use at major section breaks. Angular accents: fine 135°/315° corner traces at ~14–15% gold opacity, small diagonal slashes and sparse blueprint network lines. Decorative SVG must be aria-hidden and pointer-events none. Do not obscure content.
- Inputs: 8px radius, neutral #333 border, near-black background with 3.5% to .8% white vertical overlay, focus gold border and subtle glow (160ms), placeholder #8f8f8f. Keep real labels visible for applications (storefront uses visually hidden labels in contact). Error text #ffb0a8, explicit error message. Disabled state opacity .55 is verified for product CTA.
- Table: `.table-wrap` with `.atlas table`, gold header, dark rows, restrained separators, horizontal scroll on narrow displays. Portable table row padding and alternating fill are adaptation choices. Right align numeric values where appropriate. Never encode status using colour alone.
- FAQ: native `<details>`/`<summary>` or accessible accordion, radius 8px, gap 10px. Cards/panels use 8–14px radii rather than old Dawn 30/40px defaults.
- Icons: simple monoline SVG, rounded joins, gold accents, product purchase icon 21px, 1.7px stroke. Use 20–28px for controls, larger for feature blocks; avoid emoji for UI.

## 5. Application adaptation
Use a compact application header and sidebar rather than a 600px marketing hero for working tools. Keep black canvas, gold active selection, condensed page titles, dark technical panels. Recommended app defaults (not storefront measurements): sidebar 220px, content gap 20px, panels 20–28px internal padding, controls 44px min height, primary action 1 per workflow, form rows 12px. App page heading 36–48px where needed; use the full 64px only for spacious landing pages. Maintain consistent status vocabulary (green/red/amber only for meaningful states). Gold is brand/selection, not automatic warning. Data-heavy interfaces should prioritize legibility and dense-but-readable layouts, not oversized decoration.

For Qt/PySide, WPF, SwiftUI, Flutter or React Native, map JSON tokens to framework colours and dimensions. Native frameworks may not support CSS multi-layer shadows/gradients directly: use a subtle gradient brush and one shadow rather than approximating with oversized glow. On web, use semantic buttons, inputs, nav and tables. Preserve keyboard focus, accessible names, screen reader status announcements, and reduced motion. Keep contrast at least WCAG AA; avoid small muted text over gold. Test keyboard-only, 200% zoom and narrow widths. At 1180px product stacks; at 1100px contact stacks; 989px tablet, 749px mobile and 560px small hero breakpoint. App sidebar becomes horizontally scrollable navigation at 749px in reference code.

## 6. Assets and source traceability
Verified source: live Shopify theme via read-only theme access, 25 Nov 2026. Primary files: `sections/atlas-new-banner.liquid` (lines 510–610 CTA), `atlas-shop-by-type.liquid` (380–435 card), `atlas-contact-form.liquid` (680–810 form), `atlas-main-product-feature.liquid` (1370–1445 CTA, 1857/1876 breakpoints); `templates/index.json`, `page.contact.json`, `page.about-us-page.json`, `product.json`, `sections/header-group.json`, `sections/footer-group.json`, `config/settings_data.json`. Prior design conversations also establish the older #161616/#2a2a2a and #dca101 palette, which should not override current Style 2 styling.

The original font file and logo artwork are not distributed here. Supply your existing licensed Bebas Neue Regular font locally in `fonts/` and approved Atlas logo/product photography. The reference uses a text logo placeholder and CSS geometric decoration. The HTML is an adaptation, not a pixel-exact screenshot or export of the entire theme. Browser tab access did not provide computed styles or live visual measurements; the Shopify section source and settings were used instead. No live storefront changes were made. Exact per-product imagery, conditional blocks and header/footer CSS require further asset-level verification for pixel-perfect reproduction. No visual browser regression test has been performed on this package.

## Version 1.1 — mandatory frame and shadow specification

The companion `FRAME-GUIDE.md` supersedes the earlier generic panel guidance. Use `atlas-frames.css` after `atlas.css` and consult `frames.html` for individual cards, enclosing frames, chamfered product frames, contact shells and interactive states. Preserve the layered 1px border, inset bevel, deep black shadow, localised gold glints and directional surface lighting. These are essential to Atlas Tools' visual identity, not optional decoration.
