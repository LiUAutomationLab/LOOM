MT SheetRibs {
  descriptor { usage Template; }
  naturalLanguage { summary "Simplified rectangular sheet stiffening beads, split at actual openings in MT. This is not a manufacturer corrugation profile."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length thickness source configuration.thickness;
    input List<List<Length>> openings source configuration.openings;
    output List<Solid> outside source algorithm.outside;
    output List<Solid> inside source algorithm.inside;
  }
  configuration {
    parameter Length width default 1 m;
    parameter Length height default 4 m;
    parameter Length thickness default 40 mm;
    parameter List<List<Length>> openings default [];
  }
  algorithm {
    let List<Solid> outside = [];
    let List<Solid> inside = [];
    for each i in range(128) {
      let Length x = (i+1)*100 mm;
      if x < inputs.width-30 mm {
        let List<Length> stops = [0 m];
        for each opening in inputs.openings {
          if x+12 mm > opening[0] and x-12 mm < opening[2] {
            append opening[1] to stops; append opening[3] to stops;
          }
        }
        append inputs.height to stops;
        for each edge in range(count(stops)) {
          if edge%2 == 0 and edge+1 < count(stops) {
            module Geometry.Solids.BoxSolid bead;
            bead.minimum = {coordinates:[x-8 mm,-inputs.thickness/2-3 mm,stops[edge]]};
            bead.maximum = {coordinates:[x+8 mm,-inputs.thickness/2,stops[edge+1]]};
            append bead.solid to outside;
            module Geometry.Solids.BoxSolid rearBead;
            rearBead.minimum = {coordinates:[x-8 mm,inputs.thickness/2,stops[edge]]};
            rearBead.maximum = {coordinates:[x+8 mm,inputs.thickness/2+3 mm,stops[edge+1]]};
            append rearBead.solid to inside;
          }
        }
      }
    }
  }
}
