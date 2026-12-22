"""Tools exposed to the assistant. One catalogue drives /api/agent/*, mcp_server.py and the UI routes."""

from __future__ import annotations

import dataclasses
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from . import APP_ID, __version__, embeds
from . import decks as store
from . import generate as gen
from . import images as images_mod
from .errors import CiceroError, RevisionConflict
from .hoard_link import agentkit
from .hoard_link.agentkit import Empty, Tool, ann as _ann
from .models import (
    ArchiveTextBody, Block, DeckCreate, DeckDuplicate, DeckPatch, ExportFormat, FamilyDeck, FamilyDeckAddress, FamilyDeckPassages, FamilyLinkBody, FamilyPassage, FamilyPassageBatch, Language, Layout, MarkdownDeckBody, MAX_BLOCKS, MAX_SLIDES, SlideFamilyPassage,
    OutlineItemIn, PdfBookletBody, PdfHandoutBody, SlideApprovalBatch, SlideCopyBody, SlideMoveBody, SlidePatch, SlideSetImageBody,
)
from .services import Services
from . import family_outbox
from .figure_handoff import (
    ChartExportBody, ChartSelection, FigureAddition, FigureReplacement, add_chart_review_slides, apply as apply_figure,
    chart_review_origin, compare_chart, figures as family_figures,
    export_chart_changes, insert as insert_figure, review_revisions as review_figure_revisions,
)
from .slide_evidence import deck_evidence, evidence as slide_evidence
from .family_delivery import (
    AtlasFileAddress, Envelope, atlas_catalogue_files, atlas_chart_preview, atlas_project_files,
    atlas_revision_history, deck_ref as family_deck_ref, list_received, received,
)
from .section_handoff import (
    ReceivedSectionChoice, SectionAppend, Sections, append as append_sections, create as create_sections,
    reuse_received_section,
)
from .style_handoff import DesignSystemChoice, StyleRevision, apply as apply_style, from_design_system, preview_design_system
from . import custom_themes
from . import craft_apps
from . import agent_undo
from .templates import TemplateBinding
from . import agent_visuals
from . import titles

AGENT_INSTRUCTIONS = """Cicero's Hoard builds presentations that a person can review slide by slide. Work in this order: deck_create (title, brief,
audience, tone, language, number of slides) -> source_add (paste the text you may use, or a document the user names; figures on slides must come from
sources) -> outline_generate (or outline_update with your own items) -> show the outline to the user and wait for their agreement -> slides_generate ->
deck_check -> slide_update / slide_regenerate for what the check reports -> slide_approve for each slide the user accepts -> deck_export
(pptx, pdf, html or md).
Rules: never invent figures, names, dates or quotes: a number on a slide must appear in a source (deck_check lists the ones that do not); charts only
from numbers in the sources. Every edit creates a revision and slide_revert undoes it. Approved slides are kept when slides are generated again;
draft slides are rewritten. Without a reachable model the outline and slides come from the sources by fixed rules ("generator": "fallback"), and
slide_regenerate says so instead of pretending. Speaker notes are part of the deliverable: write them. Deletes (deck_delete, slide_delete,
source_remove) need confirm=true; ask the user first. Replacing the outline (outline_generate, outline_update) or drafts (slides_generate) discards
what they held: ask when the user has edited them. To place an existing figure, use asset_import then slide_set_image; it preserves the other
blocks and notes. Correct a figure caption with slide_set_image and one title/note/bullet with slide_edit_text. deck_export returns the file path on disk and the download URL.
Visual capabilities: call visual_catalog(kind='summary') first, then the relevant typed schema (charts, diagrams, metrics, tables or timelines).
For CSV/TSV/XLSX, dataset_import -> dataset_get -> optional dataset_transform -> dataset_visual.
Resolve ambiguous separators with number_format es/en; attach returned source_ids through slide_visual_update.
Imported and derived data are immutable snapshots. For automatic local/URL updates use dataset_link -> dataset_bind;
dataset_links reports schedule/errors; dataset_link_control refreshes, pauses, resumes or unlinks without deleting snapshots.
Check deck_evidence for title_conflict, then slide_evidence.title_trend for linked series endpoints.
Read the relevant snapshot with dataset_get(source_id, offset=row-1, limit=1). Null means no unambiguous comparison.
To apply an accepted suggested_title, use slide_update with the title and expected_revision from slide_evidence.
Figures from Nightingale: dataset_connect kind=nightingale (chart_id or dataset) -> dataset_bind; never retype them.
When a table changed after a deck was shown: deck_data_renew makes the next version, deck_data_status explains what moved and deck_data_texts_update corrects the texts.
Freeform block.frame fractions position content inside the body region; font_size is explicit. Check overlaps and fit.
Images support contain/cover and normalized crop focus. Reuse stable block IDs between adjacent slides for deck_transitions morph;
inspect reports matched/entering/leaving IDs. Group, easing, duration and unmatched settings control web morph.
media_import imports audio/video with poster and metadata. Use typed audio/video blocks with trim, rate, volume, loop,
autoplay and captions; media_get inspects originals. deck_media_control controls the current live slide's media.
Do not generate positioning code: diagram nodes/edges are laid out automatically. Numeric x_values keep irregular spacing; nulls are gaps;
band charts need lower/upper bounds, bubble charts need explicit sizes. Never turn uncertainty into invented intervals.
Use slide_visual_update with block_index and expected_revision to replace or append one block while preserving notes and other content.
Compare slide_variants before choosing a layout; its fit estimate is not a visual-quality score. Inspect deck_scene for object frames,
font sizes and build steps, then deck_check for evidence/overflow warnings. Visually review native exports too: geometry checks cannot judge aesthetics.
Use build/effect/duration_ms for meaningful click stages; effect='stages' on diagrams reveals nodes and incoming connectors together.
Timelines can also use stages to reveal milestones. deck_live_start returns separate audience and speaker URLs.
Share only the audience window; deck_live_state/control navigate the local session and operate its paused/resumable clock.
Sessions live in server memory; restart=true adopts deck edits. Optional expected_version catches concurrent commands.
deck_present returns a local playback URL. HTML is offline and interactive; PDF shows the complete static state.
Native PPTX carries timing, transitions and embedded media without an office renderer. Automatic live data refreshes preserve
navigation and timer; manual slide edits require restarting the live session. Offline exports freeze the current data snapshot.
Read visual_catalog export_notes for differences; do not promise identical effects across formats."""
AGENT_INSTRUCTIONS += """\nInteractive routes: deck_navigation inspects or sets a block.action (slide, url, next, previous, return).
Use stable destination slide_id, not position; expected_revision preserves concurrent edits. Inspect lists broken targets.
In live sessions deck_live_control(action='branch', slide_id=...) records the origin and return restores its click stage.
Offline HTML supports nested route returns. Native return means last slide viewed, not a stage-aware return stack."""


DeckId = Field(..., min_length=1, max_length=40, description="Deck id (from deck_list or deck_create).")


class DeckGetArgs(BaseModel):
    deck_id: str = DeckId
    detail: Literal["summary", "full"] = Field("summary", description="summary: slides as one line each; full: every block and note (large).")


class DeckUpdateArgs(DeckPatch):
    deck_id: str = DeckId


class DeckDeleteArgs(BaseModel):
    deck_id: str = DeckId
    confirm: bool = Field(False, description="Required: removes the deck with its sources, slides, revisions, images and exports.")


class SourceAddArgs(BaseModel):
    deck_id: str = DeckId
    title: str = Field("", max_length=300)
    text: str = Field("", max_length=400_000, description="The text to keep as a source (paste it).")
    path: str = Field("", max_length=1000, description="A local txt/md/pdf/docx/pptx file the user named explicitly (allowed folders may be restricted).")
    kind: Literal["text", "markdown"] = "text"


class SourceRefArgs(BaseModel):
    deck_id: str = DeckId
    source_id: int


class SourceGetArgs(SourceRefArgs):
    offset: int = Field(0, ge=0)
    max_chars: int = Field(4000, ge=200, le=12000)


class SourceRemoveArgs(SourceRefArgs):
    confirm: bool = Field(False, description="Required to remove the source.")


class DeckIdArgs(BaseModel):
    deck_id: str = DeckId


class ReceivedSectionArgs(ReceivedSectionChoice):
    request_id: str


def run_reuse_family_section(svc: Services, args: ReceivedSectionArgs) -> dict:
    return reuse_received_section(svc, args.request_id, args)


class DeliveryLookupArgs(BaseModel):
    request_id: str


class AtlasCatalogueFilesArgs(BaseModel):
    query: str = ""
    offset: int = 0


def run_family_atlas_catalogue(svc: Services, args: AtlasCatalogueFilesArgs) -> dict:
    return atlas_catalogue_files(svc, args.query, args.offset)


class AtlasProjectFilesArgs(BaseModel):
    project: str
    query: str = ""
    offset: int = 0


def run_family_atlas_files(svc: Services, args: AtlasProjectFilesArgs) -> dict:
    return atlas_project_files(svc, args.project, args.query, args.offset)


class AtlasRevisionHistoryArgs(BaseModel):
    uri: str


def run_family_atlas_revisions(svc: Services, args: AtlasRevisionHistoryArgs) -> dict:
    return atlas_revision_history(svc, args.uri)


def run_family_atlas_chart_preview(svc: Services, args: AtlasFileAddress) -> dict:
    return atlas_chart_preview(svc, args)


class DeliveryListArgs(BaseModel):
    deck_id: str | None = None
    offset: int = 0
    query: str = ""


def run_family_deliveries(svc: Services, args: DeliveryListArgs) -> dict:
    return list_received(svc, args.deck_id, args.offset, args.query)


def run_family_delivery_get(svc: Services, args: DeliveryLookupArgs) -> dict:
    return received(svc, args.request_id)


def run_deck_family_ref(svc: Services, args: DeckIdArgs) -> dict:
    return family_deck_ref(svc, args.deck_id)


class DesignSystemVariantArgs(DeckIdArgs, DesignSystemChoice):
    pass


def run_deck_style_preview(svc: Services, args: DesignSystemVariantArgs) -> dict:
    return preview_design_system(svc, args.deck_id, args)


def run_deck_style_variant(svc: Services, args: DesignSystemVariantArgs) -> dict:
    return from_design_system(svc, args.deck_id, args)


class SendDeckArgs(DeckIdArgs, family_outbox.SendBody):
    pass


class RetryDeckSendArgs(DeckIdArgs, DeliveryLookupArgs):
    pass


class RepeatDeckSendArgs(RetryDeckSendArgs, family_outbox.RepeatSendBody):
    pass


def run_deck_family_repeat(svc: Services, args: RepeatDeckSendArgs) -> dict:
    return family_outbox.repeat(svc, args.deck_id, args.request_id, args.slide_ids)


def run_deck_family_send(svc: Services, args: SendDeckArgs) -> dict:
    return family_outbox.send(svc, args.deck_id, family_outbox.SendBody.model_validate(args.model_dump()))


def run_deck_family_sends(svc: Services, args: DeckIdArgs) -> dict:
    return family_outbox.list_sent(svc, args.deck_id)


def run_deck_family_retry(svc: Services, args: RetryDeckSendArgs) -> dict:
    return family_outbox.retry(svc, args.deck_id, args.request_id)


class SlideSearchArgs(BaseModel):
    query: str = Field(..., description="Words in a saved slide title, content or speaker notes.")
    offset: int = Field(0, description="Use the previous page's next_offset to continue.")
    deck_id: str | None = Field(None, description="Search only this presentation; omit for the entire library.")


