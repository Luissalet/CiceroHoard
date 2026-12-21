---
name: "Cicero image-block figures"
description: "Scoped record of portable Vitruvius figures in the incumbent slide image editor"
colors:
  primary: "#d98f86"
  primary-hover: "#e3aca5"
  primary-ink: "#1a1414"
  neutral-bg: "#1c1515"
  neutral-field: "#161110"
  neutral-surface: "#241d1c"
  neutral-elevated: "#2f2625"
  neutral-border: "#423736"
  neutral-text: "#ece3e1"
  neutral-muted: "#beb5b4"
typography:
  body:
    fontFamily: "Source Sans 3, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Noto Sans, Liberation Sans, Arial, sans-serif"
    fontSize: "14px"
    lineHeight: 1.5
  control:
    fontSize: "13px"
    fontWeight: 600
    lineHeight: "18px"
  small-control:
    fontSize: "12px"
    fontWeight: 600
    lineHeight: "18px"
  label:
    fontSize: "12px"
    fontWeight: 600
rounded:
  button: "7px"
  field: "6px"
  block: "8px"
spacing:
  field: "6px 9px"
  button: "6px 13px"
  small-button: "2px 9px"
  block: "10px"
  actions: "8px"
components:
  button-secondary:
    backgroundColor: "{colors.neutral-elevated}"
    textColor: "{colors.neutral-text}"
    rounded: "{rounded.button}"
    padding: "{spacing.small-button}"
  field:
    backgroundColor: "{colors.neutral-field}"
    textColor: "{colors.neutral-text}"
    rounded: "{rounded.field}"
    padding: "{spacing.field}"
  block:
    backgroundColor: "{colors.neutral-elevated}"
    rounded: "{rounded.block}"
    padding: "{spacing.block}"
---

# Image-block figures surface record

> Final status, 20 October 2026: independently approved through CAS4, integrated in Main at be7769bfe0750b17eba5ab2e692bb1804e3276c1 and final package installed. Earlier isolated/pending statements below are preserved historical checkpoints, superseded by the final closure at the end of this record.

## Overview

**Creative North Star: "Existing Cicero slide workbench"**

This Operate extension imports a portable Vitruvius figure through the existing image upload control and keeps its native source beside the image asset. The slide, caption, crop and other editing controls remain part of the incumbent slide editor. Warm dark surfaces, muted coral actions, serif headings and sans controls are observed implementation facts; no replacement identity is introduced.

This brief covers `client/src/pages/deck/BlockEditor.jsx`, its API/i18n support and native figure storage. The companion `.impeccable/surfaces/figures.json` is surface-scoped. Root PRODUCT.md and DESIGN.md are absent at this checkpoint, but Cicero is an existing product with an established implementation. This record neither creates a root design system nor asserts automatic discovery by the context loader. The figures extension remains in an isolated worktree, unintegrated and uninstalled.

**Key Characteristics:**
- The existing image selector accepts PNG, JPEG, WebP and portable `.vfigure` files.
- Title, revision, document ID and optional page ID form one source group below the selector.
- Origin and source-download actions sit together using existing small buttons.
- Replacement changes the image asset while retaining the current block's caption, crop, position and other properties.
- Imported source is a frozen revision; opening the origin does not synchronize it automatically.

## Colors

### Primary

Muted coral is the inherited selection, action and focus accent. Its lighter sibling belongs to existing primary-action hover. The two figure-source actions use the secondary button treatment instead of creating another accent hierarchy.

### Neutral

Warm charcoal grounds distinguish the page, panels, raised image blocks and sunken fields. Pale text carries the title and revision; muted helper text carries document/page identity and upload guidance. The white figure and slide are authored content rather than shell color tokens.

**The Content Ground Rule.** Preserve the figure's authored preview independently of the surrounding Cicero theme.

## Typography

The loaded Hoard stylesheet assigns the body its Source Sans 3 and system fallback stack, superseding the layered Segoe UI declaration in `index.css`. Body and source-title copy use the body size; upload guidance, identifiers and small actions use the existing compact label/control sizes. The source group wraps words and its action row wraps buttons. The incumbent serif heading relationship remains unchanged.

