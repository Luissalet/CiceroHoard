<img src="app-icon.png" width="96" alt="">

# Cicero's Hoard

A local workspace that turns a brief and source documents into an editable presentation, for a person and an assistant working together. [Español](README.es.md)

## What it is

You give Cicero an objective, an audience and the material. It proposes an outline, writes slides with speaker notes, lets you review and approve each slide, applies a theme and exports the result. The bundled interface uses the REST API, and MCP tools expose the deck workflows to agents.

For outline and slide generation, Cicero reads source documents locally and sends selected numbered excerpts along with the brief and relevant deck context to the model resolved by Hoard Link. Without a reachable model, outline and batch slide generation use rules to build a draft from the material (`generator: fallback`). Regenerating one slide with feedback requires a model.

## What it does

### Decks, sources and slides
- **Write on the slide itself.** Press a title, a bullet, a cell, a figure or the name of a node and type there. Enter opens another bullet, Backspace joins it with the one before and Tab goes to the next text. A chosen block grows, shrinks, moves up or down or goes away from the bar below it; “Place by hand” lets you move and stretch each block on the slide. Ctrl Z undoes, Ctrl S saves, and going to another slide saves by itself. The notes are underneath, with how long they take to say, and slides are put in order by dragging them in the strip.
- **Versions that follow the original.** The same talk in eight minutes, or for other people: say the time and Cicero chooses the slides that matter most and fit, with how long each one takes and why it stays; change the choice and create it. A version is a presentation of its own. When the original changes, the version says so and shows each change where it goes, to keep or discard; what you adapted stays, and a sentence changed on both sides is joined when it can be. What improves in a version can be taken to the original the same way.
- **A library where the slides can be seen.** Each presentation shows its cover, on a board or in a list that can be sorted, with its details beside. Light or dark look.
- **Decide change by change on what an agent proposes.** An agent works on the presentation without touching it: what it changes is kept apart. In **Slides** you see each change on the slide and beside its field, with what was there, what is new and why, and you keep it or discard it. On the keyboard, J and K move between changes, A keeps, X discards and Z undoes. If you edited that field meanwhile, the change goes out of date and your text stays.
- **Compare revisions.** See a saved slide beside the current slide and read both sets of speaker notes before restoring a version.
- **Library.** Search by title, filter by status and resume the last slide you opened on this browser. Pin presentations to keep them first or filter the library to pinned items.
- **Central memory.** Publish or update a presentation card from the library with its address, title, brief summary, language and source links.
- **Numbers and sources.** Choose citations and see which ones contain each number. Open the source, visual revision or origin of a received section. Search central memory and cite a passage directly. Review lists unmatched figures and visuals without a recorded source file.
- **Where you were.** A presentation untouched for days opens again on its tab and its slide, and a notice says what you wrote last, which slides are still empty or not approved and what was open beside it (with the family Hub running).
- **Title trend.** In Review, open the sources when a title conflicts with a linked series. Compare the endpoints in the current and previous snapshots, expand the rows and bring the correction into the draft. Save the title after reviewing the suggestion.
- **Add or update a family figure.** Insert an Atlas image or an editable chart into a slide. Replace an image or the data in an editable chart from an Atlas file revision while keeping the slide's notes and visual placement. Search the Atlas catalogue by name, browse a project or enter a file address and, optionally, a revision to use the registered material directly. The editor can list the recorded Atlas revisions and use the one you choose. Before replacing a figure, preview up to five rows of chart data and page through the differences from the saved chart, filter them by series or row and copy the selected cells as a table. Download all differences matching the current filter as a CSV with their source revisions, turn them into editable review slides that open their original comparison with its saved filters, or send them directly to a dossier as a citation. Reopen confirmed comparisons from the slide or presentation delivery history. The replacement uses the revision shown in the preview. Review checks which figures use a different revision from the current Atlas file and opens the exact figure with the current revision ready to apply. Comparing or restoring a slide shows the source of the visual in that revision.
- **Receive family sections.** Import a structured delivery into editable slides with its precise citations and registered figures. JSON figures with categories and series arrive as editable charts with citations to the original revision. The library and presentation card let you search received deliveries by presentation, section or source address and open their editable slides directly. The editor can insert received sections immediately after the open slide.
- **Import Markdown.** Paste a draft from the library to turn headings, subtitles, bullet lists, paragraphs and speaker notes into editable slides. A document with sections (minutes, a report, an article) gets a cover and the slides each section needs: a few points on each, its tables as tables, and the full text in the notes.
- **Reuse slides.** Select and order slides in Review to copy them as editable drafts at the end of another presentation. The copies keep their notes, cited sources and assets. You can move the group within the current presentation while keeping its slide IDs and links.
- **Search inside slides.** Search saved titles, visible text and speaker notes from the library. Preview a result in the library or open the exact slide in the editor. Limit the search to one presentation. The library restores the latest submitted search in the same browser tab.
- **Quick preview.** Open a slide from its library card to see the last slide you visited, or the first slide, and jump straight into its editor. Use Previous slide and Next slide to browse the rest of the presentation from the card.
- **Direct relationships.** Open Family on a library card to find and link a record from central memory or enter its address, including a page or passage. Open the linked item from the card or remove the manual link. Existing source and archive relationships also appear here.
- **Family sources.** Add a document from a family address in a library card. Cicero keeps its address with the source so you can open the original from the brief. Search central memory from the library and add a selected passage with its precise origin. You can also start a new presentation with that passage as its first source. You can also paste a known family address to create a presentation and attach its document as the first source. Select multiple passages to create editable slides in that order or start a presentation with their sources. Each passage keeps its original link. You can also append the selected passages to an existing presentation as slides. Reuse an incoming section in another presentation directly from its delivery receipt, with its original citations and figures. Going back from the result restores the search and selection in the same tab.
- **Duplicate a presentation.** Start an editable variant from the library with its slides, notes, sources, assets and theme. Linked data in the copy starts from the saved snapshots. In Review, select and reorder slides to create an editable version for another audience. Approve a selection or return it to draft in one operation.
- Decks with title, brief, audience, tone, language (Spanish or English), a target of 3 to 40 slides and a theme. The status is derived from the outline and slides: draft, outline, review or ready (every slide approved). The interface also switches between Spanish and English.
- Sources: pasted text or `.txt`, `.text`, `.md`, `.markdown`, `.pdf`, `.docx` and `.pptx` uploads. The family document service can read scanned PDFs when it is available. Sources are numbered and slides can cite them.
- Outline generated from the brief and source excerpts, or written by hand.
- Fifteen layouts (including evidence, comparison and freeform composition) built from blocks such as text, image, chart, diagram, metric, table and timeline. Slides have an editable speaker-notes field.
- Per-slide review: approve, return to draft, regenerate with feedback or edit by hand. Content edits create revisions, and reverting restores an old revision as a new one. Batch generation updates drafts linked to the outline and keeps approved and manually added slides.
- Duplicate a slide, edit one title, note or bullet without rebuilding the rest, add draft slides in idempotent batches, and swap an existing figure.
- Import a `.pptx` into an editable deck (text, tables, charts with data, pictures, notes) with a Cicero layout and theme.
- Titles that state the conclusion: label titles are flagged and Cicero can propose a conclusion from the slide content. Apply or restore titles per slide or per deck. Restoration preserves later manual title edits by default.

