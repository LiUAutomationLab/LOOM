"""An extrude distance typed below zero is the same length the other way (audit DM-114): written as a positive distance with Reverse turned round, so the field reads as a length."""
import re

CLASSES = ('Geometry.Solids.ExtrudeClosedProfile',)
NEGATIVE = re.compile(r'^\s*-\s*(\d+(?:\.\d+)?\s*(?:mm|cm|m|in|ft)?)\s*$')


def turned(class_name, bindings, now=None):
    """`bindings` with a negative `distance` made positive and `flip` turned round; `now`: the text of the inputs as written already."""
    found = NEGATIVE.match(str(bindings.get('distance') or '')) if class_name in CLASSES else None
    if not found or not float(re.match(r'[\d.]+', found[1])[0]):
        return bindings
    flip = str((bindings.get('flip') if 'flip' in bindings else (now or {}).get('flip')) or 'false').strip()
    if flip not in ('true', 'false'):
        return bindings      # an expression decides the side: the sign is left as typed
    return {**bindings, 'distance': found[1], 'flip': 'false' if flip == 'true' else 'true'}
