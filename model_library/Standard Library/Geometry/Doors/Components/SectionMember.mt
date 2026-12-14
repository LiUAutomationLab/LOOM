MT SectionMember {
  descriptor { usage Template; }
  naturalLanguage { summary "Extrude an MT-authored angle or channel cross-section, or cut a hollow rectangular tube. No door dimensions are embedded in the backend."; }
  methodSignature {
    input String profile source configuration.profile;
    input Length width source configuration.width;
    input Length depth source configuration.depth;
    input Length gauge source configuration.gauge;
    input Length length source configuration.length;
    output Solid solid source algorithm.result;
  }
  configuration {
    parameter String profile default "Angle";
    parameter Length width default 140 mm;
    parameter Length depth default 90 mm;
    parameter Length gauge default 5 mm;
    parameter Length length default 4 m;
  }
  algorithm {
    check inputs.length > 0 m and inputs.gauge > 0 m and 2 * inputs.gauge < inputs.width and 2 * inputs.gauge < inputs.depth;
    check inputs.profile == "Angle" or inputs.profile == "Channel" or inputs.profile == "Tube";
    let List<Solid> solids = [];
    if inputs.profile == "Tube" {
      module Geometry.Solids.BoxSolid outer;
      outer.minimum = {coordinates: [0 m,0 m,0 m]}; outer.maximum = {coordinates: [inputs.width,inputs.depth,inputs.length]};
      module Geometry.Solids.BoxSolid bore;
      bore.minimum = {coordinates: [inputs.gauge,inputs.gauge,-1 mm]}; bore.maximum = {coordinates: [inputs.width-inputs.gauge,inputs.depth-inputs.gauge,inputs.length+1 mm]};
      module Geometry.Boolean.BooleanDifference tube;
      tube.target = outer.solid; tube.tool = bore.solid;
      append tube.solid to solids;
    } else {
      let List<Point> points = if inputs.profile == "Angle" then [
        {coordinates:[0 m,0 m,0 m]},{coordinates:[inputs.width,0 m,0 m]},{coordinates:[inputs.width,inputs.gauge,0 m]},
        {coordinates:[inputs.gauge,inputs.gauge,0 m]},{coordinates:[inputs.gauge,inputs.depth,0 m]},{coordinates:[0 m,inputs.depth,0 m]}]
        else [{coordinates:[0 m,0 m,0 m]},{coordinates:[inputs.width,0 m,0 m]},{coordinates:[inputs.width,inputs.gauge,0 m]},
        {coordinates:[inputs.gauge,inputs.gauge,0 m]},{coordinates:[inputs.gauge,inputs.depth-inputs.gauge,0 m]},
        {coordinates:[inputs.width,inputs.depth-inputs.gauge,0 m]},{coordinates:[inputs.width,inputs.depth,0 m]},{coordinates:[0 m,inputs.depth,0 m]}];
      module Geometry.Profiles.ClosedPolygonProfile section;
      section.points = points;
      module Geometry.Solids.ExtrudeClosedProfile bar;
      bar.profile = section.profile; bar.plane = {origin:[0 m,0 m,0 m],normal:[0,0,1]}; bar.distance = inputs.length;
      append bar.solid to solids;
    }
    let Solid result = solids[0];
  }
}
