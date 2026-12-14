MT FaceCanvas {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A picture laid on a face to model over (a canvas outside a sketch): a photo, a scan or a drawing of the part, on the face nearest at and centred there. artwork is an image in the model library (PNG, JPEG, WebP, GIF or SVG), written as its library path such as User Library/Photos/side.jpg. width and height are its size on the face (a height of 0 keeps the picture's proportions), rotation turns it on the face and opacity fades it. It is a record on the part, not geometry, and it is not printed: unlike a decal it is left out of the Decals property and the decal list (reference, on by default; off makes it a printed decal). color is the colour of a text: picture. To trace it into a sketch, start the sketch on the same face; Sketch > Canvas lays a picture under a sketch instead."; useWhen "Place a photo or drawing on a face to model over, for printed logos or labels use SurfaceDecal."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
    parameter String artwork default "text:CANVAS";
    parameter Length width domain [0.001 m,5 m] default 0.1 m;
    parameter Length height domain [0 m,5 m] default 0 m;
    parameter Angle rotation domain [-360 deg,360 deg] default 0 deg;
    parameter Real opacity domain [0,1] default 0.5;
    parameter String color default "#111111";
    parameter Boolean reference default true;
  }
  algorithm {
    operation surfaceDecal;
  }
}
