MT FixtureAssembly {
  descriptor { usage Template; }
  naturalLanguage { summary "Ordered MT-authored fixture generation from named contact frames. Contact positions stay fixed while reach, clamps and replaceable unit constructions change."; }
  methodSignature {
    input List<FixtureContact> contacts source configuration.contacts;
    input Point minimum source configuration.minimum;
    input Point maximum source configuration.maximum;
    input Length baseTop source configuration.baseTop;
    input Length reach source configuration.reach;
    input Boolean open source configuration.open;
    input List<FixtureOverride> overrides source configuration.overrides;
    input Method<FixtureRequest,FixtureUnitResult> supportMethod source configuration.supportMethod;
    input Method<FixtureRequest,FixtureUnitResult> locatorMethod source configuration.locatorMethod;
    input Method<FixtureRequest,FixtureUnitResult> clampMethod source configuration.clampMethod;
    output List<Solid> base source algorithm.base.solids;
    output List<Solid> units source algorithm.units;
    output List<Point> tips source algorithm.tips;
    output List<Point> feet source algorithm.feet;
    output List<FixtureSetting> settings source algorithm.settings;
  }
  configuration {
    parameter List<FixtureContact> contacts required;
    parameter Point minimum required;
    parameter Point maximum required;
    parameter Length baseTop default 30 mm;
    parameter Length reach default 180 mm;
    parameter Boolean open default false;
    parameter List<FixtureOverride> overrides default [];
    parameter Method<FixtureRequest,FixtureUnitResult> supportMethod default Geometry.Fixtures.Factories.SupportUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> locatorMethod default Geometry.Fixtures.Factories.PinLocatorUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> clampMethod default Geometry.Fixtures.Factories.SwingClampFactory;
  }
  algorithm {
    check count(inputs.contacts) > 0 and distinct([row.name for row in inputs.contacts]);
    check distinct([row.name for row in inputs.overrides]);
    for each override in inputs.overrides {
      let List<String> found = [];
      for each c in inputs.contacts { if c.name == override.name { append c.name to found; } }
      check count(found) == 1;
      check count(override.reach) <= 1 and count(override.open) <= 1;
    }
    replaceable module Geometry.Fixtures.Bases.FramedFixtureBase base;
    base.minimum = inputs.minimum; base.maximum = inputs.maximum; base.top = inputs.baseTop;
    let List<Solid> units = []; let List<List<Solid>> rows = []; let List<Point> tips = []; let List<Point> feet = []; let List<FixtureSetting> settings = [];
    for each contact in inputs.contacts {
      let List<FixtureOverride> matches = [];
      for each o in inputs.overrides { if o.name == contact.name { append o to matches; } }
      let Length reach = if count(matches) == 1 and count(matches[0].reach) == 1 then matches[0].reach[0] else inputs.reach;
      let Boolean open = if count(matches) == 1 and count(matches[0].open) == 1 then matches[0].open[0] else inputs.open;
      check contact.role == "support" or contact.role == "locator" or contact.role == "clamp";
      let FixtureRequest request = {contact: contact,baseTop: inputs.baseTop,reach: reach,open: open};
      if contact.role == "support" {
        let FixtureUnitResult support = invoke(inputs.supportMethod,request);
        append support.solids to rows; append support.contactTip to tips; append support.foot to feet;
      } else {
        if contact.role == "locator" {
          let FixtureUnitResult locator = invoke(inputs.locatorMethod,request);
          append locator.solids to rows; append locator.contactTip to tips; append locator.foot to feet;
        } else {
          let FixtureUnitResult clamp = invoke(inputs.clampMethod,request);
          append clamp.solids to rows; append clamp.contactTip to tips; append clamp.foot to feet;
        }
      }
      let Point foot = feet[count(feet) - 1];
      let List<Solid> pieces = rows[count(rows) - 1];
      check foot.coordinates[0] - 55 mm >= inputs.minimum.coordinates[0] and foot.coordinates[0] + 55 mm <= inputs.maximum.coordinates[0];
      check foot.coordinates[1] - 45 mm >= inputs.minimum.coordinates[1] and foot.coordinates[1] + 45 mm <= inputs.maximum.coordinates[1];
      for each i in range(count(pieces)) { append labelGeometry(pieces[i],indexedName(contact.name + "/",i)) to units; }
      append {name: contact.name,role: contact.role,frame: contact.frame,reach: reach,open: open} to settings;
    }
  }
}
