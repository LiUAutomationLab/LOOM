// Sheet > Flat > Export flat pattern... (design tools audit SM-014, 2026-12-08): one dialog for the flat-pattern DXF and its options, instead of a
// button per option. It fires the export action the buttons fired, with the options as the export query (geometry_sheet_options.dxf_options).

export const FLAT_EXPORT_DEFAULTS = { notes: false, layers: 'named', splines: 'lines', labels: 'label', split: false, forms: false };

export const FLAT_EXPORT_CHOICES = {
  layers: [['named', 'Named layers (CUT, BEND_UP, BEND_DOWN...)'], ['single', 'Everything on layer 0']],
  splines: [['lines', 'Free curves as short lines'], ['arcs', 'Free curves as arcs (within 0.01 mm)']],
  labels: [['label', 'Part name below the part'], ['etch', 'Part name inside the outline (ETCH layer)'], ['none', 'No part name']],
};

/** The mt-action detail that downloads the flat pattern with these options: one DXF, or a zip of one DXF per part. */
export function flatExportRequest(form = {}) {
  const value = { ...FLAT_EXPORT_DEFAULTS, ...form };
  const options = {};
  if (value.notes) options.dxfnotes = '1';
  if (value.layers !== 'named') options.dxflayers = value.layers;
  if (value.splines !== 'lines') options.dxfsplines = value.splines;
  if (value.labels !== 'label') options.dxflabels = value.labels;
  if (value.forms) options.dxfforms = '1';
  return { action: value.split ? 'export:dxfparts' : 'export:dxf', options };
}
