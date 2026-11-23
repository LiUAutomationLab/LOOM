MT RailAssembly {
  descriptor { usage Template; }
  naturalLanguage { summary "Representative kinked BIW longitudinal channel with bottom, closing panel, webs, flanges and real datum holes. Its centreline law also positions every fixture contact."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length bend source configuration.bend;
    input Length height source configuration.height;
    input Length railHeight source configuration.railHeight;
    input Length sheet source configuration.sheet;
    output List<Solid> solids source algorithm.solids;
    output List<FixtureContact> contacts source algorithm.contacts;
  }
  configuration {
    parameter Length length default 1.8 m;
    parameter Length width default 0.18 m;
    parameter Length bend default 0.3 m;
    parameter Length height default 0.6 m;
    parameter Length railHeight default 0.12 m;
    parameter Length sheet default 3 mm;
  }
  algorithm {
    check inputs.length >= 1 m and inputs.width >= 0.12 m and inputs.bend >= 0 m;
    let Length l = inputs.length; let Length w = inputs.width; let Length b = inputs.bend; let Length z = inputs.height;
    let RigidFrame frame = {origin: {coordinates: [0 m,0 m,z]},axes: [[1,0,0],[0,1,0],[0,0,1]]};
    let List<FixtureContact> contacts = [];
    for each i in range(7) {
      let Real f = [0.12,0.5,0.88,0.28,0.72,0.38,0.62][i];
      let Length cy = if f <= 0.5 then b * f * 0.4 else b * (0.2 + (f - 0.5) * 1.6);
      let String role = if i < 3 then "support" else (if i < 5 then "locator" else "clamp");
      let Length y = cy + (if i < 5 then 0 m else w / 2 + 20 mm);
      let Length cz = if i < 5 then z else z + inputs.railHeight + inputs.sheet;
      append {name: indexedName("rail_" + role + "_",i),role: role,frame: {origin: {coordinates: [l * f,y,cz]},axes: (if i < 5 then [[0,1,0],[-1,0,0],[0,0,1]] else [[0,-1,0],[1,0,0],[0,0,1]])},holeRadius: (if role == "locator" then 8 mm else 0 m)} to contacts;
    }
    module Geometry.Fixtures.Components.Panel bottom;
    bottom.frame = frame; bottom.thickness = inputs.sheet;
    bottom.outline = [{coordinates: [0 m,-w / 2,0 m]},{coordinates: [l / 2,b * 0.2 - w / 2,0 m]},{coordinates: [l,b - w / 2,0 m]},{coordinates: [l,b + w / 2,0 m]},{coordinates: [l / 2,b * 0.2 + w / 2,0 m]},{coordinates: [0 m,w / 2,0 m]}];
    module Geometry.Fixtures.Components.ContactHoles drilled;
    drilled.solid = bottom.solid; drilled.contacts = contacts;
    let List<Solid> solids = [labelGeometry(drilled.solid,"rail/bottom")];
    module Geometry.Solids.PlaceSolidInXY closingPanel;
    closingPanel.solid = bottom.solid; closingPanel.origin = {coordinates: [0 m,0 m,inputs.railHeight + inputs.sheet]};
    append labelGeometry(closingPanel.solid,"rail/closing_panel") to solids;
    for each side in [-1,1] {
      let Length outer = side * w / 2; let Length inner = outer - side * inputs.sheet;
      module Geometry.Fixtures.Components.Panel web;
      web.frame = frame; web.thickness = inputs.railHeight;
      web.outline = [{coordinates: [0 m,outer,0 m]},{coordinates: [l / 2,b * 0.2 + outer,0 m]},{coordinates: [l,b + outer,0 m]},{coordinates: [l,b + inner,0 m]},{coordinates: [l / 2,b * 0.2 + inner,0 m]},{coordinates: [0 m,inner,0 m]}];
      append labelGeometry(web.solid,if side < 0 then "rail/web/right" else "rail/web/left") to solids;
      module Geometry.Planes.ComposeFrame flangeFrame;
      flangeFrame.parent = frame; flangeFrame.origin = {coordinates: [0 m,0 m,inputs.railHeight]};
      module Geometry.Fixtures.Components.Panel flange;
      flange.frame = flangeFrame.frame; flange.thickness = inputs.sheet;
      flange.outline = [{coordinates: [0 m,outer,0 m]},{coordinates: [l / 2,b * 0.2 + outer,0 m]},{coordinates: [l,b + outer,0 m]},{coordinates: [l,b + outer + side * 40 mm,0 m]},{coordinates: [l / 2,b * 0.2 + outer + side * 40 mm,0 m]},{coordinates: [0 m,outer + side * 40 mm,0 m]}];
      append labelGeometry(flange.solid,if side < 0 then "rail/flange/right" else "rail/flange/left") to solids;
    }
  }
}
