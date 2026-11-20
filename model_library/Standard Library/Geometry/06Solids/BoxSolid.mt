MT BoxSolid {
  descriptor { usage Template; }
  naturalLanguage { summary "Construct an axis-aligned native box from two explicitly supplied corners."; }
  methodSignature {
    input Point minimum source configuration.minimum;
    input Point maximum source configuration.maximum;
    output Solid solid source algorithm.extruded.solid;
  }
  configuration {
    parameter Point minimum required;
    parameter Point maximum required;
  }
  algorithm {
    let List<Length> a = inputs.minimum.coordinates;
    let List<Length> b = inputs.maximum.coordinates;
    check a[0] < b[0] and a[1] < b[1] and a[2] < b[2];
    module Geometry.Profiles.ClosedPolygonProfile outline;
    outline.points = [{coordinates: [a[0],a[1],a[2]]},{coordinates: [b[0],a[1],a[2]]},{coordinates: [b[0],b[1],a[2]]},{coordinates: [a[0],b[1],a[2]]}];
    module Geometry.Solids.ExtrudeClosedProfile extruded;
    extruded.profile = outline.profile; extruded.plane = {origin: a, normal: [0,0,1]}; extruded.distance = b[2] - a[2];
  }
}
