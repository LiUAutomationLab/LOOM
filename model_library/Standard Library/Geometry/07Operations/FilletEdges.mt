MT FilletEdges {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  about { summary "Rounds the selected edges of a solid with a radius; a tangent chain of edges is rounded together. continuity G2 gives the round the curvature of the faces beside it, so no line shows in a glossy part: on straight edges and circles, and on a curved rim that runs on all round (round its corners first). chordWidth (not 0) sizes the fillet by its width straight across, from one tangent line to the other, instead of by radius: each edge gets the radius that gives that width at the angle between its faces (0, the default, uses radius; not with keep features, G2, miter or rolling ball). profile conic makes the cross-section a conic instead of a circular arc, ending where a round of that radius would touch the faces; rho sets how full it is (0.5 a parabola; less flatter, more fuller; 0.414 is the circle at a right angle); straight edges and circular rims between flat faces only, not with keep features, G2 or rolling ball."; useWhen "Round selected edges with one constant radius; for a radius that changes along the edge use FilletEdgesVariable."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Length radius domain [0.000001 m,100 m] default 0.005 m;
    parameter String selector default "all";
    parameter String continuity domain ["G1", "G2"] default "G1";
    parameter String corner domain ["automatic", "rolling ball", "miter"] default "automatic";
    parameter Boolean tangentChain default true;
    parameter List<Point> at default [];
    parameter List<Point> except default [];
    parameter List<Solid> keepFeatures default [];
    parameter List<Solid> keepCuts default [];
    parameter Length chordWidth domain [0 m,10 m] default 0 mm;
    parameter String profile domain ["circular", "conic"] default "circular";
    parameter Real rho domain [0.01,0.99] default 0.5;
  }
  steps {
    operation filletEdges;
  }
}
