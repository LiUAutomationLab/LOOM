MT FloorAssembly {
  descriptor { usage Template; }
  naturalLanguage { summary "Representative BIW floor: formed tunnel sheet, four conceptual crossmember halves and real datum holes. All fixture contacts derive from panel dimensions."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length tunnelHeight source configuration.tunnelHeight;
    input Length sheet source configuration.sheet;
    output List<Solid> solids source algorithm.solids;
    output List<FixtureContact> contacts source algorithm.contacts;
  }
  configuration {
    parameter Length length default 2.4 m;
    parameter Length width default 1.45 m;
    parameter Length height default 0.65 m;
    parameter Length tunnelHeight default 0.22 m;
    parameter Length sheet default 3 mm;
  }
  algorithm {
    check inputs.length >= 1.5 m and inputs.width >= 1 m and inputs.tunnelHeight >= 80 mm;
    let Length w = inputs.width / 2; let Length tw = inputs.width * 0.12; let Length h = inputs.tunnelHeight; let Length t = inputs.sheet;
    let List<FixtureContact> contacts = [
      {name: "floor_support_1",role: "support",frame: {origin: {coordinates: [inputs.length * 0.15,inputs.width * -0.35,inputs.height - inputs.sheet]},axes: [[0,1,0],[-1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_support_2",role: "support",frame: {origin: {coordinates: [inputs.length * 0.5,inputs.width * -0.35,inputs.height - inputs.sheet]},axes: [[0,1,0],[-1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_support_3",role: "support",frame: {origin: {coordinates: [inputs.length * 0.85,inputs.width * -0.35,inputs.height - inputs.sheet]},axes: [[0,1,0],[-1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_support_4",role: "support",frame: {origin: {coordinates: [inputs.length * 0.25,inputs.width * 0.35,inputs.height - inputs.sheet]},axes: [[0,-1,0],[1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_support_5",role: "support",frame: {origin: {coordinates: [inputs.length * 0.75,inputs.width * 0.35,inputs.height - inputs.sheet]},axes: [[0,-1,0],[1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_locator_1",role: "locator",frame: {origin: {coordinates: [inputs.length * 0.25,-inputs.width * 0.35,inputs.height - inputs.sheet]},axes: [[0,1,0],[-1,0,0],[0,0,1]]},holeRadius: 8 mm},
      {name: "floor_locator_2",role: "locator",frame: {origin: {coordinates: [inputs.length * 0.75,-inputs.width * 0.35,inputs.height - inputs.sheet]},axes: [[0,1,0],[-1,0,0],[0,0,1]]},holeRadius: 8 mm},
      {name: "floor_clamp_1",role: "clamp",frame: {origin: {coordinates: [inputs.length * 0.2,inputs.width * 0.42,inputs.height]},axes: [[0,-1,0],[1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_clamp_2",role: "clamp",frame: {origin: {coordinates: [inputs.length * 0.5,inputs.width * 0.42,inputs.height]},axes: [[0,-1,0],[1,0,0],[0,0,1]]},holeRadius: 0 m},
      {name: "floor_clamp_3",role: "clamp",frame: {origin: {coordinates: [inputs.length * 0.8,inputs.width * 0.42,inputs.height]},axes: [[0,-1,0],[1,0,0],[0,0,1]]},holeRadius: 0 m}
    ];
    module Geometry.Profiles.ClosedPolygonProfile section;
    section.points = [{coordinates: [0 m,-w,-t]},{coordinates: [0 m,-tw + t,-t]},{coordinates: [0 m,-tw + t,h - t]},{coordinates: [0 m,tw - t,h - t]},{coordinates: [0 m,tw - t,-t]},{coordinates: [0 m,w,-t]},{coordinates: [0 m,w,0 m]},{coordinates: [0 m,tw,0 m]},{coordinates: [0 m,tw,h]},{coordinates: [0 m,-tw,h]},{coordinates: [0 m,-tw,0 m]},{coordinates: [0 m,-w,0 m]}];
    module Geometry.Solids.ExtrudeClosedProfile floor;
    floor.profile = section.profile; floor.plane = {origin: [0 m,0 m,0 m],normal: [1,0,0]}; floor.distance = inputs.length;
    module Geometry.Solids.PlaceSolidInXY raised;
    raised.solid = floor.solid; raised.origin = {coordinates: [0 m,0 m,inputs.height]};
    module Geometry.Fixtures.Components.ContactHoles drilled;
    drilled.solid = raised.solid; drilled.contacts = contacts;
    let List<Solid> solids = [labelGeometry(drilled.solid,"floor/panel")];
    for each x in [0.33,0.66] {
      for each side in [-1,1] {
        module Geometry.Solids.BoxSolid reinforcement;
        reinforcement.minimum = {coordinates: [x * inputs.length - 30 mm,if side < 0 then -w else tw + t,inputs.height - 65 mm]};
        reinforcement.maximum = {coordinates: [x * inputs.length + 30 mm,if side < 0 then -tw - t else w,inputs.height - t]};
        append labelGeometry(reinforcement.solid,"floor/crossmember") to solids;
      }
    }
  }
}
