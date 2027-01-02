"""A surface finish on a part, for the photo-real render (ui/src/renderStudio.js FINISHES): gloss, metallic or matte paint, satin, chrome,
brushed or anodised metal, and the solid textures wood, marble and granite. AssignMaterial and BodyAppearance take `finish`; empty, the
default, leaves the part as it was (the render then works the look out from the material, as before). The material, density and mass stay.
"""
from __future__ import annotations

# Finishes that follow a direction or are made per face (FaceAppearance): polished, and the three ways metal is brushed
FACE_ONLY = ('sunray brushed', 'circular brushed')
FACE_FINISHES = ('polished', 'brushed metal', *FACE_ONLY)
FINISHES = ('gloss paint', 'metallic paint', 'matte paint', 'satin', 'chrome', 'brushed metal', 'anodised', 'wood', 'marble', 'granite', 'polished')


def _finish_wrap(impl):
    def run(raw):
        result = impl(raw)
        text = str(raw.get('finish') or '').strip().lower()
        if not text:
            return result
        if text in FACE_ONLY:
            raise ValueError(f'{text} runs round the middle of one face: give it to that face with FaceAppearance')
        if text not in FINISHES:
            raise ValueError(f"finish must be one of: {', '.join(FINISHES)} (or empty)")
        return {**result, 'finish': text} if isinstance(result, dict) else result
    return run


EXTENDS = {name: ({'finish': 'String'}, _finish_wrap) for name in ('bodyAppearance', 'assignMaterial')}