def run_slide_search(svc: Services, args: SlideSearchArgs) -> dict:
    from .slide_search import search

    return search(svc, args.query, args.offset, args.deck_id)


class DeckQuickPreviewArgs(DeckIdArgs):
    slide_id: str | None = Field(None, description="Slide id to preview; defaults to the first slide if absent or no longer present.")


def run_deck_quick_preview(svc: Services, args: DeckQuickPreviewArgs) -> dict:
    return store.quick_preview(svc, args.deck_id, args.slide_id)


class DeckFamilyLinkArgs(DeckIdArgs, FamilyLinkBody):
    pass


class DeckFamilyCandidateArgs(DeckIdArgs):
    query: str = ""


def run_deck_family_candidates(svc: Services, args: DeckFamilyCandidateArgs) -> dict:
    from .deck_relations import candidates

    return candidates(svc, args.deck_id, args.query)


def run_deck_family_links(svc: Services, args: DeckIdArgs) -> dict:
    from .deck_relations import list_links

    return list_links(svc, args.deck_id)


def run_deck_family_link_add(svc: Services, args: DeckFamilyLinkArgs) -> dict:
    from .deck_relations import add

    return add(svc, args.deck_id, args.uri, args.label)


def run_deck_family_link_remove(svc: Services, args: DeckFamilyLinkArgs) -> dict:
    from .deck_relations import remove

    return remove(svc, args.deck_id, args.uri)


class SlideMoveArgs(DeckIdArgs, SlideMoveBody):
    pass


def run_slide_move(svc: Services, args: SlideMoveArgs) -> dict:
    return store.move_selected_slides(svc, args.deck_id, args.slide_ids, args.before_id)


class SlideCopyArgs(DeckIdArgs, SlideCopyBody):
    pass


def run_slide_copy(svc: Services, args: SlideCopyArgs) -> dict:
    from .deck_copy import append_selection

    return append_selection(svc, args.deck_id, args.target_id, args.slide_ids)


class DeckDuplicateArgs(DeckIdArgs, DeckDuplicate):
    pass


def run_deck_duplicate(svc: Services, args: DeckDuplicateArgs) -> dict:
    from .deck_copy import duplicate

    return duplicate(svc, args.deck_id, args.title and args.title.strip(), args.slide_ids)


class SpeakerNoteChange(BaseModel):
    slide_id: str
    notes: str = Field(..., max_length=6000)
    expected_revision: int


class RehearsalNotesArgs(DeckIdArgs):
    changes: list[SpeakerNoteChange]


def run_rehearsal_notes(svc: Services, args: RehearsalNotesArgs) -> dict:
    with svc.db.transaction():
        store._deck_row(svc, args.deck_id)
        for change in args.changes:
            slide = store.get_slide(svc, args.deck_id, change.slide_id)
            if slide["notes"] == change.notes:
                continue
            store.patch_slide(svc, args.deck_id, change.slide_id,
                              {"notes": change.notes, "expected_revision": change.expected_revision},
                              reason="edited in rehearsal")
        return store.deck_view(svc, args.deck_id)


class FamilySearchArgs(BaseModel):
    query: str


class FamilyPassageArgs(DeckIdArgs, FamilyPassage):
    pass


def run_family_search(svc: Services, args: FamilySearchArgs) -> dict:
    from .family_sources import search

    return search(args.query)


def run_family_passage(svc: Services, args: FamilyPassageArgs) -> dict:
    from .family_sources import add_passage

    return add_passage(svc, args.deck_id, args.uri, args.title, args.text)


def run_create_from_family_address(svc: Services, args: FamilyDeckAddress) -> dict:
    from .family_sources import create_from_address

    return create_from_address(svc, args.uri, args.language)


class AppendFamilyPassageArgs(DeckIdArgs, FamilyPassageBatch):
    pass


def run_append_family_passages(svc: Services, args: AppendFamilyPassageArgs) -> dict:
    from .family_sources import append_passages

    return append_passages(svc, args.deck_id, args.passages, args.batch_key)


def run_create_from_family_passages(svc: Services, args: FamilyDeckPassages) -> dict:
    from .family_sources import create_from_passages

    return create_from_passages(svc, args.passages, args.title, args.language, as_slides=args.as_slides)


def run_create_family_deck(svc: Services, args: FamilyDeck) -> dict:
    from .family_sources import create_from_passage

    return create_from_passage(svc, args.uri, args.title, args.text, args.language)


class FamilySourceArgs(DeckIdArgs):
    uri: str


def run_family_source(svc: Services, args: FamilySourceArgs) -> dict:
    from .family_sources import add

    return add(svc, args.deck_id, args.uri)


def run_family_publish(svc: Services, args: DeckIdArgs) -> dict:
    from .family_publish import publish

    return publish(svc, args.deck_id)


class ArchiveTextArgs(DeckIdArgs, ArchiveTextBody):
    pass


def run_family_archive(svc: Services, args: ArchiveTextArgs) -> dict:
    from .family_archive import archive

    return archive(svc, args.deck_id, args.slide_ids)


class RehearsalArgs(DeckIdArgs):
    language: Optional[Language] = Field(None, description="Language of the portable speaker script; defaults to the deck language.")
    duration_minutes: float = Field(15, ge=1, le=180)
    words_per_minute: int = Field(130, ge=80, le=240)
    pause_seconds: int = Field(10, ge=0, le=120, description="Planning allowance per main slide, for pauses and transitions.")
    main_slides: Optional[int] = Field(None, ge=1, le=MAX_SLIDES,
                                     description="Number of leading slides in the timed talk. Remaining slides are support; omit for all.")
    reserve_ratio: float = Field(0.1, ge=0, le=0.5,
                                 description="Share of the limit kept free; slots are planned inside the rest and risk is 'tight' when the estimate enters it.")


def _rehearsal_with_text(deck: dict, a: RehearsalArgs) -> dict:
    from .rehearsal import rehearsal_plan, rehearsal_text
    plan = rehearsal_plan(deck, duration_minutes=a.duration_minutes,
                          words_per_minute=a.words_per_minute, pause_seconds=a.pause_seconds,
                          main_slides=a.main_slides, reserve_ratio=a.reserve_ratio)
    return {**plan, 'text': rehearsal_text(deck, plan, a.language or deck['language'])}


def run_deck_rehearsal(svc: Services, args: RehearsalArgs) -> dict:
    return _rehearsal_with_text(store.deck_view(svc, args.deck_id), args)


def run_rehearsal_archive(svc: Services, args: RehearsalArgs) -> dict:
    from .family_archive import save_document

    deck = store.deck_view(svc, args.deck_id)
    plan = _rehearsal_with_text(deck, args)
    suffix = " — Speaker script" if (args.language or deck["language"]) == "en" else " — Guion del orador"
    title = deck["title"][:160 - len(suffix)] + suffix
    return save_document(svc, deck, title, plan["text"], "Archive the speaker script of the selected presentation")


class OutlineUpdateArgs(BaseModel):
    deck_id: str = DeckId
    items: list[OutlineItemIn] = Field(..., max_length=MAX_SLIDES, description="The whole outline: {id?, title, purpose, points[], layout_hint?} in order.")


class SlidesGenerateArgs(BaseModel):
    deck_id: str = DeckId
    only_missing: bool = Field(False, description="Only create slides for outline items that have none.")


class SlideRefArgs(BaseModel):
    deck_id: str = DeckId
    slide_id: str = Field(..., min_length=1, max_length=40)


class ArchiveDossierSearchArgs(BaseModel):
    query: str = ""
    offset: int = 0


class ArchiveDossierRefArgs(BaseModel):
    dossier_id: str


def run_family_archive_dossiers(svc: Services, args: ArchiveDossierSearchArgs) -> dict:
    return family_outbox.archive_dossiers(svc, args.query, args.offset)


def run_family_archive_dossier_ref(svc: Services, args: ArchiveDossierRefArgs) -> dict:
    return family_outbox.archive_dossier_ref(svc, args.dossier_id)


class PrepareArchiveDossierArgs(DeckIdArgs, family_outbox.ArchiveDossierBody):
    pass


def run_deck_prepare_archive_dossier(svc: Services, args: PrepareArchiveDossierArgs) -> dict:
    return family_outbox.prepare_archive_dossier(svc, args.deck_id, args.title)


class SlideFamilySendArgs(SlideRefArgs, family_outbox.SendBody):
    slide_id: str = Field(..., min_length=1, max_length=40)


def run_slide_family_send(svc: Services, args: SlideFamilySendArgs) -> dict:
    send = family_outbox.SendBody.model_validate(args.model_dump(exclude={"deck_id"}))
    return family_outbox.send_slide(svc, args.deck_id, args.slide_id, send)


def run_deck_pending_family_sends(svc: Services, args: DeckIdArgs) -> dict:
    return family_outbox.list_pending(svc, args.deck_id)


def run_slide_family_sends(svc: Services, args: SlideRefArgs) -> dict:
    return family_outbox.list_slide_sends(svc, args.deck_id, args.slide_id)


def run_deck_evidence(svc: Services, args: DeckIdArgs) -> dict:
    return deck_evidence(svc, args.deck_id)


def run_slide_evidence(svc: Services, args: SlideRefArgs) -> dict:
    return slide_evidence(svc, args.deck_id, args.slide_id)


class CiteFamilyPassageArgs(SlideRefArgs, SlideFamilyPassage):
    pass


def run_slide_cite_family_passage(svc: Services, args: CiteFamilyPassageArgs) -> dict:
    from .family_sources import cite_passage

    return cite_passage(svc, args.deck_id, args.slide_id, args)


class ChartComparisonArgs(SlideRefArgs, ChartSelection):
    change_offset: int = 0


class ChartExportArgs(SlideRefArgs, ChartExportBody):
    pass


def run_slide_family_chart_compare(svc: Services, args: ChartComparisonArgs) -> dict:
    address = AtlasFileAddress(uri=args.uri, revision=args.revision, locator=args.locator)
    return compare_chart(svc, args.deck_id, args.slide_id, args.block_index, address,
                         slide_revision=args.slide_revision, change_offset=args.change_offset,
                         series_index=args.series_index, row_number=args.row_number)


def run_slide_family_chart_export(svc: Services, args: ChartExportArgs) -> dict:
    address = AtlasFileAddress(uri=args.uri, revision=args.revision, locator=args.locator)
    return export_chart_changes(svc, args.deck_id, args.slide_id, args.block_index, address,
                                slide_revision=args.slide_revision, series_index=args.series_index,
                                row_number=args.row_number, lang=args.lang)


def run_slide_family_chart_review(svc: Services, args: ChartExportArgs) -> dict:
    return add_chart_review_slides(svc, args.deck_id, args.slide_id, args)


def run_slide_family_chart_review_origin(svc: Services, args: SlideRefArgs) -> dict:
    return chart_review_origin(svc, args.deck_id, args.slide_id)


class ChartArchiveArgs(SlideRefArgs, family_outbox.ArchiveChartChangesBody):
    pass


def run_slide_family_chart_archive(svc: Services, args: ChartArchiveArgs) -> dict:
    return family_outbox.archive_chart_changes(svc, args.deck_id, args.slide_id, args)


def run_deck_figure_revisions(svc: Services, args: DeckIdArgs) -> dict:
    return review_figure_revisions(svc, args.deck_id)


def run_slide_family_figures(svc: Services, args: SlideRefArgs) -> dict:
    return family_figures(svc, args.deck_id, args.slide_id)


