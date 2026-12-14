"""Work package P15, sketch-side options that reach the kernel: a canvas on a face outside a sketch (SC129). A reference picture laid on a
face to model over, as a sketch canvas is laid under a drawing: the decal record marked `reference`, drawn on the face but left out of the
part's Decals property and the decal list (it is not printed). The option is added to the existing operation (EXTENDS), so every saved
model keeps its result."""


def _reference_wrap(impl):
    def run(raw):
        if not raw.get('reference'):
            return impl(raw)       # as before: a printed decal
        solid = raw['solid']
        before = dict((solid.get('properties') or {}))
        result = impl(raw)
        entry = {**result['decals'][-1], 'reference': True}
        entry['label'] = 'canvas: ' + entry['label']
        result['decals'] = [*result['decals'][:-1], entry]
        properties = dict(result.get('properties') or {})
        if 'Decals' in before:
            properties['Decals'] = before['Decals']
        else:
            properties.pop('Decals', None)
        result['properties'] = properties
        return result
    return run


EXTENDS = {
    'surfaceDecal': ({'reference': 'Boolean'}, _reference_wrap),
}
