MT OffsetOnSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A curve moved sideways over a skin by a distance measured along the skin, so the gap stays even on a curved part. The skin is a body or a surface, and the curve must lie on it. flip moves it to the other side. deviation is how far it lies from the skin."; useWhen "Use it for a groove, a trim line or a border that runs beside a seam or an edge on a curved skin."; }
  outputs {
    output Curve curve;
    output Length length;
    output Length deviation;
  }
  parameters {
    parameter Curve curve required;
    parameter Solid solid optional;
    parameter Surface surface optional;
    parameter Length distance domain [0.00001 m,1 m] default 5 mm;
    parameter Boolean flip default false;
  }
  steps {
    operation offsetOnSurface;
  }
}
