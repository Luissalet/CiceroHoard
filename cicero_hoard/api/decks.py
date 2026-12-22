"""/api/decks: the presentation, its check and its previews."""

from __future__ import annotations

from html import escape
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from ..models import DeckCreate, DeckDuplicate, DeckPatch, DeckStatus, FamilyDeck, FamilyDeckAddress, FamilyDeckPassages, FamilyLinkBody, FamilyPassageBatch, MarkdownDeckBody, SlideApprovalBatch, SlideCopyBody, SlideFamilyPassage, SlideMoveBody, SlidePatch
from ..family_delivery import Envelope
from .. import decks, embeds
from ..family_outbox import ArchiveChartChangesBody, ArchiveDossierBody, RepeatSendBody, SendBody, preview_receipt_url
from ..figure_handoff import ChartExportBody, FigureAddition, FigureReplacement
from ..section_handoff import ReceivedSectionChoice, SectionAppend, Sections
from ..style_handoff import DesignSystemChoice, StyleRevision
from .deps import services, tool

router = APIRouter(prefix="/api")

PREVIEW_HEADERS = {
    # Packaged model buffers and decoder workers remain offline; no external origins.
    "Content-Security-Policy": "default-src 'none'; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self' data: blob:; worker-src blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline' 'wasm-unsafe-eval'; frame-ancestors 'self'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}


@router.get("/slides/search")
def slide_search(request: Request, query: str, offset: int = 0, deck_id: str | None = None):
    return tool(request, "slide_search", query=query, offset=offset, deck_id=deck_id)


@router.get("/decks")
def decks_list(request: Request, query: str = "", status: DeckStatus | None = None, pinned: bool | None = None):
    return tool(request, "deck_list", query=query, status=status, pinned=pinned)


@router.post("/decks", status_code=201)
def decks_create(request: Request, body: DeckCreate):
    return tool(request, "deck_create", **body.model_dump(exclude_none=True))


@router.get("/family/atlas-files")
def family_atlas_catalogue(request: Request, query: str = "", offset: int = 0):
    return tool(request, "family_atlas_catalogue", query=query, offset=offset)


@router.get("/family/atlas-project-files")
def family_atlas_files(request: Request, project: str, query: str = "", offset: int = 0):
    return tool(request, "family_atlas_files", project=project, query=query, offset=offset)


@router.get("/family/atlas-file-revisions")
def family_atlas_revisions(request: Request, uri: str):
    return tool(request, "family_atlas_revisions", uri=uri)


@router.get("/family/atlas-chart-preview")
def family_atlas_chart_preview(request: Request, uri: str, revision: str | None = None):
    return tool(request, "family_atlas_chart_preview", uri=uri, revision=revision)


@router.get("/family/deliveries")
def family_deliveries(request: Request, deck_id: str | None = None, offset: int = 0, query: str = ""):
    return tool(request, "family_deliveries", deck_id=deck_id, offset=offset, query=query)


@router.post("/family/deliveries/{request_id}/reuse-section")
def family_delivery_reuse_section(request: Request, request_id: str, body: ReceivedSectionChoice):
    return tool(request, "reuse_family_section", request_id=request_id, **body.model_dump())


@router.get("/family/deliveries/{request_id}")
def family_delivery(request: Request, request_id: str):
    return tool(request, "family_delivery_get", request_id=request_id)


@router.post("/decks/family-sections")
def decks_create_from_sections(request: Request, body: Envelope[Sections]):
    return tool(request, "deck_from_sections", **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/family-sections")
def decks_append_family_sections(request: Request, deck_id: str, body: Envelope[SectionAppend]):
    if body.payload.target.uri != f"hoard://cicero/deck/{deck_id}":
        return {"status": "failed", "request_id": body.request_id, "code": "revision_unavailable", "retryable": False}
    return tool(request, "append_family_sections", **body.model_dump(exclude_none=True))


@router.post("/decks/markdown", status_code=201)
def decks_create_from_markdown(request: Request, body: MarkdownDeckBody):
    return tool(request, "deck_from_markdown", **body.model_dump(exclude_none=True))


@router.post("/decks/family-address", status_code=201)
def decks_create_from_address(request: Request, body: FamilyDeckAddress):
    return tool(request, "deck_from_family_address", **body.model_dump(exclude_none=True))


@router.post("/decks/family-passages", status_code=201)
def decks_create_from_passages(request: Request, body: FamilyDeckPassages):
    return tool(request, "deck_from_family_passages", **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/family-passages", status_code=201)
def decks_append_passages(request: Request, deck_id: str, body: FamilyPassageBatch):
    return tool(request, "append_family_passages", deck_id=deck_id, **body.model_dump(exclude_none=True))


@router.post("/decks/family", status_code=201)
def decks_create_from_family(request: Request, body: FamilyDeck):
    return tool(request, "deck_from_family_passage", **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/duplicate", status_code=201)
def decks_duplicate(request: Request, deck_id: str, body: DeckDuplicate | None = None):
    arguments = body.model_dump(exclude_none=True) if body else {}
    return tool(request, "deck_duplicate", deck_id=deck_id, **arguments)


@router.patch("/decks/{deck_id}/slides/move")
def deck_slide_move(request: Request, deck_id: str, body: SlideMoveBody):
    return tool(request, "slides_move", deck_id=deck_id, **body.model_dump())


@router.post("/decks/{deck_id}/slides/copy", status_code=201)
def deck_slide_copy(request: Request, deck_id: str, body: SlideCopyBody):
    return tool(request, "slides_copy_to_deck", deck_id=deck_id, **body.model_dump())


@router.get("/decks/{deck_id}/family-ref")
def deck_family_ref(request: Request, deck_id: str):
    return tool(request, "deck_family_ref", deck_id=deck_id)


@router.post("/decks/{deck_id}/family-style")
def deck_family_style(request: Request, deck_id: str, body: Envelope[StyleRevision]):
    if body.payload.target.uri != f"hoard://cicero/deck/{deck_id}":
        return {"status": "failed", "request_id": body.request_id, "code": "revision_unavailable", "retryable": False}
    return tool(request, "apply_style_revision", **body.model_dump(exclude_none=True))


@router.get("/decks/{deck_id}/style-variant-preview")
def deck_style_preview(request: Request, deck_id: str, tokens_id: str, mode: Literal["light", "dark"] = "light"):
    return tool(request, "deck_style_preview", deck_id=deck_id, tokens_id=tokens_id, mode=mode)


@router.post("/decks/{deck_id}/style-variant")
def deck_style_variant(request: Request, deck_id: str, body: DesignSystemChoice):
    return tool(request, "deck_style_variant", deck_id=deck_id, **body.model_dump())


@router.get("/family/archive-dossiers")
def family_archive_dossiers(request: Request, query: str = "", offset: int = 0):
    return tool(request, "family_archive_dossiers", query=query, offset=offset)


@router.get("/family/archive-dossiers/{dossier_id}")
def family_archive_dossier_ref(request: Request, dossier_id: str):
    return tool(request, "family_archive_dossier_ref", dossier_id=dossier_id)


@router.post("/decks/{deck_id}/archive-dossier", status_code=201)
def deck_prepare_archive_dossier(request: Request, deck_id: str, body: ArchiveDossierBody):
    return tool(request, "deck_prepare_archive_dossier", deck_id=deck_id, title=body.title)


@router.get("/decks/{deck_id}/family-pending-sends")
def deck_pending_family_sends(request: Request, deck_id: str):
    return tool(request, "deck_pending_family_sends", deck_id=deck_id)


@router.get("/decks/{deck_id}/family-sends")
def deck_family_sends(request: Request, deck_id: str):
    return tool(request, "deck_family_sends", deck_id=deck_id)


@router.post("/decks/{deck_id}/family-sends")
def deck_family_send(request: Request, deck_id: str, body: SendBody):
    return tool(request, "deck_family_send", deck_id=deck_id, **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/family-sends/{request_id}/repeat")
def deck_family_send_repeat(request: Request, deck_id: str, request_id: str, body: RepeatSendBody):
    return tool(request, "deck_family_send_repeat", deck_id=deck_id, request_id=request_id, **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/family-sends/{request_id}/retry")
def deck_family_send_retry(request: Request, deck_id: str, request_id: str):
    return tool(request, "deck_family_send_retry", deck_id=deck_id, request_id=request_id)


@router.get("/decks/{deck_id}/slides/{slide_id}/family-sends")
def slide_family_sends(request: Request, deck_id: str, slide_id: str):
    return tool(request, "slide_family_sends", deck_id=deck_id, slide_id=slide_id)


@router.post("/decks/{deck_id}/slides/{slide_id}/family-sends")
def slide_family_send(request: Request, deck_id: str, slide_id: str, body: SendBody):
    return tool(request, "slide_family_send", deck_id=deck_id, slide_id=slide_id,
                **body.model_dump(exclude={"slide_id", "slide_ids"}, exclude_none=True))


@router.get("/decks/{deck_id}/figure-revisions")
def deck_figure_revisions(request: Request, deck_id: str):
    return tool(request, "deck_figure_revisions", deck_id=deck_id)


@router.get("/decks/{deck_id}/evidence")
def deck_evidence(request: Request, deck_id: str):
    return tool(request, "deck_evidence", deck_id=deck_id)


@router.get("/decks/{deck_id}/slides/{slide_id}/evidence")
def slide_evidence(request: Request, deck_id: str, slide_id: str):
    return tool(request, "slide_evidence", deck_id=deck_id, slide_id=slide_id)


@router.post("/decks/{deck_id}/slides/{slide_id}/family-citations")
def slide_cite_family_passage(request: Request, deck_id: str, slide_id: str, body: SlideFamilyPassage):
    return tool(request, "slide_cite_family_passage", deck_id=deck_id, slide_id=slide_id, **body.model_dump())


@router.get("/decks/{deck_id}/slides/{slide_id}/family-chart-comparison")
def slide_family_chart_compare(request: Request, deck_id: str, slide_id: str, block_index: int,
                               uri: str, revision: str | None = None, slide_revision: int | None = None,
                               change_offset: int = 0, series_index: int | None = None, row_number: int | None = None):
    return tool(request, "slide_family_chart_compare", deck_id=deck_id, slide_id=slide_id,
                block_index=block_index, uri=uri, revision=revision, slide_revision=slide_revision,
                change_offset=change_offset, series_index=series_index, row_number=row_number)


@router.get("/decks/{deck_id}/slides/{slide_id}/family-chart-comparison/csv")
def slide_family_chart_export(request: Request, deck_id: str, slide_id: str, block_index: int,
                              uri: str, revision: str | None = None, slide_revision: int | None = None,
                              series_index: int | None = None, row_number: int | None = None, lang: str = "en"):
    result = tool(request, "slide_family_chart_export", deck_id=deck_id, slide_id=slide_id, block_index=block_index,
                  uri=uri, revision=revision, slide_revision=slide_revision, series_index=series_index,
                  row_number=row_number, lang=lang)
    return Response(result["csv"].encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{result["filename"]}"'})


@router.get("/decks/{deck_id}/slides/{slide_id}/chart-review-origin")
def slide_family_chart_review_origin(request: Request, deck_id: str, slide_id: str):
    return tool(request, "slide_family_chart_review_origin", deck_id=deck_id, slide_id=slide_id)


@router.post("/decks/{deck_id}/slides/{slide_id}/family-chart-comparison/review")
def slide_family_chart_review(request: Request, deck_id: str, slide_id: str, body: ChartExportBody):
    return tool(request, "slide_family_chart_review", deck_id=deck_id, slide_id=slide_id,
                **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/slides/{slide_id}/family-chart-comparison/archive")
def slide_family_chart_archive(request: Request, deck_id: str, slide_id: str, body: ArchiveChartChangesBody):
    return tool(request, "slide_family_chart_archive", deck_id=deck_id, slide_id=slide_id,
                **body.model_dump(exclude_none=True))


@router.get("/decks/{deck_id}/slides/{slide_id}/family-figures")
def slide_family_figures(request: Request, deck_id: str, slide_id: str):
    return tool(request, "slide_family_figures", deck_id=deck_id, slide_id=slide_id)


@router.post("/decks/{deck_id}/slides/{slide_id}/embeds")
def slide_embed_place(request: Request, deck_id: str, slide_id: str, body: embeds.PlaceBody):
    """Put a thing the page has already brought in the slide, or another part of it in the place of a block."""
    return embeds.place(services(request), deck_id, slide_id, body.embed, position=body.position, block_id=body.block_id)


@router.post("/decks/{deck_id}/slides/{slide_id}/family-figures")
def update_family_figure(request: Request, deck_id: str, slide_id: str, body: FigureReplacement):
    if body.payload.target.uri != f"hoard://cicero/slide/{slide_id}":
        return {"status": "failed", "request_id": body.request_id, "code": "revision_unavailable", "retryable": False}
    tool(request, 'slide_family_figures', deck_id=deck_id, slide_id=slide_id)
    return tool(request, "replace_family_figure", **body.model_dump(exclude_none=True))


@router.post("/decks/{deck_id}/slides/{slide_id}/family-figures/add")
def add_family_figure(request: Request, deck_id: str, slide_id: str, body: FigureAddition):
    if body.payload.target.uri != f"hoard://cicero/slide/{slide_id}":
        return {"status": "failed", "request_id": body.request_id, "code": "revision_unavailable", "retryable": False}
    tool(request, "slide_family_figures", deck_id=deck_id, slide_id=slide_id)
    return tool(request, "insert_family_figure", **body.model_dump(exclude_none=True))


@router.get("/decks/{deck_id}/quick-preview")
def deck_quick_preview(request: Request, deck_id: str, slide_id: str | None = None):
    return tool(request, "deck_quick_preview", deck_id=deck_id, slide_id=slide_id)


@router.get("/decks/{deck_id}/family-link-candidates")
def deck_family_candidates(request: Request, deck_id: str, query: str = ""):
    return tool(request, "deck_family_candidates", deck_id=deck_id, query=query)


@router.get("/decks/{deck_id}/family-links")
def deck_family_links(request: Request, deck_id: str):
    return tool(request, "deck_family_links", deck_id=deck_id)


@router.post("/decks/{deck_id}/family-links", status_code=201)
def deck_family_link_add(request: Request, deck_id: str, body: FamilyLinkBody):
    return tool(request, "deck_family_link_add", deck_id=deck_id, **body.model_dump())


@router.delete("/decks/{deck_id}/family-links")
def deck_family_link_remove(request: Request, deck_id: str, uri: str):
    return tool(request, "deck_family_link_remove", deck_id=deck_id, uri=uri)


@router.post("/decks/{deck_id}/memory")
def decks_publish_memory(request: Request, deck_id: str):
    return tool(request, "deck_publish_memory", deck_id=deck_id)


@router.get("/decks/{deck_id}")
def decks_get(request: Request, deck_id: str):
    return tool(request, "deck_get", deck_id=deck_id, detail="full")


@router.patch("/decks/{deck_id}")
def decks_patch(request: Request, deck_id: str, body: DeckPatch):
    return tool(request, "deck_update", deck_id=deck_id, **body.model_dump(exclude_none=True))


@router.delete("/decks/{deck_id}")
def decks_delete(request: Request, deck_id: str, confirm: bool = False):
    return tool(request, "deck_delete", deck_id=deck_id, confirm=confirm)


@router.patch("/decks/{deck_id}/slides/approval")
def decks_approve_slides(request: Request, deck_id: str, body: SlideApprovalBatch):
    return tool(request, "slides_approve", deck_id=deck_id, **body.model_dump(exclude_none=True))


@router.get("/decks/{deck_id}/check")
def decks_check(request: Request, deck_id: str):
    return services(request).check(deck_id)


@router.get("/decks/{deck_id}/cover.html", response_class=HTMLResponse)
def deck_cover(request: Request, deck_id: str):
    """The first slide, or the title on its theme while there is none: what the library shows of each presentation."""
    # Its address carries the date of the last change, so coming back to the library need not render it again.
    return HTMLResponse(services(request).cover_html(deck_id), headers={**PREVIEW_HEADERS, "Cache-Control": "private, max-age=300"})


@router.get("/decks/{deck_id}/preview.html", response_class=HTMLResponse)
def deck_preview(request: Request, deck_id: str, mode: str = 'stacked'):
    if mode not in ('stacked','present'):raise ValueError('Unknown presentation mode')
    return HTMLResponse(services(request).preview_html(deck_id,mode=mode), headers=PREVIEW_HEADERS)


@router.get("/decks/{deck_id}/slides/{slide_id}/preview.html", response_class=HTMLResponse)
def slide_preview(request: Request, deck_id: str, slide_id: str, proposal: str | None = None, edit: bool = False):
    svc = services(request)
    if proposal:  # how it would look with the changes that wait
        document = svc.proposals.within(proposal, lambda branch: branch.preview_html(deck_id, slide_id))
    else:
        document = svc.preview_html(deck_id, slide_id, editing=edit)
    return HTMLResponse(document, headers=PREVIEW_HEADERS)


@router.post("/decks/{deck_id}/slides/{slide_id}/draft.html", response_class=HTMLResponse)
def slide_draft(request: Request, deck_id: str, slide_id: str, body: SlidePatch):
    """The slide as it would look with what is written and not saved. Its texts say which field they come from."""
    draft = body.model_dump(exclude_none=True, exclude={"expected_revision"})
    return HTMLResponse(services(request).preview_html(deck_id, slide_id, draft=draft, editing=True), headers=PREVIEW_HEADERS)


@router.get("/decks/{deck_id}/slides/{slide_id}/revisions/{revision}/compare")
def compare_slide_revision(request: Request, deck_id: str, slide_id: str, revision: int):
    return tool(request, "slide_revision_compare", deck_id=deck_id, slide_id=slide_id, revision=revision)


@router.get("/decks/{deck_id}/slides/{slide_id}/revisions/{revision}/preview.html", response_class=HTMLResponse)
def preview_slide_revision(request: Request, deck_id: str, slide_id: str, revision: int,
                           receipt: str | None = None, lang: str | None = None):
    svc = services(request)
    document = svc.preview_html(deck_id, slide_id, revision=revision)
    if receipt and (url := preview_receipt_url(svc, deck_id, slide_id, revision, receipt)):
        language = lang or decks._deck_row(svc, deck_id)["language"]
        label = "Back to delivery receipt" if language == "en" else "Volver al recibo del envío"
        nav = f'<nav class="receipt-return"><a href="{escape(url, quote=True)}">{label}</a></nav>'
        styles = (
            '<style>.mode-single{overflow-y:auto}.receipt-return{padding:0 12px;min-height:44px;'
            'display:flex;align-items:center;font:inherit}.receipt-return a{color:inherit;text-decoration:underline}'
            '@media print{.receipt-return{display:none}}</style>'
        )
        document = document.replace("</head>", styles + "</head>", 1)
        document = document.replace('<main class="deck">', nav + '<main class="deck">', 1)
    return HTMLResponse(document, headers=PREVIEW_HEADERS)


@router.get('/decks/{deck_id}/slides/{slide_id}/variant.html',response_class=HTMLResponse)
def variant_preview(request: Request,deck_id: str,slide_id: str,layout: str):
    return HTMLResponse(services(request).preview_html(deck_id,slide_id,layout=layout),headers=PREVIEW_HEADERS)
