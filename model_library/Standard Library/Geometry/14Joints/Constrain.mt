MT Constrain {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Constrain: one mate between a face or edge picked on the part (fromPoint, fromEntity) and one picked on the parent (toPoint, toEntity), solved by the smallest move of the part. kind coincident puts flat faces against each other (flip: flush), an axis into a plane or onto an axis, a point onto a face; distance does the same at a gap; angle sets the angle between the faces (0 is face against face) or the axes; parallel and perpendicular only turn the part; tangent puts a cylinder or sphere on a face or against another cylinder; concentric lines up round faces and circular edges. insert puts a circular rim of the part onto a circular rim of the parent (axes in line, rim centres together, distance out along the parent's axis), as a pin goes into a hole; flush puts two flat faces in one plane facing the same way, distance apart along the normal. Chain several Constrain modules to fix more of the part: each keeps what the earlier ones set when it can. axisEnds picks (new inserts): when both picks are round (a round face, a hole, a circular rim) the clicks choose the way round instead of flip: the end of the part nearest its click goes in first, into the opening of the parent nearest its click; flat faces still follow flip. start (12 numbers, a 3 x 4 move; the 3D view's drag writes it) is where the solve starts from: the part moved by it from where it is drawn, picks still made on the part as drawn; empty: from where it is drawn. Advanced kinds: symmetric makes the part's face or axis the mirror image of the parent's about a plane (the first of more: a face picked on the parent, or a point picked with a direction); width centres the part's two faces (fromPoint and the first of more) between the parent's two faces (toPoint and the second of more), as a tab in a slot; profileCentre puts face against face with the middle of the part's face on the middle of the parent's; limitDistance puts flat faces face to face (flip: flush) and leaves the gap where it is between distance and maxDistance, else the nearer of the two; limitAngle leaves the angle (as angle) where it is between angle and maxAngle, else the nearer, and only turns the part."; useWhen "Use it to align a specific point or edge on a part to a point or edge on a parent, for multiple simultaneous mates use MateSet."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point fromPoint required;
    parameter String fromEntity domain ["face", "edge"] default "face";
    parameter Solid parent required;
    parameter Point toPoint required;
    parameter String toEntity domain ["face", "edge"] default "face";
    parameter String kind domain ["coincident", "distance", "angle", "parallel", "perpendicular", "tangent", "concentric", "insert", "flush", "symmetric", "width", "profileCentre", "limitDistance", "limitAngle"] default "coincident";
    parameter Length distance default 0 m;
    parameter Angle angle domain [0 deg,180 deg] default 0 deg;
    parameter Boolean flip default false;
    parameter String axisEnds domain ["flip", "picks"] default "flip";
    parameter List<Real> start default [];
    parameter List<Point> more default [];
    parameter Length maxDistance default 0 m;
    parameter Angle maxAngle domain [0 deg,180 deg] default 180 deg;
  }
  algorithm {
    operation constrainSolid;
  }
}
