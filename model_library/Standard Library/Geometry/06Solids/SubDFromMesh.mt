MT SubDFromMesh {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A smooth SubD body fitted over a closed scan: a box cage of countX by countY by countZ faces pulled onto the scan. The body is smooth everywhere and has few control points; points and faces are its cage, to copy into a SubD solid and change by hand. deviation is the mean distance from the scan."; useWhen "Use it to turn a scanned blob (a hand grip, an ear piece, a clay model) into a clean solid. Line the scan up first, and give more faces along the directions with more detail."; }
  outputs {
    output Solid solid;
    output List<Point> points;
    output List<Integer> faces;
    output Length deviation;
  }
  parameters {
    parameter Surface mesh required;
    parameter Integer countX domain [1,12] default 4;
    parameter Integer countY domain [1,12] default 4;
    parameter Integer countZ domain [1,12] default 3;
  }
  steps {
    operation subdFromMesh;
  }
}
