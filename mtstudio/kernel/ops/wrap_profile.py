"""Kernel registration and replay builder for wrapping profiles onto round faces."""


def _call(module, name):
    def run(raw):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(raw)
    return run


def _build(module, name):
    return lambda s: getattr(__import__(f'mtstudio.kernel.{module}', fromlist=['x']), name)(s)


S, AT, STR, L = 'Solid', 'List<Point>', 'String', 'Length'
EXTENDS = {}

KERNEL_OPS = {
    'wrapOnFace': ({'solid': S, 'profile': 'ClosedProfile', 'at': AT, 'height': L, 'mode': STR}, {'solid': S},
                   {name: 'inputs.' + name for name in ('solid', 'profile', 'at', 'height', 'mode')}, _call('geometry_wrap', 'op_wrap_on_face'),
                   'An outline wrapped round a cylinder or cone face at its true lengths, as far round as it goes: raised on it (emboss) or cut into it (engrave)'),
}

BUILDERS = {
    'p19_wrap_on_face': _build('geometry_wrap', 'make_wrap_on_face'),
}
