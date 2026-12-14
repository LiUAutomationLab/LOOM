MT ClosedCorner {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal closed corner, as SolidWorks' Closed Corner: closes the corner between two flanges made by separate features (two Edge flanges on edges that meet, say). at names the flanges in pairs: a click on the flat face of the flange to extend, then one on the flange it meets; more pairs close more corners. Both flanges run on into the corner and are cut apart there. kind butt mitres them on the plane between them, gap apart; overlap runs the first flange on over the end of the second, to its outside face (ratio 1) or ratio of the way across its thickness, the second stopping gap short of the first's inside face; underlap is the other way round. The bends are mitred in every case. The two flanges need the same angle and bend radius and must bend the same way. The flat pattern, its DXF and the bend table follow: each flange's blank runs into the corner as far as the folded flange does."; useWhen "Use it to close a box corner between flanges added one at a time, where a single Edge flange with corner closed cannot be used."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter List<Point> at required;
    parameter String kind domain ["butt", "overlap", "underlap"] default "butt";
    parameter Length gap domain [0 m,0.01 m] optional;
    parameter Real ratio domain [0,1] default 1;
  }
  algorithm {
    operation closedCorner;
  }
}
