MT ShapedTube {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A tube or bar along any path (a curve: a polyline, a spline, an arc; or a straight line given as line) whose cross-section is named and sized: section round, oval, aero (a teardrop, its round nose toward -width), rounded rectangle or rectangle, width across and height up. It can change along the path: endSection, endWidth and endHeight give the section at the end (empty or 0 keeps the start's), and the skin runs smoothly from one to the other: a tapered post, an oval tube that becomes round, a flattened or hydroformed tube, an aero blade. wall makes it hollow with the outline offset inward (0 is a solid bar). corner is the corner radius of a rounded rectangle. The width runs square to the path and to the up direction (upX, upY, upZ; Z by default), turned about the path by rotation; orientation follow turns the section with the path, fixed keeps its direction."; useWhen "Use it for a tube or bar whose section is not round, or whose size or shape changes along its length, such as a tapered, oval, aero or hydroformed tube, when you do not want to draw the sections yourself."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve path optional;
    parameter Line line optional;
    parameter String section domain ["round", "oval", "aero", "rounded rectangle", "rectangle"] default "round";
    parameter Length width domain [0.0005 m,5 m] default 0.03 m;
    parameter Length height domain [0 m,5 m] default 0 m;
    parameter String endSection domain ["", "round", "oval", "aero", "rounded rectangle", "rectangle"] default "";
    parameter Length endWidth domain [0 m,5 m] default 0 m;
    parameter Length endHeight domain [0 m,5 m] default 0 m;
    parameter Length wall domain [0 m,1 m] default 0 m;
    parameter Length corner domain [0 m,1 m] default 0 m;
    parameter Angle rotation domain [-360 deg,360 deg] default 0 deg;
    parameter String orientation domain ["follow", "fixed"] default "follow";
    parameter Real upX default 0;
    parameter Real upY default 0;
    parameter Real upZ default 1;
  }
  algorithm {
    operation shapedTube;
  }
}