class SlideUpdateArgs(SlidePatch):
    deck_id: str = DeckId
    slide_id: str = Field(..., min_length=1, max_length=40)


class SlideRegenerateArgs(SlideRefArgs):
    feedback: str = Field("", max_length=2000, description="What to change, in the person's words.")


class SlideSetImageArgs(SlideSetImageBody):
    deck_id: str = DeckId
    slide_id: str = Field(..., min_length=1, max_length=40)


def run_slide_set_image(svc: Services, a: SlideSetImageArgs) -> dict:
    # Read, validate and revise under one transaction; retries keep both the
    # image count and the revision stable when the desired state already exists.
    with svc.db.transaction():
        slide = store.get_slide(svc, a.deck_id, a.slide_id)
        if a.expected_revision is not None and slide['revision'] != a.expected_revision:
            raise RevisionConflict('The slide changed; read its current revision before editing.')
        blocks = slide['blocks']
        positions = [i for i, b in enumerate(blocks) if b.get('type') == 'image']
        if a.image_index > len(positions):
            raise CiceroError('That image does not exist; use the image count to append.')
        position = positions[a.image_index] if a.image_index < len(positions) else len(blocks)
        image = dict(blocks[position]) if position < len(blocks) else {'type': 'image'}
        image['asset_id'] = a.asset_id
        if 'caption' in a.model_fields_set:
            if a.caption is None:
                image.pop('caption', None)
            else:
                image['caption'] = a.caption
        if position < len(blocks) and image == blocks[position]:
            return {**slide, 'changed': False, 'block_index': position}
        if not image.get('id'):
            image['id'] = store.new_id()
        if position == len(blocks):
            blocks.append(image)
        else:
            blocks[position] = image
        patch = SlidePatch(blocks=blocks).model_dump(exclude_none=True)
        result = store.patch_slide(svc, a.deck_id, a.slide_id, patch, reason='targeted image edit')
        return {**result, 'changed': True, 'block_index': position}


class SlideEditTextArgs(SlideRefArgs):
    field: Literal['title', 'subtitle', 'notes', 'bullet']
    text: str = Field(..., max_length=6000)
    block_index: int = Field(0, ge=0, description="For bullet edits: zero-based block index.")
    item_index: int = Field(0, ge=0, description="For bullet edits: zero-based item index.")


def run_slide_edit_text(svc: Services, a: SlideEditTextArgs) -> dict:
    # Keep the read and write together, so a concurrent edit cannot be lost.
    with svc.db.transaction():
        slide = store.get_slide(svc, a.deck_id, a.slide_id)
        if a.field == 'bullet':
            blocks = slide['blocks']
            if a.block_index >= len(blocks) or blocks[a.block_index].get('type') != 'bullets':
                raise CiceroError('That index does not identify a bullet block.')
            items = blocks[a.block_index].get('items', [])
            if a.item_index >= len(items):
                raise CiceroError('That bullet item does not exist.')
            items[a.item_index] = a.text
            patch = SlidePatch(blocks=blocks)
        else:
            patch = SlidePatch(**{a.field: a.text})
        return store.patch_slide(svc, a.deck_id, a.slide_id, patch.model_dump(exclude_none=True),
                                reason='targeted text edit')


class SlidesApproveArgs(DeckIdArgs, SlideApprovalBatch):
    pass


def run_slides_approve(svc: Services, args: SlidesApproveArgs) -> dict:
    return store.set_approvals(svc, args.deck_id, args.approved, args.slide_ids)


class SlideApproveArgs(SlideRefArgs):
    approved: bool = Field(True, description="false removes the approval.")


class SlideCompareArgs(SlideRefArgs):
    revision: int


def run_slide_compare(svc: Services, args: SlideCompareArgs) -> dict:
    return store.compare_revision(svc, args.deck_id, args.slide_id, args.revision)


class SlideRevertArgs(SlideRefArgs):
    revision: Optional[int] = Field(None, ge=1, description="Restore this revision as a new one; omit to list the revisions.")


class SlideAddArgs(BaseModel):
    deck_id: str = DeckId
    after_id: Optional[str] = Field(None, max_length=40, description="Insert after this slide; omit to append.")
    layout: Layout = "bullets"
    title: str = Field("", max_length=200)
    subtitle: Optional[str] = Field(None, max_length=300)
    blocks: Optional[list[Block]] = Field(None, max_length=MAX_BLOCKS)
    notes: str = Field("", max_length=6000)
    image_prompt: Optional[str] = Field(None, max_length=1000, description="Description of the picture for the image studio (slide_image).")
    sources: Optional[list[int]] = Field(None, max_length=50, description="Source ids this slide draws on.")


class SlideDeleteArgs(SlideRefArgs):
    confirm: bool = Field(False, description="Required to delete the slide and its revisions.")


class SlideDraftArgs(BaseModel):
    layout: Layout = "bullets"
    title: str = Field("", max_length=200)
    subtitle: Optional[str] = Field(None, max_length=300)
    blocks: list[Block] = Field(default_factory=list, max_length=MAX_BLOCKS)
    notes: str = Field("", max_length=6000)
    sources: list[int] = Field(default_factory=list, max_length=50)


class SlidesAddArgs(BaseModel):
    deck_id: str = DeckId
    batch_key: str = Field(..., min_length=1, max_length=100,
                           description="Unique batch label; retry the same label and content after an interrupted response.")
    slides: list[SlideDraftArgs] = Field(..., min_length=1, max_length=MAX_SLIDES)


def run_slides_add(svc: Services, a: SlidesAddArgs) -> dict:
    return store.add_slide_batch(svc, a.deck_id, a.batch_key,
                                 [s.model_dump(exclude_none=True) for s in a.slides])


class ReorderArgs(BaseModel):
    deck_id: str = DeckId
    order: list[str] = Field(..., min_length=1, max_length=MAX_SLIDES * 3, description="Every slide id, in the new order.")


class ThemeArgs(BaseModel):
    deck_id: Optional[str] = Field(None, max_length=40)
    theme: Optional[str] = Field(None, max_length=40, description="Theme id to apply; omit to list the themes.")


class ThemeFromTokensArgs(BaseModel):
    tokens_id: Optional[str] = Field(None, max_length=80, description="Id of a design system in the family design-system app; omit to list the ones available.")
    mode: Literal["light", "dark"] = Field("light", description="Which of the design system's two colour modes becomes the theme.")
    deck_id: Optional[str] = Field(None, max_length=40, description="Also apply the new theme to this presentation.")


class ThemeDeleteArgs(BaseModel):
    theme_id: str = Field(..., min_length=1, max_length=80, description="Id of a saved theme (made from a design system or a preset), as deck_theme lists it.")


class ExportArgs(BaseModel):
    deck_id: str = DeckId
    format: ExportFormat
    slide_ids: list[str] | None = Field(None, description="Export these slides in the supplied order; omit to export the entire presentation.")


class TemplateInspectArgs(BaseModel):
    path: str = Field(..., min_length=1, max_length=1000)


class DeckTemplateArgs(DeckIdArgs):
    path: Optional[str] = Field(None, max_length=1000, description='Attach a local PPTX template; omit to read the current attachment.')
    bindings: Optional[dict[str, TemplateBinding]] = None
    clear: bool = False


def run_template_inspect(svc: Services, a: TemplateInspectArgs) -> dict:
    from .templates import read_template, inspect_bytes
    return inspect_bytes(read_template(svc,a.path))


def run_deck_template(svc: Services, a: DeckTemplateArgs) -> dict:
    from .templates import attach_template, read_template
    from pathlib import Path
    if a.clear:
        if a.path or a.bindings:raise CiceroError('Use clear alone to detach a template.')
        store._deck_row(svc,a.deck_id)
        svc.db.execute('UPDATE decks SET template=NULL,updated_ts=? WHERE id=?',(svc.clock(),a.deck_id))
        return store.deck_view(svc,a.deck_id)
    if a.path:
        return attach_template(svc,a.deck_id,read_template(svc,a.path),Path(a.path).name,a.bindings)
    if a.bindings:raise CiceroError('Provide path when changing template bindings.')
    return {'deck_id':a.deck_id,'template':store.deck_view(svc,a.deck_id).get('template')}


class SlideImageArgs(SlideRefArgs):
    prompt: Optional[str] = Field(None, max_length=1000, description="Picture description; defaults to the slide's image_prompt.")


class AssetImportArgs(BaseModel):
    deck_id: str = DeckId
    path: str = Field(..., min_length=1, max_length=1000, description='Existing local PNG, JPEG, WEBP or vitruvius.figure/1 (.vfigure/.json) file to copy into the presentation.')


def run_asset_import(svc: Services, a: AssetImportArgs) -> dict:
    from .assets import import_file
    return import_file(svc, a.deck_id, a.path)


class CraftDiscoverArgs(BaseModel):
    app: Literal["vectorcraft", "designcraft"]


class CraftCallArgs(BaseModel):
    app: Literal["vectorcraft", "designcraft"]
    calls: list[dict[str, Any]] = Field(..., min_length=1, max_length=80,
        description="Ordered native MCP calls: [{kind?: tool|prompt|resource, name, arguments}]. Use names and schemas from craft_discover.")


class PdfHandoutArgs(DeckIdArgs, PdfHandoutBody):
    pass


def _with_path(svc: Services, export: dict) -> dict:
    """The export and where its file is, for whoever takes it on."""
    return {**export, "path": str(store.export_file(svc, export["id"])[0].resolve())}


def run_pdf_handout(svc: Services, args: PdfHandoutArgs) -> dict:
    return _with_path(svc, svc.export(args.deck_id, "pdf", slides_per_page=args.slides_per_page))


class PdfBookletArgs(DeckIdArgs, PdfBookletBody):
    pass


def preview_booklet(svc: Services, args: PdfBookletArgs) -> dict:
    from .pdf_handout import booklet_plan

    slides = store.deck_view(svc, args.deck_id)["slides"]
    if args.slide_ids is not None:
        slides = store.ordered_selection(slides, args.slide_ids)
    if not slides:
        raise CiceroError("The presentation has no slides to export.", code="no_slides")
    plan = booklet_plan(len(slides), args.binding)
    plan["flip"] = args.flip
    plan["slide_ids"] = [s["id"] for s in slides]
    return {"booklet": plan}


def run_pdf_booklet(svc: Services, args: PdfBookletArgs) -> dict:
    return _with_path(svc, svc.export(args.deck_id, "pdf", slide_ids=args.slide_ids, booklet={"binding": args.binding, "flip": args.flip}))


class HandoutArgs(BaseModel):
    deck_id: str = DeckId


class VectorFigureArgs(BaseModel):
    deck_id: str = DeckId
    slide_id: str = Field(..., min_length=1, max_length=40)
    title: str = Field("Vector figure", min_length=1, max_length=100)
    shape: Literal["star", "rectangle", "ellipse", "triangle", "polygon"] = "star"
    fill: str = Field("#d59b32", pattern=r"^#[0-9a-fA-F]{6}$")
    stroke: str = Field("#162f43", pattern=r"^#[0-9a-fA-F]{6}$")
    replace_block_index: Optional[int] = Field(None,ge=0,le=7,description='Replace an existing image block in place instead of adding another figure. Other slide blocks and notes are preserved.')


def run_craft_discover(svc: Services, a: CraftDiscoverArgs) -> dict:
    return craft_apps.discover(svc, a.app)


def run_craft_call(svc: Services, a: CraftCallArgs) -> dict:
    return craft_apps.call(svc, a.app, a.calls)


