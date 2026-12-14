MT Web {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Web (plastic and cast parts): a thin wall thickness thick whose free edge is the open line through points, filled out from that line to the walls of the solid it meets and joined to them (Open CASCADE BRepFeat_MakeLinearForm). The points must lie in the plane, which is the web mid-plane. Draw the line across an inside corner for a gusset, or from wall to wall for one rib of a rib network. paths gives the free edge as curves instead of points (a sketch path or a polyline lying in the plane). direction normal instead grows the web from its free edge along the plane normal (the line thickened in the plane, thickness centred on it) until it meets the solid, like a rib standing on its sketch; flip grows it the other way along the normal (in the plane: the plane normal is turned round)."; useWhen "Use it to add a thin wall to a solid, starting from a line of points and filling out to the existing walls."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> points default [];
    parameter List<Curve> paths default [];
    parameter Plane plane required;
    parameter Length thickness domain [0.000001 m,1 m] default 2 mm;
    parameter String direction domain ["in plane", "normal"] default "in plane";
    parameter Boolean flip default false;
  }
  algorithm {
    operation web;
  }
}
