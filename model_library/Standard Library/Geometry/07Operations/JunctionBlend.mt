MT JunctionBlend {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Joins bodies and rounds the seams where they meet: the target and the tool (or several tools) are fused, and every edge where they meet is filleted with radius, like the blend where two tubes join, a boss sits on a plate or a handle meets a body. For a radius that changes along the seam, pick points at on or near it and give radii, one for each: each corner of the seam takes the radius of the nearest picks (weighted by distance) and every seam edge runs smoothly between its ends, so the blend is continuous round a closed junction. Material is the target's."; useWhen "Use it to join a tube, boss, rib or handle to another body and round the junction in one step, with a constant or a varying radius, without picking the seam edges yourself."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid target required;
    parameter Solid tool optional;
    parameter List<Solid> tools default [];
    parameter Length radius domain [0.00001 m,1 m] default 0.003 m;
    parameter List<Point> at default [];
    parameter List<Length> radii default [];
  }
  algorithm {
    operation junctionBlend;
  }
}
