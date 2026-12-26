// The pure part of the Review checklist (audit REV-020/021): the profile as table rows, and a row's tone.

export const LIMITS = {
  interference: { key: 'clearance_mm', label: 'mm clearance' },
  thickness: { key: 'minimum_mm', label: 'mm thinnest wall' },
  draft: { key: 'minimum_deg', label: '° draft' },
  'print-check': { key: 'minimum_mm', label: 'mm thinnest wall' },
  quality: { key: 'score', label: 'least score' },
};

export const LABELS = { geometry: 'Geometry check', 'self-intersection': 'Self-intersection', interference: 'Interference', 'hole-alignment': 'Hole alignment', thickness: 'Thinnest wall',
  'sheet-check': 'Sheet check', draft: 'Draft', 'print-check': '3D print check', symmetry: 'Symmetry', 'tolerance-status': 'Tolerance status', quality: 'Build quality' };

/** The profile's checks as rows: { name, label, on, required, limit: { key, label, value } | null }. */
export const profileRows = profile => Object.entries(profile?.checks || {}).map(([name, row]) => ({
  name, label: LABELS[name] || name, on: Boolean(row.on), required: Boolean(row.required),
  limit: LIMITS[name] ? { ...LIMITS[name], value: row[LIMITS[name].key] ?? 0 } : null,
}));

/** The card tone of a checklist row: failed ones red, warnings amber, passes green, the rest quiet. */
export const statusOf = row => ({ fail: 'open', warn: 'changed', pass: 'good' }[row.status] || 'accepted');
