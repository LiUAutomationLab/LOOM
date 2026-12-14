MT TextProfile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Text as a closed profile: the outlines of the letters (Open CASCADE text builder with a system font: Arial, Segoe UI or DejaVu Sans unless one is named), capital letters height tall, the baseline starting at the plane origin along the plane's first axis. Feed it to Extrude, Emboss or Engrave for raised or cut lettering; width is how long the line of text is. align (left, centre, right) and valign (baseline, bottom, middle, top) set where the text sits on the plane origin; spacing scales the advance from letter to letter and lineSpacing the distance between lines (a line break in the text starts a new line). Inside a Sketch the same text is the statement text NAME P H followed by the words in double quotes."; useWhen "Use it to create closed letter outlines on a plane for extrusion or reference, rather than drawing individual lines in a Sketch."; }
  methodSignature {
    values configuration;
    output ClosedProfile profile;
    output Length width;
  }
  configuration {
    parameter Plane plane required;
    parameter String text required;
    parameter Length height domain [0.0001 m,10 m] default 10 mm;
    parameter String font default "";
    parameter Angle angle default 0 deg;
    parameter String align domain ["left", "centre", "right"] default "left";
    parameter String valign domain ["baseline", "bottom", "middle", "top"] default "baseline";
    parameter Real spacing domain [0.1,10] default 1;
    parameter Real lineSpacing domain [0.1,10] default 1;
  }
  algorithm {
    operation textProfile;
  }
}
