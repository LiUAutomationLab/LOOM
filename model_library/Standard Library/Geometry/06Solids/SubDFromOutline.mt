MT SubDFromOutline {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "SubD from an outline, as other CAD programs start a Form body from a sketch: a flat closed outline (points in order on one plane, not repeated) is made thickness thick, centred on its plane along the normal nx, ny, nz, and smoothed into an organic solid. The quad cage is made for you: the outline is split into triangles and each into quads, and the sides have layers rows. The smooth shape stays inside the outline and the thickness, its rims rounded; sharpRim keeps the outline's two rims sharp (a flat-sided carving with crisp edges). levels as for SubDSolid. Any simple outline works, convex or not (a horse's head, a hand, a leaf, a handle)."; useWhen "Use it for an organic, carved or sculpted body you can draw as a side view: a chess knight's head, an animal or figure in relief, a grip or handle, a leaf; when you need to shape it in all three directions, use SubDSolid with your own cage."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter List<Point> points required;
    parameter Real nx default 0;
    parameter Real ny default 1;
    parameter Real nz default 0;
    parameter Length thickness domain [0.0001 m,10 m] required;
    parameter Integer layers domain [1,8] default 2;
    parameter Integer levels domain [0,4] default 2;
    parameter Boolean sharpRim default false;
  }
  algorithm {
    operation subdFromOutline;
  }
}
