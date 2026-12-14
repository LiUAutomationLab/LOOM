"""A surface finish on a part, for the photo-real render (ui/src/renderStudio.js FINISHES): gloss, metallic or matte paint, satin, chrome,
brushed or anodised metal, and the solid textures wood, marble and granite. AssignMaterial and BodyAppearance take `finish`; empty, the
default, leaves the part as it was (the render then works the look out from the material, as before). The material, density and mass stay.
"""
from __future__ import annotations

FINISHES = ('gloss paint', 'metallic paint', 'matte paint', 'satin', 'chrome', 'brushed metal', 'anodised', 'wood', 'marble', 'granite')


def _finish_wrap(impl):
    def run(raw):
        result = impl(raw)
        text = str(raw.get('finish') or '').strip().lower()
        if not text:
            return result
        if text not in FINISHES:
            raise ValueError(f"finish must be one of: {', '.join(FINISHES)} (or empty)")
        return {**result, 'finish': text} if isinstance(result, dict) else result
    return run


EXTENDS = {name: ({'finish': 'String'}, _finish_wrap) for name in ('bodyAppearance', 'assignMaterial')}