def run_handout(svc: Services, a: HandoutArgs) -> dict:
    return craft_apps.create_handout(svc, store.deck_view(svc, a.deck_id))


def run_vector_figure(svc: Services, a: VectorFigureArgs) -> dict:
    return craft_apps.create_vector_figure(svc, a.deck_id, a.slide_id, title=a.title, shape=a.shape, fill=a.fill, stroke=a.stroke,replace_block_index=a.replace_block_index)


# ---------------- runners ----------------

def run_status(svc: Services, args: Empty) -> dict:
    return svc.status()


class DeckListArgs(BaseModel):
    query: str = ""
    status: Literal["draft", "outline", "review", "ready"] | None = None
    pinned: bool | None = None


def run_deck_list(svc: Services, args: DeckListArgs) -> dict:
    return store.list_decks(svc, args.query, args.status, args.pinned)


def run_deck_from_markdown(svc: Services, args: MarkdownDeckBody) -> dict:
    from .markdown_import import create

    return create(svc, args.markdown, args.title, args.language)


def run_deck_create(svc: Services, a: DeckCreate) -> dict:
    return store.create_deck(svc, a)


def _compact_slide(s: dict) -> dict:
    bullets = sum(len(b.get("items", [])) for b in s["blocks"] if b.get("type") == "bullets")
    return {"id": s["id"], "position": s["position"], "layout": s["layout"], "title": s["title"], "status": s["status"], "revision": s["revision"],
            "blocks": [b["type"] for b in s["blocks"]], "bullets": bullets, "has_notes": bool(s["notes"].strip()), "sources": s["sources"]}


def run_deck_get(svc: Services, a: DeckGetArgs) -> dict:
    deck = store.deck_view(svc, a.deck_id)
    if a.detail == "summary":
        deck["slides"] = [_compact_slide(s) for s in deck["slides"]]
    return deck


def run_deck_update(svc: Services, a: DeckUpdateArgs) -> dict:
    return store.update_deck(svc, a.deck_id, a.model_dump(exclude={"deck_id"}, exclude_none=True))


def run_deck_delete(svc: Services, a: DeckDeleteArgs) -> dict:
    return store.delete_deck(svc, a.deck_id, a.confirm)


def run_source_add(svc: Services, a: SourceAddArgs) -> dict:
    if a.path and a.text:
        raise CiceroError("Pass either text or path, not both.")
    if a.path:
        return store.add_source_path(svc, a.deck_id, a.path)
    if not a.text.strip():
        raise CiceroError("Pass the source text (text) or a local file (path).")
    return store.add_source_text(svc, a.deck_id, a.title or "Text", a.text, a.kind)


def run_source_list(svc: Services, a: DeckIdArgs) -> dict:
    return store.list_sources(svc, a.deck_id)


def run_source_get(svc: Services, a: SourceGetArgs) -> dict:
    return store.get_source(svc, a.deck_id, a.source_id, offset=a.offset, max_chars=a.max_chars)


def run_source_remove(svc: Services, a: SourceRemoveArgs) -> dict:
    if not a.confirm:
        raise CiceroError("Removing a source needs confirm=true; slides that cite it lose the reference.", code="confirm_required")
    return store.remove_source(svc, a.deck_id, a.source_id)


def run_outline_generate(svc: Services, a: DeckIdArgs) -> dict:
    return gen.generate_outline(svc, a.deck_id)


def run_outline_update(svc: Services, a: OutlineUpdateArgs) -> dict:
    return store.set_outline(svc, a.deck_id, a.items)


def run_slides_generate(svc: Services, a: SlidesGenerateArgs) -> dict:
    return gen.generate_slides(svc, a.deck_id, a.only_missing)


def run_slide_get(svc: Services, a: SlideRefArgs) -> dict:
    return store.get_slide(svc, a.deck_id, a.slide_id)


def run_slide_update(svc: Services, a: SlideUpdateArgs) -> dict:
    return store.patch_slide(svc, a.deck_id, a.slide_id, a.model_dump(exclude={"deck_id", "slide_id"}, exclude_none=True))


def run_slide_regenerate(svc: Services, a: SlideRegenerateArgs) -> dict:
    return gen.regenerate_slide(svc, a.deck_id, a.slide_id, a.feedback)


def run_slide_approve(svc: Services, a: SlideApproveArgs) -> dict:
    return store.set_approval(svc, a.deck_id, a.slide_id, a.approved)


def run_slide_revert(svc: Services, a: SlideRevertArgs) -> dict:
    if a.revision is None:
        items = store.list_revisions(svc, a.deck_id, a.slide_id)["items"]
        return {"items": [{"revision": r["revision"], "created_at": r["created_at"], "reason": r["reason"], "title": r["snapshot"].get("title", ""),
                           "layout": r["snapshot"].get("layout", "")} for r in items]}
    return store.revert_slide(svc, a.deck_id, a.slide_id, a.revision)


def run_slide_add(svc: Services, a: SlideAddArgs) -> dict:
    return store.add_slide(svc, a.deck_id, after_id=a.after_id, layout=a.layout, title=a.title, subtitle=a.subtitle, blocks=a.blocks, notes=a.notes,
                          image_prompt=a.image_prompt, sources=a.sources)


def run_slide_delete(svc: Services, a: SlideDeleteArgs) -> dict:
    if not a.confirm:
        raise CiceroError("Deleting a slide needs confirm=true; its revisions are deleted with it.", code="confirm_required")
    return store.delete_slide(svc, a.deck_id, a.slide_id)


def run_slides_reorder(svc: Services, a: ReorderArgs) -> dict:
    return store.reorder_slides(svc, a.deck_id, a.order)


def run_deck_check(svc: Services, a: DeckIdArgs) -> dict:
    issues = svc.check(a.deck_id)["issues"]
    return {"issues": issues, "warnings": sum(1 for i in issues if i["severity"] == "warning"), "infos": sum(1 for i in issues if i["severity"] == "info")}


def run_deck_theme(svc: Services, a: ThemeArgs) -> dict:
    if a.theme is None:
        current = store.deck_view(svc, a.deck_id)["theme"] if a.deck_id else None
        return {"current": current, "themes": svc.themes()}
    if not a.deck_id:
        raise CiceroError("Pass deck_id to set a theme.")
    store.update_deck(svc, a.deck_id, {"theme": a.theme})  # validates the id, built-in or made from a design system
    return {"current": a.theme, "themes": [{"id": t["id"], "name": t["name"]} for t in svc.themes()]}


def run_theme_from_tokens(svc: Services, a: ThemeFromTokensArgs) -> dict:
    if not a.tokens_id:
        return {"ok": True, "design_systems": [{"id": d["id"], "name": d["name"]} for d in svc.design_systems()],
                "hint": "Call again with tokens_id (and mode light or dark) to turn one into a theme."}
    made = svc.theme_from_tokens(a.tokens_id, a.mode)
    out = {"ok": True, "theme_id": made["theme"]["id"], "theme": {k: made["theme"][k] for k in ("id", "name", "colors", "fonts", "radius")}, "created": made["created"],
           "warnings": made["warnings"], "contrast_issues": made["contrast_issues"]}
    if a.deck_id:
        store.update_deck(svc, a.deck_id, {"theme": made["theme"]["id"]})
        out["applied_to"] = a.deck_id
    return out


def run_theme_delete(svc: Services, a: ThemeDeleteArgs) -> dict:
    return {"ok": True, **svc.theme_delete(a.theme_id)}


def run_deck_export(svc: Services, a: ExportArgs) -> dict:
    export = svc.export(a.deck_id, a.format, slide_ids=a.slide_ids)
    path, _ = store.export_file(svc, export["id"])
    base = svc.base_url()
    return {"export": export, "path": str(path.resolve()), "download_url": f"{base}{export['url']}"}


def run_slide_image(svc: Services, a: SlideImageArgs) -> dict:
    return images_mod.generate_for_slide(svc, a.deck_id, a.slide_id, a.prompt)



class AnimationsArgs(BaseModel):
    deck_id: str = DeckId
    action: Literal["get", "set", "reset", "preview", "list"] = Field("get", description="list: the effects and transitions; preview: what the next .pptx would carry per slide.")
    mode: Optional[str] = Field(None, max_length=60, description="builds | auto | mixed | none | a native effect such as entrance_fly.")
    trigger: Optional[Literal["after-previous", "on-click"]] = None
    duration: Optional[float] = Field(None, ge=0.05, le=10, description="Seconds per element.")
    transition: Optional[str] = Field(None, max_length=60, description="none or a transition such as fade, push, morph.")
    transition_duration: Optional[float] = Field(None, ge=0.05, le=10)
    slides: Optional[dict[str, dict[str, Any]]] = Field(None, description="Per-slide overrides by slide id ({} removes one).")


def run_deck_animations(svc: Services, a: AnimationsArgs) -> dict:
    from . import animations as motion
    if a.action == "list":
        return motion.catalogue()
    if a.action == "get":
        return svc.animations_get(a.deck_id)
    if a.action == "reset":
        return svc.animations_reset(a.deck_id)
    if a.action == "preview":
        return svc.animations_preview(a.deck_id)
    settings = {k: v for k, v in a.model_dump().items() if k not in ("deck_id", "action") and v is not None}
    return svc.animations_set(a.deck_id, settings)



class VisualReviewArgs(BaseModel):
    deck_id: str = DeckId
    fix: bool = Field(False, description="Apply the allowed automatic fix (minimum font size where text overflows) and review again.")


def run_deck_visual_review(svc: Services, a: VisualReviewArgs) -> dict:
    return svc.visual_review(a.deck_id, fix=a.fix)


