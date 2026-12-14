MT CornerTrim {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal corner trim, as SolidWorks' Corner Trim: cuts made on the flat pattern only, the folded part left as it is. kind circular or square cuts a relief of radius (or half side) size at each point in at, or with no points at both ends of every bend line; round or chamfer breaks the flat outline's corners nearest the points by size. Points are given where they lie on the flat pattern. The flat pattern, its DXF and its cut-list properties then have the trims."; useWhen "Use it for reliefs or broken corners the laser cuts in the blank but the folded model does not need to show."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at optional;
    parameter String kind domain ["circular", "square", "round", "chamfer"] default "circular";
    parameter Length size domain [0.00001 m,0.1 m] default 0.001 m;
  }
  algorithm {
    operation sheetCornerTrim;
  }
}
