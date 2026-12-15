"""What an ASME sheet has of its own (audit DM-148): the inch papers A to E, their frame and zones, and a title block with the ASME fields.

Source of the papers: ASME Y14.1-2020, Drawing Sheet Size and Format: A 8.5 x 11, B 11 x 17, C 17 x 22, D 22 x 34, E 34 x 44 inch.
The frame margin, the zones and the arrangement of the title block are our own, after common practice: they are not copied from the tables of Y14.1.
Lengths are millimetres on the paper, as everywhere in the drawing engine."""

INCH = 25.4
PAPER_SOURCE = 'ASME Y14.1-2020'
INCH_SIZES = {name: (long * INCH, short * INCH) for name, (long, short) in {'A': (11, 8.5), 'B': (17, 11), 'C': (22, 17), 'D': (34, 22), 'E': (44, 34)}.items()}      # landscape
INCH_FIELDS = {'A': (1, 1), 'B': (4, 2), 'C': (4, 4), 'D': (8, 4), 'E': (8, 8)}      # zones along the long, short edge, all the same size
INCH_MARGIN = 0.4 * INCH

PAPERS = {'ISO': ('A4', 'A3', 'A2', 'A1', 'A0'), 'ASME': tuple(INCH_SIZES)}      # from small to large: the order a sheet grows in


def papers(size_or_standard):
    """The series a paper size, or a standard, belongs to."""
    return PAPERS['ASME'] if size_or_standard == 'ASME' or size_or_standard in INCH_SIZES else PAPERS['ISO']


TITLE_BLOCK_ASME = {
    'name': 'TitleBlock.ASME',
    'width': 6.25 * INCH,
    'rows': [      # from the bottom up, as TITLE_BLOCK_ISO7200 (drawing_sheet.py)
        {'height': 9.0, 'cells': [
            {'label': 'SCALE', 'field': 'sheet.scale', 'width': 42, 'size': 3.5},
            {'label': 'WEIGHT', 'field': 'part.mass', 'width': 42, 'size': 3.5},
            {'label': 'DATE', 'field': 'drawing.date', 'width': 38, 'size': 3.5},
            {'label': 'SHEET', 'field': 'sheet.number', 'width': 36.75, 'size': 3.5}]},
        {'height': 11.0, 'cells': [
            {'label': 'SIZE', 'field': 'sheet.size', 'width': 14, 'size': 5.0, 'bold': True},
            {'label': 'CAGE CODE', 'field': 'drawing.cageCode', 'width': 28, 'size': 3.5},
            {'label': 'DWG NO.', 'field': 'drawing.id', 'width': 98.75, 'size': 5.0, 'bold': True},
            {'label': 'REV', 'field': 'drawing.revision', 'width': 18, 'size': 5.0}]},
        {'height': 14.0, 'cells': [
            {'label': 'TITLE', 'field': 'drawing.title', 'second': 'drawing.subtitle', 'width': 93.75, 'size': 5.0, 'bold': True},
            {'label': 'COMPANY', 'field': 'drawing.owner', 'width': 65, 'size': 3.5}]},
        {'height': 9.0, 'cells': [
            {'label': 'DRAWN', 'field': 'drawing.drawnBy', 'width': 36, 'size': 3.5},
            {'label': 'APPROVED', 'field': 'drawing.approvedBy', 'width': 36, 'size': 3.5},
            {'label': 'DOCUMENT TYPE', 'field': 'drawing.documentType', 'width': 49.75, 'size': 3.5},
            {'label': 'STATUS', 'field': 'drawing.status', 'width': 37, 'size': 3.5}]},
        {'height': 12.0, 'cells': [
            {'label': 'UNLESS OTHERWISE SPECIFIED', 'field': 'sheet.generalTolerance', 'width': 49, 'size': 3.5},
            {'label': 'DIMENSIONS IN', 'field': 'sheet.units', 'width': 24, 'size': 3.5},
            {'label': 'MATERIAL', 'field': 'part.material', 'width': 55.75, 'size': 3.5},
            {'label': 'PROJECTION', 'symbol': 'projection', 'width': 30}]},
    ],
}


def title_block(standard, name=None):
    """The title block of a sheet: the one it names, else the one of its standard."""
    from mtstudio.kernel.drawing_sheet import TITLE_BLOCK_ISO7200
    return {row['name']: row for row in (TITLE_BLOCK_ISO7200, TITLE_BLOCK_ASME)}[name or ('TitleBlock.ASME' if standard == 'ASME' else 'TitleBlock.ISO7200')]


def broken_line(a, b, u, wide, high):
    """The pieces of a slanted dimension line with room for an upright text of wide x high at its middle, or None when it is too short for that."""
    reach = [(half + 1.0) / abs(part) for half, part in ((wide / 2, u[0]), (high / 2, u[1])) if abs(part) > 1e-9]
    gap, long = min(reach), ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
    if long / 2 - gap < 4.5:      # an arrowhead and a little line at each end
        return None
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return (a, (mid[0] - u[0] * gap, mid[1] - u[1] * gap)), ((mid[0] + u[0] * gap, mid[1] + u[1] * gap), b)


def beside(n, wide, high, gap=1.0):
    """How far along the normal n the middle of an upright text goes to stand clear of a line."""
    return abs(n[0]) * wide / 2 + abs(n[1]) * high / 2 + gap