`browser-results.json` records this body CSS stack and `document.fonts: []` for both apps at desktop/mobile sizes. Neither the declaration nor these captures proves Source Sans 3 or Cinzel was loaded. No webfont-loading claim is made.

## Layout

At the observed desktop width (1440px), the existing slide layout places thumbnails, slide preview and a 400px editor column beside one another. Its source CSS changes to two columns from 1024px and a sequential single column below that. On the observed mobile width (390px), the image block is in the normal vertical editing flow below the slide preview; no new overlay or floating source panel is added.

Within each image block, the preview precedes the upload/replace selector and accepted-format guidance. Provenance follows those controls and precedes the caption and fit fields. Title/revision and muted document/page identity are separate lines; the two source actions wrap together with an 8px gap. The supplied R2 detail captures show readable provenance and both actions at desktop/mobile sizes. Long full-page mobile captures establish sequence; their scaled display alone is not used to judge text size.

## Elevation & Depth

The extension uses the existing flat raised block surface, thin border and tonal fields. No new shadow or material treatment is added. Existing buttons transition background/border over 0.16s; the source group adds no motion.

## Shapes

Image blocks retain their existing rounded bordered container; fields and small buttons use the incumbent radii. The preview keeps its image border and rounded corners. Document geometry and the synthetic PNG's shapes are content and do not establish new shell primitives.

## Components

### Upload and replacement

Subir imagen / Cambiar imagen retains the existing labelled file input, busy upload flow and disabled behavior. Guidance explicitly adds Vitruvius `.vfigure` alongside ordinary images and the existing 15MB limit. The actual input also accepts `.json`; the native upload path recognizes either extension as a figure package. Invalid packages are rejected through the existing operation/error flow. Those errors and focus/hover appearance are not separately captured here.

The upload applies a returned `asset_id` to the latest block only if its request sequence and previous asset still match. It preserves current caption, fit, focus position, frame, identity and other block fields. Source reads discard stale responses after the asset changes or the component unmounts. This describes implemented behavior rather than a blanket race-freedom or accessibility certification.

### Figure source group

The labelled source group shows title (or document ID when untitled), Revisión/Revision, Documento de Vitruvius/Vitruvius document and optional page ID. Abrir en Vitruvius / Open in Vitruvius appears when an origin editor URL exists and opens separately. Descargar figura y fuente / Download figure and source downloads the retained package. The download is available without contacting the originating Hoard.

Source lookup uses `GET /api/assets/{asset_id}/source`; download adds `?download=true`. Ordinary images have no figure metadata, so they omit the group. A lookup error uses the inherited helper text with `role=status` rather than an empty source panel.

**The Frozen Source Rule.** Download the imported revision and native source attached to that asset; an origin link does not imply live synchronization.

### Native package and image controls

`vitruvius.figure/1` carries document ID, revision, title, optional selected page, full native content, origin links and a PNG preview. Cicero stores the preview through the existing asset store and retains the native metadata with it. Selecting one editorial page for the preview does not reduce the retained native document to that page. Different retained revisions may have identical preview pixels and remain distinct source assets. Caption and contain/cover with horizontal/vertical crop focus stay in their ordinary locations beneath provenance.

## Do's and Don'ts

### Do:
- **Do** extend the ordinary image selector and retain caption and crop controls in their existing flow.
- **Do** keep source identity, revision and the two related actions grouped and readable on narrow screens.
- **Do** preserve the full imported native source independently of its preview pixels.
- **Do** retain current block properties when an uploaded figure replaces its asset.

### Don't:
- **Don't** treat opening the origin as live synchronization or rewriting the imported revision.
- **Don't** promote authored figure colors or synthetic QA geometry into shell tokens.
- **Don't** infer loaded webfonts, unseen-state certification or installed activation from this scoped review.

## Final closure — 20 October 2026

The reviewed combination is integrated in Main at `be7769bfe0750b17eba5ab2e692bb1804e3276c1` and its final package is installed. The incumbent UI/code for figures and ChromeEditor retains the relationships shown by the earlier eight captures and scoped SHIP finish; this closure adds no visual changes or polish. Earlier isolated/pending checkpoints remain as history, not the current release state. PRODUCT.md and DESIGN.md remain absent; the incumbent implementation and surface briefs retain authority.
