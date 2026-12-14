MT BentTube {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A round tube or pipe along a polyline of points, with a bend of one radius at each interior point. wall 0 makes a solid rod. The cut list length is the developed length (straights plus bend arcs), and the Tube bends export gives, for each bend, the straight before it, the rotation of its plane and the bend angle, as a tube bender reads them. The radius must be at least the tube radius, and the bends must fit between the points. path (a sketch path or 3D sketch of straight lines) gives the corners instead of points: each corner of the path is a bend."; useWhen "Use it to create a round tube along a polyline with one constant bend radius at each interior point."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<Point> points default [];
    parameter Length diameter domain [0.001 m,1 m] default 0.025 m;
    parameter Length wall domain [0 m,0.1 m] default 0.002 m;
    parameter Length radius domain [0.001 m,5 m] default 0.05 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Curve path optional;
  }
  algorithm {
    operation bentTube;
  }
}
