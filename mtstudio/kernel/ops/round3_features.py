"""Design-tools audit round 3 (2026-12-09): build specs for the part-feature rows closed in round 3. Geometry in geometry_round3_features."""


def _b(name):
    def build(s):
        from mtstudio.kernel import geometry_round3_features as g
        return getattr(g, name)(s)
    return build


BUILDERS = {'r3_thin_draft': _b('make_thin_draft')}


# PF-001: depths of a From-plane extrude measured from the start plane (read by geometry_extrude_unified; the operation itself is unchanged)
def _w(name):
    def wrap(impl):
        from mtstudio.kernel import geometry_round3_features as g
        return getattr(g, name)(impl)
    return wrap


EXTENDS = {
    'extrudeUnified': ({'depthFrom': 'String'}, lambda impl: impl),
    # PF-006: pipe threads (NPT, R, G) on the Hole Wizard and the hole series
    'holeWizard': ({'pipeThread': 'String'}, _w('pipe_thread_wrap')),
    'holeSeries': ({'pipeThread': 'String'}, _w('pipe_thread_wrap')),
    # PF-048: step draft (read by geometry_part_feature_options.draft_faces_wrap)
    'draftFaces': ({'partingMode': 'String'}, lambda impl: impl),
    # PF-024: start and end tangency, and the Follow path and guide orientation, of Sweep
    'sweepProfile': ({'startTangency': 'String', 'endTangency': 'String'}, _w('sweep_tangency_wrap')),
}
