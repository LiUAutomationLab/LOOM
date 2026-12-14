MT ImportSurfaceFile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads the faces of an IGES, BREP or STEP file kept inside the model library as one surface (sewn where the faces meet): for surface models that do not close into a solid. unit file (the default) trusts the unit the file declares; m or mm say what its numbers are, for a file that declares them wrongly."; useWhen "Use it to read IGES, BREP, or STEP files from the library as one sewn surface for models that do not close into a solid."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["file", "m", "mm", "cm", "in", "ft"] default "file";
  }
  algorithm {
    operation importSurfaceFile;
  }
}
