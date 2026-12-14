MT FaceAppearance {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A colour on chosen faces of a part: put a point on each face to colour (at); colour is #rrggbb or a name (red, green, blue, yellow, orange, black, white, grey, silver, gold, brown, purple). The faces keep their colour through later features named by the same points; the material colour stays on the rest. STEP files written by MT Studio carry each face's colour (XCAF), and the 3MF sent to a slicer colours its triangles per face. The 3D view still draws the part in its material colour. colour may also name a material (Brass, Oak): its colour goes on the faces, a library entry put on faces only. opacity below 1 makes the faces see-through in exports that carry it."; useWhen "Use it to colour specific faces of a solid, unlike BodyAppearance which colours the entire part."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String colour default "#d23c32";
    parameter String baseColorMap default "";
    parameter String roughnessMap default "";
    parameter String metalnessMap default "";
    parameter String normalMap default "";
    parameter Real opacity domain [0.01,1] default 1;
  }
  algorithm {
    operation faceAppearance;
  }
}
