"""One skin through a net of crossing curves (geometry_curve_net.py)."""


def _net(raw):
    from mtstudio.kernel.geometry_curve_net import op_curve_net_surface
    return op_curve_net_surface(raw)


NET = {'along': 'List<Curve>', 'across': 'List<Curve>', 'adjacent': 'List<Surface>', 'continuity': 'String', 'continuities': 'List<String>'}

KERNEL_OPS = {
    'netSurface': (NET, {'surface': 'Surface', 'deviation': 'Length'}, {name: 'inputs.' + name for name in NET}, _net,
                   'A spline surface through every curve of two crossing sets, each outer edge sharp, G1, G2 or G3 to its neighbour'),
}
