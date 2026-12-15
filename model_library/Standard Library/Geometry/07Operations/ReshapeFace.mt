MT ReshapeFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Reshape face: the face at names (one point on it) is rebuilt as a smooth surface through its own edges and the points in through (Open CASCADE BRepOffsetAPI_MakeFilling), put in the solid in place of the old face (BRepTools_ReShape) and sewn closed again. A flat lid domed through a point, a panel bulged, a face pulled in."; useWhen "Use it to rebuild a face as a smooth surface passing through specific points, for a flat swap use ReplaceFace."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter List<Point> through required;
  }
  steps {
    operation reshapeFace;
  }
}
