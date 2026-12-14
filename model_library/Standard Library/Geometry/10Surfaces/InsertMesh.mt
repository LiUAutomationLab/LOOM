MT InsertMesh {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Shows a mesh file kept inside the model library (STL, OBJ, glTF, GLB, PLY or 3MF, for example User Library/Scans/part.stl) as it is: its triangles, area, and the volume it encloses when it is watertight. Use ConvertMesh to make it a solid. unit says what the numbers in the file are (m, mm, cm, in or ft). upAxis Y turns a Y-up file (glTF, many scanners) so its up is Z. origin centre moves the middle of its box to the origin, base the middle of its bottom. creaseAngle shades edges that bend more than it sharp and the gentler ones smooth (0: smooth everywhere, as before)."; useWhen "Use it to display a mesh file from the library as a surface, keeping its triangles and area."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["m", "mm", "cm", "in", "ft"] default "mm";
    parameter String upAxis domain ["Z", "Y"] default "Z";
    parameter String origin domain ["file", "centre", "base"] default "file";
    parameter Angle creaseAngle domain [0 deg,180 deg] default 0 deg;
  }
  algorithm {
    operation insertMesh;
  }
}
