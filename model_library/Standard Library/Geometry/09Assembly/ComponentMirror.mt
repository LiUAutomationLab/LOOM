MT ComponentMirror {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Puts the image of parts of an assembly on the other side of a plane, from where they stand (after their mates). The images read the first parts, so they follow their mates, places and sizes; the first ones stay. The plane is a flat face clicked (faceAt on faceSolid), a plane, or a point and the direction it faces (nx, ny, nz); offset moves it out along that direction. hand opposite gives the mirror image: the opposite hand, a part of its own. copy gives the same part, the same way round, where the image is. turned gives the same part turned half round to face the first one."; useWhen "Use it in an assembly to put a part or a sub-assembly on the other side too: the left bracket from the right one, the second door, the legs of the far side. Inside a part, use MirrorSolid."; }
  outputs {
    value Plane plane source parameters.plane optional;
    value Solid faceSolid source parameters.faceSolid optional;
    value Point point source parameters.point optional;
    output List<Solid> images;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter String hand domain ["opposite", "copy", "turned"] default "opposite";
    parameter Plane plane optional;
    parameter Solid faceSolid optional;
    parameter List<Point> faceAt default [];
    parameter Point point optional;
    parameter Real nx default 1; parameter Real ny default 0; parameter Real nz default 0;
    parameter Length offset default 0 m;
  }
  steps {
    operation componentMirror;
  }
}
