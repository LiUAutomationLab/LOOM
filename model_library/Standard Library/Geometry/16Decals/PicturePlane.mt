MT PicturePlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A photo or drawing standing in the 3D view to model over, kept with the file. One for each of front, side and top gives the three pictures a designer works between. artwork is an image in the model library (PNG, JPEG, WebP, GIF or SVG), written as its library path. view is the side it is looked at from; across and up move its middle in that view, behind moves it away from you, so that the model stands in front of it. width is its real width; or give knownLength, the real length of something in it, with knownShare, the part of the picture's width that thing takes (0 to 1). opacity fades it. It is not geometry: it adds no body and is not printed or exported. A sketch can be drawn on plane."; useWhen "Use it to model from photos or drawings of more than one side. For a picture under one sketch use Sketch > Canvas, on a face Canvas."; }
  outputs {
    output Plane plane;
    output Length width;
  }
  parameters {
    parameter String artwork required;
    parameter String view domain ["front", "back", "right", "left", "top", "bottom"] default "front";
    parameter Length width domain [0.001 m,100 m] default 0.1 m;
    parameter Length height domain [0 m,100 m] default 0 m;
    parameter Length knownLength domain [0 m,100 m] default 0 m;
    parameter Real knownShare domain [0,1] default 0;
    parameter Length across domain [-100 m,100 m] default 0 m;
    parameter Length up domain [-100 m,100 m] default 0 m;
    parameter Length behind domain [-100 m,100 m] default 0 m;
    parameter Angle rotation domain [-360 deg,360 deg] default 0 deg;
    parameter Real opacity domain [0,1] default 0.5;
  }
  steps {
    operation picturePlane;
  }
}