TOOLS: list[Tool] = [
    Tool("cicero_link_health", "Check the HTTP tool connection. Comprobar la conexión HTTP de herramientas.",
         Empty, _ann(True), lambda svc, args: {"ok": True, "app": APP_ID, "version": __version__}),
    Tool("cicero_status",
         "Health and counts: decks, sources, slides, exports; model and PDF availability. Estado de Cicero.\n"
         "Sinónimos: estado, salud, ¿funciona?, modelo disponible.\nKeywords: status, health, counts.",
         Empty, _ann(True), run_status),
    Tool("deck_list",
         "List presentations by title, status or pin, with approval counts. Listar presentaciones.\n"
         "Sinónimos: presentaciones, diapositivas, mis decks, buscar presentación.\nKeywords: decks, list, presentations.",
         DeckListArgs, _ann(True), run_deck_list),
    Tool("append_family_sections", "Insert editable family sections into an existing deck. Insertar secciones.",
         Envelope[SectionAppend], _ann(False, False, True), append_sections, timeout_s=120),
    Tool("deck_from_sections", "Create editable slides from family sections and cited figures. Recibir secciones.",
         Envelope[Sections], _ann(False, False, True), create_sections, timeout_s=120),
    Tool("deck_style_preview", "Preview the saved first slide in a family design style. Previsualizar estilo.",
         DesignSystemVariantArgs, _ann(True), run_deck_style_preview),
    Tool("deck_style_variant", "Create an editable variant from a family design system. Crear variante de estilo.",
         DesignSystemVariantArgs, _ann(False), run_deck_style_variant),
    Tool("apply_style_revision", "Create a deck variant from a family style revision. Aplicar una revisión de estilo.",
         Envelope[StyleRevision], _ann(False, False, True), apply_style),
    Tool("deck_family_ref", "Read the stable address and revision of a presentation. Consultar referencia.",
         DeckIdArgs, _ann(True), run_deck_family_ref),
    Tool("deck_family_send", "Send material to a family archive, campaign or production. Enviar una presentación.",
         SendDeckArgs, _ann(False, False, True), run_deck_family_send, timeout_s=600),
    Tool("deck_family_sends", "List a presentation's family sends and receipts. Consultar envíos.",
         DeckIdArgs, _ann(True), run_deck_family_sends),
    Tool("deck_family_send_repeat", "Send the current presentation or selection to a previous destination. Repetir destino.",
         RepeatDeckSendArgs, _ann(False, False, True), run_deck_family_repeat, timeout_s=600),
    Tool("deck_family_send_retry", "Resume a saved family send. Reanudar un envío.",
         RetryDeckSendArgs, _ann(False, False, True), run_deck_family_retry, timeout_s=600),
    Tool("insert_family_figure", "Add an Atlas image or editable chart to a saved slide. Añadir figura.",
         FigureAddition, _ann(False, False, True), insert_figure, timeout_s=120),
    Tool("replace_family_figure", "Replace a saved figure or chart with an exact revision. Renovar una figura.",
         FigureReplacement, _ann(False, False, True), apply_figure, timeout_s=120),
    Tool("family_archive_dossiers", "Find archive dossiers by title. Buscar expedientes.",
         ArchiveDossierSearchArgs, _ann(True), run_family_archive_dossiers),
    Tool("family_archive_dossier_ref", "Read the current archive dossier reference. Consultar referencia del expediente.",
         ArchiveDossierRefArgs, _ann(True), run_family_archive_dossier_ref),
    Tool("deck_prepare_archive_dossier", "Prepare a dossier for a presentation delivery. Crear un expediente para el envío.",
         PrepareArchiveDossierArgs, _ann(False, False, False), run_deck_prepare_archive_dossier, timeout_s=90),
    Tool("slide_family_send", "Send one saved slide to a family app. Enviar una diapositiva.",
         SlideFamilySendArgs, _ann(False, False, True), run_slide_family_send, timeout_s=600),
    Tool("deck_pending_family_sends", "List pending and recoverable deliveries. Consultar envíos pendientes.",
         DeckIdArgs, _ann(True), run_deck_pending_family_sends),
    Tool("slide_family_sends", "List family deliveries that included this slide. Consultar envíos de la diapositiva.",
         SlideRefArgs, _ann(True), run_slide_family_sends),
    Tool("deck_evidence", "List missing citations, visual provenance and title conflicts. Consultar procedencia y tendencias.",
         DeckIdArgs, _ann(True), run_deck_evidence),
    Tool("slide_evidence", "Read numeric matches, visual references and title trends. Consultar cifras, procedencia y tendencia.\n"
         "title_trend includes linked snapshot rows (1-based), direction and a suggested correction.",
         SlideRefArgs, _ann(True), run_slide_evidence),
    Tool("slide_cite_family_passage", "Add and cite a family passage on a slide. Citar un pasaje.",
         CiteFamilyPassageArgs, _ann(False, False, True), run_slide_cite_family_passage),
    Tool("deck_figure_revisions", "Compare saved figure revisions with current Atlas files. Consultar vigencia de figuras.",
         DeckIdArgs, _ann(True), run_deck_figure_revisions, timeout_s=120),
    Tool("slide_family_figures", "Read the exact family figure revisions of a slide. Consultar figuras.",
         SlideRefArgs, _ann(True), run_slide_family_figures),
    Tool("family_atlas_catalogue", "Search files across Atlas projects. Buscar archivos en Atlas.",
         AtlasCatalogueFilesArgs, _ann(True), run_family_atlas_catalogue),
    Tool("family_atlas_files", "Find registered files in one Atlas project. Buscar archivos del proyecto.",
         AtlasProjectFilesArgs, _ann(True), run_family_atlas_files),
    Tool("family_atlas_revisions", "List observed revisions of a registered Atlas file. Ver revisiones del archivo.",
         AtlasRevisionHistoryArgs, _ann(True), run_family_atlas_revisions),
    Tool("slide_family_chart_compare", "Compare a saved chart with a revision of its Atlas data. Comparar gráfico.",
         ChartComparisonArgs, _ann(True), run_slide_family_chart_compare),
    Tool("slide_family_chart_export", "Export filtered chart changes as CSV. Exportar las diferencias del gráfico.",
         ChartExportArgs, _ann(True), run_slide_family_chart_export),
    Tool("slide_family_chart_review", "Add editable slides from filtered chart changes. Añadir diapositivas de revisión.",
         ChartExportArgs, _ann(False, True, False), run_slide_family_chart_review),
    Tool("slide_family_chart_review_origin", "Find the comparison behind a review slide. Abrir la comparación de origen.",
         SlideRefArgs, _ann(True), run_slide_family_chart_review_origin),
    Tool("slide_family_chart_archive", "Send filtered chart changes to a dossier. Enviar cambios al expediente.",
         ChartArchiveArgs, _ann(False, True, True), run_slide_family_chart_archive, timeout_s=120),
    Tool("family_atlas_chart_preview", "Read a sample of editable chart data from a specific Atlas file revision. Vista previa de datos.",
         AtlasFileAddress, _ann(True), run_family_atlas_chart_preview),
    Tool("reuse_family_section", "Add a section from a receipt to another deck. Reutilizar sección recibida.",
         ReceivedSectionArgs, _ann(False, True, True), run_reuse_family_section, timeout_s=120),
    Tool("family_deliveries", "List confirmed family arrivals with their origins and direct links. Ver entregas recibidas.",
         DeliveryListArgs, _ann(True), run_family_deliveries),
    Tool("family_delivery_get", "Recover a family delivery receipt by request ID. Consultar recibo.",
         DeliveryLookupArgs, _ann(True), run_family_delivery_get),
    Tool("deck_from_markdown", "Create editable slides from pasted Markdown. Crear una presentación desde Markdown.",
         MarkdownDeckBody, _ann(False, False, False), run_deck_from_markdown),
    Tool("deck_create",
         "Create a presentation: title, brief, audience, tone, language (es/en), slide count, theme. Crear presentación.\n"
         "Sinónimos: nueva presentación, encargo, charla, guion, pase de diapositivas.\nKeywords: new deck, brief, audience, slides.",
         DeckCreate, _ann(False, False, False), run_deck_create),
    Tool("deck_duplicate", "Duplicate all or selected slides into a new deck. Duplicar una selección de diapositivas.",
         DeckDuplicateArgs, _ann(False, False, False), run_deck_duplicate),
    Tool("slides_move", "Move a group of slides within a presentation. Mover varias diapositivas.",
         SlideMoveArgs, _ann(False, False, True), run_slide_move),
    Tool("slides_copy_to_deck", "Copy selected slides into an existing presentation. Copiar diapositivas.",
         SlideCopyArgs, _ann(False, False, False), run_slide_copy),
    Tool("slide_search", "Find saved slides by title, content or notes. Buscar en diapositivas.",
         SlideSearchArgs, _ann(True), run_slide_search),
    Tool("deck_quick_preview", "Find a slide to preview and open directly in the editor. Vista previa rápida.",
         DeckQuickPreviewArgs, _ann(True), run_deck_quick_preview),
    Tool("deck_family_candidates", "Find family records that can be linked to the presentation. Buscar elementos para relacionar.",
         DeckFamilyCandidateArgs, _ann(True), run_deck_family_candidates),
    Tool("deck_family_links", "List records linked to a presentation across the family. Ver relaciones de familia.",
         DeckIdArgs, _ann(True), run_deck_family_links),
    Tool("deck_family_link_add", "Link a presentation to another record. Relacionar una presentación.",
         DeckFamilyLinkArgs, _ann(False, False, True), run_deck_family_link_add),
    Tool("deck_family_link_remove", "Remove a presentation's manual family link. Quitar una relación manual.",
         DeckFamilyLinkArgs, _ann(False, True, True), run_deck_family_link_remove),
    Tool("deck_publish_memory", "Publish the shareable card of a presentation to central memory. Publicar una ficha en la memoria central.",
         DeckIdArgs, _ann(False, False, True), run_family_publish),
    Tool("deck_archive_script", "Send the timed speaker script to the family archive. Archivar el guion.",
         RehearsalArgs, _ann(False, False, False), run_rehearsal_archive),
    Tool("deck_archive_text", "Archive visible slide text or a selection. Archivar el texto de las diapositivas.",
         ArchiveTextArgs, _ann(False, False, True), run_family_archive),
    Tool("deck_from_family_address", "Start a presentation from a family address. Crear desde una dirección.",
         FamilyDeckAddress, _ann(False, False, False), run_create_from_family_address),
    Tool("append_family_passages", "Append editable slides from selected family passages. Añadir pasajes a una presentación.",
         AppendFamilyPassageArgs, _ann(False, False, True), run_append_family_passages),
    Tool("deck_from_family_passages", "Start a presentation from selected family passages. Crear desde varios pasajes.",
         FamilyDeckPassages, _ann(False, False, False), run_create_from_family_passages),
    Tool("deck_from_family_passage", "Prepare a deck with its first family source. Crear una presentación con su primera fuente.",
         FamilyDeck, _ann(False, False, False), run_create_family_deck),
    Tool("deck_get",
         "One presentation with sources, outline and slides (summary or full). Ver presentación.\n"
         "Sinónimos: abrir presentación, estado, qué diapositivas hay, esquema.\nKeywords: deck, outline, slides, status.",
         DeckGetArgs, _ann(True), run_deck_get),
    Tool("deck_update",
         "Edit a presentation's details, theme or library pin. Editar presentación.\n"
         "Sinónimos: cambiar encargo, público, tono, idioma, número de diapositivas.\nKeywords: update deck, brief, tone.",
         DeckUpdateArgs, _ann(False, False, True), run_deck_update),
    Tool("deck_delete",
         "Delete a presentation with everything in it (needs confirm=true). Borrar presentación.\n"
         "Only when the user asks. Sinónimos: eliminar, quitar presentación.\nKeywords: delete deck, remove.",
         DeckDeleteArgs, _ann(False, True, True), run_deck_delete),
    Tool("source_add",
         "Add a source to a presentation: pasted text or a local txt/md/pdf/docx/pptx file. Añadir fuente.\n"
         "Figures on slides must come from sources. Sinónimos: documento, material, pegar texto, adjuntar.\nKeywords: source, document, text, file.",
         SourceAddArgs, _ann(False, False, False), run_source_add),
    Tool("source_search_family", "Search central memory for citeable passages. Buscar fuentes en la familia.",
         FamilySearchArgs, _ann(True), run_family_search),
    Tool("source_add_family_passage", "Attach a selected family passage as a source. Añadir un pasaje de la familia.",
         FamilyPassageArgs, _ann(False, False, True), run_family_passage),
    Tool("source_add_family", "Attach citeable material from a family address. Incorporar una fuente de la familia.",
         FamilySourceArgs, _ann(False, False, True), run_family_source),
    Tool("source_list",
         "List the sources of a presentation (id, title, kind, size). Listar fuentes.\n"
         "Sinónimos: fuentes, documentos, material.\nKeywords: sources, list.",
         DeckIdArgs, _ann(True), run_source_list),
    Tool("source_get",
         "Read the text of one source, paged. Leer una fuente.\n"
         "Sinónimos: ver fuente, texto del documento, comprobar una cifra.\nKeywords: source text, read.",
         SourceGetArgs, _ann(True), run_source_get),
    Tool("source_remove",
         "Remove a source (needs confirm=true); slides that cite it lose the reference. Quitar fuente.\n"
         "Sinónimos: borrar fuente, eliminar documento.\nKeywords: remove source, delete.",
         SourceRemoveArgs, _ann(False, True, True), run_source_remove),
    Tool("outline_generate",
         "Generate the outline from the brief and sources; replaces the current one. Generar guion.\n"
         "Uses the local model, or fixed rules without one (generator=fallback). Sinónimos: esquema, índice, estructura, guion.\nKeywords: outline, structure.",
         DeckIdArgs, _ann(False, True, False), run_outline_generate),
    Tool("outline_update",
         "Replace the outline with your own items {title, purpose, points, layout_hint}. Editar guion.\n"
         "Sinónimos: reordenar guion, cambiar puntos, escribir el esquema.\nKeywords: outline, edit, items.",
         OutlineUpdateArgs, _ann(False, True, True), run_outline_update),
    Tool("slides_generate",
         "Generate one slide per outline item; approved slides are kept, drafts are rewritten. Generar diapositivas.\n"
         "Charts only from source numbers. Sinónimos: crear diapositivas, redactar slides, montar.\nKeywords: generate slides.",
         SlidesGenerateArgs, _ann(False, True, False), run_slides_generate),
    Tool("slide_get",
         "One slide in full: layout, title, blocks, notes, status, revision, sources. Ver diapositiva.\n"
         "Sinónimos: leer slide, contenido de la diapositiva.\nKeywords: slide, blocks, notes.",
         SlideRefArgs, _ann(True), run_slide_get),
    Tool("slide_update",
         "Edit a slide; makes a new revision and returns it to draft. Editar diapositiva.\n"
         "Blocks: bullets, text, quote, columns, chart, image. Sinónimos: cambiar texto, corregir, añadir notas.\nKeywords: edit slide, blocks.",
         SlideUpdateArgs, _ann(False, False, True), run_slide_update),
    Tool("slide_set_image",
         "Add or replace one imported image or its caption, preserving text, notes, charts and other images.\n"
         "Use asset_import first, then pass its asset_id. image_index counts only images (default first); use the image count to append.\n"
         "Omit caption to preserve it; null clears it. Identical retries make no new revision. Layout remains unchanged.\n"
         "Keywords: insert figure, correct caption, preserve blocks. Añadir figura sin reescribir la diapositiva.",
         SlideSetImageArgs, _ann(False, False, True), run_slide_set_image),
    Tool("slide_regenerate",
         "Rewrite one slide with the model from the person's feedback; needs a model. Regenerar diapositiva.\n"
         "Sinónimos: rehacer, reescribir con indicaciones, mejorar esta slide.\nKeywords: regenerate, feedback, rewrite.",
         SlideRegenerateArgs, _ann(False, False, False), run_slide_regenerate),
    Tool("slides_approve", "Approve selected slides or return them to draft. Cambiar el estado de varias diapositivas.",
         SlidesApproveArgs, _ann(False, False, True), run_slides_approve),
    Tool("slide_approve",
         "Approve a slide the person accepted (approved=false removes it). Aprobar diapositiva.\n"
         "The deck is ready when all slides are approved. Sinónimos: dar por buena, validar, revisar.\nKeywords: approve, review.",
         SlideApproveArgs, _ann(False, False, True), run_slide_approve),
    Tool("slide_revision_compare", "Compare a saved slide revision with the current slide. Comparar revisiones.",
         SlideCompareArgs, _ann(True), run_slide_compare, capped=False),
    Tool("slide_revert",
         "List a slide's revisions, or restore one as a new revision. Revisiones y deshacer.\n"
         "Sinónimos: versiones, volver atrás, deshacer cambios, historial.\nKeywords: revisions, revert, undo, history.",
         SlideRevertArgs, _ann(False, False, False), run_slide_revert),
    Tool("slides_add", "Append draft slides in one atomic batch, including notes, charts and sources.\n"
         "The same batch_key and content returns original IDs; changed content needs a new key. No approval is applied.\n"
         "Keywords: batch slides, bulk draft, add several slides. Añadir varias diapositivas con notas.",
         SlidesAddArgs, _ann(False, False, True), run_slides_add),
    Tool("slide_edit_text", "Edit one title, subtitle, note or bullet item, preserving every other field and chart.\n"
         "For a bullet, give block_index and item_index (zero-based). Every edit creates a draft revision.\n"
         "Keywords: edit one bullet, change notes, preserve chart. Editar texto sin reescribir otros bloques.",
         SlideEditTextArgs, _ann(False, False, False), run_slide_edit_text),
    Tool("slide_add",
         "Add a slide (blank or with content) after a given slide or at the end. Añadir diapositiva.\n"
         "Sinónimos: nueva slide, insertar diapositiva.\nKeywords: add slide, insert.",
         SlideAddArgs, _ann(False, False, False), run_slide_add),
    Tool("slide_embed",
         "Show a thing of another app in a slide, whole or in part. Incrustar una cosa de otra app.\n"
         "A table becomes a table of the slide, a table with show=bars|line|area|pie a chart, a model a picture from its angle, a passage a quote. It keeps where it comes from: with "
         "mode=live a changed original arrives as a proposal.\nSinónimos: insertar tabla de Nightingale, poner la pieza, cita viva.\nKeywords: embed, transclude, live table, linked chart.",
         embeds.EmbedArgs, _ann(False, False, False), embeds.add),
    Tool("slide_delete",
         "Delete a slide and its revisions (needs confirm=true). Borrar diapositiva.\n"
         "Only when the user asks. Sinónimos: quitar slide, eliminar diapositiva.\nKeywords: delete slide, remove.",
         SlideDeleteArgs, _ann(False, True, True), run_slide_delete),
    Tool("slides_reorder",
         "Reorder the slides: pass every slide id in the new order. Reordenar diapositivas.\n"
         "Sinónimos: mover, cambiar el orden, subir, bajar.\nKeywords: reorder, move, order.",
         ReorderArgs, _ann(False, False, True), run_slides_reorder),
    Tool("deck_rehearsal_notes", "Save speaker notes for several slides in one operation. Guardar el guion del orador.",
         RehearsalNotesArgs, _ann(False, False, True), run_rehearsal_notes),
    Tool("deck_rehearsal", "Plan a timed rehearsal from speaker notes; separate the main talk from support slides.\n"
         "Returns a target schedule, a speech estimate and portable text with saved notes (language: es/en). Does not measure actual speech or change the deck.\n"
         "Keywords: rehearsal, timed talk, speaker schedule. Ensayo, guion cronometrado, diapositivas de apoyo.",
         RehearsalArgs, _ann(True, False, True), run_deck_rehearsal),
    Tool("deck_check",
         "Review the deck: overflow, numbers absent from sources, missing notes, unapproved. Revisar.\n"
         "Sinónimos: comprobar, validar, errores, qué falta, cifras sin fuente.\nKeywords: check, review, issues, overflow.",
         DeckIdArgs, _ann(True), run_deck_check),
    Tool("deck_theme",
         "List the themes, or set the theme of a presentation. Tema visual.\n"
         "Sinónimos: colores, tipografía, estilo, tema claro u oscuro.\nKeywords: theme, colours, fonts, style.",
         ThemeArgs, _ann(False, False, True), run_deck_theme),
    Tool("theme_from_tokens",
         "Make a theme from a design system (colours, fonts, radius); no tokens_id lists them. Tema desde diseño.\n"
         "Colours are adjusted to read (contrast 4.5:1); a font that is not a Windows font is replaced. Sinónimos: usar mi marca, identidad visual, paleta corporativa, design system, tokens.\n"
         "Keywords: theme, design system, tokens, brand, palette, vitruvius.",
         ThemeFromTokensArgs, _ann(False, False, True, True), run_theme_from_tokens),
    Tool("theme_delete",
         "Delete a saved theme (one made from a design system or a preset). Borrar tema.\n"
         "Built-in themes cannot be deleted. Presentations that used it move to the built-in theme of the same kind (claro, or oscuro "
         "for a dark page) and keep exporting; finished export files are kept.\n"
         "Sinónimos: eliminar tema, quitar tema, borrar paleta, limpiar temas.\nKeywords: theme, delete, remove, custom theme.",
         ThemeDeleteArgs, _ann(False, True, True), run_theme_delete),
    Tool("template_inspect", "Inspect a PPTX template: dimensions, layouts, source slides and editable shape IDs.\n"
         "Use these IDs to map title, subtitle and content slots for any presentation. Inspeccionar una plantilla.",
         TemplateInspectArgs, _ann(True, False, True), run_template_inspect),
    Tool("deck_template", "Attach, inspect or clear a reusable PPTX template snapshot for a presentation.\n"
         "Optional bindings map layouts to source_slide, title_shape, subtitle_shape, content_frame, keep_text_shapes and remove_shapes. IDs come from template_inspect. PPTX retains editable masters and branding. Web uses native furniture plus live content; PDF is static.",
         DeckTemplateArgs, _ann(False, False, True), run_deck_template),
    Tool("deck_export",
         "Export to pptx (editable, native charts), pdf, html or md; returns the file path and download URL. Exportar.\n"
         "PDF uses the local office engine for template decks, or Chromium otherwise. Sinónimos: descargar, guardar, generar archivo, pptx, PDF.\nKeywords: export, pptx, pdf, html, markdown.",
         ExportArgs, _ann(False, False, False), run_deck_export),
    Tool("deck_animations",
         "Native animations and transitions of the exported .pptx: get, set, reset, preview, list. Animaciones.\n"
         "mode builds (click stages only), auto (cover zoom, title fade, chart/table wipe, picture zoom, cards fly), mixed, none or any of 203\n"
         "native effects; transition none or any of 48 (fade, push, morph...). Per-slide overrides. Sinónimos: animar, transiciones, efectos.",
         AnimationsArgs, _ann(False, False, True), run_deck_animations),
    Tool("deck_visual_review",
         "Render every slide in the browser and check hard rules before exporting; PNG per slide. Revisión visual.\n"
         "Rules: off the slide, text overflow, overlap, contrast, broken image, missing title/chart/picture; fix=true sets the minimum\n"
         "font size where text overflows and reviews again. Sinónimos: revisar diseño, comprobar antes de exportar, capturas.",
         VisualReviewArgs, _ann(False, False, False), run_deck_visual_review),
    Tool("asset_import", "Import an existing local figure or photo; returns an asset_id usable in image blocks.\n"
         "Figure files retain their immutable source revision. Reuse requires matching pixels AND source. Importar figura o imagen local.",
         AssetImportArgs, _ann(False, False, True, False), run_asset_import),
    Tool("craft_discover", "Discover full VectorCraft or DesignCraft MCP tool, prompt, and resource schemas.",
         CraftDiscoverArgs, _ann(True, False, True), run_craft_discover, capped=False),
    Tool("craft_call", "Dispatch native VectorCraft or DesignCraft MCP tools, prompts, and resource reads.",
         CraftCallArgs, _ann(False, False, False), run_craft_call, capped=False),
    Tool("deck_export_handout", "Export an A4 PDF with two or four slides per page. Exportar PDF para imprimir.",
         PdfHandoutArgs, _ann(False, False, False), run_pdf_handout, timeout_s=120),
    Tool("deck_booklet_preview", "Preview sheet pairs before printing without saving a PDF. Vista previa del cuadernillo.",
         PdfBookletArgs, _ann(True), preview_booklet),
    Tool("deck_export_booklet", "Export a double-sided booklet PDF. Cuadernillo plegable para imprimir a doble cara.\n"
         "Imposes the slides (or a reordered selection) two per side on A4 landscape sheets, pads with blank pages to a multiple of four, "
         "and returns `booklet`: for each sheet which page goes on the left and right of the front and back. Text stays selectable.",
         PdfBookletArgs, _ann(False, False, False), run_pdf_booklet, timeout_s=120),
    Tool("deck_handout_designcraft", "Create an editable DesignCraft handout from the deck and render PNG previews.",
         HandoutArgs, _ann(False, False, True), run_handout),
    Tool("vector_figure_create", "Create a VectorCraft figure and place its editable SVG on a slide.\nPPTX contains SVG and PNG compatibility content.",
         VectorFigureArgs, _ann(False, False, True), run_vector_figure),
    Tool("slide_image",
         "Generate a picture for a slide with the family image studio (optional). Generar imagen.\n"
         "Fails with image_studio_unavailable when no studio runs. Sinónimos: ilustración, foto, imagen para la slide.\nKeywords: image, picture, studio.",
         SlideImageArgs, _ann(False, False, False, True), run_slide_image),
]

