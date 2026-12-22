# HTTP API

## Interactive Object Navigation

GET `/api/decks/{id}/navigation` inspects destinations and broken slide links.
PUT uses the `deck_navigation` arguments (`action: set|clear`, `slide_id`, `block_index`, `target`, `expected_revision`).
Live control accepts `branch` with a stable `slide_id` and `return`; state includes `return_depth`.
See [interactive navigation](INTERACTIVE_NAVIGATION.md) for HTML/native return differences.

Default base URL `http://127.0.0.1:5194`. Requests must pass the guard below. Bodies and answers
are JSON unless stated. Ids of decks, slides, outline items, assets and exports are 12-character hex strings; source
ids are integers (per installation). Slide positions are 1-based.

Errors are `{"error": "message", "code": "..."}` (one envelope for the whole app; validation errors add `issues: [{loc, msg}]`; `code` is always present):

| status | meaning |
| --- | --- |
| 400 | invalid input or a rule of the domain (also validation errors, joined in `error`) |
| 401 | `/api/agent/call` without a valid token |
| 403 | refused: a foreign host or origin, or a local file that is not allowed |
| 404 | the deck, slide, source, asset or export does not exist |
| 503 | the client is not built (only the SPA routes) |

Codes in use: `pdf_unavailable`, `image_studio_unavailable`, `generation_failed`, `model_unavailable`, `no_slides`,
`no_material`, `outline_required`, `prompt_required`, `confirm_required`.

## Guard

Every request must have a local `Host` (`localhost`, `127.0.0.1`, `[::1]`, or a name in `CICERO_ALLOWED_HOSTS`). An
`Origin`, when present, must pass the same rule (the Vite dev origins are allowed). Cross-site requests are refused
unless they are top-level navigations, and state-changing methods are never accepted as navigations. Requests with no
`Sec-Fetch-*` headers (curl, the MCP bridge) pass.

## Health

