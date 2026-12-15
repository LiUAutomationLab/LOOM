"""Strength class and coating of a fastener (audit TR-078): what a screw must be ordered with beside its standard and size. They go on the Part number
("ISO 4762 M8x20 8.8 zinc plated"), so two classes are two lines of the parts list, and stand as properties of their own. Left empty nothing changes.

In a bolted stack one class is given, the screw's: the nut gets the class that goes with it (ISO 898-2: 8 with 8.8, 10 with 10.9, 12 with 12.9; stainless
ISO 3506 the same steel and number), the washer its hardness (ISO 7089: 200 HV up to class 8.8, 300 HV up to 10.9) or its stainless steel."""

GRADES = ('', '4.6', '5.8', '8.8', '10.9', '12.9', 'A2-50', 'A2-70', 'A4-70', 'A4-80')
NUT_OF = {'4.6': '5', '5.8': '5', '8.8': '8', '10.9': '10', '12.9': '12'}
WASHER_OF = {'4.6': '200 HV', '5.8': '200 HV', '8.8': '200 HV', '10.9': '300 HV'}


def grade_of(kind, grade):
    """The class a nut or washer carries beside a screw of this class; the screw's own for a screw. '' where the standard names none."""
    if grade.startswith('A'):
        return grade.split('-')[0] if kind == 'washer' else grade
    return NUT_OF.get(grade, grade) if kind == 'nut' else WASHER_OF.get(grade, '') if kind == 'washer' else grade


def marked(solid, kind, grade='', coating=''):
    """The fastener with its class and coating on its properties."""
    grade, coating = str(grade or '').strip(), str(coating or '').strip()
    if not grade and not coating:
        return solid
    if grade and grade not in GRADES and not (kind != 'screw' and grade in (*NUT_OF.values(), '200 HV', '300 HV', 'A2', 'A4')):
        raise ValueError(f"The strength class is one of {', '.join(GRADES[1:])} (got {grade})")
    own = grade_of(kind, grade) if grade in GRADES else grade
    properties = dict(solid.get('properties') or {})
    properties['Part number'] = ' '.join(filter(None, [properties.get('Part number', ''), own, coating]))
    if own:
        properties['Strength class'] = own
    if coating:
        properties['Coating'] = coating
    return {**solid, 'properties': properties}


def graded_wrap(impl):
    def run(raw):
        result = impl(raw)
        part = str(raw.get('part') or raw.get('family') or '').lower()
        kind = 'nut' if 'nut' in part else 'washer' if 'washer' in part else 'screw'
        if (raw.get('grade') or raw.get('coating')) and not (raw.get('part') or 'screw' in part or 'bolt' in part or part == 'stud' or kind != 'screw'):
            raise ValueError(f'A {part} has no strength class or coating here: leave them empty')
        return marked(result, kind, raw.get('grade'), raw.get('coating'))
    return run
