MT AnglePlane {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A reference plane tilted from another plane about one of its own sketch axes, U or V, through its origin. The tilt follows the right-hand rule about that axis: a positive angle about U tips the normal toward -V, about V toward +U. The new plane's sketch axes come from its normal by the rule every plane uses: u = world Z crossed with the normal, made unit length (so u is always level; +X when the normal is straight up or down), and v = normal x u. What that means for a tilt: when the hinge axis is level, u lies along the hinge and v runs up the tilted plane; when the hinge is vertical, v stays the hinge (+Z) and u turns with the plane. The sign of u is the one that keeps u = Z x normal, so it can flip with the sign of the angle. On the standard planes: XY about U by a positive angle: u = +X, v = (0, cos a, sin a); by a negative angle u = -X. XY about V by a positive angle: u = +Y, v = (-cos a, 0, sin a); by a negative angle u = -Y. XZ about U (between -90 and 90 deg): u = +X, v = (0, -sin a, cos a). XZ about V: u = (cos a, sin a, 0), v = +Z. YZ about U (between -90 and 90 deg): u = +Y. YZ about V: u = (-sin a, cos a, 0), v = +Z. Use a positive angle with a level hinge when the sketch should keep its x along the hinge. axis hinge turns the plane by the angle about any line given as hinge (an edge from Axis through edge, a round face's axis from Axis through round, a sketch line; the right-hand rule about the line's direction): a plane at an angle through an edge. pivot, a point, puts the U or V hinge through that point instead of the plane's origin."; useWhen "Use it to tilt a sketch plane from an existing plane about its U or V axis."; }
  methodSignature {
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Plane plane required;
    parameter String axis domain ["U","V","hinge"] default "U";
    parameter Angle angle domain [-180 deg,180 deg] default 30 deg;
    parameter List<Line> hinge default [];
    parameter List<Point> pivot default [];
  }
  algorithm {
    operation anglePlane;
  }
}
