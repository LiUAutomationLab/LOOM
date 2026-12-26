MT SubDSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "SubD (subdivision surface) modelling, as the Form workspace in other CAD programs: a coarse control cage of quads is smoothed into a solid. points are the cage's corners; faces lists four point numbers (from 0) for each quad, anticlockwise seen from outside, and the cage must be closed (every edge shared by two quads). The smooth shape stays inside the cage and is pulled toward wherever the cage is denser; move cage points to shape it. creases lists pairs of point numbers whose cage edges stay sharp (a flat base, a ridge, a lip). levels (0 to 4) is how far the cage is subdivided before it becomes B-spline patches: 2 is smooth for most shapes, more follows a dense cage more closely and is slower. The result is a closed solid that can be cut, filleted, shelled and exported like any other. weights makes a crease soft: 0 is smooth, 1 is sharp, one value for each crease pair. mirror (YZ, XZ or XY) takes a half cage, open along that plane, and mirrors it into the whole shape, so both sides stay the same. In the 3D view, Edit cage shows the cage: drag its points, edges and faces, insert a loop, crease an edge or mirror it."; useWhen "Use it for organic shapes that primitives, lofts and sweeps cannot make: figures and statues, heads and faces, animals, drapery, ergonomic handles and grips, smooth housings."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter List<Point> points required;
    parameter List<Integer> faces required;
    parameter List<Integer> creases default [];
    parameter List<Real> weights default [];
    parameter Integer levels domain [0,4] default 2;
    parameter String mirror domain ["", "YZ", "XZ", "XY"] default "";
  }
  steps {
    operation subdSolid;
  }
}
