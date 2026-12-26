MT SkinBand {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The layer on a body's skin under an outline: what lies within thickness of the skin, outside the body or inside it, and within the body given as within (an outline extruded through the skin). Emboss adds it and Engrave takes it away when they follow a curved face. On a free form (a loft, a SubD body) its sides stand square to the skin; on other bodies they run along the extrusion."; useWhen "Use it for a pad, patch or recess that follows a curved face; for a raised or cut label use Emboss or Engrave with follow, which do this for you."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Solid within required;
    parameter Plane plane required;
    parameter Length thickness domain [0.000001 m,1 m] default 1 mm;
    parameter String side domain ["outside", "inside"] default "outside";
  }
  steps {
    operation skinBand;
  }
}
