MT FaceAppearance {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A colour on chosen faces of a part: put a point on each face to colour (at), or name the faces by words (selector: all, planar, curved, cylindrical, top, bottom, vertical, horizontal, normal:+z ...; several with commas), which still finds them when sizes change; colour is #rrggbb or a name (red, green, blue, yellow, orange, black, white, grey, silver, gold, brown, purple). The faces keep their colour through later features named by the same points; the material colour stays on the rest. STEP files written by LOOM carry each face's colour (XCAF), and the 3MF sent to a slicer colours its triangles per face. The 3D view draws each face in its own colour. finish gives the faces a metal finish of their own: polished, brushed metal (straight lines along the face, or round it on a round face), sunray brushed (lines from the middle, as on a watch dial) or circular brushed (rings, as turned); with colour empty they keep the colour the part has at that step, so assign the material first. A finish is how the face looks: the roughness a maker must reach goes in SurfaceFinish, and STEP carries the colour only. colour may also name a material (Brass, Oak): its colour goes on the faces, a library entry put on faces only. opacity below 1 makes the faces see-through in exports that carry it."; useWhen "Use it to colour specific faces of a solid, or to polish some faces and brush others, unlike BodyAppearance which colours the entire part."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at default [];
    parameter String selector default "";
    parameter String colour default "#d23c32";
    parameter String baseColorMap default "";
    parameter String roughnessMap default "";
    parameter String metalnessMap default "";
    parameter String normalMap default "";
    parameter String finish default "";
    parameter Real opacity domain [0.01,1] default 1;
  }
  steps {
    operation faceAppearance;
  }
}