### Checks and trust
- Source checks: the model is prompted to use supplied evidence. Charts with unsupported values are dropped during generation. `deck_check` flags unmatched figures in slide text and chart data, normalising notations such as `1.234` and `1,5`. The check uses a slide's cited sources when present. For an uncited slide in a deck with sources, it compares against all sources and the deck's own fields.
- Automatic text fitting for the built-in layouts in preview, HTML and PPTX, using shared geometry. The deck check flags overflow that remains at the minimum font size.
- Visual review: renders slides in a local browser and measures off-slide objects, overflowing text, overlaps, contrast, missing images and missing titles. It can apply a minimum-font fix to eligible text and bullet blocks.
- Design review through Vitruvius's Hoard: scores the generated look 0-100 and maps slide findings to their slides. The visual lab renders and compares alternative compositions before applying one, with a design workflow that can use measurements, a vision model or feedback on a rendered image.
- Per-slide source checking, plus a benchmark that compares complete PPTX workflows with a common rasteriser and a fixed rubric.

### Themes and templates

- **Family style variants.** Receive a palette and typefaces for an exact presentation revision and open an editable styled copy.
- Seven built-in themes with at least 4.5:1 contrast for the checked text and accent colours against the background and cards. Create custom themes from a design system or from a Vitruvius preset (light or dark), or delete saved themes. The preset picker requests three suggestions for the brief by default.
- Your own PPTX templates: masters, layouts, backgrounds, logos and fonts are kept, with layout-to-slide bindings for unusual templates.
- Slide numbering and a progress bar (top or bottom), with an appendix excluded from the total.

