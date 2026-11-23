"""Fixture value types only. Geometry, contact generation and rules live in MT."""
FIXTURE_SCHEMAS = {
    'FixtureContact': {'name': 'String', 'role': 'String', 'frame': 'RigidFrame', 'holeRadius': 'Length'},
    'FixtureOverride': {'name': 'String', 'reach': 'List<Length>', 'open': 'List<Boolean>'},
    'FixtureSetting': {'name': 'String', 'role': 'String', 'frame': 'RigidFrame', 'reach': 'Length', 'open': 'Boolean'},
    'FixtureRequest': {'contact': 'FixtureContact', 'baseTop': 'Length', 'reach': 'Length', 'open': 'Boolean'},
    'FixtureUnitResult': {'solids': 'List<Solid>', 'contactTip': 'Point', 'foot': 'Point'},
}
