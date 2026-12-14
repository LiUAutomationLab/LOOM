MT SurfaceDecal {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Printed artwork on a face: a logo, a label or marketing text. It is a record on the part, not geometry, so the body, its volume and its mass do not change; the 3D view draws it just above the face, the bill of materials lists it in the part's Decals property, and Production > Decal list gives the print shop each decal's artwork, size and place. at is a point on the face (the face nearest it is used) and the decal is centred there. artwork is either text, written text:SALE 20%, or an image in the model library (PNG, JPEG, WebP, GIF or SVG), written as its library path such as User Library/Brand/logo.svg. width and height are the printed size; a height of 0 keeps the artwork's own proportions. rotation turns it on the face, opacity is 0 to 1, and color is the text colour (images keep their own). Several decals on one part are chained: feed one's solid into the next. Raised or cut logos are geometry: use Emboss or Engrave. reference makes it a canvas to model over instead (FaceCanvas): drawn on the face, but not printed, so it is left out of the Decals property and the decal list."; useWhen "Place a logo, label, or marketing text on a solid face; for a photo or scan to model over, use FaceCanvas."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
    parameter String artwork default "text:LOGO";
    parameter Length width domain [0.001 m,5 m] default 0.04 m;
    parameter Length height domain [0 m,5 m] default 0 m;
    parameter Angle rotation domain [-360 deg,360 deg] default 0 deg;
    parameter Real opacity domain [0,1] default 1;
    parameter String color default "#111111";
    parameter Boolean reference default false;
  }
  algorithm {
    operation surfaceDecal;
  }
}