### Visuals, motion and media
- Typed visuals: 14 chart types, diagrams, metrics and tables with versioned schemas; replace one block while keeping the others; compare three compositions.
- Click stages, native PPTX animations and transitions, interactive routes between slides, audio and video blocks, and offline import of 3D scene models.
- Local VectorCraft and DesignCraft integration for editable vector figures and A4 handouts, and editable-source figures from Vitruvius.
- Images: upload your own or ask Prospero's Hoard for one per slide.

### Data and live presentation
- **Live family data.** Link a Nightingale chart or dataset by its family address in the slide editor. Bind the resulting columns to a visual and keep the original address alongside the link.
- **Data and versions.** Charts, tables and key figures follow the table they come from. A refresh changes only the affected visuals and keeps what was edited by hand: titles, colours, renamed or hidden rows and typed values, with the table's own value next to them. Review can make a new version of the presentation with today's figures while the one already shown stays frozen, lists every cell that moved and finds the titles, texts and notes that still quote the old figure. Each figure on a slide opens the exact saved version of its rows.
- **Speaker script.** Edit the notes of several slides from Rehearsal, with a reading time estimate for each. Saving updates the timing plan. Send the timed speaker script directly to the family document archive and open its record from Rehearsal.
- Import CSV, TSV and XLSX as immutable datasets, filter, group and sort them reproducibly, map them to charts and tables, and link them to local or URL sources, spreadsheets, SQL queries or a Nightingale chart or table that refresh as snapshots; a Nightingale source keeps its dataset, version, query and fingerprint in the snapshot's origin.
- **Presenting.** The slide full screen on one monitor and, on the other, the notes in large letters, what comes next, the time of each slide and how much is left over or missing at the end. Pointer, pen, marker and magnifier on the slide, black screen, video and 3D figures that turn the same on both screens, and any slide by number or word without the audience seeing the search. If Cicero closes in the middle of a talk, the talk goes on from that window. A last-minute correction comes in without losing the place or the clock. Polls and the separate presenter and audience URLs are still there.
- **The phone as a remote.** A QR code opens on the phone, over the local network, the notes, the clock, what comes next and the slide to point at with a finger.
- **Short version.** Cicero orders the slides by what the talk would lose without them and prepares the version for half the time: it takes slides out and never shrinks the text. It can be switched on in the middle of the talk, also with what fits in the time left.
- **Collaboration.** The editor lets several people edit slides at once and shows who is there.
- Timed rehearsal planning from the speaker notes, and measured rehearsals from the presenter console compared with the plan.
- Slide defects sent back by an objection rehearsal: each slide with the objection it did not withstand, its expected answer and evidence. Open defects show in the deck check and close when the next rehearsal verdict no longer has them; one the rehearsal could not judge stays open.

