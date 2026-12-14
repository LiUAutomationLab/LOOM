MT SocketRow {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Six 3/8 inch drive sockets (10, 12, 13, 14, 17 and 19 mm) standing in a row along +X, the first on the origin, nut ends up. One Socket per size, made in a loop over lists of sizes and positions. The row is about 144 mm long and 28 mm wide."; }
  methodSignature {
    output List<Solid> sockets source algorithm.sockets;
  }
  configuration {
  }
  algorithm {
    let List<Length> sizes = [10 mm, 12 mm, 13 mm, 14 mm, 17 mm, 19 mm];
    let List<Length> places = [0 mm, 21 mm, 43 mm, 66 mm, 92 mm, 121 mm];
    let List<Solid> sockets = [];
    for each i in range(6) {
      module ToolBox.library.Socket socket;
      socket.size = sizes[i];
      module Geometry.Operations.TranslateSolid placed;
      placed.solid = socket.solid;
      placed.dx = places[i];
      append placed.solid to sockets;
    }
  }
}
