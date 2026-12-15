MT PartLink {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "What a part follows of its neighbour in an assembly: a corner, edge, flat face or axis of the neighbour, or a point, line or plane of a layout part, given as points in the part's own coordinates. The neighbour's face names find it, so it is the same one when the neighbour changes size. The part's place comes from its mates with the linked inputs at the values its own file keeps; when the part would move with the link, the build says so."; useWhen "Use it to hand an edge or face of one part to an input of another, as Bring in does while a part is edited in place."; }
  outputs {
    output List<Point> points;
  }
  parameters {
    parameter Solid part required;
    parameter Solid neighbour optional;
    parameter String take domain ["corner", "edge", "face", "axis"] default "edge";
    parameter List<String> faces default [];
    parameter Point near optional;
    parameter Point point optional;
    parameter Line line optional;
    parameter Plane plane optional;
    parameter List<Point> given default [];
    parameter String label default "";
  }
  steps {
    operation partLink;
  }
}
