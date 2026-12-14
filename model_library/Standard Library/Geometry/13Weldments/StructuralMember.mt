MT StructuralMember {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "Native weldment members: one length of a profile along each line in paths, centred on the line. size picks a standard section by name (SHS, RHS and CHS tubes of EN 10219, equal angles L, UPN channels, IPE and HEA beams, flat bars FL, round bars RB, British parallel flange channels PFC and equal angles RSA), which sets the whole section; leave it empty to give profile, width, height, wall and flange yourself. profile: SHS, RHS, CHS (width is the outside diameter), angle, channel, I, T or flat. wall is the web or tube wall thickness (0 makes SHS, RHS and CHS solid); flange is the flange thickness of channel, I and T (0 means the same as wall). The section's height side points up (world Z; along X for a vertical member) and rotation turns it about the member's axis. Where two members end at the same point corner decides the joint: miter cuts both on the plane between them, butt lets the first run through and the second stop at its face, butt2 lets the second run through, none leaves the ends as drawn; corners gives each such joint its own treatment (corner 1 is the first joint in path order; an empty entry takes corner); gap is left between the two for the weld. A member that ends on the side of another (a T) stops at that member's face, a gap short of it (tee square), or is coped to it: its end, on the other's axis, is cut by its outer surface, the fish mouth of a tube on a tube (tee cope). stockLength and kerf are the bar length the member is cut from and the saw kerf, for the cut plan. Each member is its own solid with its material and its cut-list properties (Stock, Cut length, End cuts, Stock length, Kerf). Each member is its own solid listed by Weldments > Cut list and Cut plan; draw the frame with Polyline segments or lines between points. anchor puts that point of the section on the line instead of its centre: its area centroid, or a corner or side middle of its box (centroid and the box points work best with mitred corners); mirror flips the section side for side (horizontal) or up for down (vertical). curves are members along curves too (arcs, splines, sketch paths; open), numbered after the lines: the section is carried along the curve without twisting and joins its neighbours at its ends by the curve's end tangents (a tee onto the side of a curved member is left as drawn); its Cut length is the developed centre-line length. Butt joints and tees size the cut by where the anchored section really lies, so an off-centre anchor butts flush."; useWhen "Use it to create standard sections like SHS along straight lines; for a section you drew use CustomStructuralMember."; }
  methodSignature {
    values configuration;
    output List<Solid> members source algorithm.members;
  }
  configuration {
    parameter List<Line> paths required;
    parameter List<Curve> curves default [];
    parameter String profile domain ["SHS", "RHS", "CHS", "angle", "channel", "I", "T", "flat"] default "SHS";
    parameter String size domain ["", "SHS 20x20x2", "SHS 25x25x2.5", "SHS 30x30x2.5", "SHS 30x30x3", "SHS 40x40x3", "SHS 40x40x4", "SHS 50x50x3", "SHS 50x50x4", "SHS 60x60x4", "SHS 70x70x4", "SHS 80x80x4", "SHS 80x80x5", "SHS 100x100x5", "SHS 120x120x6", "SHS 150x150x6", "RHS 40x20x2", "RHS 40x25x2.5", "RHS 50x30x3", "RHS 60x40x3", "RHS 60x40x4", "RHS 80x40x4", "RHS 80x60x4", "RHS 100x50x4", "RHS 100x60x5", "RHS 120x60x5", "RHS 120x80x5", "RHS 150x100x5", "CHS 21.3x2.6", "CHS 26.9x2.6", "CHS 33.7x3.2", "CHS 42.4x3.2", "CHS 48.3x3.2", "CHS 60.3x3.2", "CHS 76.1x3.2", "CHS 88.9x3.2", "CHS 114.3x3.6", "CHS 139.7x4", "L 30x30x3", "L 40x40x4", "L 50x50x5", "L 60x60x6", "L 70x70x7", "L 80x80x8", "L 100x100x10", "UPN 50", "UPN 65", "UPN 80", "UPN 100", "UPN 120", "UPN 140", "UPN 160", "UPN 200", "IPE 80", "IPE 100", "IPE 120", "IPE 140", "IPE 160", "IPE 180", "IPE 200", "IPE 240", "HEA 100", "HEA 120", "HEA 140", "HEA 160", "HEA 200", "FL 30x5", "FL 40x5", "FL 40x8", "FL 50x5", "FL 50x8", "FL 60x6", "FL 80x8", "FL 100x10", "RB 10", "RB 12", "RB 16", "RB 20", "RB 25", "RB 30", "PFC 100x50x10", "PFC 125x65x15", "PFC 150x75x18", "PFC 180x75x20", "PFC 200x90x30", "PFC 230x90x32", "PFC 260x90x35", "PFC 300x90x41", "RSA 40x40x4", "RSA 50x50x5", "RSA 60x60x6", "RSA 70x70x6", "RSA 80x80x8", "RSA 90x90x8", "RSA 100x100x10", "RSA 120x120x10", "RSA 150x150x12"] default "";
    parameter Length width domain [0.002 m,2 m] default 0.04 m;
    parameter Length height domain [0 m,2 m] default 0.04 m;
    parameter Length wall domain [0 m,0.1 m] default 0.003 m;
    parameter Length flange domain [0 m,0.1 m] default 0 m;
    parameter Angle rotation domain [-180 deg,180 deg] default 0 deg;
    parameter String corner domain ["miter", "butt", "butt2", "none"] default "miter";
    parameter String tee domain ["square", "cope"] default "square";
    parameter Length gap domain [0 m,0.05 m] default 0 m;
    parameter Length stockLength domain [0.1 m,30 m] default 6 m;
    parameter Length kerf domain [0 m,0.02 m] default 0.003 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String anchor domain ["centre", "centroid", "top left", "top centre", "top right", "middle left", "middle right", "bottom left", "bottom centre", "bottom right"] default "centre";
    parameter String mirror domain ["none", "horizontal", "vertical"] default "none";
    parameter List<String> corners default [];
  }
  algorithm {
    let List<Solid> members = [];
    for each i in range(count(inputs.paths) + count(inputs.curves)) {
      module Geometry.Weldments.FrameMember member;
      member.index = i;
      member.paths = inputs.paths;
      member.curves = inputs.curves;
      member.profile = inputs.profile;
      member.size = inputs.size;
      member.width = inputs.width;
      member.height = inputs.height;
      member.wall = inputs.wall;
      member.flange = inputs.flange;
      member.rotation = inputs.rotation;
      member.corner = inputs.corner;
      member.corners = inputs.corners;
      member.tee = inputs.tee;
      member.gap = inputs.gap;
      member.stockLength = inputs.stockLength;
      member.kerf = inputs.kerf;
      member.material = inputs.material; member.colour = inputs.colour;
      member.anchor = inputs.anchor;
      member.mirror = inputs.mirror;
      append member.solid to members;
    }
  }
}
