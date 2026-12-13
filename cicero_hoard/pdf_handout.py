"""Lay out presentation pages for printing while retaining PDF text and vectors.

``compose`` puts two or four slides on each A4 page. ``compose_booklet`` imposes the slides as a saddle-stitched booklet:
each A4 landscape sheet carries two pages per side, printed front and back, folded in half and nested. The page count is
padded with blank pages to a multiple of four, and ``booklet_plan`` says which page lands on which half of each side.
"""

from io import BytesIO
from typing import Any, Optional

from pypdf import PdfReader, PdfWriter, Transformation

A4_SHORT, A4_LONG = 595.28, 841.89
MARGIN, GUTTER = 28, 16
#: Space left on each side of the fold in a booklet, so the binding does not eat the page.
FOLD_GAP = 14


def _place(sheet: Any, slide: Any, left: float, bottom: float, cell_width: float, cell_height: float,
           turn: Optional[tuple[float, float]] = None) -> None:
    """Scale ``slide`` into the cell and merge it; ``turn`` (sheet width, height) rotates the result half a turn."""
    if slide.rotation:
        slide.transfer_rotation_to_content()
    bounds = slide.cropbox
    source_width, source_height = float(bounds.width), float(bounds.height)
    scale = min(cell_width / source_width, cell_height / source_height)
    x = left + (cell_width - scale * source_width) / 2
    y = bottom + (cell_height - scale * source_height) / 2
    placement = Transformation().scale(scale).translate(x - scale * float(bounds.left), y - scale * float(bounds.bottom))
    if turn is not None:
        placement = placement.rotate(180).translate(turn[0], turn[1])
    sheet.merge_transformed_page(slide, placement)


def compose(slides_pdf: bytes, slides_per_page: int) -> bytes:
    slides = PdfReader(BytesIO(slides_pdf))
    result = PdfWriter()
    columns = slides_per_page // 2
    width, height = (A4_SHORT, A4_LONG) if columns == 1 else (A4_LONG, A4_SHORT)
    cell_width = (width - 2 * MARGIN - (columns - 1) * GUTTER) / columns
    cell_height = (height - 2 * MARGIN - GUTTER) / 2

    for index, slide in enumerate(slides.pages):
        slot = index % slides_per_page
        if slot == 0:
            sheet = result.add_blank_page(width=width, height=height)
        row, column = divmod(slot, columns)
        _place(sheet, slide, MARGIN + column * (cell_width + GUTTER),
               height - MARGIN - (row + 1) * cell_height - row * GUTTER, cell_width, cell_height)

    output = BytesIO()
    result.write(output)
    return output.getvalue()


def booklet_plan(page_count: int, binding: str = "left") -> dict[str, Any]:
    """Which page goes on each half of each printed side of a saddle-stitched booklet.

    Pages are numbered from 1; ``None`` is a blank added to reach a multiple of four. ``binding`` ``left`` is a booklet
    that opens like a book read left to right (the fold on the left of the cover); ``right`` mirrors every side."""
    if page_count < 1:
        raise ValueError("A booklet needs at least one page.")
    if binding not in ("left", "right"):
        raise ValueError("binding must be left or right")
    total = -(-page_count // 4) * 4
    sheets = []
    for index in range(total // 4):
        front = [total - 2 * index, 1 + 2 * index]
        back = [2 + 2 * index, total - 1 - 2 * index]
        if binding == "right":
            front.reverse()
            back.reverse()
        real = lambda pair: [number if number <= page_count else None for number in pair]  # noqa: E731
        sheets.append({"sheet": index + 1, "front": real(front), "back": real(back)})
    return {"pages": page_count, "padded": total, "blanks": total - page_count, "binding": binding,
            "sheets": sheets, "printed_sides": total // 2}


def compose_booklet(slides_pdf: bytes, *, binding: str = "left", flip: str = "short") -> tuple[bytes, dict[str, Any]]:
    """Impose the slides as a booklet: one A4 landscape page per printed side (front of sheet 1, back of sheet 1, …).

    ``flip`` is how the printer turns the paper for the back: ``short`` (short edge, the usual setting for booklets)
    prints every side upright; ``long`` turns each back half a turn so it comes out upright after a long-edge flip.
    The slides are merged as PDF content, so their text stays selectable."""
    if flip not in ("short", "long"):
        raise ValueError("flip must be short or long")
    slides = PdfReader(BytesIO(slides_pdf))
    plan = booklet_plan(len(slides.pages), binding)
    width, height = A4_LONG, A4_SHORT
    half = width / 2
    cell_width = half - MARGIN - FOLD_GAP
    cell_height = height - 2 * MARGIN
    result = PdfWriter()
    for sheet_plan in plan["sheets"]:
        for side in ("front", "back"):
            sheet = result.add_blank_page(width=width, height=height)
            turn = (width, height) if side == "back" and flip == "long" else None
            for slot, number in enumerate(sheet_plan[side]):
                if number is None:
                    continue
                left = MARGIN if slot == 0 else half + FOLD_GAP
                _place(sheet, slides.pages[number - 1], left, MARGIN, cell_width, cell_height, turn)
    output = BytesIO()
    result.write(output)
    plan["flip"] = flip
    return output.getvalue(), plan


def reading_order(plan: dict[str, Any]) -> list[Optional[int]]:
    """The pages in the order a reader meets them once the printed sides are folded and nested (blanks included)."""
    sheets = plan["sheets"]
    outer = 1 if plan["binding"] == "left" else 0   # the half of a front that faces the reader first
    inner = 1 - outer
    first_half, second_half = [], []
    for sheet in sheets:
        first_half += [sheet["front"][outer], sheet["back"][inner]]
    for sheet in reversed(sheets):
        second_half += [sheet["back"][outer], sheet["front"][inner]]
    return first_half + second_half
