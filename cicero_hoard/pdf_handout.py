"""Lay out presentation pages for printing while retaining PDF text and vectors."""

from io import BytesIO

from pypdf import PdfReader, PdfWriter, Transformation

A4_SHORT, A4_LONG = 595.28, 841.89
MARGIN, GUTTER = 28, 16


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
        if slide.rotation:
            slide.transfer_rotation_to_content()
        bounds = slide.cropbox
        source_width, source_height = float(bounds.width), float(bounds.height)
        scale = min(cell_width / source_width, cell_height / source_height)
        x = MARGIN + column * (cell_width + GUTTER) + (cell_width - scale * source_width) / 2
        y = height - MARGIN - (row + 1) * cell_height - row * GUTTER + (cell_height - scale * source_height) / 2
        placement = Transformation().scale(scale).translate(
            x - scale * float(bounds.left), y - scale * float(bounds.bottom),
        )
        sheet.merge_transformed_page(slide, placement)

    output = BytesIO()
    result.write(output)
    return output.getvalue()
