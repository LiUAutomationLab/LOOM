MT BodySideAssembly {
  descriptor { usage Template; }
  naturalLanguage { summary "Representative upright BIW side inner with two door openings, sill/roof stiffeners and datum holes. Contact frames orient the common fixture units horizontally."; }
  methodSignature {
    input Length length source configuration.length;
    input Length roofHeight source configuration.roofHeight;
    input Length height source configuration.height;
    input Length sheet source configuration.sheet;
    output List<Solid> solids source algorithm.solids;
    output List<FixtureContact> contacts source algorithm.contacts;
  }
  configuration {
    parameter Length length default 3 m;
    parameter Length roofHeight default 1.15 m;
    parameter Length height default 0.35 m;
    parameter Length sheet default 3 mm;
  }
  algorithm {
    check inputs.length >= 2 m and inputs.roofHeight >= 0.8 m;
    let Length l = inputs.length; let Length h = inputs.roofHeight;
    let List<FixtureContact> contacts = [
      {name: "side_support_1",role: "support",frame: {origin: {coordinates: [inputs.length * 0.12,0 m,inputs.height + inputs.roofHeight * 0.12]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_support_2",role: "support",frame: {origin: {coordinates: [inputs.length * 0.5,0 m,inputs.height + inputs.roofHeight * 0.12]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_support_3",role: "support",frame: {origin: {coordinates: [inputs.length * 0.88,0 m,inputs.height + inputs.roofHeight * 0.12]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_support_4",role: "support",frame: {origin: {coordinates: [inputs.length * 0.43,0 m,inputs.height + inputs.roofHeight * 0.9]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_support_5",role: "support",frame: {origin: {coordinates: [inputs.length * 0.82,0 m,inputs.height + inputs.roofHeight * 0.9]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_locator_1",role: "locator",frame: {origin: {coordinates: [inputs.length * 0.3,0 m,inputs.height + inputs.roofHeight * 0.12]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 8 mm},
      {name: "side_locator_2",role: "locator",frame: {origin: {coordinates: [inputs.length * 0.7,0 m,inputs.height + inputs.roofHeight * 0.12]},axes: [[1,0,0],[0,0,1],[0,-1,0]]},holeRadius: 8 mm},
      {name: "side_clamp_1",role: "clamp",frame: {origin: {coordinates: [inputs.length * 0.42,-inputs.sheet,inputs.height + inputs.roofHeight * 0.12]},axes: [[-1,0,0],[0,0,-1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_clamp_2",role: "clamp",frame: {origin: {coordinates: [inputs.length * 0.58,-inputs.sheet,inputs.height + inputs.roofHeight * 0.9]},axes: [[-1,0,0],[0,0,-1],[0,-1,0]]},holeRadius: 0 m},
      {name: "side_clamp_3",role: "clamp",frame: {origin: {coordinates: [inputs.length * 0.95,-inputs.sheet,inputs.height + inputs.roofHeight * 0.45]},axes: [[-1,0,0],[0,0,-1],[0,-1,0]]},holeRadius: 0 m}
    ];
    let RigidFrame frame = {origin: {coordinates: [0 m,0 m,inputs.height]},axes: [[1,0,0],[0,0,1],[0,-1,0]]};
    module Geometry.Fixtures.Components.Panel blank;
    blank.frame = frame; blank.thickness = inputs.sheet;
    blank.outline = [{coordinates: [0 m,0 m,0 m]},{coordinates: [l,0 m,0 m]},{coordinates: [l,h * 0.65,0 m]},{coordinates: [l * 0.85,h,0 m]},{coordinates: [l * 0.15,h,0 m]},{coordinates: [0 m,h * 0.65,0 m]}];
    let List<Solid> stages = [blank.solid];
    for each x in [0.22,0.55] {
      let Solid previous = stages[count(stages) - 1];
      module Geometry.Fixtures.Components.OrientedBox window;
      window.frame = frame;
      window.minimum = {coordinates: [l * x,h * 0.23,-10 mm]};
      window.maximum = {coordinates: [l * (x + 0.23),h * 0.82,10 mm]};
      module Geometry.Boolean.BooleanDifference cut;
      cut.target = previous; cut.tool = window.solid;
      append cut.solid to stages;
    }
    module Geometry.Fixtures.Components.ContactHoles drilled;
    drilled.solid = stages[2]; drilled.contacts = contacts;
    let List<Solid> solids = [labelGeometry(drilled.solid,"side/inner_panel")];
    for each z in [0 m,h * 0.94] {
      module Geometry.Fixtures.Components.OrientedBox flange;
      flange.frame = frame;
      flange.minimum = {coordinates: [l * 0.18,z,inputs.sheet]};
      flange.maximum = {coordinates: [l * 0.82,z + h * 0.04,45 mm]};
      append labelGeometry(flange.solid,"side/edge_stiffener") to solids;
    }
  }
}
