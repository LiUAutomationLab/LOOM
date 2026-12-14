MT CornerRelief {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal corner relief, as SolidWorks' Corner Relief: at each corner of the base where the bends of two flanges meet (an open corner), a relief is cut so the corner can be bent without tearing. rectangular takes out the corner of the base size in along both edges and the ends of both bends up to where the flanges' flat walls start; round is a hole round the corner of radius bend radius + thickness + size; tear is a slit on the corner's bisector; constant width is that slit size wide; obround is the rectangular relief with its inside end rounded (a quarter circle of radius size round the corner). Put a point at or near each corner, or set allCorners to relieve every corner of the base where two bends meet (SolidWorks' Collect all corners). The flat pattern carries the relief into both bend zones."; useWhen "Use it after flanging two edges that meet at a corner, when the flanges were made without a relief there."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at default [];
    parameter String shape domain ["rectangular", "round", "tear", "obround", "constant width"] default "rectangular";
    parameter Length size domain [0.00001 m,0.1 m] default 0.002 m;
    parameter Boolean allCorners default false;
  }
  algorithm {
    operation sheetCornerRelief;
  }
}