# the MCP bridge waits this long for a tool (seconds): a local model writing a whole deck, a PDF render or a picture
# takes far longer than the bridge's default
_WAIT_S = {"outline_generate": 300.0, "slides_generate": 900.0, "slide_regenerate": 300.0, "deck_export": 240.0, "slide_image": 660.0}
from . import datasets, figures
from . import presentation
from . import navigation
TOOLS.extend([
    Tool('figure_get', 'Read the retained source and revision of an imported figure. Leer fuente de figura.\nNo origin server is contacted.', figures.GetArgs, _ann(True), figures.get, capped=False),
    Tool('deck_navigation','Inspect, set or clear interactive object links. Stable slide IDs survive reorder.\nTargets: slide, URL, next, previous, return. Live branch/return restores the origin stage.',navigation.NavigationArgs,_ann(False,False,True),navigation.run,capped=False),
    Tool('deck_live_start','Start or reuse a local session with separate audience and presenter URLs.\nTimer starts paused; restart=true adopts slide edits and resets state. Abrir consola de defensa.',presentation.StartArgs,_ann(False,False,True),presentation.start),
    Tool('deck_live_state','Read audience-safe navigation, stages, blackout and timer state. No speaker notes. Estado de la presentacion.',presentation.StateArgs,_ann(True),presentation.state),
    Tool('deck_live_control','Advance or reverse stages, jump slides, blackout and control the timer.\nexpected_version detects concurrent controls. Live controls do not change deck content. Controlar presentacion.',presentation.ControlArgs,_ann(False,False,False),presentation.control),
    Tool('dataset_import','Import CSV, TSV or XLSX as an immutable, deduplicated source.\nSelect number_format es/en when separators are ambiguous. Importar datos tabulares.',datasets.ImportArgs,_ann(False,False,True),datasets.import_data),
    Tool('dataset_get','Inspect dataset columns, numeric profiles, warnings and paginated rows. Inspeccionar datos.',datasets.GetArgs,_ann(True),datasets.inspect),
    Tool('dataset_transform','Filter, group, aggregate and sort into a new immutable dataset with parent provenance.\nDoes not change its source. Transformar datos.',datasets.TransformArgs,_ann(False,False,True),datasets.transform),
    Tool('dataset_visual','Map dataset columns to a typed chart or table block.\nReturns complete values and source_ids for slide_visual_update; numeric arrays are never result-capped. No slide is changed. Crear visual desde datos.',datasets.VisualArgs,_ann(True),datasets.visual,capped=False),
    Tool('visual_catalog','Discover visual schemas and export capabilities. Catálogo de capacidades visuales.',agent_visuals.CatalogArgs,_ann(True),agent_visuals.catalog),
    Tool('slide_visual_update','Edit one visual block, preserving other content and notes. Editar un bloque visual.',agent_visuals.VisualUpdateArgs,_ann(False,False,True),agent_visuals.update),
    Tool('slide_variants','Compare content-preserving composition alternatives. Alternativas de composición.',agent_visuals.SceneArgs,_ann(True),agent_visuals.variants),
    Tool('deck_scene','Inspect object geometry, typography and motion stages. Inspeccionar objetos.',agent_visuals.SceneArgs,_ann(True),agent_visuals.scene),
    Tool('deck_present','Get the local interactive presentation URL. Presentar con animaciones.',agent_visuals.SceneArgs,_ann(True),agent_visuals.present),
])
_WAIT_S.update({'deck_scene':120.0,'slide_variants':60.0})
agent_undo.HOOKS['slide_visual_update']=agent_undo.HOOKS['slide_update']
agent_undo.DRAFT_SAFE=agent_undo.DRAFT_SAFE|{'slide_visual_update'}
for _name in ('dataset_import','dataset_transform'):
    agent_undo.HOOKS[_name]={'track':datasets.track,'undo':datasets.undo}
