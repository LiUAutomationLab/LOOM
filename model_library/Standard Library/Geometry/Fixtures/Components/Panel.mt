MT Panel {
  descriptor { usage Template; }
  naturalLanguage { summary "Straight-edge sheet outline with native thickness and explicit rigid placement."; }
  methodSignature {
    input List<Point> outline source configuration.outline;
    input Length thickness source configuration.thickness;
    input RigidFrame frame source configuration.frame;
    output Solid solid source algorithm.placed.solid;
  }
  configuration {
    parameter List<Point> outline required;
    parameter Length thickness default 3 mm;
    parameter RigidFrame frame required;
  }
  algorithm {
    module Geometry.Profiles.ClosedPolygonProfile profile;
    profile.points = inputs.outline;
    module Geometry.Solids.ExtrudeClosedProfile extruded;
    extruded.profile = profile.profile; extruded.plane = {origin: [0 m,0 m,0 m],normal: [0,0,1]}; extruded.distance = inputs.thickness;
    module Geometry.Solids.PlaceSolidInFrame placed;
    placed.solid = extruded.solid; placed.origin = inputs.frame.origin; placed.axes = inputs.frame.axes;
  }
}
