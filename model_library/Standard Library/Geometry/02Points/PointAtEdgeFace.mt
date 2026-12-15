MT PointAtEdgeFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Where an edge of one solid pierces a face of another (Open CASCADE GeomAPI_IntCS on the face own surface, kept inside the face): at is a point on the edge, target the other solid (leave it unset for the same solid) and targetAt a point on its face. The crossing nearest the edge pick is taken; count says how many there are. The point carries the face normal there."; useWhen "Use it to find where an edge of one solid pierces a face of another solid."; }
  outputs {
    value Solid solid source parameters.solid;
    value List<Point> at source parameters.at;
    value Solid target source parameters.target optional;
    value List<Point> targetAt source parameters.targetAt;
    output Point point;
    output Integer count;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Solid target optional;
    parameter List<Point> targetAt required;
  }
  steps {
    operation pointAtEdgeFace;
  }
}
