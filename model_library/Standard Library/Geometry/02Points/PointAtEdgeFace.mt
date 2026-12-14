MT PointAtEdgeFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Where an edge of one solid pierces a face of another (Open CASCADE GeomAPI_IntCS on the face own surface, kept inside the face): at is a point on the edge, target the other solid (leave it unset for the same solid) and targetAt a point on its face. The crossing nearest the edge pick is taken; count says how many there are. The point carries the face normal there."; useWhen "Use it to find where an edge of one solid pierces a face of another solid."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value List<Point> at source configuration.at;
    value Solid target source configuration.target optional;
    value List<Point> targetAt source configuration.targetAt;
    output Point point;
    output Integer count;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Solid target optional;
    parameter List<Point> targetAt required;
  }
  algorithm {
    operation pointAtEdgeFace;
  }
}
