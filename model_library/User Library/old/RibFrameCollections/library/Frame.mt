MT Frame {
  descriptor { version "0.9"; usage Template; }
  naturalLanguage { summary "Ordered reusable ribs and adjacent corner-to-corner rails; count and all geometry laws are authored in MT."; }
  methodSignature {
    value Integer ribCount source configuration.ribCount;
    value Length length source configuration.length;
    value Length width source configuration.width;
    value Length height source configuration.height;
    value Ratio centreY source configuration.centreY;
    value Ratio centreZ source configuration.centreZ;
    output List<Line> ribs source geometry.ribs;
    output List<Line> rails source geometry.rails;
    output Integer ribCount source collections.actualCount;
  }
  configuration {
    parameter Integer ribCount domain [2,64] default 7;
    parameter Length length domain [0.001 m,1000 m] default 8 m;
    parameter Length width domain [0.001 m,1000 m] default 4 m;
    parameter Length height domain [0.001 m,1000 m] default 3 m;
    parameter Ratio centreY domain [0,1] default 0.5;
    parameter Ratio centreZ domain [0,1] default 0.5;
  }
  collections {
    module Collections.Range indices { start = 0; step = 1; count = inputs.ribCount; };
    let Integer actualCount = count(collections.indices.values);
    let List<Length> positions = [];
    for each index in collections.indices.values {
      let Length position = inputs.length * index / (inputs.ribCount - 1);
      append position to positions;
    }
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    let List<Line> ribs = [];
    let List<Point> baseLeft = [];
    let List<Point> baseRight = [];
    let List<Point> topRight = [];
    let List<Point> topLeft = [];
    for each position in collections.positions {
      module old.RibFrameCollections.library.RectangularRib rib {
        position = position; width = inputs.width; height = inputs.height;
        centreY = inputs.centreY; centreZ = inputs.centreZ;
      };
      append rib.baseLeft to baseLeft;
      append rib.baseRight to baseRight;
      append rib.topRight to topRight;
      append rib.topLeft to topLeft;
      for each edge in rib.edges {
        append edge to ribs;
      }
    }
    let List<Line> rails = [];
    for each spanIndex in range(inputs.ribCount - 1) {
      module old.RibFrameCollections.library.ConnectRibs span {
        firstBaseLeft = geometry.baseLeft[spanIndex]; nextBaseLeft = geometry.baseLeft[spanIndex + 1];
        firstBaseRight = geometry.baseRight[spanIndex]; nextBaseRight = geometry.baseRight[spanIndex + 1];
        firstTopRight = geometry.topRight[spanIndex]; nextTopRight = geometry.topRight[spanIndex + 1];
        firstTopLeft = geometry.topLeft[spanIndex]; nextTopLeft = geometry.topLeft[spanIndex + 1];
      };
      for each rail in span.rails {
        append rail to rails;
      }
    }
  }
}
