MT MateSet {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Mate set: several mates between several parts solved together, not one after another as a chain of Constrain modules is. ground stays where it is (part 0); parts move (part 1, 2, ...). Mate k joins the face or edge picked at fromPoints[k] on part fromParts[k] (default 1) to the one picked at toPoints[k] on part toParts[k] (default 0, the ground), by kinds[k]: coincident, distance, angle, parallel, perpendicular, tangent or concentric, as in Constrain; distances, angles, flips and the entities (face or edge) give one item per mate or stay empty. The poses of all moving parts are solved at once (least squares over their rigid moves, from where they are drawn), so a mate never undoes an earlier one. freedom is how many motions no mate holds (0: fully constrained), redundant how many conditions repeat others; a set no pose can meet is an error naming the mates still off (over-constrained). starts (12 numbers per moving part, a 3 x 4 move each; the 3D view's drag writes it) is where the solve starts from instead of where the parts are drawn, picks still made on the parts as drawn. solid is the first part moved, solids every part."; useWhen "Use it to solve several mates between multiple parts simultaneously, rather than applying them one after another as a chain."; }
  outputs {
    output Solid solid;
    output List<Solid> solids;
    output Integer freedom;
    output Integer redundant;
    output String status;
  }
  parameters {
    parameter Solid ground required;
    parameter List<Solid> parts required;
    parameter List<String> kinds required;
    parameter List<Integer> fromParts default [];
    parameter List<Point> fromPoints required;
    parameter List<String> fromEntities default [];
    parameter List<Integer> toParts default [];
    parameter List<Point> toPoints required;
    parameter List<String> toEntities default [];
    parameter List<Length> distances default [];
    parameter List<Angle> angles default [];
    parameter List<Boolean> flips default [];
    parameter List<Real> starts default [];
    parameter String frames domain ["world", "parts"] default "world";
  }
  steps {
    operation mateSet;
  }
}
