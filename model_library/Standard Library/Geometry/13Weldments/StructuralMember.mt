MT StructuralMember {
  descriptor { version "0.2"; usage Template; }
  about { summary "Native weldment members: one length of a profile along each line in paths, centred on the line. size picks a standard section by name (SHS, RHS and CHS tubes of EN 10219, angles L, channels UPN and UPE, beams IPE, HEA and HEB, tees T, flat bars FL, round bars RB, British channels PFC and angles RSA, American W, C and HSS; a file frame_profiles.json in User Library/Specs adds your own), which sets the whole section; leave it empty to give profile, width, height, wall and flange yourself. profile: SHS, RHS, CHS (width is the outside diameter), angle, channel, I, T or flat. wall is the web or tube wall thickness (0 makes SHS, RHS and CHS solid); flange is the flange thickness of channel, I and T (0 means the same as wall). The section's height side points up (world Z; along X for a vertical member) and rotation turns it about the member's axis. Where two members end at the same point corner decides the joint: miter cuts both on the plane between them, butt lets the first run through and the second stop at its face, butt2 lets the second run through, none leaves the ends as drawn; corners gives each such joint its own treatment (corner 1 is the first joint in path order; an empty entry takes corner); gap is left between the two for the weld. A member that ends on the side of another (a T) stops at that member's face, a gap short of it (tee square), or is coped to it: its end, on the other's axis, is cut by its outer surface, the fish mouth of a tube on a tube (tee cope). stockLength and kerf are the bar length the member is cut from and the saw kerf, for the cut plan. Each member is its own solid with its material and its cut-list properties (Stock, Cut length, End cuts, Stock length, Kerf). Each member is its own solid listed by Weldments > Cut list and Cut plan; draw the frame with Polyline segments or lines between points. anchor puts that point of the section on the line instead of its centre: its area centroid, or a corner or side middle of its box (centroid and the box points work best with mitred corners); mirror flips the section side for side (horizontal) or up for down (vertical). curves are members along curves too (arcs, splines, sketch paths; open), numbered after the lines: the section is carried along the curve without twisting and joins its neighbours at its ends by the curve's end tangents (a tee onto the side of a curved member is left as drawn); its Cut length is the developed centre-line length. Butt joints and tees size the cut by where the anchored section really lies, so an off-centre anchor butts flush. Where three or more members meet at a corner, such as the corner of a box frame, each is cut to the ones it would run into, so no two share any material. fitTo names bodies made by other features that the members must fit between, such as two rails for a cross bar: each end that reaches one of them is cut where it meets it, flat or coped to a round one. radii draws the section with the corner radii of its standard, so its mass is right; off draws sharp corners."; useWhen "Use it to create standard sections like SHS along straight lines; for a section you drew use CustomStructuralMember."; }
  outputs {
    output List<Solid> members source steps.members;
  }
  parameters {
    parameter List<Line> paths required;
    parameter List<Curve> curves default [];
    parameter String profile domain ["SHS", "RHS", "CHS", "angle", "channel", "I", "T", "flat"] default "SHS";
    parameter String size domain specNames("frame_profiles", "optional") default "";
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
    parameter List<Solid> fitTo default [];
    parameter Boolean radii default false;
  }
  steps {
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
      member.corners = inputs.corners; member.fitTo = inputs.fitTo; member.radii = inputs.radii;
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