agent_undo.DRAFT_SAFE=agent_undo.DRAFT_SAFE|{'dataset_import','dataset_transform'}
TOOLS = [dataclasses.replace(t, timeout_s=_WAIT_S[t.name]) if t.name in _WAIT_S else t for t in TOOLS]



def _track_with_ctx(fn):
    """``track(args, result, ctx=)`` is what the router calls; the hooks in agent_undo take the services first."""
    def track(args, result, ctx=None):
        return fn(ctx, args, result)
    return track


def _accountable(tool: Tool) -> Tool:
    """Attach the capture / track / undo hooks and the draft-safe flag (see agent_undo.py)."""
    hooks = agent_undo.HOOKS.get(tool.name, {})
    changes: dict[str, Any] = {}
    if "capture" in hooks:
        changes["capture"] = hooks["capture"]
    if "track" in hooks:
        changes["track"] = _track_with_ctx(hooks["track"])
    if "undo" in hooks:
        changes["undo"] = hooks["undo"]
    if tool.name in agent_undo.DRAFT_SAFE:
        changes["annotations"] = {**tool.annotations, "draftSafeHint": True}
    return dataclasses.replace(tool, **changes) if changes else tool


TOOLS = [_accountable(t) for t in TOOLS]

from .agent_workbench import TOOLS as workbench_tools
TOOLS.extend(workbench_tools)
from . import visual_lab,advanced,connectors,autodesign,scene3d,benchmark
agent_undo.HOOKS['deck_visual_lab']={'capture':visual_lab.capture,'track':visual_lab.track,'undo':agent_undo.undo_slide}
agent_undo.HOOKS['deck_design']={'capture':autodesign.capture,'track':autodesign.track,'undo':autodesign.undo}
AGENT_INSTRUCTIONS += """\nAutonomous authoring: deck_design run uses the configured global model to propose compositions, renders real PNGs and corrects against measurements. critic=external pauses for your native image review; feedback must match run, variant, source revision and PNG hash. Use step to resume. Structured metrics are NOT a visual aesthetic judgement. Keep a direct, independently authored harness baseline for end-to-end evaluations.\n"""
AGENT_INSTRUCTIONS += """\nVisual design loop: deck_visual_lab variants -> render(include_image=true) -> compare -> candidate to correct frames/type size -> render -> apply.
Inspect the native PNG image before choosing. Preserve evidence, notes and citations. benchmark requires an independently authored baseline_id;
report errors, legibility, visual preference and ties separately. 3D scenes use editable Three primitives or fully packaged glTF models and camera paths; poll tools create live local audience votes.
Animated chart series/points/update and states run in HTML; native files preserve static evidence. Local database and file snapshots use the scheduled dataset worker.
"""
TOOLS.extend([
    Tool('deck_benchmark','Evaluate complete Cicero versus independent direct-harness PPTX workflows on multiple briefs.\nImport immutable baselines, render both with the same native engine and slide size, create blind native-image pairs and score a fixed rubric. Check actual values, units, labels, citations and order. Summary includes every failure, tie and regression; no universal superiority claim.',benchmark.BenchmarkArgs,_ann(False,False,False),benchmark.run,capped=False,timeout_s=1800),
    Tool('scene_model_import','Import a local GLB, glTF or ZIP model with all buffers, images, textures, materials and animation clips.\nResources are embedded into an immutable offline glTF asset. Use the asset_id in scene3d objects with shape=model. resource_root resolves local relative dependencies; entry selects a ZIP scene.',scene3d.ImportArgs,_ann(False,False,True),scene3d.run,capped=False,timeout_s=120),
    _accountable(Tool('deck_design','Run, resume, inspect, cancel or apply a model-driven create/render/correct loop.\ncritic=structured uses real measurements; vision uses a configured visual model; external returns image-bound feedback requests for the calling LLM. Every candidate preserves evidence, notes and citations. include_image returns a native MCP image.',autodesign.DesignArgs,_ann(False,False,False),autodesign.run,capped=False,timeout_s=1800)),
    _accountable(Tool('deck_visual_lab','Generate content-preserving layouts, render real PNG evidence, compare, critique and apply variants.\ninclude_image returns a native MCP image. benchmark uses baseline_id; scores measure constraints, not universal aesthetic superiority.',visual_lab.LabArgs,_ann(False,False,False),visual_lab.run,capped=False,timeout_s=600)),
    Tool('deck_poll','Create audience polls, vote, inspect counts, open/close, reset or obtain a poll block.\nVotes persist; a participant may replace their choice. Web is interactive; exported files use snapshots.',advanced.PollArgs,_ann(False,False,False),advanced.poll,capped=False),
    Tool('slide_collaborate','Join or merge a persistent Yjs collaborative slide document and publish presence.\nText updates converge; patches use title/subtitle/notes/blocks. No private account is required.',advanced.CollaborationArgs,_ann(False,False,False),advanced.collaboration,capped=False),
    Tool('dataset_connect','Connect a cloud spreadsheet, SQL query or Nightingale chart/table to the scheduled data worker.\nPublic sheets or configured credentials; SQLAlchemy databases use read queries; kind=nightingale accepts a family uri, chart_id or dataset through the Hub with its provenance (dataset, version, fingerprint). Returns link_id for dataset_bind. Conectar datos de Nightingale.',connectors.ConnectorArgs,_ann(False,False,False),connectors.create,capped=False,timeout_s=120),
])



class DesignAuditArgs(BaseModel):
    deck_id: str = DeckId
    action: Literal["run", "latest"] = Field("run", description="run: audit now (takes 5-60 s); latest: the last audit, with stale=true when slides or theme changed since.")
    prepare: bool = Field(False, description="When Vitruvius's Hoard is down or its design module is off: start it through the Hub, switch the module on and retry.")
    slide_id: Optional[str] = Field(None, max_length=40, description="Only the issues of this slide.")
    lang: Optional[Literal["es", "en"]] = Field(None, description="Language of titles, messages and fixes: es (Spanish, Spain; default) or en. latest re-reads a kept audit in that language.")


def run_deck_design_audit(svc: Services, a: DesignAuditArgs) -> dict:
    audit = svc.design_audit(a.deck_id, prepare=a.prepare, lang=a.lang) if a.action == "run" else svc.design_audit_latest(a.deck_id, a.lang or "es")
    if audit is None:
        return {"audit": None, "hint": "No audit yet: call with action=run."}
    issues = audit["issues"] if not a.slide_id else [i for i in audit["issues"] if i.get("slide_id") == a.slide_id]
    keep = ("slop_score", "mode", "signs", "summary", "counts", "per_slide", "by_pass", "studio_url", "render_id", "stale", "credit", "prepared", "lang")
    return {**{k: audit[k] for k in keep if k in audit},
            "issues": [{k: i.get(k) for k in ("scope", "slide_id", "slide_number", "severity", "rule", "title", "message", "fix", "pass", "slop")} for i in issues]}