| method and path | answer |
| --- | --- |
| `GET /api/health` | `{service: "cicero-hoard", version, dataDirConfigured, counts, hoard_link, knowledge}`; cheap, polled by the launcher. `knowledge` is the central memory block, read from memory only (the Hub's central memory panel reads it here) |
| `GET /api/status` | adds `model` (Hoard Link status), `pdf_available`, `family`, `uptime_s`, `db`, `schema` |

## Decks

| method and path | body | answer |
| --- | --- | --- |
| `GET /api/slides/search?query=…&offset=0` | Optional `deck_id` to search within one presentation | `{items, next_offset}`. Items include the deck and slide IDs, matched field, excerpt and direct preview and editor URLs. |
| `GET /api/decks` | Query: `query?` (title words), `status?`, `pinned?` | `{items: [{id, title, status, language, slides, approved, updated_at, theme, pinned, pending_deliveries}]}. The count includes in-progress and retryable failed deliveries.` |
| `POST /api/decks` | `{title, brief?, audience?, tone?, language? ("es"\|"en"), slide_count? (3-40, default 10), theme?}` | 201, the deck |
| `POST /api/decks/family-sections` | Family v1 envelope with `sections` and `deck_title` in its payload | Delivery receipt with the created deck and slide references. Atlas JSON figures with chart categories and series become native charts with source citations. |
| `POST /api/decks/{id}/family-sections` | Family v1 envelope with target, sections and after_slide_id? | Inserts the sections in order and returns the new slide references and a direct link |
| `GET /api/family/atlas-files` | query?, offset? | Registered files across projects with their project names and file addresses |
| `GET /api/family/atlas-project-files` | Query: project (Atlas address), query?, offset? | Registered file titles and addresses with the next offset |
| `GET /api/family/atlas-file-revisions` | Query: uri | Current revision, if any, and the revision history reported by Atlas |
| `GET /api/decks/{id}/slides/{slide_id}/family-chart-comparison` | Query: block_index, uri, optional revision, slide_revision, change_offset, series_index, row_number | Saved slide revision, exact file reference, chart sample and a page of positional changes |
| `GET /api/decks/{id}/slides/{slide_id}/family-chart-comparison/csv` | Query: block_index, uri, optional revision, slide_revision, series_index, row_number, lang | CSV of every change matching the filter |
| `GET /api/decks/{id}/slides/{slide_id}/chart-review-origin` | | Exact chart comparison, saved filters and link back to the source editor for a chart review slide |
| `POST /api/decks/{id}/slides/{slide_id}/family-chart-comparison/review` | uri, block_index, optional revision, slide_revision, series_index, row_number, lang | Adds editable review slides with the exact source quote and returns their IDs and first editor link |
| `POST /api/decks/{id}/slides/{slide_id}/family-chart-comparison/archive` | uri, block_index, dossier ref, optional revision, slide_revision, series_index, row_number, lang | Recorded receipt for a dossier citation, also available in the slide and deck delivery history |
| `POST /api/family/deliveries/{request_id}/reuse-section` | deck_id, section_index (zero-based) | Imports the exact section from the original receipt and returns the new delivery receipt |
| `GET /api/family/atlas-chart-preview` | Query: uri, optional revision | Exact Atlas file reference and up to five rows of editable chart data |
| `GET /api/family/deliveries` | Query: deck_id?, offset?, query? | Confirmed receipts matching presentation, section, source address or request ID, with origin, result, section links and next_offset |
| `GET /api/family/deliveries/{request_id}` | | Confirmed family receipt or `status: missing` |
| `POST /api/decks/markdown` | `{markdown, title?, language?}` | 201, `{deck_id, slide_ids, title}` for the editable drafts |
| `POST /api/decks/family-address` | `{uri, language?}` | 201, `{deck, source}` after reading a record by its family address |
| `POST /api/decks/{id}/family-passages` | {passages: [{uri, title?, text}], batch_key?} | Appends editable slides with source citations and returns the slide IDs in selection order |
| `POST /api/decks/family-passages` | `{passages: [{uri, title?, text}], title?, language?, as_slides?}` | 201, `{deck, sources, slide_ids?}` in selection order. Editable slides cite their original passages |
| `POST /api/decks/family` | `{uri, title?, text, language?}` | 201, `{deck, source}` for a new presentation and its first source |
| `POST /api/decks/{id}/duplicate` | Optional `{title?, slide_ids?}` with slide IDs in the requested order | 201, an independent editable copy of the deck with linked data saved as snapshots |
| `PATCH /api/decks/{id}/slides/move` | `{slide_ids, before_id?}` in the requested order | the updated presentation with the selected slides moved before the given slide or to the end |
| `POST /api/decks/{id}/slides/copy` | `{target_id, slide_ids}` in the requested order | 201, `{deck_id, slide_ids}` for the newly copied drafts |
| `GET /api/decks/{id}/evidence` | | Figures without matches in the slide citations and visuals without a recorded source file, by slide |
| `GET /api/decks/{id}/slides/{slide_id}/evidence` | | Numeric matches in the slide's citations, recorded visual references and the exact origin of a received section when present |
| `POST /api/decks/{id}/slides/{slide_id}/family-citations` | {uri, title, text, expected_revision?} | Saves the family passage and cites it on the slide in one operation |
| `GET /api/decks/{id}/slides/{slide_id}/family-figures` | | Exact provenance and project context for saved figures |
| `POST /api/decks/{id}/slides/{slide_id}/family-figures` | Family v1 envelope with optional project and payload containing `target`, `figure` (Asset or Atlas address with optional revision), and `block_id` or `block_index` | Confirmed slide receipt, retaining notes and composition |
| `POST /api/decks/{id}/slides/{slide_id}/family-figures/add` | Family v1 envelope with optional project and payload containing target and figure | Adds an image or editable chart and returns the confirmed slide reference |
| `GET /api/decks/{id}/family-ref` | | Exact deck `Ref` for family operations |
| `POST /api/decks/{id}/family-style` | Family v1 envelope with `target`, `palette`, `typefaces` and `base_revision` | Receipt for a styled copy. Palette order is background, surface, text, muted, accent and secondary accent. |
| `GET /api/decks/{id}/style-variant-preview` | tokens_id, mode? | Read-only first-slide preview with current preview URL and styled HTML |
| `POST /api/decks/{id}/style-variant` | {tokens_id, mode?} | Confirmed receipt for the editable variant with the selected design-system palette and fonts |
| `POST /api/decks/{id}/slides/{slide_id}/family-sends` | Same destination settings as the deck send | Sends only the specified slide and returns the destination receipt |
| `GET /api/decks/{id}/slides/{slide_id}/family-sends` | | Original slide reference, destination receipt and exact saved preview when available |
| `GET /api/decks/{id}/figure-revisions` | | Saved figure references and current Atlas revisions by slide and block |
| `GET /api/decks/{id}/family-pending-sends` | | Pending and recoverable receipts, with the original slide editor link when available |
| `GET /api/decks/{id}/family-sends` | | Saved send receipts, destination references, sent slide previews, and reusable `items[].settings` for confirmed sends |
| `GET /api/family/archive-dossiers` | Query: query, offset | Archive dossier titles and identifiers only |
| `GET /api/family/archive-dossiers/{id}` | | Title and current reference of the chosen dossier |
| `POST /api/decks/{id}/archive-dossier` | `{title}` | 201, confirmed dossier reference for an archive delivery |
| `POST /api/decks/{id}/family-sends` | `{destination, project, scope?, request_id?, flow_id?, slide_ids?, ...}` | Sends PDF to a `dossier`, the chosen `slide_id` to a campaign, or a board with `duration_ms` and `frame_rate` |
| `POST /api/decks/{id}/family-sends/{request_id}/repeat` | {slide_ids?} | Sends the current revision to a confirmed destination using its saved settings |
| `POST /api/decks/{id}/family-sends/{request_id}/retry` | | Resume the saved send |
| `GET /api/decks/{id}/quick-preview?slide_id=…` | | `{deck_id, slide, navigation: {previous_id, next_id, total}, preview_url, editor_url}` for the requested or first slide, or `{deck_id, slide: null}` |
| `GET /api/decks/{id}/family-link-candidates` | query | Titles and exact addresses of family records found in central memory |
| `GET /api/decks/{id}/family-links` | | `{items: [{uri, label, relation, removable}]}` with relationships from the Hub |
| `POST /api/decks/{id}/family-links` | `{uri, label?}` | 201, the manual relationship and its precise address |
| `DELETE /api/decks/{id}/family-links?uri=…` | | `{removed: true}` for a manual relationship |
| `POST /api/decks/{id}/memory` | | the family URI and publication status (`published` or `queued`) |
| `GET /api/decks/{id}` | | the deck: `{id, ref, title, brief, audience, tone, language, slide_count, theme, status, pinned, created_at, updated_at, model_used, sources[], outline[], slides[]}` |
| `PATCH /api/decks/{id}` | any of the create fields or `pinned` | the deck |
| `DELETE /api/decks/{id}?confirm=true` | | `{deleted: true, id}`; without `confirm=true` it answers 400 |
| `GET /api/decks/{id}/check` | | `{issues: [{slide_id, position, kind, severity ("warning"\|"info"), message}]}` |
| `GET /api/decks/{id}/preview.html` | | the whole deck as one HTML page (stacked slides); CSP `default-src 'none'` |
| `GET /api/decks/{id}/slides/{slide}/preview.html` | | one slide as an HTML page |
| `GET /api/decks/{id}/cover.html` | | the first slide, or the title on its theme while there is none |
| `POST /api/decks/{id}/slides/{slide}/draft.html` | the fields of a slide (`layout`, `title`, `subtitle`, `blocks`…) | the slide as an HTML page with those values in place, saved nowhere. Each text carries `data-edit` with its field (`title`, `items/2`, `rows/0/1`) and each block `data-block` with its place |

`status` is derived: `draft`, `outline`, `review`, `ready`. `language` defaults to the setting `default_language`.
The message language of `check` follows the deck's language.

Issue kinds: `no_slides`, `empty_slide`, `overflow`, `overflow_risk`, `too_many_bullets`, `long_bullet`,
`unsourced_numbers`, `unsourced_chart`, `chart_empty`, `chart_mismatch`, `chart_pie_series`, `image_missing`,
`image_prompt_only`, `layout_content`, `missing_notes`, `not_approved`. When a slide cites sources, the number check
uses only those sources. For an uncited slide in a deck with sources, it uses all source texts plus the deck's title,
brief, audience and tone. The check reports up to eight unmatched figures per number or chart warning.

## Slide numbering and progress

GET `/api/decks/{id}/chrome` returns `{deck_id, settings, custom}`. PUT accepts
`number: auto|n|n_total|none`, `progress: none|bar|segments`,
`position: bottom|top`, `thickness: 2..20`, optional `main_slides`,
`show_title` and `on_cover`. DELETE resets to the historical theme/template
footer. The equivalent MCP operation is `deck_chrome` with `action: get|set|reset`.
The optional main-slide count excludes later appendix slides from totals and
progress. Preview, HTML, native PPTX and template output share these settings;
the template's existing two-digit numbering remains the default.

## Sources

| method and path | body | answer |
| --- | --- | --- |
| `POST /api/decks/{id}/sources` | JSON `{title?, text, kind? ("text"\|"markdown")}` or multipart with a `file` part (and optional `title` field) | 201, `{id, title, kind, chars, created_at, truncated}` |
| `POST /api/decks/{id}/sources/family` | `{uri}` | 201, the source including `origin_uri`; reusing the address returns the existing source |
| `GET /api/family/sources?query=…` | | `{items: [{uri, title, text}]}` with passage addresses from central memory |
| `POST /api/decks/{id}/sources/family/passage` | `{uri, title?, text}` | 201, the attached passage source |
| `GET /api/decks/{id}/sources` | | `{items: [...]}` without the text |
| `GET /api/decks/{id}/sources/{source_id}?offset=0&max_chars=12000` | | the source with a slice of `text` and `offset` |
| `GET /api/sources/{source_id}/deck` | | `{source_id, deck_id}`: the deck a source belongs to (how `hoard://cicero/source/<id>` finds its page); 404 when it is gone |
| `DELETE /api/decks/{id}/sources/{source_id}` | | `{deleted: true, id}`; slides that cited it lose the reference |

Multipart endpoints return HTTP 413 with code `too_large` for files above their size limit.
The multipart body allows an additional 1 MiB for headers and form fields.

Upload file types include `.txt`, `.text`, `.md`, `.markdown`, `.pdf`, `.docx` and `.pptx`. Adding a source by local
path accepts the same types except `.text`. Source uploads are limited to 20 MiB and 400,000 characters
of extracted text (longer text is cut and `truncated` is true).
Source responses use `kind` values `text`, `markdown`, `pdf`, `docx` and `pptx`.
To turn an existing PPTX into its own editable deck, use `POST /api/import/pptx`
with a multipart `file` (optional `title`, `theme`, `language`) or the JSON arguments for `deck_import_pptx`.

## Outline

| method and path | body | answer |
| --- | --- | --- |
| `POST /api/decks/{id}/outline/generate` | | the deck plus `generator` (`model` or `fallback`) and `warnings[]` |
| `PUT /api/decks/{id}/outline` | `{items: [{id?, title, purpose?, points?, layout_hint?}]}` | the deck; items with a known `id` keep it (and the slide linked to it) |

`outline/generate` answers 400 `generation_failed` when the model returns unusable JSON twice, and 400 `no_material`
when there is no brief and no source to work from. When no model is reachable it builds the outline by rules.

## Slides

| method and path | body | answer |
| --- | --- | --- |
| `POST /api/decks/{id}/slides/generate` | `{only_missing?: false}` (optional) | the deck plus `generator` (`model`, `fallback`, `mixed`), `warnings[]`, `generated`, `kept` |
| `POST /api/decks/{id}/slides/reorder` | `{order: [slide ids]}`; every slide exactly once | the deck |
| `POST /api/decks/{id}/slides` | `{after_id?, layout?, title?, subtitle?, blocks?, notes?, image_prompt?, sources?}` (optional body) | 201, the slide |
| `GET /api/decks/{id}/slides/{slide}` | | the slide |
| `PATCH /api/decks/{id}/slides/{slide}` | any of `title, subtitle, layout, blocks, notes, image_prompt, sources` | the slide, new revision, back to draft |
| `DELETE /api/decks/{id}/slides/{slide}` | | `{deleted: true, id}` |
| `POST /api/decks/{id}/slides/{slide}/regenerate` | `{feedback?}` | the slide (new revision) plus `generator`, `warnings`; 400 `model_unavailable` without a model |
| `PATCH /api/decks/{id}/slides/approval` | `{approved?, slide_ids?}` | updated deck and number of changed slides. Omit IDs to apply to all slides. |
| `POST /api/decks/{id}/slides/{slide}/approve` | | the slide, `status: "approved"` |
| `POST /api/decks/{id}/slides/{slide}/unapprove` | | the slide, `status: "draft"` |
| `GET /api/decks/{id}/slides/{slide}/revisions/{revision}/compare` | | the snapshots, changed fields and preview URLs |
| `GET /api/decks/{id}/slides/{slide}/revisions/{revision}/preview.html` | Optional receipt and lang (es/en) | Saved slide rendered with the presentation theme and a return link for the matching receipt |
| `GET /api/decks/{id}/slides/{slide}/revisions` | | `{items: [{slide_id, revision, created_at, reason, snapshot}]}`, newest first |
| `POST /api/decks/{id}/slides/{slide}/revert` | `{revision}` | the slide, restored as a new revision with reason `reverted` |
| `POST /api/decks/{id}/slides/{slide}/image` | `{prompt?}` | the slide with the generated picture; 400 `image_studio_unavailable` without a studio |
| `PUT /api/decks/{id}/slides/{slide}/image` | `{asset_id, caption?, image_index?: 0, expected_revision?}` | the slide plus `changed` and `block_index`; adds/replaces one image only, preserves other blocks and notes; same state creates no revision; stale revision returns 409 `conflict` |

A slide: `{id, position, layout, title, subtitle, blocks[], notes, status ("draft"|"approved"), revision, sources[],
image_prompt, outline_id}`. Revision reasons: `generated`, `edited`, `regenerated`, `reverted`.

Layouts: `title`, `section`, `bullets`, `two_column`, `image_text`, `quote`, `chart`, `closing`.

Blocks (at most 8 per slide; bullets at most 12 items of 400 characters):

```json
{"type": "bullets", "items": ["..."]}
{"type": "text", "text": "..."}
{"type": "image", "asset_id": "...", "caption": "..."}
{"type": "quote", "text": "...", "attribution": "..."}
{"type": "columns", "left_title": "...", "left": ["..."], "right_title": "...", "right": ["..."]}
{"type": "chart", "chart": "bar|line|pie", "title": "...", "categories": ["..."], "series": [{"name": "...", "values": [1, 2]}]}
```

An `image` block must reference an asset that exists.

## Assets

| method and path | body | answer |
| --- | --- | --- |
| `POST /api/decks/{id}/assets` | multipart, `file` part: PNG, JPEG or WEBP, at most 15 MB and 50 megapixels | 201, `{asset_id, width, height, mime, bytes}`; EXIF orientation is applied |
| `POST /api/decks/{id}/assets/import` | `{path}`: existing local PNG/JPEG/WEBP, same limits and `CICERO_FILE_ROOTS` as local sources | 201, `{asset_id, width, height, mime, bytes, reused?}`; identical normalized images in this deck return the existing ID |
| `GET /api/assets/{asset_id}` | | the image (`nosniff`, private cache) |
| `GET /api/assets/{asset_id}/native` | | Editable VectorCraft source download when present |
| `GET /api/assets/{asset_id}/preview` | | PNG compatibility preview when present |

## Exports

| method and path | body | answer |
| --- | --- | --- |
| `POST /api/decks/{id}/export/handout` | `{slides_per_page: 2 or 4}` | 201, A4 PDF export with a download URL |
| `POST /api/decks/{id}/archive-text` | Optional `{slide_ids?}` in the requested order | 201, the family archive document URI and title |
| `POST /api/decks/{id}/export` | `{format: "pptx"\|"pdf"\|"html"\|"md", slide_ids?}` with optional ordered slide IDs | 201, `{id, deck_id, format, filename, bytes, sha256, created_at, url}` |
| `GET /api/decks/{id}/exports` | | `{items: [...]}` |
| `GET /api/exports/{export_id}/file` | | the file as an attachment; HTML is served with `Content-Security-Policy: sandbox` |

Errors: 400 `no_slides` when the deck has no slides. Built-in PDF export and browser-based visual review use
Playwright with a compatible Chromium browser. Template preview and template HTML/PDF export use a local
office slide engine on Windows. The app returns 400 `pdf_unavailable` if the renderer needed for the operation
is unavailable. Files live in `<data>/exports/<export id>/`. The HTML export leaves speaker notes out.

`POST /api/decks/{id}/visual-review` renders the deck and reports per-slide findings. An optional
`{fix: true}` applies the minimum-font fix to eligible blocks with text overflow.
`GET /api/decks/{id}/visual-review/{name}` returns a rendered `slide-NN.png` image.

## Themes and settings

### Presentation templates

| method and path | body | answer |
| --- | --- | --- |
| `POST /api/templates/inspect` | `{path}` or multipart `file`: PPTX | Dimensions, master count, layouts and source slides with shape IDs, text and frames |
| `GET /api/decks/{id}/template` | | Attached template descriptor, or `template: null` |
| `POST /api/decks/{id}/template` | Multipart `file`, or `{path, bindings?}`, or `{clear: true}` | Updated deck; copies the template into `data/templates/` |

`bindings` maps Cicero layout names to `{source_slide, title_shape?, subtitle_shape?, keep_text_shapes?,
remove_shapes?, content_frame?, title_frame?, subtitle_frame?, title_font_points?, chart_font_points?, prefix?}`. Source slide numbers and shape IDs are one-based; `content_frame`
is `[x, y, width, height]` in CSS pixels. Inspect the file before selecting slots. Defaults infer cover,
body and closing examples. Explicit IDs override the inference for unusual templates.

PPTX export uses the saved snapshot, keeps source masters/layouts, backgrounds, decorative shapes and related
media, and replaces content with editable text, native charts and new speaker notes. Template examples are
not appended to the authored deck. Source animations and transitions are not copied. The browser preview
uses live objects over source-template furniture when a local office slide engine is installed on Windows.
PDF is the native rendering of the exported PPTX. HTML retains interactive objects with click stages.
Missing or failed native rendering returns `pdf_unavailable`.
Native snapshots are cached by deck state. After rendering, `deck_check` adds `native_review` and measured
`native_text_overflow` findings. Markdown remains available. Detaching changes the deck only; it does not
delete the original file or template snapshot. Frame overrides must contain finite coordinates inside
the source slide. Font overrides use points, whereas frames use CSS pixels.

### Themes

| method and path | body | answer |
| --- | --- | --- |
| `GET /api/themes` | | `{items: [{id, name, colors: {background, surface, text, muted, accent, accent2}, fonts: {heading, body}}]}`; themes made from a design system also carry `custom: true`, `radius`, `source_ref`, `source_revision` and `warnings`. A deck whose `theme` is one of them has its definition in `theme_def` |
| `GET /api/themes/design-systems` | | `{items: [{id, name, created_ts, roles}]}`: the design systems of the family design-system app, read through the hub (400 `family_unavailable` when the hub or that app is not there) |
| `POST /api/themes/from-tokens` | `{tokens_id, mode?: "light" \| "dark"}` | 201 `{theme, created, warnings, contrast_issues}`: saves the design system as a custom theme; the same system in the same state answers with the theme made before (`created: false`) |
| `GET /api/themes/presets?query=&source=&limit=` | | `{items: [{name, title, source, genre, character, fonts, radius, swatches: {light, dark}, contrast}], count, total}`: the design presets of Vitruvius's Hoard, read through the hub (400 `family_unavailable` when it is not there) |
| `POST /api/themes/presets/pick` | `{deck_id?, brief?, n?: 1-6, use_model?: bool}` | `{brief, recommended, items: [... with why, score], ranked_by, model, model_error}`: presets for the brief (or the deck's title, brief, audience and tone); 400 `brief_required` with neither |
| `POST /api/themes/from-preset` | `{preset, mode?: "light" \| "dark"}` | 201 `{theme, created, warnings, contrast_issues, preset}`: saves the preset as a custom theme (id `vp-<name>-<mode>-<rev>`); idempotent like `from-tokens` |
| `DELETE /api/themes/{id}` | - | 200 `{deleted, name, decks_moved, fallback}`: deletes a saved theme; decks that used it move to `claro` or `oscuro` (dark page); 400 `builtin_theme` for a built-in, 404 when it does not exist |
| `GET /api/decks/{id}/design-audit` | | `{audit: null \| {...as below, stale}}`: the last design audit; `stale` is true when slides or theme changed since |
| `POST /api/decks/{id}/design-audit` | `{prepare?: bool}` | `{audit: {slop_score, mode, signs, sign_ids, summary, by_pass, issues: [{scope: slide\|deck\|page, slide_id, slide_number, severity, rule, title, message, fix, pass, tier, slop, widths, items}], per_slide, counts, studio_url, render_id, credit}}`; 400 `vitruvius_down`, `design_module_off`, `hub_down`, `vitruvius_outdated` or `no_slides`. `prepare` starts the studio through the Hub (or switches its design module on) and retries |
| `POST /api/design/vitruvius/start` | | `{started, running?, hub_status?, design_module, error?}`: asks the Hoard Hub to start Vitruvius's Hoard when it is down, then switches its design module on when it is off |
| `GET /api/settings` | | `{model, default_language, pdf_available, image_studio: {configured_url, timeout_s}, file_roots, max_upload_mb}` |
| `PATCH /api/settings` (also `PUT`) | `{model?, default_language?}` | the settings |

## Agent bridge

| method and path | answer |
| --- | --- |
| `GET /api/agent/tools` | `{instructions, tools: [{name, description, annotations, inputSchema}]}` |
| `POST /api/agent/call` | body `{name, arguments?, reason?, caller?}` with `Authorization: Bearer <contents of data/mcp-token>`; answers the tool result (trimmed to about 20 KB); 401 without the token, 404 for an unknown tool, 400 for invalid arguments or a domain error, 403 for a refused path or a token profile that does not allow the tool (`profile_forbidden`); every tool that is not read-only needs `reason` (3 to 300 characters, else 400 `reason_required`); identity from `X-Agent-Id` / `X-Agent-Session` |
| `GET /api/agent/journal?session=&agent=&limit=&kind=&since=` | `{entries: [{id, kind: "write" \| "undo", tool, agent, session, reason, args_digest, args_summary, ids, objects, ok, error, undoable, undone, ts}], count, undo_tools}`; same Bearer token |
| `POST /api/agent/undo` | body `{session, agent?, dry_run?, confirm?, reason?}`; `{undone \| would_undo, conflicts, not_undoable, already_undone, complete, counts}`; `confirm: true` and `reason` are required unless `dry_run`; 404 `session_not_found` |
| `GET/POST /api/agent/tokens`, `DELETE /api/agent/tokens/{id}` | scoped agent tokens `{agent, profile: read_only \| drafts \| all}` (main token only; a minted token is shown once) |

The MCP bridge reads the live catalogue from `GET /api/agent/tools`. The catalogue can include tools from the local
skills shelf, so its size depends on the app version and local configuration. Set `HOARD_SKILLS=0` on a test
instance to check the base catalogue alone. Slow tools include an `x-timeout-s` field, which the bridge also
exposes inside `inputSchema` for MCP clients. Deck operations share their domain code with the REST routes.
The editor confirms deck, slide and source deletions, and the MCP tools require `confirm: true` for all three.
The REST deck delete requires `confirm=true` as a query parameter.

## Visual agent API

`visual_catalog {kind?: summary|charts|diagrams|metrics|tables|timelines}` returns capability metadata or a JSON schema.
`slide_visual_update {deck_id,slide_id,block_index,block,expected_revision?,source_ids?}` makes a targeted visual edit and
returns `changed` plus the resulting slide. Identical retries with the current revision do not create a revision.
`slide_variants {deck_id,slide_id}` returns three content-preserving layout alternatives and estimated fit.
`deck_scene {deck_id,slide_id?}` returns shared export geometry, typography and motion groups.
`deck_present {deck_id}` returns `/api/decks/{deck_id}/preview.html?mode=present` for local interactive playback.

`GET /api/decks/{deck_id}/slides/{slide_id}/variants` and `GET /api/decks/{deck_id}/scene?slide_id=` expose the same
readonly operations to the editor. The ordinary slide PATCH accepts all visual block schemas. A block can have
`build` (0-40), `effect` (`none`, `fade`, `wipe`, `draw`, `stages`) and `duration_ms` (100-2000). Bounds must contain
the central value, numeric coordinate arrays must have matching lengths, and every diagram connection must
reference an existing unique node ID. The target application differences are available in `visual_catalog`.

`GET /api/decks/{deck_id}/slides/{slide_id}/variant.html?layout=` renders an alternative composition without
writing a slide revision. `slide_variants` returns these preview URLs alongside its patches and estimates.

## VectorCraft and DesignCraft MCP bridge

| tool | input | result |
| --- | --- | --- |
| `craft_discover` | `{app: "vectorcraft" | "designcraft"}` | Complete installed MCP tool, prompt, resource and resource-template inventories |
| `craft_call` | `{app, calls: [{kind?: "tool" | "prompt" | "resource", name, arguments}]}` | Ordered native MCP dispatch with complete results |
| `vector_figure_create` | `{deck_id, slide_id, title?, shape?, fill?, stroke?, replace_block_index?}` | Editable VectorCraft file plus an SVG figure attached to the slide; replace one image block without changing text/notes; PPTX embeds SVG and PNG fallback |
| `deck_handout_designcraft` | `{deck_id}` | Editable `.designcraft` handout with embedded raster image frames, PNG preview paths, page count and portable-copy verification |

Set `CICERO_VECTORCRAFT_CLI` and `CICERO_DESIGNCRAFT_CLI` to portable executable paths. MCP schemas are discovered at runtime, so Cicero does not filter the native command catalogue. Craft app data is isolated under the configured Cicero data directory. Handout pages preserve slide text, notes, chart values and figure captions; previews are PNG. PDF and source-deck brand parity are not claimed for this workflow.

Handouts also embed raster assets as separate graphic frames. SVG assets use their stored PNG fallback; their original vector source remains available through Cicero. The saved native project is copied and reopened before preview generation. The result reports `image_transfer`, `images_transferred`, and `portable_copy_verified`. Missing images or overset text produce an explicit error.

Local executable configuration can also be read from `<data>/craft-engines.json` using `{app: {executable: path}}`. A raw `craft_call` batch starts a fresh native process; state-dependent operations belong in that batch, and documents must be saved before it ends. In-memory selection and undo do not survive separate batches.

## Tabular Sources

`POST /api/decks/{deck_id}/datasets`: JSON `dataset_import` arguments or multipart `file`,
`number_format`, optional `sheet`, `header_row`, `delimiter`, `title`.
`GET /api/decks/{deck_id}/datasets/{source_id}?offset=0&limit=20`: numeric profiles and paginated raw rows.
`POST /api/decks/{deck_id}/datasets/{source_id}/transform`: `dataset_transform` arguments except IDs.
`POST /api/decks/{deck_id}/datasets/{source_id}/visual`: `dataset_visual` arguments except IDs; does not write a slide.

Sources are immutable JSON snapshots. Reimport unchanged input reuses the source; changed input creates a new one.
`dataset_visual` returns a block plus `source_ids`; pass both to `slide_visual_update`.
Transforms support `eq`, `ne`, `gt`, `ge`, `lt`, `le`, `contains`, `isnull`, grouping and
`sum`, `mean`, `median`, `min`, `max`, non-empty `count` and last non-empty `last`.
Comparisons are numeric for range operators; null rows do not match. Missing sort values remain last.
Use `number_format: es|en` for ambiguous separators. XLSX formulas require cached values;
uncached formulas produce missing values and warnings, not invented results.

## Live Presentation

- `POST /api/decks/{id}/rehearsal`: build a rehearsal plan from speaker notes.
- `PATCH /api/decks/{id}/rehearsal/notes`: save `{changes: [{slide_id, notes, expected_revision}]}` together and return the updated deck.
- `GET /api/decks/{id}/rehearsal.txt`: download the plan as text.
- `POST /api/decks/{id}/rehearsal/archive` accepts the rehearsal options and returns the document address and title.
- `GET|POST /api/decks/{id}/rehearsal/runs`: list recorded runs or save the active session's timings.
- `DELETE /api/decks/{id}/rehearsal/runs/{run_id}`: delete a recorded run.

`POST /api/decks/{deck_id}/live`: `deck_live_start` (`target_seconds`, `main_slide_count`, `restart`).
`GET /api/decks/{deck_id}/live/{session_id}/state`: audience-safe state.
`POST /api/decks/{deck_id}/live/{session_id}/control`: `deck_live_control` arguments except deck ID.
`GET /api/decks/{deck_id}/live/{session_id}/speaker`: notes, separate from audience state.
`GET /api/decks/{deck_id}/live/{session_id}/audience.html`: synchronized local playback.

The presenter UI is `/#/presenter/{deck_id}`. Share the audience window, not the console.
- `GET /api/decks/{deck_id}/live/{session_id}/events`: server-sent events with every change: `state`, `pointer`, `phone`, `replaced`.
- `GET /api/decks/{deck_id}/live/{session_id}/slides.html`: the slides as still pages, without notes, for the presenter's thumbnails.
- `POST /api/decks/{deck_id}/live/{session_id}/pointer`: `{x, y}` as fractions of the slide, or nulls to hide it. Not kept.
- `POST /api/decks/{deck_id}/live/{session_id}/media`: `deck_media_control` arguments except deck ID.
- `POST /api/decks/{deck_id}/live-adopt`: the presenter page's place, clock and marks after a cut; it starts a session when there is none.
- `GET /api/decks/{deck_id}/talk`: `deck_talk`: notes, seconds per slide, short version and prepared questions.
- `GET /api/decks/{deck_id}/versions` (`?minutes=8` adds which slides would fit), `POST /api/decks/{deck_id}/versions` and
  `POST /api/decks/{deck_id}/versions/update`: `deck_versions`, `deck_version_create` and `deck_version_update`.
- `GET /api/decks/{deck_id}/short` and `POST /api/decks/{deck_id}/short`: `deck_short_version`.
- `GET /api/decks/{deck_id}/phone`, `POST /api/decks/{deck_id}/phone` `{address?}` and `DELETE /api/decks/{deck_id}/phone`: the phone remote.
- `POST /api/decks/{deck_id}/preflight` `{run?, links?}`: `deck_preflight`. `POST /api/decks/{deck_id}/package` `{spare?}`: `deck_package`.

`deck_live_start` with `restart` and `keep` takes the slide edits and keeps the place, the clock and the marks. The control actions
also include `route` (`full` or `short`), `ink`, `ink_undo`, `ink_clear` and `scene`. The remote listens on a second port
(the app's port plus 1000, or the next free one) only while it is open, answers private addresses only and serves that one talk.

Tools `deck_live_state` and `deck_live_control` use the deck's current local session.
Navigation uses zero-based slide indices and normalized fragment groups (`-1` before any stage).
The clock starts paused and tracks elapsed time across pause/resume. Commands include `next`, `previous`,
`goto`, `sync`, `blackout`, `pause`, `resume`, `reset`, `target` and `main`.
`expected_version` detects concurrent navigation. Sessions are in-memory; restart after deck edits or server restart.
This is local screen sharing, not a hosted remote broadcast. Offline HTML contains no live navigation polling or speaker notes;
authored audience poll blocks require the running service to collect votes.

`freeform` layout uses normalized `block.frame: [x,y,width,height]` inside the body area.
`block.font_size` sets text size; `block.id` identifies scene objects. Overlapping regions generate fit warnings.
`timeline` blocks hold 2-8 labeled milestones with optional date, detail and emphasis; `effect: stages`
reveals them on click. Images support `fit: contain|cover` and `position: [0..1,0..1]` crop focus.

## Motion, Media And Linked Data

- `GET|PUT|DELETE /api/decks/{id}/transitions`: default and per-slide effects; optional native effect override.
- `POST|GET /api/decks/{id}/media`: multipart import or JSON local path/HTTP(S) URL; inspect metadata and poster.
- `POST /api/decks/{id}/live/media`: play, pause, seek, volume or mute on the active slide.
- `GET|POST /api/decks/{id}/data-links`: inspect links or create a durable local/URL source.
- `POST /api/decks/{id}/data-links/bind`: bind a visual recipe by slide and stable block ID.
- `POST /api/decks/{id}/data-links/control`: refresh, pause, resume or unlink.
- `GET /api/decks/{id}/data-links/version`: lightweight content version for live view refresh.

These routes share eight MCP tool implementations. [Full contract](LIVE_MEDIA.md).

## PWA and client

Advanced local routes share seven native MCP tools (`deck_visual_lab`, `deck_design`, `deck_benchmark`, `scene_model_import`, `deck_poll`, `slide_collaborate`, `dataset_connect`):

- `POST /api/decks/{id}/visual-lab`: variants, candidate, render, compare, critique, apply, benchmark, history.
- `POST /api/decks/{id}/design`: model-driven run/start/step/review/feedback/status/list/apply/cancel. Image feedback identifies exact variant and PNG hash.
- `POST /api/decks/{id}/benchmarks`: create/case/render/blind/rate/summary/list; actual independent baseline PPTX and common native renderer.
- `GET /api/decks/{id}/benchmarks/{benchmark}/{token}.png`: randomized A/B evidence.
- `POST /api/decks/{id}/models`: local GLB/glTF/ZIP path with optional resource_root/entry; returns an immutable offline model asset.
- `POST /api/decks/{id}/models/upload`: multipart complete GLB or ZIP; plain glTF needs embedded dependencies.
  Both model import routes accept model files up to 20 MB by default.
- `GET /api/decks/{id}/visual-lab/{variant}.html|png`: real composition preview/render evidence.
- `POST /api/decks/{id}/polls`: authoring, state, vote, open/close, reset, rounds, restore, block.
- `GET /api/decks/{id}/polls/{poll}` and `POST .../{poll}/vote`: audience state/voting.
- `POST /api/decks/{id}/connectors`: schedule refreshes from a SQL query, spreadsheet or Nightingale chart or dataset. With `kind: "nightingale"`, `uri` accepts a family address instead of `chart_id` or `dataset`.
- `POST|WebSocket /api/decks/{id}/slides/{slide}/collaboration`: persistent granular Yjs state, updates, object field/order operations and presence.

See [advanced authoring](ADVANCED_AUTHORING.md) for format boundaries and comparative evaluation scope.

The shared Faustus panel uses `GET /api/copilot/info` (stable app/data-space identity,
panel and settings URLs), `GET /api/copilot/panel.js` (the bundle served by Faustus),
and `POST /api/copilot/proxy` (native JSON or raw multipart envelope and streamed response).
The relay uses the configured Faustus service; it stores no conversations and executes no model.

«Related across the family» (the panel at the end of the sources section) uses the shared `hoard_link.fam_related`:
`GET /api/family/related?uri=&title=&text=&limit=` answers `{ok, items, apps, terms, took_ms, reason}` with what other
apps of the family hold in the central memory, always asked in the personal sphere (the server ignores a `scope`
parameter); `GET /api/family/related/open?uri=&locator=` relays the hub's exact place for one entry; and
`GET /api/family/related.js` serves the `<hoard-related>` element.

«Family links» (any `hoard://<app>/<type>/<id>` written in the brief, a source's text or the speaker notes becomes a
link «app · title» that opens the exact place in its app) uses the shared `hoard_link.fam_open`:
`GET /api/family/open?uri=&locator=` resolves where a family URI opens (it opens nothing), `POST /api/family/open`
`{uri, locator?, start?, mode?}` asks the hub to open it in its app's window (the hub's status code: `409 not_running`
until `start: true` is sent), `GET /api/family/open/describe?uri=` gives its title from the central memory (app and
type without it), and `GET /api/family/uri-links.js` serves the page's script. A malformed URI is
`400 {ok: false, reason: "bad_uri"}`; only the URI is sent, never the text around it.

«Things of the family» (the presentations and saved themes, for the other apps and the hub) uses the shared
`hoard_link.fam_materials`: `GET /api/family/things?since=&q=&limit=&type=&kind=&uri=` lists them newest first with their
revision; `GET /api/family/things/preview?uri=` answers what is in one (pictures of its slides, drawn in the background
and kept per state of the deck, and their titles; a theme, its colours and fonts), with its pictures at
`GET /api/family/things/asset?uri=&n=`; and `GET /api/family/material?uri=&type=` exports it (`deck/pptx`,
`document/pdf`, `page/html`, `text/markdown`, `image/png`; a theme, `style/json`), reusing the file already made for the
deck as it is. `raw=1` answers the bytes. What Cicero takes from other apps is in `x-family.materials` of the manifest.

`POST /api/family/known` asks the central memory what it already knows about the thing on screen, `POST /api/family/known/note` keeps a
note and `POST /api/family/known/settle` settles two values that disagree; `GET /api/family/known.js` is the page's script.

`GET /api/family/compare.js` and `GET /api/family/compare-view.js` serve the side by side comparison of two versions of a thing,
`GET /api/family/world.js` what a character or a place is at each moment of a story, and `GET /api/family/fast.js` the painting of
long lists by screen.

`GET /api/family/theme.css` and `GET /api/family/fonts/{name}` serve the family's look, and `GET /api/family/gestures.js` with
`GET /api/family/gestures/info` the shared gestures (look at a thing with the space bar, drag it, `Ctrl K`).

Also from the shared package: `GET /api/family/model/waits` (what this app has waiting for the model), `POST /api/family/model/cancel` (take back something that waits), `GET /api/family/place.js` (where each thing was left, to go on there), `GET /api/family/compare-slides.js` (the slides of two presentations side by side), `GET /api/family/compare-sound.js` (two sounds side by side), `GET /api/family/compare-wave.js` (two waves side by side), `GET /api/family/compare-pages.js` (the pages of two documents side by side), `GET /api/family/compare-film.js` (two films side by side), `GET /api/family/voice.js` (speaking to the family), `GET /api/family/voice-mic.js` (the microphone), `GET /api/family/offline.js` (what can still be read without a network), `GET /api/family/modelq.js` (what waits for the model, with its place and a way to take it back).

Also from the shared package: `POST /api/family/embeds`.

Other scripts of the family's pages: `GET /api/family/embed.js` (things of other apps inside a document), `GET /api/family/motion.js` (movement), `GET /api/family/player.js` (audio), `GET /api/family/compare-mesh.js` and `GET /api/family/compare-solid.js` (two versions of a model), `GET /api/family/faults.js` and `GET /api/family/faults-watch.js` (errors of the page, kept in this computer under `GET /api/family/faults/{what}`).

Proposals (what an agent wants to change in a presentation, kept apart until the person keeps or discards each change) use the
shared `hoard_link.fam_proposals`; `cicero_hoard/proposals.py` says how a presentation is read as a document and written.
`GET /api/family/proposals?uri=hoard://cicero/deck/{id}` lists them, `POST /api/family/proposals` `{uri, request, changes?}` opens
one, `GET /api/family/proposals/{pid}` reads it with its changes checked against the presentation as it is now, and
`POST /api/family/proposals/{pid}/{verb}` adds to it, hands it over, decides, undoes or withdraws it (`changes`, `ready`,
`decide` `{keep, discard}`, `undo` `{changes?}`, `withdraw`). `GET /api/family/proposals/document?uri=&path=` reads a presentation as
its changes address it, `GET /api/family/proposals/blob/{sha}` serves a proposed file and
`GET /api/family/proposals.js` the page's script. The places are `title`, `brief`, `audience`, `tone`, `language`,
`slide_count`, `theme`, `slides/<id>` (a slide that is added or taken out), `slides/<id>/@after` (the slide before it),
`slides/<id>/<field>` and `slides/<id>/blocks/<block>/<field>`; the bullets of a block are one text with a bullet per line.
A slide's `preview.html?proposal=<id>` shows it with the waiting changes in place, also when the slide is only proposed.

`GET /manifest.webmanifest` and `GET /sw.js` serve the installable app. Any other path that is not under `/api/` is
served from `cicero_hoard/static` (the built client), falling back to `index.html`; when the client is not built the
answer is 503 `{"error": ...}`.

## Portable figure source

`POST /api/decks/{id}/assets` accepts an uploaded `.vfigure` or JSON file in the native `vitruvius.figure/1` format, besides the existing raster formats. `POST /api/decks/{id}/assets/import` accepts a local figure path through `asset_import`. The same preview with different source revisions produces different immutable asset IDs.

`GET /api/assets/{id}/source` returns `{asset_id, figure}` with captured document ID, revision, page ID, native content and origin links. Ordinary images return `figure: null`. Add `?download=true` to download the complete portable figure including its PNG; unavailable figure sources return 404. MCP `figure_get(asset_id, include_preview=false)` reads the same stored snapshot without contacting its origin.

## Conclusion titles

`GET /api/decks/{id}/titles` returns `{mode, labels, applied, proposals, slides: [{slide_id, position, layout, title, mode, own_mode, exempt, is_label, proposal, proposal_by, label, applied}]}`. The deck view (`GET /api/decks/{id}`) carries the same per slide in `slide.titling` and the deck's `title_mode` (`label` or `conclusion`).

| Route | Body | Result |
| --- | --- | --- |
| `POST /api/decks/{id}/titles/propose` | `{slide_ids?, use_model?: true, force?: false}` | `{proposals: [{slide_id, position, title, proposal, by: "model" or "rule"}], skipped: [{slide_id, reason}], generator, model, note?}`. Slides are not changed. |
| `POST /api/decks/{id}/titles/apply` | `{slide_ids?, titles?: {slide_id: text}, use_model?}` | `{mode, applied: [{slide_id, from, to}], skipped}`. Without `slide_ids` and `titles` it applies to the whole deck and sets its mode to `conclusion`. |
| `POST /api/decks/{id}/titles/restore` | `{slide_ids?, force?: false}` | `{mode, restored: [{slide_id, from, to}], skipped}`. Without `slide_ids` the deck's mode becomes `label`. |
| `POST /api/decks/{id}/titles/mode` | `{mode?: "label" or "conclusion", slide_id?}` | The apply or restore result; with `slide_id` and no `mode`, the slide follows the deck again. |

Skip reasons: `exempt_layout` (title, section, closing, quote), `already_a_conclusion`, `kept_as_label`, `no_title`, `nothing_to_conclude`, `invented_figures: <figures>`, `edited_since`, `unchanged`, `too_long`. The figure rule is the one of the deck check (a number with two or more digits, a decimal or a percentage): it must be among the numbers of the slide's text, table, metrics, chart values or notes, or follow from a chart (first-to-last change and its percentage, share of the largest part). `deck_check` issues of kind `label_title` carry `proposal` when there is one. The MCP tools `titles_overview`, `titles_propose`, `titles_apply`, `titles_restore` and `titles_mode` are the same code.
