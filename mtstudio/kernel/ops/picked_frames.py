"""Tool guide audit, partly-fixed rows (2026-12-09): clicks in place of objects that had to be made first, on three operations.

  - Flange / Bent bracket (sheetMetalFlange, TG-073, TG-184): `at`, a click on a face of `onSolid`, stands the bracket on that face: its
    corner at the click, its base leg on the face and its flange rising along the face's outward normal (the face frame Boss and Sprocket
    use; `spin` turns it about the normal). It carries the sheet rules a Base flange does: `kFactor` (0.44 as before) and `rule`, a named
    shop rule that sets the thickness, bend radius, K-factor and material, so Edge flange, Hem, Flat pattern and the cut list read it as
    any other sheet part.
  - Split face (splitFace, TG-242): `planeAt`, a click on a flat face (of `planeSolid`, or of the solid itself when that is empty), stands for
    the plane; `planeOffset` moves it along the face's outward normal, so a split line a set distance from a face needs no plane made first.
  - Trim (trimByPlane, TG-246): `keepAt`, a click on the part on the side to keep, decides the side: the side of the plane the click lies
    on is kept, whichever way the plane's normal points. keep is not read then.

Each is an EXTENDS: the operation's name and every saved model stay, and with the new inputs left empty the result is as before."""


def _picks(raw, key):
    from mtstudio.kernel.geometry_model_options import _pts
    return _pts(raw, key)


# ---------------------------------------------------------------- Flange / Bent bracket
def _flange_rules(raw):
    """A named sheet rule sets the thickness, bend radius and K-factor (as Base flange's rule does); unknown names are refused."""
    rule = str(raw.get('rule') or '').strip()
    if not rule:
        return raw, rule, None
    from mtstudio.kernel.geometry_sheet import sheet_rules
    named = sheet_rules()
    if rule not in named:
        raise ValueError(f"No sheet rule called {rule!r}. Rules: {', '.join(named)}")
    material, thickness_mm, radius_mm, k_value = named[rule]
    return {**raw, 'thickness': thickness_mm / 1000, 'bendRadius': radius_mm / 1000, 'kFactor': k_value}, rule, material


def _flange_on_face(impl):
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        raw, rule, material = _flange_rules(dict(raw))
        given_k = raw.get('kFactor')
        k = 0.44 if given_k in (None, '') else _num(given_k, 'kFactor', nonnegative=True)
        if k > 1:
            raise ValueError('kFactor is the neutral line position as a fraction of the thickness: 0 to 1 (0.44 is typical for steel)')
        result = impl(raw)
        if abs(k - 0.44) > 1e-12 or rule:     # the sheet record carries the rules a Base flange's does (unchanged at the defaults)
            sheet = dict(result['sheet'])
            sheet['k'] = k
            sheet['bends'] = [{**bend, 'k': k} for bend in sheet.get('bends') or []]
            sheet['rule'] = rule
            if rule:
                from mtstudio.kernel.geometry_specs import optional_pack
                settings = optional_pack('sheet_rules.json').get(rule, {})
                options = {key: settings[key] for key in ('reliefWidth', 'reliefDepth', 'cornerReliefSize', 'cornerReliefShape', 'hemGap', 'flangeGap',
                                                          'angleDisplay', 'gauge', 'radii', 'minFlangeRatio', 'holeBendRatio', 'minHoleRatio') if key in settings}
                if options:
                    sheet['ruleOptions'] = options
            result = {**result, 'sheet': sheet}
        near = _picks(raw, 'at')
        if near:
            if not isinstance(raw.get('onSolid'), dict):
                raise ValueError('at is a click on a face: give the body the face is on (onSolid)')
            from mtstudio.kernel import geometry_construct as gc
            from mtstudio.kernel.geometry_arrange import _frame_move
            from mtstudio.kernel.geometry_kernel import _point
            from mtstudio.kernel.geometry_plastic_options import _frame_trsf
            shape = gc.shape_of_input(raw['onSolid'], 'onSolid')
            point, normal = gc.surface_point(gc.picked_face(shape, near[0]), near[0])
            spin = _num(raw.get('spin', 0.0) or 0.0, 'spin')
            result = _frame_move(result, _frame_trsf(point, normal, spin, list(_point(raw['origin'], 'origin'))))
        if material:
            from mtstudio.kernel.geometry_kernel import op_assign_material
            result = op_assign_material({'solid': result, 'material': material})
        return result
    return run


# ---------------------------------------------------------------- Split face
def _split_plane_from_face(impl):
    def run(raw):
        near = _picks(raw, 'planeAt')
        if near:
            if raw.get('plane'):
                raise ValueError('Split face cuts along one plane: a clicked face (planeAt) or a plane, not both')
            from mtstudio.kernel.geometry_kernel import _num, op_plane_from_face
            body = raw.get('planeSolid') if isinstance(raw.get('planeSolid'), dict) else raw.get('solid')
            if not isinstance(body, dict):
                raise ValueError('planeAt is a click on a flat face: give the body it is on (planeSolid), or the solid itself')
            plane = op_plane_from_face({'solid': body, 'at': [raw['planeAt'][0] if isinstance(raw['planeAt'], list) else raw['planeAt']],
                                        'origin': 'picked point', 'flip': False})['plane']
            offset = _num(raw.get('planeOffset', 0.0) or 0.0, 'planeOffset')
            if offset:
                normal = [float(c) for c in plane['normal']]
                plane = {**plane, 'origin': [float(plane['origin'][i]) + offset * normal[i] for i in range(3)]}
            raw = {**raw, 'plane': plane}
        return impl(raw)
    return run


# ---------------------------------------------------------------- Trim
def _keep_side_clicked(impl):
    def run(raw):
        near = _picks(raw, 'keepAt')
        if near:
            from mtstudio.kernel.geometry_kernel import _direction, _num
            plane = raw['plane']
            normal = list(_direction(plane['normal'], 'plane normal'))
            origin = [_num(c, 'plane origin') for c in plane['origin']]
            side = sum((near[0][i] - origin[i]) * normal[i] for i in range(3))
            size = max(1e-6, max((abs(c) for p in near for c in p), default=0.0) * 1e-6)
            if abs(side) <= size:
                raise ValueError('The click to keep lies on the plane itself: click the part on the side to keep, away from the cut')
            raw = {**raw, 'keep': 'above' if side > 0 else 'below'}
        return impl(raw)
    return run


EXTENDS = {
    'sheetMetalFlange': ({'onSolid': 'Solid', 'at': 'List<Point>', 'spin': 'Angle', 'kFactor': 'Real', 'rule': 'String'}, _flange_on_face),
    'splitFace': ({'planeAt': 'List<Point>', 'planeSolid': 'Solid', 'planeOffset': 'Length'}, _split_plane_from_face),
    'trimByPlane': ({'keepAt': 'List<Point>'}, _keep_side_clicked),
}