class ThemeFromPresetArgs(BaseModel):
    deck_id: Optional[str] = Field(None, max_length=40, description="Apply the theme to this deck; with pick=true its brief chooses the presets.")
    preset: Optional[str] = Field(None, max_length=80, description="A preset name; omit to list presets (query/source) or pick three (pick=true).")
    mode: Literal["light", "dark"] = "light"
    pick: bool = Field(False, description="Three presets for the deck brief (or brief), one recommended.")
    brief: Optional[str] = Field(None, max_length=2000)
    query: Optional[str] = Field(None, max_length=120, description="Filter the list by name, genre, keyword or character.")
    source: Optional[Literal["vitruvius", "hallmark", "hoard"]] = None
    limit: int = Field(40, ge=1, le=200)


def run_deck_theme_from_preset(svc: Services, a: ThemeFromPresetArgs) -> dict:
    compact = lambda p: {k: p.get(k) for k in ("name", "title", "genre", "character", "fonts", "radius", "swatches", "why") if p.get(k) is not None}  # noqa: E731
    if not a.preset:
        if a.pick or a.brief:
            from .api.themes import deck_brief
            brief = a.brief or (deck_brief(svc, a.deck_id) if a.deck_id else "")
            picked = svc.pick_presets(brief)
            return {"brief": picked["brief"], "recommended": picked["recommended"], "presets": [compact(p) for p in picked["items"]],
                    "ranked_by": picked["ranked_by"], "hint": "Call again with preset=<name> (and deck_id) to make and apply the theme."}
        listed = svc.design_presets(query=a.query, source=a.source, limit=a.limit)
        return {"total": listed["total"], "count": listed["count"], "presets": [compact(p) for p in listed["items"]],
                "hint": "Call again with preset=<name> (and deck_id, mode) to make and apply the theme."}
    made = svc.theme_from_preset(a.preset, a.mode)
    out = {"ok": True, "theme_id": made["theme"]["id"], "theme": {k: made["theme"][k] for k in ("id", "name", "colors", "fonts", "radius")},
           "created": made["created"], "warnings": made["warnings"], "contrast_issues": made["contrast_issues"]}
    if a.deck_id:
        store.update_deck(svc, a.deck_id, {"theme": made["theme"]["id"]})
        out["applied_to"] = a.deck_id
    return out


TOOLS.extend([
    Tool("deck_design_audit",
         "Review a deck's design with the design studio: slop score, fixes mapped to slides. Revisar diseño.\n"
         "Exports the deck as stacked HTML, Vitruvius's Hoard renders it at 8 widths and finds generated-look signs; each finding goes to its slide\n"
         "(scope slide), the deck (deck) or the HTML wrapper (page) with the fix text. prepare=true starts the studio through the Hub when it is down.\n"
         "Sinónimos: auditoría de diseño, slop, parece hecho por IA, revisar estilo, arreglos de diseño.",
         DesignAuditArgs, _ann(False, False, True, True), run_deck_design_audit, capped=False, timeout_s=300),
    Tool("deck_theme_from_preset",
         "Make and apply a theme from a Vitruvius design preset (colours, fonts, radius). Tema desde preset.\n"
         "112 presets with light and dark colours. No preset lists them (query, source); pick=true proposes three for the deck brief, one recommended. Colours are adjusted to read\n"
         "(contrast 4.5:1); non-Windows fonts are replaced. PPTX, PDF and HTML exports use the theme. Sinónimos: paleta, estilo, preset, tema para el encargo.",
         ThemeFromPresetArgs, _ann(False, False, True, True), run_deck_theme_from_preset, timeout_s=180),
])

TOOLS.extend([
    Tool("titles_overview",
         "Which slide titles are labels and which state a conclusion; the deck's title mode. Títulos.\n"
         "Per slide: is_label, the proposal waiting (if any), whether a conclusion is applied and the label it replaced, and the mode (label or\n"
         "conclusion; a slide follows the deck unless it has its own). Cover, section, closing and quote slides are exempt.\n"
         "Sinónimos: títulos rótulo, títulos conclusión, títulos de acción, estado de los títulos.",
         titles.TitlesArgs, _ann(True), titles.tool_overview),
    Tool("titles_propose",
         "Propose a conclusion title for each slide whose title is only a label. Proponer conclusiones.\n"
         "The title becomes one sentence that says what the slide shows («Las ventas crecieron un 12 % por el canal online» instead of «Resultados\n"
         "del trimestre»), written from the slide's own text, table, metrics and chart data. No figure enters a title unless the slide holds it or it\n"
         "follows from a chart by plain arithmetic (change between the first and last category, share of the largest part); a proposal that fails this\n"
         "is asked again once and then replaced by a rule-made one. Nothing on the slides changes: proposals are kept for titles_apply. Without a\n"
         "model (use_model=false, or none reachable) only the rule-made ones are written and the result says so.\n"
         "Sinónimos: títulos que afirman, título conclusión, título de acción, reescribir títulos, mensaje de la diapositiva.",
         titles.TitlesProposeArgs, _ann(False, False, True, draft_safe=True), titles.tool_propose, timeout_s=300),
    Tool("titles_apply",
         "Put the conclusion in the slide titles: the whole deck or some slides. Aplicar títulos conclusión.\n"
         "Uses the stored proposals (making the missing ones first) or your own text per slide in `titles`, which is checked the same way: figures\n"
         "the slide does not hold are refused. Each change is a slide revision and the label is kept, so titles_restore puts it back. Applied to\n"
         "the whole deck, the deck's mode becomes conclusion and deck_check reports any remaining label title as a warning.\n"
         "Sinónimos: aplicar a toda la presentación, cambiar títulos por conclusiones, modo conclusión.",
         titles.TitlesApplyArgs, _ann(False, False, True, draft_safe=True), titles.tool_apply, timeout_s=300),
    Tool("titles_restore",
         "Undo conclusion titles: put the labels back, on the whole deck or some slides. Deshacer.\n"
         "A title edited by hand after the conclusion was applied is left alone unless force=true. The conclusions stay as proposals. Naming a slide\n"
         "also makes it keep its label while the deck is in conclusion mode.\n"
         "Sinónimos: deshacer títulos, volver a los rótulos, restaurar títulos, mantener rótulo.",
         titles.TitlesRestoreArgs, _ann(False, False, True, draft_safe=True), titles.tool_restore),
    Tool("titles_mode",
         "Set the title mode of a deck or of one slide: label or conclusion. Modo de títulos.\n"
         "Deck: conclusion applies conclusion titles to every content slide, label puts every label back. With slide_id the same for one slide;\n"
         "without mode the slide follows the deck again.\nSinónimos: modo de títulos, activar títulos conclusión, desactivar.",
         titles.TitlesModeArgs, _ann(False, False, True, draft_safe=True), titles.tool_mode, timeout_s=300),
])

AGENT_INSTRUCTIONS += """\nConclusion titles: a title that names a topic («Resultados del trimestre») is a label; deck_check reports each one (kind label_title) with a
proposed conclusion. titles_propose writes the conclusions from each slide's own content and data, titles_apply puts them in (the whole deck,
or some slides, or your own wording in `titles`), titles_restore puts the labels back, titles_mode switches a deck or a slide. Never word a
conclusion with a figure or a cause the slide does not hold: such a title is refused. Show the proposals to the user before applying them
to a deck they have edited."""

from . import rehearsal_runs, pptx_import
TOOLS.extend([
    Tool("deck_import_pptx",
         "Make a new editable deck from an existing PPTX, to re-theme and rework it. Importar PPTX.\n"
         "Reads each slide's title, subtitle, text (as bullets), tables, column/bar/line/pie charts with their data, pictures and speaker notes;\n"
         "picks a Cicero layout per slide and applies `theme` (the original look is not copied: use deck_template for that). The file and its\n"
         "chart data become sources, so deck_check can verify the figures. Then deck_theme, slide_regenerate, titles_apply, deck_export.\n"
         "Sinónimos: rehacer una presentación, cambiar el tema de un pptx, pasar un pptx a otro estilo, importar diapositivas.",
         pptx_import.ImportArgs, _ann(False, False, False), pptx_import.run, capped=False, timeout_s=180),
    Tool("deck_rehearsal_runs",
         "Measured rehearsals: time each slide stayed on screen while the presenter timer ran. Ensayos cronometrados.\n"
         "action=save keeps the timings of the deck's live session now (deck_live_start, then deck_live_control resume/next...); list returns\n"
         "every kept run with the plan from the notes beside it: per slide the planned slot, the measured seconds and the difference, the\n"
         "slides furthest over their slot and the total against the limit; delete forgets one run. Runs never change the slides.\n"
         "Sinónimos: tiempos reales por diapositiva, ensayo medido, cronometrar el ensayo, cuánto tardo en cada diapositiva.",
         rehearsal_runs.RunsArgs, _ann(False, False, False), rehearsal_runs.run, capped=False),
])

from . import defects
AGENT_INSTRUCTIONS += """\nSlide defects: a rehearsal station (Hypatia's objection rehearsal) sends back, with deck_defects_receive, each slide that does not
answer a hard question, with the expected answer and the evidence. deck_check shows them (kind rehearsal_objection); deck_defects lists them.
Fix the slide from the cited evidence (never invent the answer), then ask the rehearsal to check again: its new verdict closes what now holds."""
agent_undo.HOOKS["deck_defects_receive"] = {"capture": defects.capture, "track": defects.track, "undo": defects.undo}
TOOLS.extend([
    _accountable(Tool("deck_defects_receive",
         "Receive slide defects from a rehearsal: each slide with the objection it did not withstand. Defectos.\n"
         "origin names the sender and stays the same across runs; the list is its whole current verdict, so open defects of that origin\n"
         "missing from it are closed as resolved, except the keys in pending (not judged this time), which stay open.\n"
         "reopen (the sender's undo): defect ids the taken-back verdict closed; those in pending open again as they were.\n"
         "Open ones show in deck_check (kind rehearsal_objection). Undoable.\n"
         "Sinónimos: devolver diapositiva, objeción no respondida, diapositiva floja, defecto reproducible.",
         defects.ReceiveArgs, _ann(False, False, True), defects.receive)),
    Tool("deck_defects",
         "List a deck's slide defects: slide, objection, expected answer, evidence and origin. Defectos.\n"
         "slide_changed says the slide was edited since; include_resolved adds the closed ones. Sinónimos: objeciones pendientes, qué diapositivas no aguantan el ensayo.",
         defects.ListArgs, _ann(True, False, True), defects.listing, capped=False),
])

from . import show_tools
AGENT_INSTRUCTIONS += show_tools.INSTRUCTIONS
TOOLS.extend(show_tools.TOOLS)

TOOLS_BY_NAME = {t.name: t for t in TOOLS}


def tool_catalog() -> list[dict]:
    return agentkit.tool_catalog(TOOLS)


def call_tool(svc: Services, name: str, arguments: dict | None, *, cap: bool = False) -> Any:
    """Run one tool by name (arguments validated). ``cap=True`` trims the result to ~20 KB the way the assistant gets it
    (the shared Hoard Link cap); the web UI calls with ``cap=False``. ``KeyError`` (an ``UnknownTool``) for an unknown name."""
    return agentkit.call_tool(TOOLS_BY_NAME, svc, name, arguments, cap=cap)