### Exports

- **Export a selection.** Choose and order slides in Review, then export them to PPTX, PDF, HTML or Markdown and download the file there.
- **Print handout.** Lay out two or four slides per A4 page in a PDF with selectable text.
- **Foldable booklet.** Impose the deck, or a reordered selection, as a saddle-stitched booklet: two pages per side on A4 landscape sheets, blank pages added to reach a multiple of four, left or right binding, short- or long-edge duplex. The export shows the front and back of each sheet and keeps the text selectable. Enter slide numbers in reading order, such as `5, 1, 3`, or leave the field empty to include all slides. Check titles and blank spaces on both sides of each sheet before saving the PDF.
- **Create a variant from a design system.** Choose a system and mode from the library card. Compare the first slide before creating the editable variant, then open it from its receipt.
- **Send a presentation revision.** From a library card, send a PDF to a document dossier, a slide image to a campaign draft, or an ordered board to production. Open the confirmed result from the list of sends. From Review, send only the selected slides or resume a pending delivery and open its original receipt. When deliveries are pending, the library card shows the count and opens that panel directly. Reuse a previous delivery for the current revision or load its destination and settings into the form to adjust them before sending. The editor can send the saved slide, resume a pending delivery from its receipt, and open the result. Both the slide receipt and presentation history can also open a preview of the saved slide revision that was sent. The preview links back to the matching receipt in the editor. Find an existing dossier by title or create one in the send form to use its confirmed reference immediately. The dossier receives the citations and the production follows the selected order.
- **Family archive.** Save the visible slide text directly as a family document and open the resulting record. It contains a link back to its presentation. Send selected slides from Review to archive only their visible text in the chosen order.
- PPTX with real text boxes, speaker notes and native editable charts (16:9 or the template's size).
- PDF, one page per slide, rendered by a local Chromium browser for built-in layouts or a local office slide engine for attached templates.
- One self-contained HTML file with arrow-key navigation (no speaker notes).
- **Package to take with you.** One file that opens in any computer's browser, with no network and nothing to install, with the presenter's page, the notes and the short version inside. With a lot of video, or with PDF and PPTX copies, it is a zip. It carries the notes.
- **Check before leaving.** Plays every slide of the package with the network off and says what the audience would notice: video that does not play, missing pictures, text that does not fit, small letters, missing fonts, links, figures without a source and time over the limit.
- Markdown, with slides separated by `---`.

## Responsible use

- **Figures.** A generated deck is a draft. The number check flags figures it cannot match. Read the notes and check the meaning, units and sources of the figures before presenting.
- **Source documents.** Cicero extracts document text on this computer and uses selected numbered excerpts in outline and slide prompts. The optional vision critique sends the rendered slide to the configured model.
- **Local files.** Adding a source by path accepts `.txt`, `.md`, `.markdown`, `.pdf`, `.docx` and `.pptx`. Set `CICERO_FILE_ROOTS` to limit eligible folders.
- **Quotes.** A quote block should reproduce a quote that appears in a source. The check does not verify quotations.
- **Deletes.** The interface asks for confirmation before deleting a deck, slide or source. The corresponding MCP tools require `confirm: true`.

## How to run it

Requires Python 3.11+. Install Node.js 22.13+ to use the packaged chart, diagram and collaboration engines or to rebuild the client.

Windows:

```powershell
git clone https://github.com/Luissalet/CiceroHoard.git
cd CiceroHoard
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python -m playwright install chromium   # browser for PDF export and visual review
venv\Scripts\python -m cicero_hoard                  # http://127.0.0.1:5194
```

Linux and macOS:

```sh
git clone https://github.com/Luissalet/CiceroHoard.git
cd CiceroHoard
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -m playwright install chromium   # browser for PDF export and visual review
venv/bin/python -m cicero_hoard                  # http://127.0.0.1:5194
```

The built client and visual runtimes are committed under `cicero_hoard/static`. Install the client dependencies with `npm install` to run `python scripts/dev.py` (API and Vite) or rebuild with `npm run build`. Use `python scripts/launch.py` to open the app in the browser or start it if needed. The module command accepts `--port`, `--data-dir`, `--host` (default `127.0.0.1`) and `--browser`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `CICERO_PORT` | `5194` | Preferred port. With `PORT_STRICT=1`, a port occupied by another program causes startup to fail. The launch and development scripts also accept `PORT` as a fallback. |
| `CICERO_DATA_DIR` | `data/` beside the package | Database, assets, exports, templates, logs and local connection settings |
| `CICERO_ALLOWED_HOSTS` | local only | Extra host names the server accepts |
| `CICERO_FILE_ROOTS` | empty | Eligible folders for local source, image and PPTX imports. Separate paths with `;` on Windows or `:` elsewhere. |
| `CICERO_IMAGE_STUDIO_URL` | discovered | Address of the image studio |
| `CICERO_IMAGE_TIMEOUT` | `600` | Seconds to wait for one image render |
| `CICERO_PARALLEL_SLIDES` | `3` | Slides written at the same time after the first one (1-8) |
| `CICERO_SLIDE_EFFORT` | `low` | Reasoning effort requested for writing and rewriting slides (`off`, `low`, `medium`, `high`, `max`) |
| `CICERO_VECTORCRAFT_CLI`, `CICERO_DESIGNCRAFT_CLI` | unset | Paths of the optional vector and handout executables |
| `CICERO_FAUSTUS_URL` / `HOARD_FAUSTUS_URL` | Hoard Link configuration | Configured Faustus address for the shared panel. The Cicero setting takes precedence. |
| `CICERO_VITRUVIUS_URL` | `http://127.0.0.1:5191` | Base address for links to design audit results |

Hoard Link resolves the model from the configured data directory's `backend.json`, environment overrides such as `HOARD_LLM_URL` and `HOARD_LLM_MODEL`, or discovery. A model name chosen in Settings takes precedence.

Built-in PDF export and browser-based visual review use Playwright with Chromium or a system Edge or Chrome. Template preview and template HTML/PDF export use a local office slide engine on Windows. The app reports `pdf_unavailable` if the required renderer is unavailable. Fonts depend on those installed on the viewing computer, and text fitting estimates character widths. Scanned PDFs require readable text from OCR. See [live media](docs/LIVE_MEDIA.md) for audio/video dependencies.

## Connection with Faustus and Hoard Hub

- Declares production handoffs from a report, data chart or data table to an editable deck, from the deck to rehearsal notes or PPTX/PDF, and from rehearsal defects back to the corrected deck.

- `faustus-plugin.json` describes the plugin. `mcp_server.py` is the shared Hoard Link stdio bridge. It fetches `GET /api/agent/tools` and forwards calls through `POST /api/agent/call`. It can start the app on demand (`CICERO_BRIDGE_AUTOSTART=0` disables this). Set `CICERO_URL` for a specific local instance, or use the loopback address at `CICERO_PORT` (default `5194`). The bridge uses the token in the configured data directory by default and accepts `CICERO_TOKEN_FILE` or `CICERO_TOKEN`.
- Agent writes require a `reason` of 3 to 300 characters and are recorded in `agent_journal.jsonl` in the configured data directory. Use `GET /api/agent/journal` and `POST /api/agent/undo` to inspect a session and preview or undo supported writes. The result reports conflicts and writes it could not undo. Set `HOARD_AGENT_ID` and `HOARD_AGENT_SESSION` in the bridge to identify writes. Scoped tokens support `read_only`, `drafts` and `all` profiles.
- Decks are addressable as `hoard://cicero/deck/<id>`. Events for deck, outline, slides, export and theme creation go to the hub bus. Themes from a design system are linked to it. Images come from Prospero's Hoard when it runs; only loopback addresses are contacted.
- **Related across the family.** In "Brief and sources", the Related panel uses the saved title of the deck or the open source to query the family memory in the personal sphere. The server reads the title from Cicero and ignores the text, title and scope sent by the page. Results are grouped by app and open through the family link relay. The panel shows progress for slow replies and offers a retry when the memory is unavailable or returns an error.
- **Family links.** A `hoard://<app>/<type>/<id>` in a source or in speaker notes becomes a link that opens the corresponding item. In the brief and slide editor, these URIs also appear as links below the field. The links use the app's `/api/family/open` relay.
- **To and from any app.** The manifest declares what Cicero takes (text, presentations, images, tables, sound, video, 3D models, family sources) and what it gives (its presentations as PPTX, PDF, HTML or Markdown, handouts, booklets and themes). The hub works out the route between Cicero and any other app from it, and shows the slides without opening Cicero.
- **Open by URI.** Copy family addresses from the deck header, a source, the selected slide or a theme card. The manifest opens each `hoard://cicero/<type>/<id>` at the matching deck, source, slide or theme and focuses the destination. A source opens under "Brief and sources". A dataset opens in the data panel, and a `chars:<from>-<to>` locator highlights the indicated passage.
- The Faustus button mounts the shared assistant panel. Cicero supplies its data-space identity and context about the current deck, slide, selection and unsaved edits.
- The app declares five skills for connected agents: `presentation-from-brief`, `diagram-authoring`, `image-composition`, `deep-research` and `studio-cicero-deck-and-rehearsal`. The available skills can extend the live tool catalogue. The portable entry point is [agent-skill/SKILL.md](agent-skill/SKILL.md).
- **Knowledge backend (shadow comparison)**. The setting `knowledge_backend` (`PATCH /api/settings`) is `local` by default: the source excerpts that outline and slide generation read and cite as `[S<id>]` are chosen by Cicero alone and nothing else runs. With `shadow`, the local excerpts are still the only ones used, and the same query is also asked in the background to Mopple's Hoard (through the Hub, scoped to the deck, bounded queue, short timeout, never blocking or failing generation) to compare the two; each comparison is one line in `mopple-shadow.jsonl` in the data folder (ids, overlap, counts, a query digest and timings only, never source text, titles or the query; capped) and the summary appears under `knowledge` in `cicero_status`, `GET /api/status` and `GET /api/health`. `mopple` prioritizes project sources using central search while retaining current text and citations. It uses local selection when no valid matches are available.

<details>
<summary>Built-in MCP tools by group</summary>

- Status and decks: `cicero_status`, `deck_list`, `deck_quick_preview`, `deck_create`, `deck_from_markdown`, `deck_from_sections`, `append_family_sections`, `reuse_family_section`, `family_atlas_files`, `family_atlas_catalogue`, `family_atlas_revisions`, `family_atlas_chart_preview`, `family_deliveries`, `family_delivery_get`, `deck_family_ref`, `deck_style_preview`, `deck_style_variant`, `apply_style_revision`, `family_archive_dossiers`, `family_archive_dossier_ref`, `deck_prepare_archive_dossier`, `deck_family_send`, `deck_family_sends`, `deck_pending_family_sends`, `deck_family_send_retry`, `deck_family_send_repeat`, `deck_from_family_address`, `deck_from_family_passage`, `deck_from_family_passages`, `append_family_passages`, `deck_duplicate`, `deck_publish_memory`, `deck_archive_text`, `deck_family_links`, `deck_family_candidates`, `deck_family_link_add`, `deck_family_link_remove`, `deck_get`, `deck_update`, `deck_delete`, `deck_import_pptx`.
- Sources and outline: `source_add`, `source_add_family`, `source_search_family`, `source_add_family_passage`, `source_list`, `source_get`, `source_remove`, `outline_generate`, `outline_update`.
- Slides: `slides_generate`, `slide_search`, `slide_get`, `slide_evidence`, `slide_cite_family_passage`, `slide_family_figures`, `slide_family_chart_compare`, `slide_family_chart_export`, `slide_family_chart_review`, `slide_family_chart_review_origin`, `slide_family_chart_archive`, `slide_family_send`, `slide_family_sends`, `insert_family_figure`, `replace_family_figure`, `slide_add`, `slides_add`, `slides_copy_to_deck`, `slides_move`, `slide_update`, `slide_edit_text`, `slide_set_image`, `slide_image`, `slide_regenerate`, `slide_approve`, `slides_approve`, `slide_revision_compare`, `slide_revert`, `slide_delete`, `slides_reorder`, `asset_import`, `figure_get`.
- Review and design: `deck_check`, `deck_evidence`, `deck_figure_revisions`, `deck_visual_review`, `deck_design`, `deck_design_audit`, `deck_visual_lab`, `deck_benchmark`, `titles_overview`, `titles_propose`, `titles_apply`, `titles_restore`, `titles_mode`.
- Themes and templates: `deck_theme`, `theme_from_tokens`, `deck_theme_from_preset`, `theme_delete`, `template_inspect`, `deck_template`, `deck_chrome`.
- Visuals: `visual_catalog`, `slide_visual_update`, `slide_variants`, `deck_scene`, `deck_present`.
- Motion, navigation and media: `deck_animations`, `deck_transitions`, `deck_navigation`, `deck_media_control`, `media_import`, `media_get`, `scene_model_import`.
- Data: `dataset_import`, `dataset_get`, `dataset_transform`, `dataset_visual`, `dataset_link`, `dataset_links`, `dataset_link_control`, `dataset_bind`, `dataset_connect`, `deck_data_status`, `deck_data_renew`, `deck_data_texts_update`.
- Live and collaboration: `deck_live_start`, `deck_live_state`, `deck_live_control`, `deck_poll`, `slide_collaborate`.
- Rehearsal and export: `deck_rehearsal`, `deck_rehearsal_notes`, `deck_archive_script`, `deck_rehearsal_runs`, `deck_export`, `deck_export_handout`, `deck_booklet_preview`, `deck_export_booklet`, `deck_handout_designcraft`.
- Versions: `deck_version_create`, `deck_versions`, `deck_version_update`.
- The day of the talk: `deck_talk`, `deck_short_version`, `deck_preflight`, `deck_package`, `deck_phone_remote`.
- Defects from a rehearsal: `deck_defects_receive`, `deck_defects`.
- Craft apps: `craft_discover`, `craft_call`, `vector_figure_create`.

</details>

## Project layout

| Path | Contents |
| --- | --- |
| `cicero_hoard/` | Python package: API, generation, checks, exports, live sessions, vendored Hoard Link |
| `client/` | React/Vite interface (built into `cicero_hoard/static`) |
| `mcp_server.py` | MCP stdio bridge |
| `faustus-plugin.json` | Faustus plugin manifest |
| `agent-skill/` | Portable agent skill |
| `docs/` | API and feature references ([API](docs/API.md), [agent visuals](docs/AGENT_VISUALS.md), [data and presentation](docs/DATA_PRESENTATION.md), [live media](docs/LIVE_MEDIA.md), [interactive navigation](docs/INTERACTIVE_NAVIGATION.md), [advanced authoring](docs/ADVANCED_AUTHORING.md)) |
| `scripts/` | `dev.py`, `launch.py`, visual gallery |
| `tests/` | Test suite |

## Development

```bash
pip install -r requirements.txt
python -m pytest -q
```

The tests use stand-ins for the model and image studio. The real browser PDF test is skipped when no compatible browser is available. Licence: see [LICENSE](LICENSE).

The read-only `cicero_link_health` tool takes no arguments. It returns the app ID and version through the authenticated HTTP tool call without reading decks or models.
