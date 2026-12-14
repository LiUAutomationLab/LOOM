MT PointAtEdgePlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Where an edge of a solid pierces a plane (Open CASCADE GeomAPI_IntCS): at is a point on the edge. extend lets the edge run on past its ends to reach the plane. When it crosses more than once the crossing nearest the pick is taken; count says how many crossings there are. The point carries the plane normal as its direction."; useWhen "Pick it to find where a solid's edge crosses a plane; for an edge crossing another solid's face use PointAtEdgeFace."; }
  methodSignature {
    values configuration;
    output Point point;
    output Integer count;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Plane plane required;
    parameter Boolean extend default false;
  }
  algorithm {
    operation pointAtEdgePlane;
  }
}
