"""Place solid puts a part on a copy of a block of a sketch (audit SK-137): the work is in kernel/geometry_on_layout.py."""


def _wrap(impl):
    from mtstudio.kernel.geometry_on_layout import place_wrap
    return place_wrap(impl)


EXTENDS = {'placeSolid': ({'onSketch': 'Plane', 'copy': 'String'}, _wrap)}
