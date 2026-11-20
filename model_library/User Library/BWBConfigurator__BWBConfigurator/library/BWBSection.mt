MT BWBSection {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "The section of a blended wing body at a spanwise station y and a chord fraction: the leading edge x, the chord, the thickness ratio, the x of the point at that fraction and the half thickness of the symmetric NACA section there. The body has two linear panels on each side: the centre body from the centreline (chord centreChord, leading edge at x = 0) to blendY, and the transition from blendY to wingRootY, where the outer wing starts."; }
  methodSignature {
    input Length y source configuration.y;
    input Real fraction source configuration.fraction;
    input Length centreChord source configuration.centreChord;
    input Real centreThickness source configuration.centreThickness;
    input Length blendY source configuration.blendY;
    input Length blendX source configuration.blendX;
    input Length blendChord source configuration.blendChord;
    input Real blendThickness source configuration.blendThickness;
    input Length wingRootY source configuration.wingRootY;
    input Length wingRootX source configuration.wingRootX;
    input Length wingRootChord source configuration.wingRootChord;
    input Real wingRootThickness source configuration.wingRootThickness;
    output Length leadingEdgeX source algorithm.leadingEdgeX;
    output Length chord source algorithm.chord;
    output Real thickness source algorithm.thickness;
    output Length x source algorithm.x;
    output Length halfThickness source algorithm.section.halfThickness;
  }
  configuration {
    parameter Length y default 0 m;
    parameter Real fraction domain [0.01,0.99] default 0.3;
    parameter Length centreChord domain [1 m,100 m] default 32 m;
    parameter Real centreThickness domain [0.04,0.3] default 0.16;
    parameter Length blendY domain [0.5 m,50 m] default 9 m;
    parameter Length blendX domain [0 m,100 m] default 15 m;
    parameter Length blendChord domain [0.5 m,100 m] default 15 m;
    parameter Real blendThickness domain [0.04,0.3] default 0.13;
    parameter Length wingRootY domain [1 m,60 m] default 13 m;
    parameter Length wingRootX domain [0 m,100 m] default 20 m;
    parameter Length wingRootChord domain [0.5 m,50 m] default 8 m;
    parameter Real wingRootThickness domain [0.04,0.3] default 0.11;
  }
  algorithm {
    check inputs.y >= 0 m;
    check inputs.y <= inputs.wingRootY;
    check inputs.blendY < inputs.wingRootY;
    // Which panel, and how far along it (0 at its root, 1 at its tip).
    let Boolean inner = inputs.y <= inputs.blendY;
    let Real eta = if algorithm.inner then inputs.y / inputs.blendY else (inputs.y - inputs.blendY) / (inputs.wingRootY - inputs.blendY);
    let Length leadingEdgeX = if algorithm.inner then algorithm.eta * inputs.blendX else inputs.blendX + algorithm.eta * (inputs.wingRootX - inputs.blendX);
    let Length chord = if algorithm.inner then inputs.centreChord + algorithm.eta * (inputs.blendChord - inputs.centreChord) else inputs.blendChord + algorithm.eta * (inputs.wingRootChord - inputs.blendChord);
    let Real thickness = if algorithm.inner then inputs.centreThickness + algorithm.eta * (inputs.blendThickness - inputs.centreThickness) else inputs.blendThickness + algorithm.eta * (inputs.wingRootThickness - inputs.blendThickness);
    let Length x = algorithm.leadingEdgeX + inputs.fraction * algorithm.chord;
    // The body sections are symmetric NACA 00xx, so the upper surface is the half thickness above the chord plane.
    module Geometry.Profiles.NacaCamberPoint section;
    section.chord = algorithm.chord; section.maxCamber = 0; section.thickness = algorithm.thickness; section.fraction = inputs.fraction;
  }
}
